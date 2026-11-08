"""Audit fixed outcomes and export a reproducible semester-project result package."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
from sklearn.metrics import average_precision_score, f1_score, precision_recall_curve, roc_auc_score
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.develop_rna_pairing import cohort_pairs, suite_path
from scripts.run_protein_context_transfer import audit_protocol, check_plan, digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
LABELS = {'unary': 'RNA baseline', 'raw_seed': 'Genuine pairing (selected)',
          'decoy_seed': 'Shuffled pairing control', 'excess_seed': 'Decoy-referenced pairing'}


def validation_threshold(labels: np.ndarray, scores: np.ndarray) -> float:
    """Choose an F1 threshold exclusively from validation, without test-label input."""
    if set(np.unique(labels)) != {0, 1}: raise ValueError('both validation classes required')
    p, r, thresholds = precision_recall_curve(labels, scores)
    f1 = 2 * p[:-1] * r[:-1] / np.maximum(p[:-1] + r[:-1], 1e-15)
    return float(thresholds[int(np.argmax(f1))])


def evidence_masks(nodes: Path, edges: Path, original_ids: np.ndarray, pairs: np.ndarray) -> dict[str, np.ndarray]:
    """Join source evidence to observed positive pairs using stable IDs only."""
    with nodes.open() as handle: rows=list(csv.DictReader(handle,delimiter='\t'))
    ids={rows[int(old)]['node_id']:new for new,old in enumerate(original_ids)}
    categories={}
    with edges.open() as handle:
        for row in csv.DictReader(handle,delimiter='\t'):
            if row['edge_kind'] != 'rna_rna' or row['node_a'] not in ids or row['node_b'] not in ids:continue
            pair=tuple(sorted((ids[row['node_a']],ids[row['node_b']])))
            categories.setdefault(pair,set()).add(row['relation_id'].split('__')[-1])
    return {'source_'+e:np.array([e in categories.get(tuple(sorted(map(int,p))),set()) for p in pairs])
            for e in ['experimental_direct','literature_curated']}


def audit(cfg: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Recompute saved metrics, validate source hashes and check every search trial."""
    suite = suite_path(cfg);source = ROOT / cfg['source_suite']
    plan = json.loads((suite/'plan.json').read_text());check_plan(plan)
    check_plan(json.loads((source/'plan.json').read_text()))
    result = json.loads((suite/'family_verified_results.json').read_text())
    selection = json.loads((suite/'family_selection.json').read_text())
    receipt = json.loads((suite/'family_development_receipt.json').read_text())
    assert receipt['test_features_exist'] is False
    assert result['selection_sha256'] == digest(suite/'family_selection.json')
    for key, path in [('code_sha256', ROOT/'scripts/rna_pairing_families.py'),
                      ('family_plan_sha256', ROOT/'docs/rna_pairing_family_selection.md'),
                      ('analysis_plan_sha256', ROOT/'docs/rna_pairing_analysis_plan.md')]:
        assert selection[key] == receipt[key] == digest(path)
    assert selection['plan_sha256'] == receipt['source_plan_sha256'] == digest(suite/'plan.json')
    assert (suite/'family_development_receipt.json').stat().st_mtime < (suite/'family_selection.json').stat().st_mtime < (suite/'test_features.npz').stat().st_mtime
    assert result['status'] == 'completed'
    queue = json.loads((suite/'family_queue_status.json').read_text())
    assert queue['status'] == 'completed' and not queue['pending'] and not queue['active']
    assert len(queue['finished']) == result['development_fits'] and all(r['exit_code'] == 0 for r in queue['finished'])
    records = []
    for candidate in selection['search']:
        for saved in candidate['runs']:
            run = ROOT/saved['run'];record = json.loads((run/'summary.json').read_text())
            checkpoint = run/('checkpoint.joblib' if candidate['family'] == 'hist' else 'checkpoint.pt')
            assert digest(checkpoint) == saved['checkpoint_sha256'] == record['checkpoint_sha256']
            assert checkpoint.stat().st_mtime < (suite/'family_selection.json').stat().st_mtime
            assert record['validation_ap'] == saved['validation_ap']
            assert record['status'] in {'trained', 'completed'}
            if candidate['family'] == 'neural':
                smoke = run.with_name(run.name+'_smoke')
                assert json.loads((smoke/'summary.json').read_text())['status'] == 'completed'
            records.append({'run': saved['run'], 'family': candidate['family'], 'condition': candidate['condition'],
                            'hidden': candidate['hidden'], 'dropout': candidate['dropout'], 'seed': saved['seed'],
                            'validation_ap': saved['validation_ap'], 'test_evaluated': record['test_evaluated'],
                            'checkpoint_sha256': saved['checkpoint_sha256']})
    # Reconstruct the validation decision, including the stronger-family option for controls.
    for chosen in selection['selected']:
        options = [r for r in selection['search'] if r['condition'] == chosen['condition']]
        assert chosen['mean_validation_ap'] == max(o['mean_validation_ap'] for o in options)
    genuine = [r for r in selection['selected'] if r['condition'] in {'raw_seed', 'excess_seed'}]
    winner = max(genuine, key=lambda r:r['mean_validation_ap'])
    assert winner['condition'] == selection['candidate_condition'] == result['candidate_condition']
    controls = [r['mean_validation_ap'] for r in selection['selected'] if r['condition'] in {'unary', 'decoy_seed'}]
    assert winner['mean_validation_ap'] > max(controls) + cfg['experiments']['min_validation_gain']
    protocol = dict(np.load(suite/'protocol.npz'));data = dict(np.load(source/'inputs.npz'))
    audit_protocol(data, protocol)
    cohort = cohort_pairs(cfg, data)
    for phase in ['train', 'val', 'test']:
        positive = protocol[phase+'_pairs'][protocol[phase+'_labels'] == 1]
        assert all(tuple(sorted(map(int,pair))) in cohort for pair in positive)
    counts = {phase:int(protocol[phase+'_labels'].sum()) for phase in ['train', 'val', 'test']}
    bank = json.loads((suite/'sequence_bank.json').read_text())
    flags = np.array([bool(a) for a in bank['arms']]);n = counts['test']
    positive_pairs = protocol['test_pairs'][:n]
    np.testing.assert_array_equal(positive_pairs[:,0], protocol['test_pairs'][n:,0])
    observed = np.load(suite/'test_features.npz')['observed']
    masks = {'all':np.ones(n, dtype=bool), 'mapped_mature_arm_in_positive_pair':flags[positive_pairs].any(axis=1),
             'no_mapped_mature_arm_in_positive_pair':~flags[positive_pairs].any(axis=1),
             'positive_pair_has_site_beyond_prefix':observed[:n,8:].max(axis=1) > 0}
    masks.update(evidence_masks(ROOT/cfg['features']['original_nodes'],ROOT/cfg['features']['original_edges'],
                                data['original_ids'][:len(bank['arms'])],positive_pairs))
    secondary, checked = [], []
    for chosen in selection['selected']:
        for saved in chosen['runs']:
            run = ROOT/saved['run'];record = json.loads((run/'summary.json').read_text());pred = dict(np.load(run/'predictions.npz'))
            assert record['verification']['status'] == 'passed' and record['verification']['checkpoint_replay']
            assert record['predictions_sha256'] == digest(run/'predictions.npz')
            threshold = validation_threshold(protocol['val_labels'], pred['validation'])
            ap = float(average_precision_score(protocol['test_labels'],pred['test']))
            auroc = float(roc_auc_score(protocol['test_labels'],pred['test']))
            reported = next(r for r in result['per_seed'] if r['condition'] == chosen['condition'] and r['seed'] == saved['seed'])
            np.testing.assert_allclose([ap,auroc], [reported['ap'],reported['auroc']], atol=1e-12,rtol=0)
            checked.append({'condition':chosen['condition'],'seed':saved['seed'],'ap':ap,'auroc':auroc,
                            'validation_f1_threshold':threshold,'test_f1':float(f1_score(protocol['test_labels'],pred['test'] >= threshold))})
            for label, mask in masks.items():
                if not mask.any():continue
                ids=np.flatnonzero(mask);ids=np.concatenate([ids,ids+n])
                secondary.append({'condition':chosen['condition'],'seed':saved['seed'],'group':label,'positive_pairs':int(mask.sum()),
                    'negative_pairs':int(mask.sum()),'ap':float(average_precision_score(protocol['test_labels'][ids],pred['test'][ids]))})
    tests = list(ET.parse(suite/'preflight_tests.xml').getroot().iter('testsuite'))
    assert all(int(t.get('failures','0')) == int(t.get('errors','0')) == 0 for t in tests)
    final_tests = list(ET.parse(suite/'final_tests.xml').getroot().iter('testsuite')) if (suite/'final_tests.xml').exists() else tests
    assert all(int(t.get('failures','0')) == int(t.get('errors','0')) == 0 for t in final_tests)
    result['artifact_audit'] = {'status':'passed','audited_at_utc':datetime.now(timezone.utc).isoformat(),
        'development_checkpoints_checked':len(records),'selected_prediction_metrics_recomputed':len(checked),
        'neural_smoke_runs_checked':sum(r['family'] == 'neural' for r in records),
        'repository_tests':sum(int(t.get('tests','0')) for t in final_tests),
        'preflight_tests':sum(int(t.get('tests','0')) for t in tests),'primary_positive_counts':counts,
        'sampling':'one saved subtype/degree-matched unlabeled nonedge per positive; 50% evaluation prevalence',
        'grouping_correction':'protocol.json inherited an exact-sequence description; actual supplied groups are 9276 CD-HIT representative clusters of encoder prefixes, 90% identity / 80% coverage, not proven homology disjointness',
        'source_input_sha256':digest(source/'inputs.npz'),'protocol_sha256':digest(suite/'protocol.npz'),
        'report_source_sha256':digest(Path(__file__))}
    result['secondary_per_seed'] = checked
    result['secondary_groups'] = secondary
    result['secondary_grouping_note'] = 'Each subgroup is defined by its observed positive; the saved paired negative accompanies it. Descriptive only, no selection.'
    return result, records, secondary


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Export small versionable result tables."""
    with path.open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def figure(result: dict[str, Any], path: Path) -> None:
    """Generate a standalone scientific figure suitable for a project presentation."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    order=['unary','decoy_seed','raw_seed','excess_seed'];colors=['#718096','#A0AEC0','#087E8B','#B8D8DC']
    fig,axes=plt.subplots(1,2,figsize=(12,5),gridspec_kw={'width_ratios':[1.4,1]},layout='constrained')
    for i,(condition,color) in enumerate(zip(order,colors)):
        metric=next(r['metrics']['ap'] for r in result['aggregates'] if r['condition']==condition)
        values=[r['ap'] for r in result['per_seed'] if r['condition']==condition]
        axes[0].bar(i,metric['mean'],yerr=metric['sample_sd'],color=color,capsize=4,width=.65)
        axes[0].scatter(np.linspace(i-.14,i+.14,len(values)),values,c='#172A3A',s=22,zorder=4)
        axes[0].text(i,max(values)+.025,f"{metric['mean']:.3f}",ha='center',weight='bold')
    axes[0].set_xticks(range(4),['RNA\nbaseline','Shuffled\npairing','Genuine pairing\npreselected','Decoy referenced\nsecondary'])
    axes[0].set_ylim(.5,.84);axes[0].set_ylabel('Held-out average precision');axes[0].set_title('Cold RNA nodes: mean and individual seeds')
    for i,control in enumerate(['unary','decoy_seed']):
        effect=next(r for r in result['paired_contrasts'] if r['control']==control)
        interval=next(r for r in result['bootstrap_intervals'] if r['control']==control)
        mean=effect['mean']*100;lo=interval['lower']*100;hi=interval['upper']*100
        axes[1].errorbar(mean,i,xerr=[[mean-lo],[hi-mean]],fmt='o',capsize=5,color='#087E8B')
        axes[1].text(mean,i+.12,f'+{mean:.2f} pp [{lo:.2f}, {hi:.2f}]',ha='center',fontsize=9)
    axes[1].axvline(0,color='#A0AEC0',linestyle='--');axes[1].set_xlim(-.5,7);axes[1].set_ylim(-.5,1.6)
    axes[1].set_yticks([0,1],['vs RNA baseline','vs shuffled pairing']);axes[1].set_xlabel('Paired AP improvement (percentage points)')
    axes[1].set_title('Predeclared 95% descriptive intervals')
    for ax in axes:
        ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    fig.suptitle('Mature-miRNA pairing improves ncRNA link prediction',weight='bold')
    fig.supxlabel('Internal cluster-held-out test: 977 observed pairs + 977 unlabeled nonedges; 3 initializations; 1,000 query-group bootstrap samples.',fontsize=9)
    fig.savefig(path,dpi=200);fig.savefig(path.with_suffix('.svg'));plt.close(fig)


def report_text(result: dict[str, Any]) -> str:
    """Describe the frozen winner without switching to a better secondary test variant."""
    aggregates={r['condition']:r for r in result['aggregates']};rows=[]
    for c in ['unary','raw_seed','decoy_seed','excess_seed']:
        m=aggregates[c]['metrics'];rows.append(f"- **{LABELS[c]}:** AP {m['ap']['mean']:.5f} +/- {m['ap']['sample_sd']:.5f}; AUROC {m['auroc']['mean']:.5f} +/- {m['auroc']['sample_sd']:.5f}.")
    effects=[]
    for control in ['unary','decoy_seed']:
        e=next(r for r in result['paired_contrasts'] if r['control']==control);ci=next(r for r in result['bootstrap_intervals'] if r['control']==control)
        effects.append(f"- Versus {LABELS[control].lower()}: **+{100*e['mean']:.2f} AP percentage points**, positive on all three initializations; descriptive 95% interval **[{100*ci['lower']:.2f}, {100*ci['upper']:.2f}] pp**.")
    groups=result['secondary_groups']
    group_rows=[]
    for group,label in [('mapped_mature_arm_in_positive_pair','Mapped mature arm'),
                        ('no_mapped_mature_arm_in_positive_pair','No mapped mature arm'),
                        ('source_literature_curated','Literature-curated source annotation'),
                        ('source_experimental_direct','Experimental-direct source annotation')]:
        values={c:float(np.mean([r['ap'] for r in groups if r['group']==group and r['condition']==c])) for c in ['unary','raw_seed','decoy_seed']}
        n=next(r['positive_pairs'] for r in groups if r['group']==group)
        group_rows.append(f"- **{label} ({n} observed pairs + their saved negatives):** baseline AP {values['unary']:.3f}, genuine pairing {values['raw_seed']:.3f}, shuffled control {values['decoy_seed']:.3f}.")
    return '\n'.join([
        '# Positive internal result: sequence pairing for cold ncRNA link prediction','',
        'The validation-selected genuine-pairing model improved held-out AP over both the tuned RNA baseline and shuffled-sequence control. All 60 development fits completed; the 12 selected checkpoints were replayed and all saved prediction metrics recomputed. This is a positive internal follow-up, with a bounded project contribution.','',
        '## Main result','',*rows,'',*effects,'',
        'AP is average precision, not classification accuracy. These numbers use a balanced candidate set and do not estimate precision across all possible KG pairs. Error values above are sample SD across training initializations on one shared test split.','',
        '![Presentation-ready result figure](completed_experiments/rna_pairing/positive_result.png)','',
        '## What was added','',
        'An accession-linked mature-miRNA pairing branch augments genuine RNA-FM sequence features and an RNA-only GraphSAGE encoder. Official miRBase FASTA/GFF links precursors to mature arms; no arm is guessed from a legacy display name. The branch counts canonical seed matches across full resolved target sequences, including sites beyond the 1,022-base encoder prefix. Both directions and all mapped arms are considered. Every condition also receives identical full-sequence length/composition and mature-availability information.','',
        'The small project contribution is this RNA-specific integration and its controlled cold-node evaluation. Seed complementarity, GraphSAGE, gating and gradient boosting are established methods. The result supports useful genuine pairing information in this formulation; it does not establish global methodological novelty. A prefix-only pairing ablation was not run, so the separate causal benefit of scanning beyond the prefix is not isolated.','',
        '## Selection, split and controls','',
        'The sequence-covered RNA graph has 9,835 nodes. A fixed new partition uses the existing 9,276 CD-HIT representative clusters of encoder prefixes (90% identity, 80% coverage). Warm/validation/test node counts are 8,364/488/983. These are approximate sequence clusters, not guaranteed family- or homology-disjoint groups. The inherited exact-sequence wording in frozen protocol.json is corrected here without rewriting the historical file.','',
        'Training structure contains 41,098 RNA-RNA edges; the primary supervised cohort contains 1,243 observed training pairs, 623 validation pairs and 977 test pairs, each with one saved matched unlabeled nonedge. Positives retain source experimental_direct/literature_curated annotations; prediction-only edges are excluded from primary labels. All known graph positives, including prediction-only edges, are forbidden negatives. Every held-out RNA ID is absent from training structure and training candidates. The encoder uses no RNA-protein or protein-protein edges in this study.','',
        'Four conditions receive an equal search: four neural width/dropout settings times three seeds, plus a fixed HistGradientBoosting reference times three seeds, totaling 60 fits. For each condition, the strongest family/configuration is selected by mean validation AP. The linear/tree diagnostic and family extension were adaptive development choices documented before final test access. The validation-selected models were all neural: baseline and shuffled control use width128/dropout0.3; genuine and decoy-referenced pairing use width64/dropout0.3. Adam lr0.001, at most250 epochs, patience30, two GraphSAGE layers; seeds11/23/37. See the complete development CSV for all choices.','',
        '**Raw genuine pairing was selected before test access.** Decoy-referenced pairing has slightly higher mean test AP (0.75413 versus0.75179), but remains a disclosed secondary result. We do not switch the primary winner after observing test. This experiment does not establish an additional benefit from decoy normalization.','',
        'The genuine candidate beat both controls by the >0.01 validation gate. Its selected checkpoint hashes and decision-file hashes were saved before test features were constructed. A paired 1,000-replicate bootstrap resampled 403 query-head clusters with positive/negative blocks kept together. These descriptive intervals condition on this split and do not capture every shared-tail/source correlation.','',
        '## Where the gain appears','',*group_rows,'',
        'These are fixed descriptive breakdowns, not additional model selection or independent confirmations. The gain concentrates in pairs with mapped mature arms and literature-curated annotations. The experimental-direct subset does not beat the shuffled control, and the unmapped-arm subset shows essentially no baseline gain. Present the positive overall cohort result with this biological scope; do not claim a general benefit for every RNA pair or direct-binding assay.','',
        '## Presentation wording','',
        '> We built an evidence-annotated ncRNA knowledge graph and added mature-miRNA sequence-pairing evidence to an RNA-FM/GraphSAGE predictor. On an internal sequence-cluster-held-out cohort, the validation-selected model improved average precision from 0.728 to 0.752, with gains on all three initialization seeds and against a shuffled-sequence control.','',
        'The graph demo remains a separate construction deliverable: 9,835 RNA nodes + 10,746 proteins and 299,277 source-supported pairs. Predicted scores are research candidates and are not automatically inserted as confirmed biological edges. The earlier protein-context/distillation and protein-residual studies remain negative and are retained as ablations/background; their results have not been rewritten.','',
        '## Evidence and limitations','',
        '- [Audited metrics and provenance](completed_experiments/rna_pairing/audited_results.json), [per-seed metrics](completed_experiments/rna_pairing/per_seed.csv), [all 60 development fits](completed_experiments/rna_pairing/development_trials.csv), and [fixed secondary breakdowns](completed_experiments/rna_pairing/secondary_groups.csv).',
        '- [Frozen selection](completed_experiments/rna_pairing/family_selection.json), [evidence manifest](completed_experiments/rna_pairing/evidence_manifest.json), and [prediction/source evidence archive](completed_experiments/rna_pairing/verified_evidence.zip). Checkpoints and large inputs remain on seeklab under results/runs/rna_pairing_20261102_v1 and its trial directories.',
        '- This reused corpus and new internal split are not independent external confirmation. Source annotations are not independently certified wet-lab evidence; exact per-edge publication provenance is unavailable. Some unmapped arms/isoforms, encoder exposure and unlabeled false negatives remain unresolved. There is no claim of universal binding prediction, SOTA or professor acceptance.',
        '- Related primary sources: [TargetScan seed biology](https://elifesciences.org/articles/05005), [IntaRNA implementation](https://github.com/BackofenLab/IntaRNA), and [official miRBase downloads](https://www.mirbase.org/download/).','',
        f"Preflight: **{result['artifact_audit']['repository_tests']} repository tests passed**; 60 development checkpoints/48 neural smokes checked; 12 selected checkpoints replayed and 12 score sets independently recomputed. The proposal remains outside scope.",''])


def main() -> None:
    """Export measured outcomes only; perform no further fitting or model selection."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args()
    cfg=yaml.safe_load((ROOT/args.config).read_text());set_seed(cfg['seed'])
    suite=suite_path(cfg);out=suite/'report';out.mkdir(exist_ok=True);setup_logging('INFO',log_file=out/'audit.log')
    result,trials,secondary=audit(cfg)
    assert result['primary_finding'] == 'positive_preliminary_evidence', 'this positive-result export requires the planned success checks'
    write_json(out/'audited_results.json',result);write_csv(out/'development_trials.csv',trials)
    write_csv(out/'per_seed.csv',result['secondary_per_seed']);write_csv(out/'secondary_groups.csv',secondary)
    figure(result,out/'positive_result.png');(out/'rna_pairing_results.md').write_text(report_text(result))
    plan=json.loads((suite/'plan.json').read_text())
    sources=list(plan['code_sha256'])+['scripts/rna_pairing_families.py','scripts/report_rna_pairing.py','configs/rna_pairing.yaml',
        'docs/rna_pairing_analysis_plan.md','docs/rna_pairing_family_selection.md','tests/test_rna_pairing.py','tests/test_rna_pairing_families.py','tests/test_rna_pairing_report.py']
    evidence={}
    with zipfile.ZipFile(out/'verified_evidence.zip','w',zipfile.ZIP_DEFLATED) as archive:
        def include(path: Path, name: str) -> None:
            archive.write(path,name);evidence[name]=digest(path)
        for name in sources:include(ROOT/name,'sources/'+name)
        for name in ['plan.json','protocol.json','protocol.npz','diagnostic.json','family_selection.json','selection.json',
                     'family_development_receipt.json','analysis_plan_receipt.json','family_queue_status.json','family_verified_results.json','preflight_tests.xml']:
            include(suite/name,'suite/'+name)
        if (suite/'final_tests.xml').exists():include(suite/'final_tests.xml','suite/final_tests.xml')
        for trial in trials:
            run=ROOT/trial['run']
            for name in ['summary.json','history.json','resolved_config.yaml','links_report.txt','train.log','predictions.npz']:
                if (run/name).exists():include(run/name,'trials/'+run.name+'/'+name)
        for name in ['audited_results.json','development_trials.csv','per_seed.csv','secondary_groups.csv','positive_result.png','positive_result.svg','rna_pairing_results.md']:
            include(out/name,'report/'+name)
    write_json(out/'evidence_manifest.json',{'status':'passed','archive_sha256':digest(out/'verified_evidence.zip'),
        'archive_bytes':(out/'verified_evidence.zip').stat().st_size,'files_sha256':evidence,
        'checkpoints':'retained on seeklab; all60 hashes checked,12 selected estimators replayed',
        'large_inputs':'retained on seeklab; hashes recorded in frozen plan'})
    LOG.info('Audited and packaged %s',result['primary_finding'])
    print(json.dumps({'status':'completed','out':str(out),'finding':result['primary_finding']}))


if __name__ == '__main__':main()
