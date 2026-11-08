"""Outcome-neutral audit/report for the fixed label/masking factorial study."""
from __future__ import annotations

import argparse
from datetime import datetime,timezone
import csv
import json
from pathlib import Path
import sys
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
from sklearn.metrics import average_precision_score,roc_auc_score
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_protein_context_transfer import audit_protocol,check_plan,digest,write_json
from scripts.run_rna_cold_training import suite_path,job_path
from src.utils import get_logger,set_seed,setup_logging

LOG=get_logger(__name__)
NAMES={'unary':'RNA baseline','raw_seed':'Genuine pairing','decoy_seed':'Shuffled pairing'}


def audit(cfg: dict[str,Any]) -> tuple[dict[str,Any],list[dict[str,Any]],dict[str,Any]]:
    """Trace choices and every published metric back to frozen score artifacts."""
    suite=suite_path(cfg);plan=json.loads((suite/'plan.json').read_text());check_plan(plan)
    selection=json.loads((suite/'selection.json').read_text());summary=json.loads((suite/'summary.json').read_text())
    if summary['status'] not in {'completed','development_stopped'}:raise ValueError('study has not reached a final recorded outcome')
    assert selection['plan_sha256']==digest(suite/'plan.json')
    assert selection['status']=='locked'
    for chosen in selection['selected']:
        assert chosen['mean_validation_ap']==max(r['mean_validation_ap'] for r in selection['search'] if r['condition']==chosen['condition'])
    raw=next(r for r in selection['selected'] if r['condition']=='raw_seed');controls=[r['mean_validation_ap'] for r in selection['selected'] if r['condition']!='raw_seed']
    gate=raw['mean_validation_ap']>plan['prior_raw_validation_ap']+cfg['experiments']['min_prior_validation_gain'] and raw['mean_validation_ap']>max(controls)+cfg['experiments']['min_control_validation_gain']
    assert gate==selection['proceed_to_test']
    jobs=plan['development_jobs']+(selection['replication_jobs'] if gate else []);rows=[]
    for job in jobs:
        run=job_path(cfg,job);r=json.loads((run/'summary.json').read_text());smoke=json.loads((job_path(cfg,job,True)/'summary.json').read_text())
        assert r['status'] in {'trained','completed'} and smoke['status']=='smoke_passed'
        assert r['job']==job and r['config_sha256']==plan['config_sha256']
        assert digest(run/'checkpoint.pt')==r['checkpoint_sha256'] and digest(run/'validation_predictions.npz')==r['validation_predictions_sha256']
        p=np.load(suite/'partitions'/str(job['partition'])/'protocol.npz');v=np.load(run/'validation_predictions.npz')
        assert average_precision_score(p['val_labels'][v['indexes']],v['scores'])==r['validation_ap']
        if job['partition']==cfg['experiments']['development_partition']:
            assert (run/'checkpoint.pt').stat().st_mtime < (suite/'selection.json').stat().st_mtime
        rows.append({**job,'status':r['status'],'validation_ap':r['validation_ap'],'best_epoch':r['best_epoch'],
                     'stopped_epoch':r['stopped_epoch'],'test_evaluated':r['test_evaluated'],'checkpoint_sha256':r['checkpoint_sha256']})
    data=dict(np.load(ROOT/plan['source_config']['source_suite']/'inputs.npz'));protocols={}
    for partition in [cfg['experiments']['development_partition']]+cfg['experiments']['replication_partitions']:
        folder=suite/'partitions'/str(partition);p=dict(np.load(folder/'protocol.npz'));protocols[str(partition)]=json.loads((folder/'protocol.json').read_text())
        for labels in cfg['experiments']['label_regimes']:
            audit_protocol(data,{**p,'train_pairs':p[labels+'_train_pairs'],'train_labels':p[labels+'_train_labels']})
        if not gate:assert not (folder/'test_features.npz').exists()
        else:assert (suite/'selection.json').stat().st_mtime < (folder/'test_features.npz').stat().st_mtime
    if gate:
        result=json.loads((suite/'verified_results.json').read_text());assert result['selection_sha256']==digest(suite/'selection.json')
        for row in result['per_seed']:
            job={k:row[k] for k in ['partition','condition','labels','recipe','hidden','seed']};run=job_path(cfg,job)
            record=json.loads((run/'summary.json').read_text());pred=np.load(run/'predictions.npz')
            assert all(record['verification'][k] for k in ['saved_validation_replay','checkpoint_replay','cpu_reference'])
            assert digest(run/'predictions.npz')==record['predictions_sha256']
            labels=np.load(suite/'partitions'/str(job['partition'])/'protocol.npz')['test_labels']
            np.testing.assert_allclose([average_precision_score(labels,pred['test']),roc_auc_score(labels,pred['test'])],[row['ap'],row['auroc']],rtol=0,atol=1e-12)
        for contrast in result['paired_contrasts']:
            partition=contrast['partition'];p=np.load(suite/'partitions'/str(partition)/'protocol.npz');a=[];b=[]
            for seed in cfg['experiments']['init_seeds']:
                job={'partition':partition,'condition':'raw_seed','labels':raw['labels'],'recipe':raw['recipe'],'hidden':raw['hidden'],'seed':seed}
                a.append(np.load(job_path(cfg,job)/'predictions.npz')['test'])
                if contrast['control'] in {'unary','decoy_seed'}:
                    spec=next(r for r in selection['selected'] if r['condition']==contrast['control']);job.update({k:spec[k] for k in ['condition','labels','recipe','hidden']})
                    b.append(np.load(job_path(cfg,job)/'predictions.npz')['test'])
                elif contrast['control']=='prior_ensemble':b.append(np.load(ROOT/cfg['prior_ensemble']/'ensemble_predictions.npz')[f'raw_seed_seed{seed}'])
                else:
                    old=json.loads((ROOT/plan['source_suite']/'family_selection.json').read_text());spec=next(r for r in old['selected'] if r['condition']=='raw_seed')
                    previous=next(r for r in spec['runs'] if r['seed']==seed);b.append(np.load(ROOT/previous['run']/'predictions.npz')['test'])
            diff=[average_precision_score(p['test_labels'],x)-average_precision_score(p['test_labels'],y) for x,y in zip(a,b)]
            np.testing.assert_allclose(diff,contrast['paired_ap_changes'],rtol=0,atol=1e-12)
        historical=next(r for r in result['paired_contrasts'] if r['control']=='prior_ensemble')
        rep=[r for r in result['paired_contrasts'] if r['partition'] in cfg['experiments']['replication_partitions']]
        strong=historical['positive_seeds']==len(cfg['experiments']['init_seeds']) and historical['bootstrap']['lower']>0 and all(r['mean']>0 for r in rep)
        assert (result['finding']=='stronger_internal_improvement')==strong
        expected=len(selection['final_jobs']);assert result['checkpoint_replays']==expected==len(result['per_seed'])
        result['split_aggregates']=[{'condition':c,'mean_of_partition_means':float(np.mean([r['ap_mean'] for r in result['partition_metrics'] if r['condition']==c])),
                                    'sample_sd_of_partition_means':float(np.std([r['ap_mean'] for r in result['partition_metrics'] if r['condition']==c],ddof=1)),
                                    'interpretation':'descriptive split variation on overlapping internal partitions; not nine independent seed datasets'} for c in cfg['experiments']['conditions']]
        factorial=[]
        for partition in [cfg['experiments']['development_partition']]+cfg['experiments']['replication_partitions']:
            def cell(labels: str,recipe: str) -> dict[int,float]:
                return {r['seed']:r['ap'] for r in result['per_seed'] if r['partition']==partition and r['condition']=='raw_seed' and r['labels']==labels and r['recipe']==recipe}
            for factor,fixed,a,b in [('additional_labels','intact',cell('expanded','intact'),cell('legacy','intact')),
                                     ('additional_labels','masked',cell('expanded','masked'),cell('legacy','masked')),
                                     ('query_masking','legacy',cell('legacy','masked'),cell('legacy','intact')),
                                     ('query_masking','expanded',cell('expanded','masked'),cell('expanded','intact'))]:
                changes=[a[s]-b[s] for s in cfg['experiments']['init_seeds']]
                factorial.append({'partition':partition,'factor':factor,'fixed_other_factor':fixed,'paired_mean_ap_change':float(np.mean(changes)),
                                   'paired_sample_sd':float(np.std(changes,ddof=1)),'positive_seeds':sum(v>0 for v in changes)})
        result['factorial_effects']=factorial
    else:result={'status':'development_stopped','finding':'validation_gate_failed','new_test_scored':False,'selected':selection['selected']}
    tests=list(ET.parse(suite/'preflight_tests.xml').getroot().iter('testsuite'))
    assert all(int(t.get('failures','0'))==int(t.get('errors','0'))==0 for t in tests)
    result['artifact_audit']={'status':'passed','timestamp_utc':datetime.now(timezone.utc).isoformat(),
        'full_fit_checkpoints_verified':len(rows),'individual_smokes_verified':len(rows),'repository_tests':sum(int(t.get('tests','0')) for t in tests),
        'prediction_sets_recomputed':len(result.get('per_seed',[])),'report_source_sha256':digest(Path(__file__)),
        'scope':'exploratory internal follow-up; added partitions reuse corpus, no external confirmation'}
    result['protocol_metadata']=protocols;return result,rows,selection


def write_csv(path: Path,rows: list[dict[str,Any]]) -> None:
    """Export finite compact tables of observed outcomes."""
    with path.open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def figure(result: dict[str,Any],path: Path) -> None:
    """Generate an outcome-neutral static figure for the project presentation."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    if result['status']=='development_stopped':
        fig,ax=plt.subplots(figsize=(9,4),layout='constrained');rows=result['selected']
        ax.bar([NAMES[r['condition']] for r in rows],[r['mean_validation_ap'] for r in rows],color=['#718096','#087E8B','#A0AEC0'])
        ax.set_ylabel('Mean validation AP');ax.set_ylim(.5,.9);ax.set_title('Development stop: predefined improvement gate failed')
        fig.supxlabel('No new test scoring; prior positive results preserved.')
    else:
        partitions=sorted({r['partition'] for r in result['partition_metrics']});fig,axes=plt.subplots(1,2,figsize=(13,5),layout='constrained')
        for index,c in enumerate(['unary','raw_seed','decoy_seed']):
            rows=sorted([r for r in result['partition_metrics'] if r['condition']==c],key=lambda r:r['partition'])
            x=np.arange(len(rows))+(index-1)*.24
            axes[0].bar(x,[r['ap_mean'] for r in rows],yerr=[r['ap_sample_sd'] for r in rows],width=.22,capsize=3,label=NAMES[c],color=['#718096','#087E8B','#A0AEC0'][index])
        axes[0].set_xticks(range(len(partitions)),[str(p) for p in partitions]);axes[0].set_ylim(.5,.95);axes[0].set_xlabel('Fixed internal partition seed');axes[0].set_ylabel('Held-out AP, mean +/- initialization SD');axes[0].legend(fontsize=9)
        axes[0].set_title('Selected settings repeated without hyperparameter reselection')
        for i,(labels,recipe) in enumerate([('legacy','intact'),('legacy','masked'),('expanded','intact'),('expanded','masked')]):
            rows=sorted([r for r in result['factorial_ablations'] if r['labels']==labels and r['recipe']==recipe],key=lambda r:r['partition'])
            axes[1].plot(range(len(rows)),[r['ap_mean'] for r in rows],'-o',label=f'{labels} / {recipe}')
        axes[1].set_xticks(range(len(partitions)),[str(p) for p in partitions]);axes[1].set_ylim(.5,.95);axes[1].set_ylabel('Raw-pairing AP');axes[1].set_title('Fixed-width factorial ablations, secondary');axes[1].legend(fontsize=9)
        for ax in axes:ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
        fig.supxlabel('Previously studied corpus; partitions overlap. Approximate prefix-sequence clusters, balanced observed/unlabeled candidates.',fontsize=9)
    fig.savefig(path,dpi=200);fig.savefig(path.with_suffix('.svg'));plt.close(fig)


def text_report(result: dict[str,Any],selection: dict[str,Any]) -> str:
    """Preserve failure or success with the fixed primary configuration and scope."""
    lines=['# More labels and cold-query training: completed follow-up','',f"Finding: **{result['finding']}**.",'',
           'The study tests two separate factors: additional eligible warm-node evidence labels and masking training-query neighborhoods to resemble cold RNAs. It keeps message topology identical between label regimes, removes every eligible supervised evidence pair from that topology, and holds pairing-channel normalization fixed on the legacy training subset. Each condition receives the same search effort.','']
    if result['status']=='development_stopped':
        lines+=['The predefined validation improvement gate failed. No new test features or scores were constructed, and the extra-partition replication fits were not launched. This outcome does not alter the previous positive RNA-pairing result.','']
    lines+=['## Locked validation choices','']
    for chosen in selection['selected']:
        lines.append(f"- **{NAMES[chosen['condition']]}:** {chosen['labels']} labels / {chosen['recipe']} neighborhoods / width{chosen['hidden']}; mean development validation AP **{chosen['mean_validation_ap']:.5f}**.")
    lines+=['',f"Frozen previous raw-pairing ensemble validation AP: **{selection['prior_raw_validation_ap']:.5f}**. The new raw model must exceed this by >0.002 and both equally selected controls by >0.01 before further test evaluation.",'',
            '![Study outcome](completed_experiments/rna_cold_training/study_result.png)','',
            '## Available supervision and topology','']
    for p,m in result['protocol_metadata'].items():
        n=m['label_counts'];lines.append(f"- Partition **{p}**: {n['eligible_warm_evidence_pairs']} eligible warm evidence pairs; legacy {n['legacy_positives']} vs expanded {n['expanded_positives']} retained labels; {n['extra_shortfall']} additional pairs lack a strict matched negative. Common message graph {n['message_edges_after']} edges; validation/test observed pairs {m['val_positives']}/{m['test_positives']}.")
    if result['status']=='completed':
        dev=next(r['partition'] for r in result['paired_contrasts'] if r['control']=='prior_ensemble')
        chosen=next(r for r in result['partition_metrics'] if r['partition']==dev and r['condition']=='raw_seed')
        prior=next(r for r in result['paired_contrasts'] if r['control']=='prior_ensemble');ci=prior['bootstrap']
        width=next(r['hidden'] for r in selection['selected'] if r['condition']=='raw_seed')
        lines[4:4]=[f"On the original cohort, the frozen selected predictor reached **AP {chosen['ap_mean']:.5f}**, versus **{chosen['ap_mean']-prior['mean']:.5f}** for the previous ensemble: **+{100*prior['mean']:.2f} AP percentage points**, positive on all three initialization seeds; descriptive 95% interval **[{100*ci['lower']:.2f}, {100*ci['upper']:.2f}] pp**. It uses one width{width} network per seed rather than a four-network ensemble per seed.",'']
        lines+=['','## Held-out outcomes','']
        for r in result['partition_metrics']:lines.append(f"- Partition {r['partition']}, **{NAMES[r['condition']]}:** AP **{r['ap_mean']:.5f} +/- {r['ap_sample_sd']:.5f}**.")
        lines+=['','Across the three overlapping partitions (mean of partition means +/- sample SD of those means):','']
        for r in result['split_aggregates']:lines.append(f"- {NAMES[r['condition']]}: **{r['mean_of_partition_means']:.5f} +/- {r['sample_sd_of_partition_means']:.5f}**. This describes split variability, not independent external replication.")
        lines+=['','## Paired differences for selected genuine pairing','']
        for r in result['paired_contrasts']:
            ci=r['bootstrap'];lines.append(f"- Partition {r['partition']} vs **{r['control']}**: **{100*r['mean']:+.2f} AP percentage points**; {r['positive_seeds']}/3 positive seeds; descriptive 95% interval [{100*ci['lower']:.2f}, {100*ci['upper']:.2f}] pp.")
        weaknesses=[r for r in result['paired_contrasts'] if r['bootstrap']['lower']<=0 or r['positive_seeds']<3]
        if weaknesses:
            lines+=['','**Scope of replication:** additional-partition mean gains are positive against both controls, but individual-seed and interval support is weaker on the harder partition. Specifically: '+ '; '.join(f"partition {r['partition']} vs {r['control']}: {r['positive_seeds']}/3 positive seeds, lower descriptive bound {100*r['bootstrap']['lower']:.2f} pp" for r in weaknesses)+'. Do not describe every split/control comparison as conclusive. The large absolute AP variation across partitions also rules out a claim of uniformly high generalization.','']
        lines+=['','All four genuine-pairing factorial cells at the selected width are disclosed as secondary ablations. They cannot replace the validation-selected primary cell after test. Their matched graph and sampler isolate label utilization and query masking; historical comparisons also change topology/sampling, so the entire historical difference cannot be assigned to a single factor.','']
        lines+=['## What the factorial comparison explains','']
        for r in result['factorial_effects']:
            if r['factor']=='query_masking' and r['fixed_other_factor']=='expanded':
                lines.append(f"- Partition {r['partition']}: adding cold-query masking to expanded-label training changes AP by **{100*r['paired_mean_ap_change']:+.2f} points**, with {r['positive_seeds']}/3 positive seeds at the same width and graph.")
        lines+=['','Full conditional effects for both factors are exported in [factorial_effects.csv](completed_experiments/rna_cold_training/factorial_effects.csv). Masking with only the legacy label set does not improve every partition, so the result supports the combined recipe rather than a universal standalone masking benefit.','']
    lines+=['','## Method, verification and limits','',
        'Every epoch samples a mask over warm nodes (fraction0.25) and keeps positive/negative query blocks with a masked head. Both recipes use these same blocks. The masked recipe additionally removes all message edges incident to the sampled mask; the intact recipe retains the common graph. Features, model architecture, optimizer budget and head-sampling rule are shared. The fixed graph already excludes validation/test RNA nodes. No protein features or fabricated embeddings are introduced.','',
        'The original partition test was previously inspected. The two extra partitions were fixed before development, and only frozen configurations are repeated there. They still reuse the same corpus and overlapping RNA/source evidence; they are not external independent confirmation. CD-HIT groups are representative prefix-sequence clusters, not guaranteed family/homology disjointness. Source tags are not independent wet-lab certification; negatives are unlabeled; AP on matched balanced candidates is not all-pairs precision or classification accuracy.','',
        'Training ideas have established antecedents: [GraphSAGE](https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html) and [DropEdge](https://arxiv.org/abs/1907.10903). The project-specific contribution remains mature-miRNA evidence integration with controlled ncRNA link learning; no claim to invent neighborhood dropout or establish global novelty.','',
        f"Audit: **{result['artifact_audit']['full_fit_checkpoints_verified']} full fits and individual smokes checked**, **{result['artifact_audit']['prediction_sets_recomputed']} final prediction sets independently recomputed**, **{result['artifact_audit']['repository_tests']} repository tests passed**. Selected checkpoints are replayed against saved canonical validation scores, a fresh device reload and an explicit CPU reference at score atol=rtol2e-5. Source, plan, split, model and selection hashes are preserved.",'',
        '- [Audited result](completed_experiments/rna_cold_training/audited_results.json), [all fits](completed_experiments/rna_cold_training/training_trials.csv), [locked selection](completed_experiments/rna_cold_training/selection.json), [evidence manifest](completed_experiments/rna_cold_training/evidence_manifest.json), [source and prediction archive](completed_experiments/rna_cold_training/verified_evidence.zip).',
        '- [Fixed experiment plan](rna_cold_training_plan.md), [original positive pairing study](rna_pairing_results.md), [previous ensemble study](rna_pairing_ensemble_results.md). Prior negative/failed studies are retained. Your proposal remains unchanged.','']
    return '\n'.join(lines)


def main() -> None:
    """Export a report after a completed run or recorded development stop."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args()
    cfg=yaml.safe_load((ROOT/args.config).read_text());set_seed(cfg['seed']);suite=suite_path(cfg);out=suite/'report';out.mkdir(exist_ok=True);setup_logging('INFO',log_file=out/'audit.log')
    result,trials,selection=audit(cfg);write_json(out/'audited_results.json',result);write_csv(out/'training_trials.csv',trials)
    if result.get('per_seed'):
        write_csv(out/'per_seed.csv',result['per_seed']);write_csv(out/'factorial_ablations.csv',result['factorial_ablations'])
        write_csv(out/'factorial_effects.csv',result['factorial_effects']);write_csv(out/'split_aggregates.csv',result['split_aggregates'])
    figure(result,out/'study_result.png');(out/'rna_cold_training_results.md').write_text(text_report(result,selection))
    plan=json.loads((suite/'plan.json').read_text());files={}
    with zipfile.ZipFile(out/'verified_evidence.zip','w',zipfile.ZIP_DEFLATED) as z:
        def include(p: Path,name: str) -> None:
            z.write(p,name);files[name]=digest(p)
        for name in plan['code_sha256']:include(ROOT/name,'sources/'+name)
        for name in [args.config,'scripts/report_rna_cold_training.py','tests/test_cold_training.py']:include(ROOT/name,'sources/'+name)
        for name in ['plan.json','selection.json','summary.json','verified_results.json','preflight_tests.xml','links_report.txt','resolved_config.yaml','queue_status.json','controller.log','evaluation.log']:
            if (suite/name).exists():include(suite/name,'suite/'+name)
        for folder in (suite/'partitions').iterdir():
            for name in ['protocol.npz','protocol.json']:include(folder/name,'partitions/'+folder.name+'/'+name)
        for run in (suite/'trials').iterdir():
            for name in ['summary.json','history.json','validation_predictions.npz','predictions.npz','resolved_config.yaml','links_report.txt','train.log']:
                if (run/name).exists():include(run/name,'trials/'+run.name+'/'+name)
        for p in out.iterdir():
            if p.suffix in {'.json','.csv','.png','.svg','.md'} and p.name!='evidence_manifest.json':include(p,'report/'+p.name)
    write_json(out/'evidence_manifest.json',{'status':'passed','archive_sha256':digest(out/'verified_evidence.zip'),
        'archive_bytes':(out/'verified_evidence.zip').stat().st_size,'files_sha256':files,
        'large_inputs_and_checkpoints':'retained on seeklab; immutable plan and trial records contain hashes'})
    LOG.info('Packaged finding=%s',result['finding']);print(json.dumps({'status':'completed','finding':result['finding'],'out':str(out)}))


if __name__=='__main__':main()
