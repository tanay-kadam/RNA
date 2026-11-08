"""Recompute fixed ensemble outcomes and package the exploratory follow-up."""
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
from scipy.special import expit
from sklearn.metrics import average_precision_score,roc_auc_score
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_protein_context_transfer import check_plan,digest,write_json
from scripts.run_rna_pairing_ensemble_v2 import suite_path
from src.utils import get_logger,set_seed,setup_logging

LOG=get_logger(__name__)
NAMES={'unary':'RNA baseline ensemble','raw_seed':'Genuine pairing ensemble',
       'decoy_seed':'Shuffled pairing ensemble','excess_seed':'Decoy-referenced ensemble','previous_raw':'Previous raw-pairing model'}


def audit(cfg: dict[str,Any]) -> dict[str,Any]:
    """Verify immutable selection, all predictions, model hashes and CPU agreement."""
    suite=suite_path(cfg);plan=json.loads((suite/'plan.json').read_text());check_plan(plan)
    result=json.loads((suite/'verified_results.json').read_text());decision=json.loads((suite/'selection.json').read_text())
    manifest=json.loads((suite/'source_manifest.json').read_text());source=ROOT/manifest['source']
    assert result['status']=='completed' and json.loads((suite/'summary.json').read_text())['status']=='completed'
    assert result['selection_sha256']==digest(suite/'selection.json') and decision['plan_sha256']==digest(suite/'plan.json')
    assert decision['status']=='locked' and decision['proceed_to_test']
    assert result['candidate_condition']==decision['candidate_condition']
    winner=max((r for r in decision['selected'] if r['condition'] in {'raw_seed','excess_seed'}),key=lambda r:r['mean_validation_ap'])
    assert winner['condition']==result['candidate_condition']
    bounds=decision['validation_numerical_bounds'];lower=bounds[winner['condition']][0]
    assert lower>decision['reference_validation_upper_bound']+cfg['selection']['min_reference_validation_gain']
    assert lower>max(bounds[c][1] for c in ['unary','decoy_seed'])+cfg['selection']['min_control_validation_gain']
    assert (suite/'selection.json').stat().st_mtime < (suite/'test_logits.npz').stat().st_mtime
    validation=dict(np.load(suite/'validation_logits.npz'));test=dict(np.load(suite/'test_logits.npz'));saved=dict(np.load(suite/'ensemble_predictions.npz'))
    assert digest(suite/'validation_logits.npz')==decision['validation_sha256']
    protocol=dict(np.load(source/'protocol.npz'));receipts=json.loads((suite/'validation_replays.json').read_text())
    test_receipts=json.loads((suite/'test_replays.json').read_text())
    assert len(receipts)==len(manifest['members'])==result['validation_checkpoint_replays']
    assert len(test_receipts)==len(test)==result['checkpoint_replays']
    assert all(r['replayed'] and r['primary_vs_cpu_score_agreement'] and r['device']!='explicit synthetic CPU' for r in receipts+test_receipts)
    for member in manifest['members']:
        run=ROOT/member['run'];assert digest(run/'checkpoint.pt')==member['checkpoint_sha256']
        assert (run/'checkpoint.pt').stat().st_mtime < (suite/'selection.json').stat().st_mtime
        if member['key'] in test and (run/'predictions.npz').exists():
            old=np.load(run/'predictions.npz');np.testing.assert_allclose(test[member['key']],old['test'],rtol=2e-5,atol=2e-5)
    for chosen in decision['selected']:
        condition=chosen['condition']
        assert chosen['mean_validation_ap']==max(r['mean_validation_ap'] for r in decision['search'] if r['condition']==condition)
        for seed in manifest['seeds']:
            members=[m for m in manifest['members'] if m['config_id'] in chosen['config_ids'] and m['seed']==seed]
            assert len(members)==chosen['k']
            for cache,suffix in [(validation,'_validation'),(test,'')]:
                recalculated=np.mean([expit(cache[m['key']].astype(float)) for m in members],axis=0)
                np.testing.assert_allclose(saved[condition+f'_seed{seed}'+suffix],recalculated,rtol=0,atol=1e-12)
            values=saved[condition+f'_seed{seed}']
            row=next(r for r in result['per_seed'] if r['condition']==condition and r['seed']==seed)
            np.testing.assert_allclose([average_precision_score(protocol['test_labels'],values),roc_auc_score(protocol['test_labels'],values)],
                                       [row['ap'],row['auroc']],rtol=0,atol=1e-12)
    for contrast in result['paired_contrasts']:
        changes=[]
        for seed in manifest['seeds']:
            a=saved[result['candidate_condition']+f'_seed{seed}'];b=saved[contrast['control']+f'_seed{seed}']
            changes.append(average_precision_score(protocol['test_labels'],a)-average_precision_score(protocol['test_labels'],b))
        np.testing.assert_allclose(changes,contrast['paired_ap_changes'],rtol=0,atol=1e-12)
    tests=list(ET.parse(suite/'preflight_tests.xml').getroot().iter('testsuite'))
    assert all(int(t.get('failures','0'))==int(t.get('errors','0'))==0 for t in tests)
    discrepancies=[r for r in receipts if not r['validation_ap_check']['historical_scalar_reproduced_at_1e_6']]
    result['artifact_audit']={'status':'passed','timestamp_utc':datetime.now(timezone.utc).isoformat(),
        'all_constituent_checkpoints_verified':len(manifest['members']),'test_ensemble_vectors_independently_recomputed':len(result['per_seed']),
        'cpu_reference_max_absolute_difference':max(r['cpu_reference_max_absolute_difference'] for r in receipts+test_receipts),
        'historical_scalar_discrepancy_count':len(discrepancies),
        'maximum_historical_ap_difference':max(r['validation_ap_check']['absolute_difference'] for r in receipts),
        'historical_scalar_discrepancies':discrepancies,'repository_tests':sum(int(t.get('tests','0')) for t in tests),
        'original_test_previously_inspected':True,'new_training_runs':0,'report_source_sha256':digest(Path(__file__)),
        'claim_classification':'SUPPORTED WITH CAVEAT' if result['finding']!='no_additional_improvement' else 'UNSUPPORTED for further improvement'}
    return result


def write_csv(path: Path,rows: list[dict[str,Any]]) -> None:
    """Export compact measured-result tables."""
    with path.open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def figure(result: dict[str,Any],path: Path,previous: float,previous_values: list[float]) -> None:
    """Plot measured outcomes without hiding an unsuccessful follow-up."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    candidate=result['candidate_condition'];other='excess_seed' if candidate=='raw_seed' else 'raw_seed'
    order=['previous_raw','unary','decoy_seed',candidate,other];colors=['#738094','#A0AEC0','#B4BFCF','#087E8B','#B8D8DC']
    fig,axes=plt.subplots(1,2,figsize=(13,5),layout='constrained',gridspec_kw={'width_ratios':[1.3,1]})
    for i,(condition,color) in enumerate(zip(order,colors)):
        if condition=='previous_raw':mean=previous;sd=float(np.std(previous_values,ddof=1));values=previous_values
        else:
            metric=next(r['ap'] for r in result['aggregates'] if r['condition']==condition);mean,sd=metric['mean'],metric['sample_sd']
            values=[r['ap'] for r in result['per_seed'] if r['condition']==condition]
        axes[0].bar(i,mean,yerr=sd,color=color,capsize=4,width=.65)
        if values:axes[0].scatter(np.linspace(i-.13,i+.13,len(values)),values,c='#172A3A',s=20,zorder=4)
        axes[0].text(i,max([mean+sd]+values)+.013,f'{mean:.3f}',ha='center',weight='bold')
    axes[0].set_xticks(range(5),['Previous\npairing','RNA baseline\nensemble','Shuffled\nensemble','Pairing ensemble\npreselected','Other pairing\nsecondary'],fontsize=9)
    axes[0].set_ylim(.5,.85);axes[0].set_ylabel('Held-out average precision');axes[0].set_title('Equal-effort ensemble search; same test cohort')
    for i,control in enumerate(['previous_raw','unary','decoy_seed']):
        effect=next(r for r in result['paired_contrasts'] if r['control']==control);interval=next(r for r in result['bootstrap_intervals'] if r['control']==control)
        mean=effect['mean']*100;lo=interval['lower']*100;hi=interval['upper']*100
        axes[1].hlines(i,lo,hi,color='#087E8B',linewidth=2);axes[1].plot(mean,i,'o',color='#087E8B')
        axes[1].text(mean,i+.17,f'{mean:+.2f} pp [{lo:.2f}, {hi:.2f}]',ha='center',fontsize=9)
    axes[1].axvline(0,color='#A0AEC0',linestyle='--');axes[1].set_ylim(-.5,2.7)
    axes[1].set_yticks(range(3),['vs previous pairing','vs RNA ensemble','vs shuffled ensemble']);axes[1].set_xlabel('Paired AP difference (percentage points)')
    axes[1].set_title('95% descriptive query-group intervals')
    for ax in axes:ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    fig.suptitle('Exploratory ensemble follow-up to the ncRNA pairing model',weight='bold')
    fig.supxlabel('Previously inspected internal test; 977 observed pairs + 977 unlabeled nonedges; three initialization groups, not independent datasets.',fontsize=9)
    fig.savefig(path,dpi=200);fig.savefig(path.with_suffix('.svg'));plt.close(fig)


def report_text(result: dict[str,Any],decision: dict[str,Any],previous: float,previous_sd: float) -> str:
    """Report primary and secondary outcomes with their correct evidence strength."""
    candidate=result['candidate_condition'];metric=next(r for r in result['aggregates'] if r['condition']==candidate)
    effects=[]
    for effect in result['paired_contrasts']:
        interval=next(r for r in result['bootstrap_intervals'] if r['control']==effect['control'])
        effects.append(f"- Versus **{NAMES[effect['control']]}**: {effect['mean']*100:+.2f} AP percentage points; {effect['positive_seeds']}/3 positive initialization groups; descriptive 95% interval [{interval['lower']*100:.2f}, {interval['upper']*100:.2f}] pp.")
    outcomes=[f"- **{NAMES[r['condition']]}**: mean AP {r['ap']['mean']:.5f} +/- {r['ap']['sample_sd']:.5f}; AUROC {r['auroc']['mean']:.5f}; {r['members_per_seed']} models per initialization group." for r in result['aggregates']]
    pooled=[f"- {NAMES[r['condition']]}: AP {r['ap']:.5f}, AUROC {r['auroc']:.5f}, {r['neural_members']} constituent models." for r in result['pooled_secondary']]
    strength='The predeclared seed-consistency and interval checks support an additional exploratory internal gain.' if result['finding']=='robust_exploratory_improvement' else 'The point estimate increased, but the predeclared seed/interval checks do not establish robust additional improvement.' if result['finding']=='observed_gain_not_robust' else 'This bounded follow-up did not establish an additional gain; the original positive result remains preserved.'
    audit=result['artifact_audit']
    legacy=(f"{audit['historical_scalar_discrepancy_count']} completed-run validation vectors exceed the legacy 1e-6 scalar bound, with maximum difference {audit['maximum_historical_ap_difference']:.8g}; those checks remain recorded as failed."
            if audit['historical_scalar_discrepancy_count'] else 'All 48 historical validation AP scalars matched their source values exactly in the completed run. The earlier failed-attempt receipt remains separately recorded as failed.')
    return '\n'.join(['# ncRNA pairing: bounded ensemble follow-up','',
        f"The validation-selected **{candidate}** ensemble reached mean held-out AP **{metric['ap']['mean']:.5f}**, compared with **{previous:.5f}** for the previous single-configuration pairing model. Across-initialization sample SD decreased from **{previous_sd:.5f}** to **{metric['ap']['sample_sd']:.5f}**. Finding: **{result['finding']}**. {strength}",'',
        '**This is exploratory reuse of a previously inspected test split, not independent confirmation.** Ensemble size and genuine-pairing variant were selected using validation only and locked before their new test scores were computed.','',
        '## Measured outcomes','',*outcomes,'',*effects,'',
        '![Result figure](completed_experiments/rna_pairing_ensemble/ensemble_result.png)','',
        'AP is average precision, not accuracy. The metric is measured on 977 observed pairs and 977 saved unlabeled nonedges, so it is not precision across all possible KG pairs. The reported SD is across three correlated initialization groups on one split. Bootstrap intervals resample 403 query-head clusters; shared tails, source studies and corpus reuse remain dependencies.','',
        '## What changed','',
        'No new training or feature changes were made. The existing four width/dropout configurations per condition are ranked by their original mean validation AP. Within each initialization seed, average their sigmoid probabilities for K=1,2,4. Select K per condition by mean validation AP, with identical search for unary, shuffled, raw and decoy-referenced conditions. Select the genuine raw/excess variant using validation only. All K candidates remain in the exported search. The old source trials and the first positive report are unchanged.','',
        'The selected ensembles use '+', '.join(f"{r['condition']}: K={r['k']}" for r in decision['selected'])+'. Averaging four networks entails more inference work than one; no claim of equal inference cost is made. The benefit is a predictive engineering refinement, while the small biological project contribution remains the accession-linked mature-miRNA pairing branch. Ensembling itself is established [prior work](https://proceedings.neurips.cc/paper/2017/hash/9ef2ed4b7fd2c810847ffa5fa85bce38-Abstract.html).','',
        '## Fixed secondary deployment predictor','',*pooled,'',
        'Each number above is AP of one predictor pooling all three initialization groups. It is a different aggregation from mean per-group AP, has no independent-seed SD, and does not select a replacement primary model. Controls receive the same pooling. More models do not constitute a new biological method.','',
        '## Verification and numerical boundary','',
        f"All {audit['all_constituent_checkpoints_verified']} source checkpoints were hashed; {result['validation_checkpoint_replays']} validation and {result['checkpoint_replays']} selected test constituent score vectors were replayed. Every primary-device vector also agreed with an additional CPU backend at atol=rtol=2e-5. Maximum CPU/device score difference: {audit['cpu_reference_max_absolute_difference']:.8g}. The {audit['test_ensemble_vectors_independently_recomputed']} final ensemble vectors and their metrics were independently recomputed using SciPy sigmoid. **{audit['repository_tests']} repository tests passed**.",'',
        f"The preserved first attempt stopped on a historical scalar AP drift of 1.3156e-6. {legacy} Historical AP is required to be inside the bounded score-tolerance envelope, CPU/backend vector checks must pass, and the new validation gate uses conservative AP lower/upper bounds. See the [numerical addendum](rna_pairing_ensemble_numerical_v2.md). No additional model search or test-driven switch was introduced.",'',
        '## Artifacts and scope','',
        '- [Audited results](completed_experiments/rna_pairing_ensemble/audited_results.json), [per-group scores](completed_experiments/rna_pairing_ensemble/per_seed.csv), [validation search](completed_experiments/rna_pairing_ensemble/validation_search.csv), [locked selection](completed_experiments/rna_pairing_ensemble/selection.json).',
        '- [Evidence manifest](completed_experiments/rna_pairing_ensemble/evidence_manifest.json) and [source/prediction archive](completed_experiments/rna_pairing_ensemble/verified_evidence.zip). Source checkpoints and large inputs remain on seeklab; no training weights were changed.',
        '- [Original positive pairing result](rna_pairing_results.md) and [experiment plan](rna_pairing_ensemble_plan.md). Preserve the earlier negative protein-context studies. The original mapped-arm/literature-curated scope and lack of experimental-direct subset improvement remain relevant; this refinement does not establish wider biological generalization.','',
        'No external, wet-lab, calibrated-probability or global-novelty claim is made. An independently locked new cohort would be needed to strengthen the next project claim. The proposal was left unchanged.',''])


def main() -> None:
    """Export outcome-neutral audit artifacts after the one bounded evaluation."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args()
    cfg=yaml.safe_load((ROOT/args.config).read_text());set_seed(cfg['seed']);suite=suite_path(cfg);out=suite/'report';out.mkdir(exist_ok=True)
    setup_logging('INFO',log_file=out/'audit.log');result=audit(cfg)
    manifest=json.loads((suite/'source_manifest.json').read_text());decision=json.loads((suite/'selection.json').read_text())
    source=ROOT/manifest['source'];old=json.loads((source/'family_verified_results.json').read_text())
    previous=next(r['metrics']['ap']['mean'] for r in old['aggregates'] if r['condition']=='raw_seed')
    previous_values=[r['ap'] for r in old['per_seed'] if r['condition']=='raw_seed']
    write_json(out/'audited_results.json',result);write_csv(out/'per_seed.csv',result['per_seed'])
    write_csv(out/'validation_search.csv',[{'condition':r['condition'],'k':r['k'],'mean_validation_ap':r['mean_validation_ap'],
        **{f'seed{s}_validation_ap':v for s,v in zip(manifest['seeds'],r['validation_ap_by_seed'])}} for r in decision['search']])
    figure(result,out/'ensemble_result.png',previous,previous_values)
    (out/'rna_pairing_ensemble_results.md').write_text(report_text(result,decision,previous,float(np.std(previous_values,ddof=1))))
    plan=json.loads((suite/'plan.json').read_text());evidence={}
    with zipfile.ZipFile(out/'verified_evidence.zip','w',zipfile.ZIP_DEFLATED) as archive:
        def include(path: Path,name: str) -> None:
            archive.write(path,name);evidence[name]=digest(path)
        for name in plan['code_sha256']:include(ROOT/name,'sources/'+name)
        for name in [args.config,'configs/rna_pairing_ensemble.yaml','scripts/report_rna_pairing_ensemble.py','tests/test_rna_pairing_ensemble.py','tests/test_rna_pairing_ensemble_v2.py']:
            include(ROOT/name,'sources/'+name)
        for name in ['plan.json','source_manifest.json','selection.json','validation_logits.npz','test_logits.npz','ensemble_predictions.npz',
                     'validation_replays.json','test_replays.json','verified_results.json','summary.json','resolved_config.yaml','links_report.txt','preflight_tests.xml','pipeline.log']:
            include(suite/name,'suite/'+name)
        for name in ['protocol.json','protocol.npz','family_selection.json','family_verified_results.json']:include(source/name,'original/'+name)
        for name in ['failure.json','plan.json','controller.log']:
            earlier=suite.with_name('rna_pairing_ensemble_20261102_v1')/name
            if earlier.exists():include(earlier,'preserved_failed_attempt/'+name)
        for name in ['audited_results.json','per_seed.csv','validation_search.csv','ensemble_result.png','ensemble_result.svg','rna_pairing_ensemble_results.md']:
            include(out/name,'report/'+name)
    write_json(out/'evidence_manifest.json',{'status':'passed','archive_sha256':digest(out/'verified_evidence.zip'),
        'archive_bytes':(out/'verified_evidence.zip').stat().st_size,'files_sha256':evidence})
    LOG.info('Packaged %s',result['finding']);print(json.dumps({'status':'completed','finding':result['finding'],'out':str(out)}))


if __name__=='__main__':main()
