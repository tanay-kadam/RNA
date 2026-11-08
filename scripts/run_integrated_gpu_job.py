"""Per-device smoke-to-full transitions with durable locks and exit records."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import yaml

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.utils import set_seed
from src.utils.integrated_artifacts import digest,disk_precheck,write_json


def execute(config: str,kind: str,job: dict,gpu: int) -> dict:
    """A passed smoke starts its own full run without waiting for other devices."""
    import fcntl
    cfg=yaml.safe_load(Path(config).read_text());set_seed(cfg['seed'])
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']
    key=kind+'_'+__import__('hashlib').sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()[:16]
    folder=run/'gpu_jobs'/key;folder.mkdir(parents=True,exist_ok=True)
    lock=(folder/'job.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if (folder/'summary.json').exists():
        prior=json.loads((folder/'summary.json').read_text())
        if prior['status']=='completed':return prior
        write_json(folder/f"attempt_{time.time_ns()}.json",prior)
    env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES=str(gpu),PYTHONPATH='.integrated_deps:.leaderboard_deps:.meeting_deps',OMP_NUM_THREADS=str(cfg['training']['threads']),MKL_NUM_THREADS=str(cfg['training']['threads']))
    headers=ROOT/'third_party/integrated_python_headers/usr/include'
    if headers.exists():env['CPATH']=str(headers)+':'+str(headers/'python3.10')
    if kind=='extract':
        base=['scripts/extract_integrated_embeddings.py','--config',config,'--encoder',job['encoder'],'--shard',str(job['shard']),'--shards',str(job['shards'])]
        full_timeout=96*3600
    else:
        script='scripts/train_integrated_encoder_probe.py' if kind=='encoder' else 'scripts/train_integrated_disease.py'
        base=[script,'--config',config,'--job',json.dumps(job,separators=(',',':'))]
        full_timeout=48*3600
    record={'status':'running','kind':kind,'job':job,'gpu':gpu,'pid':os.getpid(),'config_sha256':digest(Path(config)),'started_epoch':time.time(),'steps':[]}
    write_json(folder/'summary.json',record)
    for phase,extra,timeout in [('smoke',['--smoke'],cfg['smoke']['timeout_seconds']),('full',[],full_timeout)]:
        disk_precheck(ROOT,cfg['features']['min_disk_free_gb'])
        command=['timeout','--signal=TERM','--kill-after=30s',str(timeout)+'s',sys.executable,'-u',*base,*extra]
        started=time.time()
        with (folder/(phase+'.log')).open('a') as output:
            process=subprocess.run(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT)
        record['steps'].append({'phase':phase,'command':command,'exit_code':process.returncode,'seconds':time.time()-started})
        record['status']='failed' if process.returncode else 'smoke_passed' if phase=='smoke' else 'completed'
        write_json(folder/'summary.json',record)
        if process.returncode:raise RuntimeError(f'{key} {phase} failed exit {process.returncode}; see {folder}')
    return record


def main() -> None:
    """Run one reserved GPU job."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--kind',choices=['extract','encoder','disease'],required=True);parser.add_argument('--job',required=True);parser.add_argument('--gpu',type=int,required=True);args=parser.parse_args()
    print(json.dumps(execute(args.config,args.kind,json.loads(args.job),args.gpu)))


if __name__=='__main__':main()
