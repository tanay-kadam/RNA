"""Verify frozen selections, raw metrics, checkpoints, source hashes and all repo tests."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import yaml

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.train_integrated_disease import trial_name
from src.utils import get_logger,set_seed,setup_logging
from src.utils.integrated_artifacts import digest,write_json
from src.utils.integrated_metrics import disease_metrics,paired_interval

LOG=get_logger(__name__)


def verify(cfg: dict,config: str) -> dict:
    """Fail closed; exported results require a complete independent evidence trail."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];selection=json.loads((run/'disease_selection.json').read_text())
    audit=json.loads((run/'audit_complete.json').read_text());associations=json.loads((run/'disease_assertions.json').read_text())
    for name,expected in audit['artifact_sha256'].items():
        if digest(run/name)!=expected:raise RuntimeError('audited artifact changed: '+name)
    for name,expected in selection['trial_summaries'].items():
        if digest(run/name)!=expected:raise RuntimeError('development results changed after selection: '+name)
    snapshot=json.loads((run/'implementation_manifest.json').read_text())
    for name,expected in snapshot['files'].items():
        if digest(ROOT/name)!=expected:raise RuntimeError('implementation drift: '+name)
    results={};jobs=[];metrics_by_condition={}
    for condition,width in selection['widths'].items():
        rows=[];seed_metrics=[]
        for seed in cfg['training']['confirmation_seeds']:
            job=dict(condition=condition,hidden=width,seed=seed);folder=run/'disease_trials'/trial_name(job)
            summary=json.loads((folder/'summary.json').read_text());confirmation=json.loads((folder/'confirmation.json').read_text())
            if summary['status']!='completed' or confirmation['status']!='test_completed':raise RuntimeError('incomplete confirmation')
            if digest(folder/'checkpoint.pt')!=confirmation['checkpoint_sha256']:raise RuntimeError('checkpoint drift')
            predictions=np.load(folder/'test_predictions.npz');metrics=disease_metrics(predictions['scores'],predictions['diseases'],associations,'test')
            reported=json.loads((folder/'test_metrics.json').read_text())
            np.testing.assert_allclose(metrics['macro_ap'],reported['macro_ap'],atol=1e-12,rtol=1e-12)
            np.testing.assert_allclose([r['ap'] for r in metrics['per_disease']],[r['ap'] for r in reported['per_disease']],atol=1e-12,rtol=1e-12)
            rows.append({'seed':seed,'ap':metrics['macro_ap'],'checkpoint_sha256':confirmation['checkpoint_sha256'],'predictions_sha256':digest(folder/'test_predictions.npz')})
            seed_metrics.append([r['ap'] for r in metrics['per_disease']]);jobs.append(job)
        values=np.array([r['ap'] for r in rows]);results[condition]={'mean_ap':float(values.mean()),'std_ap':float(values.std(ddof=1)),'seeds':rows}
        metrics_by_condition[condition]=np.asarray(seed_metrics)
    contrasts={}
    for control in [selection['strongest_baseline'],'budget','exclusion','shuffled','no_protein','random_exclusion']:
        difference=metrics_by_condition['combined']-metrics_by_condition[control]
        contrasts[control]={'mean_ap_gain':float(difference.mean()),'positive_seeds':int(np.sum(difference.mean(1)>0)),
            'disease_bootstrap_95':paired_interval(difference,cfg['evaluation']['bootstrap_replicates'],cfg['evaluation']['bootstrap_seed'])}
    primary=contrasts[selection['strongest_baseline']]
    favorable=primary['mean_ap_gain']>=cfg['disease']['min_test_ap_gain'] and primary['positive_seeds']>=cfg['disease']['min_positive_seeds'] and primary['disease_bootstrap_95'][0]>0 and all(contrasts[c]['mean_ap_gain']>0 for c in ['budget','exclusion'])
    def replay(job: dict) -> None:
        folder=run/'disease_trials'/trial_name(job);env=os.environ.copy();env.update(PYTHONPATH='.integrated_deps:.leaderboard_deps:.meeting_deps',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4')
        with (folder/'cpu_replay.log').open('w') as log:
            result=subprocess.run([sys.executable,'-u','scripts/train_integrated_disease.py','--config',config,'--job',json.dumps(job),'--stage','replay'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode:raise RuntimeError('CPU checkpoint replay failed: '+trial_name(job))
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(replay,jobs))
    env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='',PYTHONPATH='.integrated_deps:.leaderboard_deps:.meeting_deps',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4')
    with (run/'pytest.log').open('w') as log:
        completed=subprocess.run([sys.executable,'-m','pytest','tests/','-q','--junitxml='+str(run/'pytest.xml')],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
    if completed.returncode:raise RuntimeError('repository tests failed; see pytest.log')
    result={'status':'verified','finding':'positive_internal_result' if favorable else 'predictive_benefit_not_established',
        'conditions':results,'contrasts':contrasts,'selection':selection,'cpu_replayed_checkpoints':len(jobs),'pytest_sha256':digest(run/'pytest.xml'),
        'limitations':['Unlabeled alternatives are not confirmed biological negatives.','Publication-controlled internal evaluation is not external confirmation.',
            'Database association evidence and graph paths do not establish causality.','Strong methodological novelty remains unverified.',
            'A large connected publication component concentrates much of the training evidence.']}
    write_json(run/'verified_results.json',result);return result


def main() -> None:
    """Run verification only after all frozen confirmation jobs finish."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args();cfg=yaml.safe_load(Path(args.config).read_text());set_seed(cfg['seed'])
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];setup_logging('INFO',log_file=run/'verify.log')
    print(json.dumps(verify(cfg,args.config)))


if __name__=='__main__':main()
