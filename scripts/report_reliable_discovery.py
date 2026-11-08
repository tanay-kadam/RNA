"""Audit pilot predictions, contrast locked claims and report all failed gates."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import platform
import sys
from typing import Any

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.graph.reliable_discovery import (binary_metrics, claim_metrics, event_weights,
                                         verification_replay)
from src.models.reliable_discovery import observed_risk
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def interval(values: list[float], seed: int, replicates: int) -> dict[str, Any]:
    """Descriptive run-resampling interval; overlapping partitions are not independent."""
    values_array = np.asarray(values)
    rng = np.random.default_rng(seed)
    means = values_array[rng.integers(len(values), size=(replicates, len(values)))].mean(1)
    return {'mean': float(values_array.mean()), 'sd': float(values_array.std(ddof=1)) if len(values) > 1 else 0.,
            'lower': float(np.quantile(means, .025)), 'upper': float(np.quantile(means, .975)),
            'positive_runs': int(np.sum(values_array > 0)), 'runs': len(values),
            'positive_fraction': float(np.mean(values_array > 0)),
            'interval_scope': 'descriptive resampling of overlapping partition/initialization runs'}


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Save flat machine-readable metrics without dropping any row."""
    if not rows:
        return
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=sorted(set().union(*(r.keys() for r in rows))))
        writer.writeheader()
        writer.writerows(rows)


def duplicate_stress(cfg: dict[str, Any]) -> dict[str, Any]:
    """Compare saved-event pooling and actual objective gradients under record copying."""
    records = [{'pair': '0', 'event': 'paperA'}, {'pair': '1', 'event': 'paperB'}]
    results = []
    gradients = {}
    for copies in cfg['evidence']['duplicate_counts']:
        repeated = records + [records[0]] * (copies - 1)
        entry = {'copies_of_first_event': copies}
        for label, deduplicate in [('naive', False), ('deduplicated', True)]:
            weights = event_weights(repeated, deduplicate)
            values = torch.tensor([.2, -.3, .1], requires_grad=True)
            loss = observed_risk(values, torch.tensor([1, 1, 0], dtype=torch.bool),
                                 torch.tensor([weights['0'], weights['1'], 1.]), 'deduplicated_bce', .5)
            loss.backward()
            entry[label + '_loss'] = float(loss.detach())
            entry[label + '_gradient'] = values.grad.tolist()
            gradients[(copies, label)] = values.grad.detach().numpy()
        results.append(entry)
    base = cfg['evidence']['duplicate_counts'][0]
    invariant = all(np.array_equal(gradients[(n, 'deduplicated')], gradients[(base, 'deduplicated')])
                    for n in cfg['evidence']['duplicate_counts'])
    return {'deduplicated_gradient_exactly_invariant': invariant, 'rows': results,
            'scope': 'deterministic unit stress test; simple deduplication has this same property'}


def group_bootstrap(labels: np.ndarray, proposed: np.ndarray, baseline: np.ndarray,
                    groups: np.ndarray, seed: int, replicates: int) -> dict[str, Any]:
    """Bootstrap paired positive/unlabeled blocks by held-out publication component."""
    unique = np.unique(groups)
    indices = [np.flatnonzero(groups == g) for g in unique]
    rng = np.random.default_rng(seed)
    deltas = []
    for _ in range(replicates):
        picked = np.concatenate([indices[i] for i in rng.integers(len(indices), size=len(indices))])
        if len(np.unique(labels[picked])) < 2:
            continue
        deltas.append(binary_metrics(labels[picked], proposed[picked])['ap'] -
                      binary_metrics(labels[picked], baseline[picked])['ap'])
    return {'lower': float(np.quantile(deltas, .025)), 'upper': float(np.quantile(deltas, .975)),
            'groups': len(unique), 'replicates': len(deltas),
            'scope': 'paired source-component bootstrap of seed-averaged scores within one partition'}


def report(cfg: dict[str, Any]) -> dict[str, Any]:
    """Recompute metrics from artifacts and classify the three predeclared pilot claims."""
    out = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    folder = out / 'report'
    folder.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=out / 'report.log')
    prepared = json.loads((out / 'prepared.json').read_text())
    expected = len(cfg['training']['seeds']) * len(cfg['data']['partition_seeds']) * 10
    trials, identities, verification = [], [], []
    evidence_index = {}
    identity_index = {}
    verification_index: dict[tuple[int, int], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    audit_failures = []
    model_scores = {}
    for partition in cfg['data']['partition_seeds']:
        data = dict(np.load(out / 'partitions' / str(partition) / 'data.npz'))
        message = set(map(tuple, data['message_pairs'].tolist()))
        sets = [set(map(tuple, data[p + '_pairs'].tolist())) for p in ['train', 'validation', 'test']]
        if any(message & s for s in sets) or any(sets[i] & sets[j] for i in range(3) for j in range(i)):
            audit_failures.append('pair overlap: ' + str(partition))
        for phase in ['train', 'validation', 'test']:
            for other in ['train', 'validation', 'test']:
                if phase < other:
                    pubs = lambda p: {v for value in data[p + '_publications'] for v in str(value).split('|') if v}
                    if pubs(phase) & pubs(other):
                        audit_failures.append('publication overlap: ' + str(partition))
        for seed in cfg['training']['seeds']:
            for trial in sorted((out / 'trials' / str(partition)).glob('*_s' + str(seed))):
                if trial.name.startswith('smoke_'):
                    continue
                record = json.loads((trial / 'summary.json').read_text())
                if record['status'] != 'completed' or digest(trial / 'checkpoint.pt') != record['checkpoint_sha256']:
                    audit_failures.append('incomplete/corrupt checkpoint: ' + str(trial))
                    continue
                predictions = dict(np.load(trial / 'predictions.npz'))
                metrics = binary_metrics(data['test_labels'], predictions['test'])
                if abs(metrics['ap'] - record['test']['ap']) > 1e-10:
                    audit_failures.append('AP recomputation: ' + str(trial))
                if not json.loads((trial / 'replay.json').read_text())['passed']:
                    audit_failures.append('replay failed: ' + str(trial))
                row = {'partition': partition, 'seed': seed, 'method': record['method'], 'prior': record['prior'],
                       **metrics, 'best_epoch': record['best_epoch'], 'checkpoint': str(trial.relative_to(out))}
                trials.append(row)
                evidence_index[(partition, seed, record['method'], record['prior'])] = metrics['ap']
                if record['prior'] == cfg['evidence']['class_prior']:
                    model_scores[(partition, seed, record['method'])] = predictions['test']
            simulation_path = out / 'simulations' / str(partition) / str(seed)
            simulation = json.loads((simulation_path / 'summary.json').read_text())
            for row in simulation['identity']:
                artifact = dict(np.load(simulation_path / (row['method'] + '_claims.npz')))
                actual = claim_metrics(artifact['levels'], artifact['choices'], artifact['truth'], artifact['labels'])
                if any(abs(actual[k] - row[k]) > 1e-10 for k in actual):
                    audit_failures.append('identity metric recomputation failed')
                identities.append({'partition': partition, 'seed': seed, **row})
                identity_index[(partition, seed, row['method'])] = row
            inputs = dict(np.load(simulation_path / 'verification_inputs.npz'))
            mapping = dict(np.load(simulation_path / 'identity_inputs.npz'))
            truth = {int(g): int(mapping['truth'][g]) for g in inputs['groups']}
            for row in simulation['verification']:
                audit = verification_replay(inputs['groups'], inputs['probabilities'], inputs['labels'], truth,
                         row['method'], row['identity_cost'], cfg['verification']['edge_cost'], row['budget'],
                         cfg['verification']['horizon_edges'], seed + partition, inputs['candidate_probabilities'])
                if audit['discoveries'] != row['discoveries'] or abs(audit['normalized_area'] - row['normalized_area']) > 1e-10:
                    audit_failures.append('verification replay mismatch')
                verification.append({'partition': partition, 'seed': seed, **row})
                verification_index[(partition, seed)][row['method']].append(row['normalized_area'])
    if len(trials) != expected:
        audit_failures.append(f'expected {expected} fits, found {len(trials)}')
    if audit_failures:
        write_json(folder / 'audit_failure.json', {'failures': audit_failures})
        raise RuntimeError(str(audit_failures))
    rng_seed, reps = cfg['seed'], cfg['evaluation']['bootstrap_replicates']
    keys = [(p, s) for p in cfg['data']['partition_seeds'] for s in cfg['training']['seeds']]
    identity_delta = [identity_index[(p, s, 'hierarchical_robust')]['utility'] -
                      identity_index[(p, s, 'hierarchical_mean')]['utility'] for p, s in keys]
    identity_contrast = interval(identity_delta, rng_seed, reps)
    identity_contrast['max_test_risk'] = max(identity_index[(p, s, 'hierarchical_robust')]['risk'] for p, s in keys)
    identity_pass = (identity_contrast['mean'] >= cfg['evaluation']['practical_gain'] and
                     identity_contrast['positive_fraction'] >= cfg['evaluation']['minimum_positive_seed_fraction'] and
                     identity_contrast['lower'] > 0 and identity_contrast['max_test_risk'] <=
                     cfg['identity']['risk_target'] + cfg['evaluation']['risk_tolerance'])
    evidence_contrasts = {}
    for baseline in ['deduplicated_bce', 'nnpu']:
        values = [evidence_index[(p, s, 'provenance_pu', .5)] - evidence_index[(p, s, baseline, .5)] for p, s in keys]
        contrast = interval(values, rng_seed, reps)
        contrast['partition_source_bootstraps'] = {}
        for partition in cfg['data']['partition_seeds']:
            data = dict(np.load(out / 'partitions' / str(partition) / 'data.npz'))
            proposed = np.mean([model_scores[(partition, seed, 'provenance_pu')] for seed in cfg['training']['seeds']], 0)
            reference = np.mean([model_scores[(partition, seed, baseline)] for seed in cfg['training']['seeds']], 0)
            contrast['partition_source_bootstraps'][str(partition)] = group_bootstrap(
                data['test_labels'], proposed, reference, data['test_groups'], rng_seed, reps)
        evidence_contrasts[baseline] = contrast
    evidence_pass = all(c['mean'] >= cfg['evaluation']['practical_gain'] and
                        c['positive_fraction'] >= cfg['evaluation']['minimum_positive_seed_fraction'] and
                        c['lower'] > 0 for c in evidence_contrasts.values())
    baselines = [m for m in cfg['verification']['methods'] if m != 'joint_lookahead']
    averages = {method: float(np.mean([np.mean(verification_index[key][method]) for key in keys])) for method in baselines}
    strongest = max(averages, key=averages.get)
    discovery_contrast = interval([float(np.mean(verification_index[key]['joint_lookahead']) -
                                          np.mean(verification_index[key][strongest])) for key in keys], rng_seed, reps)
    per_cost = {}
    for cost in cfg['verification']['identity_costs']:
        joint = [r['normalized_area'] for r in verification if r['method'] == 'joint_lookahead' and r['identity_cost'] == cost]
        comparison = [r['normalized_area'] for r in verification if r['method'] == strongest and r['identity_cost'] == cost]
        per_cost[str(cost)] = float(np.mean(joint) - np.mean(comparison))
    discovery_pass = (discovery_contrast['mean'] >= cfg['evaluation']['practical_gain'] and
                      discovery_contrast['positive_fraction'] >= cfg['evaluation']['minimum_positive_seed_fraction'] and
                      discovery_contrast['lower'] > 0 and sum(v > 0 for v in per_cost.values()) > len(per_cost) / 2)
    stress = duplicate_stress(cfg)
    write_json(folder / 'duplication_stress.json', stress)
    claims = {
        'identity_specificity': {'classification': 'SUPPORTED WITH CAVEAT' if identity_pass else 'UNSUPPORTED',
           'pilot_gate_passed': identity_pass, 'contrast': identity_contrast,
           'scope': 'synthetic identities with calibrated generated priors; natural identity truth absent'},
        'provenance_pu_gain': {'classification': 'SUPPORTED WITH CAVEAT' if evidence_pass else 'UNSUPPORTED',
           'pilot_gate_passed': evidence_pass, 'contrasts': evidence_contrasts,
           'scope': 'simulated conditionally independent capture channels; supplied class prior'},
        'joint_verification_efficiency': {'classification': 'SUPPORTED WITH CAVEAT' if discovery_pass else 'UNSUPPORTED',
           'pilot_gate_passed': discovery_pass, 'contrast': discovery_contrast,
           'strongest_fixed_baseline_by_mean': strongest, 'per_identity_cost_gain': per_cost,
           'scope': 'retrospective benchmark oracle with assumed action costs'},
        'natural_biological_discovery': {'classification': 'UNVERIFIED', 'reason': 'no new experiment or naturally adjudicated identity cohort'},
        'ijcai_ready': {'classification': 'UNSUPPORTED', 'reason': 'pilots do not establish methodological novelty, external generalization or superiority to published competitors'}}
    write_csv(folder / 'evidence_metrics.csv', trials)
    write_csv(folder / 'identity_metrics.csv', identities)
    write_csv(folder / 'verification_metrics.csv', verification)
    write_json(folder / 'claims.json', claims)
    aggregate = {}
    for method in cfg['evidence']['methods']:
        values = [r['ap'] for r in trials if r['method'] == method and r['prior'] == .5]
        aggregate[method] = interval(values, rng_seed, reps)
    identity_aggregate = {method: {metric: float(np.mean([r[metric] for r in identities if r['method'] == method]))
                          for metric in ['risk', 'coverage', 'utility', 'fine_fraction']}
                          for method in cfg['identity']['methods']}
    plt.rcParams.update({'font.size': 9})
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))
    names = list(aggregate)
    axes[0].barh(names, [aggregate[n]['mean'] for n in names])
    axes[0].set(xlim=(0, 1), xlabel='Mean average precision (fraction)', ylabel='Training objective',
                title='Held-out observed/unlabeled pairs\nSimulated capture; supplied prior 0.5')
    for method, values in identity_aggregate.items():
        axes[1].scatter(values['risk'], values['utility'], label=method)
    axes[1].axvline(cfg['identity']['risk_target'], linestyle='--', color='gray')
    axes[1].set(xlabel='Mean claim error (fraction)', ylabel='Mean specificity utility (0–2)',
                title='Concealed-identity simulation\nValidation-selected operating points')
    axes[1].legend(fontsize=7)
    for method in cfg['verification']['methods']:
        budgets = cfg['verification']['budgets']
        means = [np.mean([r['discoveries'] for r in verification if r['method'] == method and r['budget'] == b]) for b in budgets]
        axes[2].plot(budgets, means, marker='o', label=method)
    axes[2].set(xlabel='Verification budget (assumed cost units)', ylabel='Mean verified benchmark-positive records',
                title='Retrospective verification simulator\nAveraged over all identity costs')
    axes[2].legend(fontsize=7)
    fig.suptitle('Reliable discovery pilots — real RNA features; simulated identities, capture and verification', fontsize=12)
    fig.text(.01, .01, 'Source: rna_reliable_discovery_20261103_v3 saved predictions; 3 overlapping source partitions × 5 initializations. No biological validation.', fontsize=8)
    fig.tight_layout(rect=(0, .045, 1, .92))
    fig.savefig(folder / 'pilot_results.png', dpi=180)
    plt.close(fig)
    result = {'status': 'completed', 'fits': len(trials), 'smokes': expected, 'checkpoint_replays': len(trials),
              'simulations': len(keys), 'identity_evaluations': len(identities),
              'verification_evaluations': len(verification), 'claims': claims,
              'evidence_aggregate': aggregate, 'identity_aggregate': identity_aggregate,
              'duplicate_gradient_invariance': stress['deduplicated_gradient_exactly_invariant'],
              'prepared': prepared, 'audit_failures': audit_failures,
              'environment': {'python': platform.python_version(), 'torch': torch.__version__,
                              'numpy': np.__version__}}
    write_json(out / 'summary.json', result)
    write_json(folder / 'audited_results.json', result)
    write_json(folder / 'artifact_manifest.json', {str(p.relative_to(out)): digest(p) for p in folder.iterdir() if p.is_file() and p.name != 'artifact_manifest.json'})
    lines = ['# Reliable discovery pilots: completed', '',
             f'{len(trials)} full fits and checkpoint replays; {len(keys)} identity/verification simulation runs.', '',
             'Real RNA features and publication-separated evidence. Synthetic identity, capture, and verification truth; benchmark unlabeled pairs are not verified noninteractions.', '']
    for name, claim in claims.items():
        lines.extend([f'## {name}: {claim["classification"]}', '', json.dumps(claim, indent=2), ''])
    lines.extend(['## Limitations', '',
                  'Shared RNA entities/families across source partitions; partitions overlap. No claim of independent fifteen-dataset replication.',
                  'Thresholds and Platt calibrator use validation only; empirical risk targets have no finite-sample biological guarantee.',
                  'Generated identity priors are calibrated by construction; natural mapping truth was not available.',
                  'Observation and class-prior assumptions are simulated and cannot identify biological truth from the source ledger alone.',
                  'Source-adjudicated natural identities, independent assay truth, published baselines and broader datasets remain required for a paper claim.'])
    (folder / 'report.md').write_text('\n'.join(lines) + '\n')
    (out / 'links_report.txt').write_text('Plan: ' + cfg['design_file'] + '\nReport: report/report.md\nClaims: report/claims.json\nReal-feature controlled pilots; no verified biological discovery.\n')
    return {'status': result['status'], 'fits': result['fits'], 'claims': {k: v['classification'] for k, v in claims.items()}}


def main() -> None:
    """Generate evidence-linked results and claim decisions."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    print(json.dumps(report(cfg)))


if __name__ == '__main__':
    main()
