"""Detached, resumable dependency queue for the approved integrated ncRNA study."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import numpy as np
import yaml

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.run_integrated_gpu_job import execute
from src.utils import get_logger,set_seed,setup_logging
from src.utils.integrated_artifacts import digest,disk_precheck,write_json

LOG=get_logger(__name__)


def merge_embeddings(cfg: dict,protocol: dict) -> dict:
    """Reassemble interleaved extraction shards into the exact frozen RNA order."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];n=len(json.loads((run/'sequences.json').read_text()));result={}
    for encoder in cfg['features']['encoders']:
        out=ROOT/cfg['paths']['embeddings_dir']/encoder;seen=set();arrays={};receipts=[]
        for shard in range(protocol['execution']['encoder_shards'][encoder]):
            folder=out/f'shard{shard}';record=json.loads((folder/'complete.json').read_text())
            if record['status']!='completed':raise RuntimeError('partial embedding extraction')
            receipts.append(record);ids=np.load(folder/'row_ids.npy')
            if len(ids)!=record['rows'] or set(ids)&seen:raise RuntimeError('duplicate/misaligned extraction rows')
            seen.update(map(int,ids))
            for treatment in cfg['features']['treatments']:
                filename=treatment+'.npy'
                if digest(folder/filename)!=record['sha256'][filename]:raise RuntimeError('embedding shard hash changed')
                values=np.load(folder/filename)
                if treatment not in arrays:arrays[treatment]=np.zeros((n,values.shape[1]),dtype=np.float32)
                arrays[treatment][ids]=values
        if seen!=set(range(n)):raise RuntimeError('incomplete encoder cohort')
        identities={r['identity']['code_sha256'] for r in receipts}
        if len(identities)!=1:raise RuntimeError('encoder source changed between shards')
        for treatment,array in arrays.items():
            if not np.isfinite(array).all():raise RuntimeError('invalid merged embeddings')
            np.save(out/(treatment+'.npy'),array)
        result[encoder]={'rows':n,'elapsed_gpu_seconds':sum(r['elapsed_seconds'] for r in receipts),'shards':receipts,
            'sha256':{t:digest(out/(t+'.npy')) for t in cfg['features']['treatments']}}
        write_json(out/'complete.json',result[encoder])
    write_json(run/'embedding_manifest.json',result);return result


def select_encoder(cfg: dict) -> dict:
    """Choose only from GraphSAGE validation, using the declared practical-tie rule."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']
    if (run/'encoder_selection.json').exists():return json.loads((run/'encoder_selection.json').read_text())
    records=[json.loads(p.read_text()) for p in (run/'encoder_trials').glob('*/summary.json')]
    candidates=[]
    for encoder,treatment,hidden in product(cfg['features']['encoders'],cfg['features']['treatments'],cfg['training']['hidden_grid']):
        selected=[r for r in records if r['job']==dict(encoder=encoder,treatment=treatment,predictor='sage',hidden=hidden,seed=r['job']['seed']) and r['job']['seed'] in cfg['training']['development_seeds']]
        if len(selected)!=len(cfg['training']['development_seeds']) or any(r['status']!='completed' for r in selected):raise RuntimeError('encoder selection requires all development fits')
        candidates.append({'encoder':encoder,'treatment':treatment,'hidden':hidden,'validation_ap':float(np.mean([r['validation_ap'] for r in selected]))})
    manifest=json.loads((run/'embedding_manifest.json').read_text());best=max(c['validation_ap'] for c in candidates)
    tied=[c for c in candidates if best-c['validation_ap']<=cfg['features']['min_validation_gain']]
    choice=min(tied,key=lambda c:(manifest[c['encoder']]['elapsed_gpu_seconds'],c['encoder']!='rna_fm',c['treatment']!='prefix',-c['validation_ap'],c['hidden']))
    result={**choice,'candidates':candidates,'selection':'GraphSAGE mean validation AP; <=0.005 practical tie uses measured extraction cost then RNA-FM and prefix',
        'test_evaluated':False,'trial_summaries':{str(p.relative_to(run)):digest(p) for p in (run/'encoder_trials').glob('*/summary.json')}}
    write_json(run/'encoder_selection.json',result);return result


def select_disease(cfg: dict) -> dict:
    """Freeze every method width and deployment choice before any disease test scoring."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']
    if (run/'disease_selection.json').exists():return json.loads((run/'disease_selection.json').read_text())
    records=[json.loads(p.read_text()) for p in (run/'disease_trials').glob('*/summary.json')];means={};widths={}
    for condition in cfg['disease']['conditions']:
        options=[]
        for hidden in cfg['training']['hidden_grid']:
            selected=[r for r in records if r['job']['condition']==condition and r['job']['hidden']==hidden and r['job']['seed'] in cfg['training']['development_seeds']]
            if len(selected)!=len(cfg['training']['development_seeds']) or any(r['status']!='completed' for r in selected):raise RuntimeError('missing disease development cells')
            options.append((float(np.mean([r['validation_macro_ap'] for r in selected])),hidden))
        score,width=max(options,key=lambda item:(item[0],-item[1]));widths[condition]=width;means[condition]=score
    for diagnostic in cfg['disease']['diagnostics']:widths[diagnostic]=widths['combined']
    baseline=max(['features','rgcn','ordinary'],key=lambda c:means[c]);deployment=max(['features','rgcn','ordinary','budget','exclusion','combined'],key=lambda c:means[c])
    result={'widths':widths,'validation_macro_ap':means,'strongest_baseline':baseline,'deployment_condition':deployment,'test_evaluated':False,
            'trial_summaries':{str(p.relative_to(run)):digest(p) for p in (run/'disease_trials').glob('*/summary.json')}}
    write_json(run/'disease_selection.json',result);return result


class Pipeline:
    """Single coordinator; subprocesses and stage receipts survive terminal disconnection."""

    def __init__(self,config: str,protocol_file: str) -> None:
        self.config=config;self.protocol_file=protocol_file;self.cfg=yaml.safe_load(Path(config).read_text());self.protocol=yaml.safe_load(Path(protocol_file).read_text())
        self.run=ROOT/self.cfg['paths']['results_dir']/'runs'/self.cfg['run_name'];self.mutex=threading.Lock();self.started=time.time()
        self.status={'status':'running','pid':os.getpid(),'started_epoch':self.started,'stage':'initializing','jobs':{},'config_sha256':digest(Path(config)),'protocol_sha256':digest(Path(protocol_file))}

    def update(self,stage: str,**values: object) -> None:
        """Serialize complete queue snapshots for reliable progress queries."""
        with self.mutex:
            self.status.update(stage=stage,updated_epoch=time.time(),**values);write_json(self.run/'pipeline_status.json',self.status)

    def command(self,name: str,arguments: list[str],gpu: int | None=None,timeout: int=172800) -> None:
        """Record every stage command and exit; never treat a timeout as success."""
        env=os.environ.copy();env.update(PYTHONPATH='.integrated_deps:.leaderboard_deps:.meeting_deps',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4')
        if gpu is not None:env['CUDA_VISIBLE_DEVICES']=str(gpu)
        command=['timeout','--signal=TERM','--kill-after=30s',str(timeout)+'s',sys.executable,'-u',*arguments]
        folder=self.run/'stage_logs';folder.mkdir(exist_ok=True);started=time.time()
        with (folder/(name+'.log')).open('a') as output:
            result=subprocess.run(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT)
        write_json(folder/(name+'.json'),{'command':command,'exit_code':result.returncode,'elapsed_seconds':time.time()-started})
        if result.returncode:raise RuntimeError(f'{name} failed exit {result.returncode}; see {folder/name}.log')

    def jobs(self,kind: str,jobs: list[dict]) -> None:
        """Each GPU claims its next job independently after smoke and full completion."""
        pending=list(jobs);lock=threading.Lock();errors=[]
        def worker(gpu: int) -> None:
            while True:
                with lock:
                    if not pending or errors:return
                    job=pending.pop(0)
                key=kind+'_'+sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()[:16]
                with self.mutex:self.status['jobs'][key]={'status':'running','gpu':gpu,'job':job}
                self.update(kind)
                try:
                    record=execute(self.config,kind,job,gpu)
                    with self.mutex:self.status['jobs'][key]={'status':'completed','gpu':gpu,'job':job}
                    self.update(kind)
                except Exception as exc:
                    with lock:errors.append(str(exc))
                    with self.mutex:self.status['jobs'][key]={'status':'failed','gpu':gpu,'job':job,'error':str(exc)}
                    self.update(kind)
                    return
        with ThreadPoolExecutor(max_workers=len(self.cfg['execution']['gpus'])) as pool:
            list(pool.map(worker,self.cfg['execution']['gpus']))
        if errors:raise RuntimeError('; '.join(errors))

    def wait_extraction(self) -> None:
        """Adopt already launched extraction workers, verifying actual artifact completion."""
        deadline=time.time()+self.protocol['execution']['extraction_timeout_hours']*3600
        while time.time()<deadline:
            completed=0;total=0;failures=[]
            for encoder,shards in self.protocol['execution']['encoder_shards'].items():
                for shard in range(shards):
                    total+=1;folder=ROOT/self.cfg['paths']['embeddings_dir']/encoder/f'shard{shard}'
                    if (folder/'complete.json').exists():completed+=1
                    job=dict(encoder=encoder,shard=shard,shards=shards);key='extract_'+sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()[:16]
                    summary=self.run/'gpu_jobs'/key/'summary.json'
                    if summary.exists() and json.loads(summary.read_text())['status']=='failed':failures.append(key)
            self.update('embedding_extraction',extraction_completed_shards=completed,extraction_total_shards=total)
            if failures:raise RuntimeError('failed encoder extraction: '+str(failures))
            if completed==total:return
            time.sleep(self.cfg['execution']['poll_seconds'])
        raise TimeoutError('embedding extraction deadline exceeded')

    def cache_paths(self) -> None:
        """Cache all candidate evidence without reading model scores or choosing test winners."""
        diseases=np.load(self.run/'disease_protocol.npz')['eligible_diseases']
        def task(disease: int) -> None:
            self.command('path_'+str(disease),['scripts/prepare_integrated_study.py','--config',self.config,'--cache-disease',str(disease)])
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures={pool.submit(task,int(d)):int(d) for d in diseases}
            for future in as_completed(futures):
                future.result()
                disk_precheck(ROOT,self.cfg['features']['min_disk_free_gb'])

    def run_all(self) -> None:
        """Advance only when artifacts meet their declared prerequisites."""
        self.update('study_preparation');self.command('prepare_study',['scripts/prepare_integrated_study.py','--config',self.config,'--protocol',self.protocol_file])
        with ThreadPoolExecutor(max_workers=2) as pool:
            paths=pool.submit(self.cache_paths);self.wait_extraction();merge_embeddings(self.cfg,self.protocol)
            encoder_jobs=[dict(encoder=e,treatment=t,predictor=p,hidden=h,seed=s) for e,t,p,h,s in product(self.cfg['features']['encoders'],self.cfg['features']['treatments'],self.protocol['encoder']['predictors'],self.cfg['training']['hidden_grid'],self.cfg['training']['development_seeds'])]
            self.jobs('encoder',encoder_jobs);select_encoder(self.cfg);paths.result()
        self.update('disease_development')
        disease_jobs=[dict(condition=c,hidden=h,seed=s) for c,h,s in product(self.cfg['disease']['conditions'],self.cfg['training']['hidden_grid'],self.cfg['training']['development_seeds'])]
        self.jobs('disease',disease_jobs);selection=select_disease(self.cfg)
        confirm_jobs=[dict(condition=c,hidden=h,seed=s) for c,h in selection['widths'].items() for s in self.cfg['training']['confirmation_seeds']]
        self.jobs('disease',confirm_jobs)
        self.update('frozen_test_confirmation')
        # Confirmation and replay use one queue per device; the width/seed lock is enforced by the runner.
        def confirm_worker(gpu_jobs: tuple[int,list[dict]]) -> None:
            gpu,jobs=gpu_jobs
            for job in jobs:
                name='test_'+job['condition']+'_'+str(job['seed'])
                self.command(name,['scripts/train_integrated_disease.py','--config',self.config,'--job',json.dumps(job),'--stage','test'],gpu)
        gpus=self.cfg['execution']['gpus']
        with ThreadPoolExecutor(max_workers=len(gpus)) as pool:list(pool.map(confirm_worker,[(g,confirm_jobs[i::len(gpus)]) for i,g in enumerate(gpus)]))
        self.update('final_verification')
        self.command('verification',['scripts/verify_integrated_study.py','--config',self.config],gpus[0],timeout=7*86400)
        self.update('final_exports')
        self.command('report',['scripts/report_integrated_study.py','--config',self.config],gpus[0],timeout=3*86400)
        self.update('completed',status='completed')


def main() -> None:
    """Acquire a coordinator lock and write an explicit failure status on any exception."""
    import fcntl
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--protocol',default='configs/integrated_study_protocol.yaml');args=parser.parse_args()
    pipeline=Pipeline(args.config,args.protocol);pipeline.run.mkdir(parents=True,exist_ok=True);set_seed(pipeline.cfg['seed'])
    lock=(pipeline.run/'pipeline.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    setup_logging('INFO',log_file=pipeline.run/'pipeline.log')
    try:pipeline.run_all()
    except Exception as exc:
        pipeline.update(pipeline.status['stage'],status='failed',error=f'{type(exc).__name__}: {exc}');LOG.exception('Integrated pipeline failed');raise


if __name__=='__main__':main()
