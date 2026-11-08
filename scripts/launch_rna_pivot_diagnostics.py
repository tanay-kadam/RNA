"""Detach a single bounded diagnostic job and preserve its launch record."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.utils import set_seed


def main() -> None:
    """Launch only after the CUDA smoke and refuse duplicate output directories."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args()
    cfg=yaml.safe_load((ROOT/args.config).read_text());set_seed(cfg['seed'])
    run=ROOT/cfg['paths']['results_dir']
    if (run/'gpu').exists() or (run/'launch.json').exists():raise RuntimeError('existing GPU run or launch retained; refusing duplicate')
    if json.loads((run/'smoke'/'summary.json').read_text())['status']!='completed':raise RuntimeError('smoke incomplete')
    command=[sys.executable,'-u','scripts/run_rna_pivot_diagnostics.py','--config',args.config]
    with (run/'gpu_console.log').open('w') as log:
        process=subprocess.Popen(command,cwd=ROOT,env={**os.environ,'CUDA_VISIBLE_DEVICES':str(cfg['training']['gpu'])},stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    record={'pid':process.pid,'command':command,'gpu':cfg['training']['gpu'],'status':'launched'}
    (run/'launch.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record))


if __name__=='__main__':main()
