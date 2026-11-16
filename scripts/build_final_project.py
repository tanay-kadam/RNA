"""Build source-linked final tables, scientific figures and an offline evidence demo."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
from typing import Any
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.arm_sensitivity import ArmCurve, pessimistic_ranks
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def read_json(path: Path) -> Any:
    """Read a UTF-8 evidence receipt."""
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path: Path) -> str:
    """Fingerprint a source or output file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Write strict finite JSON for use across the report and deck."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Export complete unrounded scalar table data."""
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def build(config_path: Path) -> dict[str, Any]:
    """Require verified evidence before generating the submission's shared data."""
    cfg = yaml.safe_load(config_path.read_text(encoding='utf-8')); set_seed(cfg['seed'])
    out = ROOT / cfg['output_dir']; out.mkdir(parents=True, exist_ok=True)
    run = ROOT / 'results/runs' / cfg['run_name']; run.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=run / 'build.log')
    evidence = ROOT / cfg['evidence_dir']; sensitivity = read_json(evidence / 'summary.json')
    assert read_json(evidence / 'orchestration.json')['status'] == 'complete'
    assert digest(evidence / 'curves.npz') == sensitivity['curves_sha256']
    checked = {}
    for relative, expected in sensitivity['inputs_sha256'].items():
        path = ROOT / relative
        if path.exists():
            actual = digest(path)
            if actual != expected:
                normalized = hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
                if normalized != expected:
                    raise ValueError('local source differs from analyzed source: ' + relative)
                checked[relative] = {'raw_sha256': actual, 'analyzed_sha256': expected,
                                     'equivalence': 'CRLF-to-LF normalization only'}
            else:
                checked[relative] = {'raw_sha256': actual, 'analyzed_sha256': expected,
                                     'equivalence': 'exact bytes'}
    suites = list(ET.parse(evidence / 'final_tests.xml').getroot().iter('testsuite'))
    tests = {key: sum(int(s.attrib[key]) for s in suites) for key in ['tests', 'failures', 'errors', 'skipped']}
    assert tests['failures'] == tests['errors'] == tests['skipped'] == 0
    arm_evidence = ROOT / cfg['arm_training_evidence']
    arm_training = read_json(arm_evidence / 'summary.json')
    correction = read_json(arm_evidence / 'execution_correction.json')
    fitted_snapshot = arm_evidence / correction['fitted_source_snapshot']
    assert digest(fitted_snapshot) == correction['fitted_source_sha256']
    assert read_json(arm_evidence / 'orchestration.json')['status'] == 'complete'
    assert digest(arm_evidence / 'predictions.npz') == arm_training['predictions_sha256']
    for relative, expected in arm_training['inputs_sha256'].items():
        path = ROOT / relative
        if relative == correction['source_path']:
            assert expected == correction['fitted_source_sha256']
            assert hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == correction['corrected_source_sha256']
            continue
        if relative == 'tests/test_arm_training.py':
            inventory = read_json(ROOT / cfg['source_inventory'])['files']
            assert hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == inventory[relative]
            continue
        if path.exists() and digest(path) != expected:
            if hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != expected:
                raise ValueError('arm-training source mismatch: ' + relative)
    arm_suites = list(ET.parse(arm_evidence / 'final_tests.xml').getroot().iter('testsuite'))
    tests = {key: sum(int(s.attrib[key]) for s in arm_suites) for key in ['tests', 'failures', 'errors', 'skipped']}
    assert tests['failures'] == tests['errors'] == tests['skipped'] == 0
    arm_examples = read_json(arm_evidence / 'demo_examples.json')
    assert read_json(arm_evidence / 'local_verification.json')['status'] == 'passed'
    assert arm_examples['summary_sha256'] == digest(arm_evidence / 'summary.json')
    arm_rows = [{'mode': mode, **{phase + '_' + k: v for phase, metrics in values.items() for k,v in metrics.items()}}
                for mode, values in arm_training['means'].items()]
    write_csv(out / 'arm_training_results.csv', arm_rows)
    cold = read_json(ROOT / cfg['cold_results']); grouped = read_json(ROOT / cfg['grouped_results'])
    original = read_json(ROOT / cfg['original_results'])
    names = {'unary': 'RNA baseline', 'raw_seed': 'Genuine pairing', 'decoy_seed': 'Shuffled pairing'}
    cold_rows = [{'partition': r['partition'], 'condition': r['condition'], 'model': names[r['condition']],
                  'test_ap_mean': r['ap_mean'], 'test_ap_sample_sd': r['ap_sample_sd']}
                 for r in cold['partition_metrics']]
    grouped_rows = []
    labels = {'sequence': 'Sequence', 'pairing': 'Sequence + pairing',
              'graph': 'Sequence + graph', 'graph_pairing': 'Sequence + graph + pairing'}
    for split in ['original', 'combined']:
        for mode in ['sequence', 'pairing', 'graph', 'graph_pairing']:
            selected = [r for r in grouped['results'] if r['split'] == split and r['mode'] == mode]
            assert len(selected) == 3
            grouped_rows.append({'split': split, 'mode': mode, 'model': labels[mode],
                **{phase + '_' + metric + '_' + stat: float(fun([r[phase][metric] for r in selected]))
                   for phase in ['val', 'test'] for metric in ['ap', 'auroc']
                   for stat, fun in [('mean', np.mean), ('sample_sd', lambda x: np.std(x, ddof=1))]}})
    write_csv(out / 'cold_results.csv', cold_rows)
    write_csv(out / 'grouped_results.csv', grouped_rows)
    write_csv(out / 'sensitivity_results.csv', sensitivity['rows'])
    curves = np.load(evidence / 'curves.npz'); witness_checks = 0
    for row in sensitivity['rows']:
        prefix = f"s{row['seed']}_q{row['query']}"
        curve = ArmCurve(*(curves[prefix + '_' + k] for k in ['base', 'offset', 'slope', 'weight']))
        suffix = prefix + '_interval_' + str(row['interval'][0]) + '_' + str(row['interval'][1])
        values = curve.evaluate(curves[suffix + '_witness'])
        ranks = pessimistic_ranks(values, 1e-8).diagonal()
        np.testing.assert_array_equal(ranks, curves[suffix + '_maximum_rank'])
        witness_checks += len(ranks)
    examples = []
    for seed in sensitivity['seeds']:
        options = [r for r in sensitivity['rows'] if r['seed'] == seed and r['interval'] == [0., 1.]]
        chosen = max(options, key=lambda r: (r['endpoint_false_certificates'], r['maximum_endpoint_blend_score_error']))
        prefix = f"s{seed}_q{chosen['query']}"; suffix = prefix + '_interval_0.0_1.0'
        examples.append({'seed': seed, 'query': chosen['query'], 'targets': curves['targets'].tolist(),
            **{k: curves[prefix + '_' + k].tolist() for k in ['base', 'offset', 'slope', 'weight']},
            'maximum_rank': curves[suffix + '_maximum_rank'].tolist(),
            'witness': curves[suffix + '_witness'].tolist(),
            'endpoint_maximum_rank': curves[suffix + '_endpoint_maximum_rank'].tolist()})
    data = {'author': cfg['author'], 'repository': cfg['repository'], 'course': cfg['course'],
        'cold': cold_rows, 'grouped': grouped_rows, 'sensitivity': sensitivity['aggregate'],
        'verification': sensitivity['verification'], 'tests': tests,
        'arm_training': arm_training, 'arm_training_examples': arm_examples,
        'query_count': sensitivity['queries'], 'eligible_queries': sensitivity['eligible_queries'],
        'targets_per_query': sensitivity['targets_per_query'], 'examples': examples,
        'example_selection': 'Illustrative cases selected after analysis for endpoint failures, then largest endpoint-blend error.',
        'local_source_files_verified': checked, 'local_witness_ranks_replayed': witness_checks}
    write_json(out / 'project_results.json', data)
    figures = ROOT / 'paper/figures/final_project'; figures.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'savefig.bbox': 'tight', 'font.family': 'DejaVu Sans'})
    colors = ['#687888', '#087f8c', '#b88631']
    fig, ax = plt.subplots(figsize=(6.3, 2.9))
    for j, (condition, name) in enumerate(names.items()):
        rows = [r for r in cold_rows if r['condition'] == condition]
        ax.errorbar(np.arange(3) + (j - 1) * .13, [r['test_ap_mean'] for r in rows],
                    yerr=[r['test_ap_sample_sd'] for r in rows], fmt='o', capsize=3,
                    color=colors[j], label=name)
    ax.set_xticks(range(3), ['Partition 20261117', 'Partition 20261119', 'Partition 20261120'])
    ax.set_ylabel('Test average precision'); ax.set_ylim(.57, .87)
    ax.legend(loc='lower left', fontsize=8, frameon=False); ax.grid(axis='y', alpha=.18)
    fig.tight_layout(); fig.savefig(figures / 'cold_results.pdf'); fig.savefig(out / 'cold_results.png', dpi=cfg['figure_dpi']); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6.3, 2.7))
    rows = [r for r in grouped_rows if r['split'] == 'combined']
    ax.barh(np.arange(4), [r['test_ap_mean'] for r in rows], color=['#8b98a5', '#40a9a7', '#687888', '#087f8c'],
            xerr=[r['test_ap_sample_sd'] for r in rows], capsize=3)
    ax.set_yticks(range(4), [r['model'] for r in rows]); ax.invert_yaxis(); ax.set_xlim(0, .75)
    ax.set_xlabel('Grouped-cohort test average precision')
    for i, r in enumerate(rows): ax.text(r['test_ap_mean'] + .018, i, f"{r['test_ap_mean']:.3f}", va='center', fontsize=9)
    fig.tight_layout(); fig.savefig(figures / 'grouped_results.pdf'); fig.savefig(out / 'grouped_results.png', dpi=cfg['figure_dpi']); plt.close(fig)
    example = examples[0]; curve = ArmCurve(*(np.asarray(example[k]) for k in ['base', 'offset', 'slope', 'weight']))
    points = np.linspace(0, 1, 501); scores = curve.evaluate(points)
    endpoints = np.array(example['endpoint_maximum_rank']); maximum = np.array(example['maximum_rank'])
    selected = np.flatnonzero((endpoints <= 5) & (maximum > 5)).tolist()
    selected += [int(i) for i in np.argsort(-scores[250])[:5] if int(i) not in selected]
    selected = selected[:7]
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.8))
    ranks = pessimistic_ranks(scores, 1e-8)
    for i in selected:
        label = f"Target {example['targets'][i]}"
        axes[0].plot(points, scores[:, i], label=label, lw=1.5)
        axes[1].plot(points, ranks[:, i], lw=1.5)
    axes[0].set_ylabel('Frozen model logit'); axes[1].set_ylabel('Pessimistic rank')
    axes[1].axhline(5, color='#333333', linestyle=':', lw=1); axes[1].invert_yaxis()
    for ax in axes: ax.set_xlabel('Arm A feature-mixture weight p')
    axes[0].legend(fontsize=6, frameon=False, loc='best')
    fig.tight_layout(); fig.savefig(figures / 'arm_curves.pdf'); fig.savefig(out / 'arm_curves.png', dpi=cfg['figure_dpi']); plt.close(fig)
    macros = [r'\newcommand{\FullCertCount}{' + str(data['sensitivity'][0]['certified']) + '}',
              r'\newcommand{\FullPairCount}{' + str(data['sensitivity'][0]['pairwise_certified']) + '}',
              r'\newcommand{\FullIndependentCount}{' + str(data['sensitivity'][0]['independent_certified']) + '}',
              r'\newcommand{\FullEndpointFalse}{' + str(data['sensitivity'][0]['endpoint_false_certificates']) + '}',
              r'\newcommand{\RepositoryTests}{' + str(tests['tests']) + '}']
    outcome = 'passes the declared robustness and AP gate' if arm_training['success_gate_passed'] else 'does not pass the declared robustness and AP gate'
    macros.append(r'\newcommand{\ArmOutcome}{' + outcome + '}')
    (ROOT / 'paper/generated_results.tex').write_text('\n'.join(macros) + '\n', encoding='utf-8')
    display = {'ordinary':'Ordinary', 'random':'Random mixture', 'independent':'Independent mixtures',
               'grid':'17-point grid', 'exact':'Boundary search', 'no_pairing':'No pairing'}
    rows = []
    for mode, metrics in arm_training['means'].items():
        selected = next(r for r in arm_training['selection']['selected'] if r['mode'] == mode)
        rows.append(f"{display[mode]} & {selected['weight']:.2f} & {metrics['validation']['ap']:.5f} & {metrics['validation']['stress_loss']:.5f} & {metrics['test']['ap']:.5f} & {metrics['test']['stress_loss']:.5f} " + r'\\')
    comparison = arm_training['comparisons']; q = arm_training['coverage']
    section = r'''\subsection{Shared-arm training: controlled outcome}
The new experiment uses ''' + str(q['train']['eligible_queries']) + '/' + str(q['val']['eligible_queries']) + '/' + str(q['test']['eligible_queries']) + r''' eligible training/validation/test queries. After the fixed per-class cap,
the stress cohorts contain 1,878/978/662 candidate records. The cap removes
1,198 validation candidates and none from training or testing; 85 training
queries lack one label class and are excluded. The ordinary BCE still uses
all 5,260/3,540/2,420 train/validation/test supervised candidate pairs.
These fresh fits retain the full RNA-FM features and trainable two-layer graph
encoder; they are distinct from the earlier PCA/fixed-aggregation comparison.

\begin{table}[t]
\centering\small
\caption{New training comparison. Means of three initialization metrics, not
an ensemble. AP uses the original feature-max policy on all supervised
candidates. Loss is exact shared-mixture query-mean hinge loss; lower is better.}
\label{tab:armtraining}
\begin{tabular}{lrrrrr}\toprule
Training method & $\lambda$ & Val AP & Val loss & Test AP & Test loss\\\midrule
''' + '\n'.join(rows) + r'''
\bottomrule\end{tabular}
\end{table}

Validation selects weight 0.1 for boundary search and the grid control.
Boundary search reduces validation loss by ''' + f"{100*comparison['grid']['validation_relative_loss_gain']:.3f}" + r'''\% versus the strongest eligible control (grid), below the declared 10\%
gate. Its test loss is ''' + f"{100*(-comparison['grid']['test_relative_loss_gain']):.3f}" + r'''\% higher than grid. The paired relation-component bootstrap 95\% interval
for boundary-minus-grid test loss is [''' + ', '.join(f'{x:.5f}' for x in comparison['grid']['test_query_loss_difference_interval']) + r''']; the experiment does not establish a boundary-search advantage.

Relative to ordinary training, boundary search reduces test loss by ''' + f"{100*comparison['ordinary']['test_relative_loss_gain']:.2f}" + r'''\%, but original-policy AP falls by ''' + f"{-100*comparison['ordinary']['test_ap_difference']:.3f}" + r''' percentage points, exceeding the allowed 0.5-point decline.
No-pairing has lower stress loss but substantially worse AP and is validation
ineligible. This control demonstrates why stress loss alone is insufficient.
The extension \ArmOutcome{}. The result supports a working RNA-specific
training implementation and a controlled negative comparison, rather than an
improved algorithm or a cleared research-novelty claim. This reused corpus
does not provide an untouched confirmatory test of the research direction.

\paragraph{Verification and execution.}
All 30 fits completed. The total of fit-process runtimes is ''' + f"{arm_training['total_fit_seconds']:.1f}" + r''' CPU seconds; fits ran concurrently, so this is not wall-clock time.
The audit replayed 18 selected validation checkpoints, 1,800 actual-head
mixture witnesses and 216 dense-grid comparisons. Maximum analytic/direct
double-precision score discrepancy is ''' + f"{arm_training['verification']['max_curve_score_error']:.2e}" + r'''. The full repository suite passes \RepositoryTests{} tests with zero
failures/errors/skips. A selection-receipt NumPy boolean serialization error
was corrected after fitting; the fitted source and initial failure log remain
preserved. AST comparison confirms training, preparation and loss/evaluation
functions did not change. Local score, metric and bootstrap checks pass.
'''
    (ROOT / 'paper/arm_training_results.tex').write_text(section, encoding='utf-8')
    template = (ROOT / 'src/web/final_project_demo.html').read_text(encoding='utf-8')
    (out / 'demo.html').write_text(template.replace('__PROJECT_DATA__', json.dumps(data, separators=(',', ':'))), encoding='utf-8')
    source_paths = [config_path, ROOT / cfg['cold_results'], ROOT / cfg['grouped_results'],
                    ROOT / cfg['original_results'], evidence / 'summary.json', evidence / 'final_tests.xml']
    receipt = {'status': 'complete', 'tests': tests, 'local_witness_ranks_replayed': witness_checks,
               'local_analysis_sources_verified': len(checked),
               'inputs_sha256': {str(p.relative_to(ROOT)): digest(p) for p in source_paths},
               'outputs_sha256': {str(p.relative_to(ROOT)): digest(p) for p in out.iterdir() if p.is_file()}}
    write_json(run / 'summary.json', receipt)
    (run / 'links_report.txt').write_text(cfg['repository'] + '\nSource evidence: ' + cfg['evidence_dir'] + '\n')
    LOG.info('Built source-linked figures, tables, shared deck data and offline demo')
    return receipt


def main() -> None:
    """Generate submission assets from the frozen evidence configuration."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', default='configs/final_submission.yaml')
    args = parser.parse_args(); result = build(ROOT / args.config)
    print(json.dumps({k: result[k] for k in ['status', 'tests', 'local_witness_ranks_replayed', 'local_analysis_sources_verified']}))


if __name__ == '__main__':
    main()
