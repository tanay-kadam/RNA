"""Start independent assay workers with persistent logs on the research server."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.prepare_followup_pilots import write_json
from src.utils import get_logger, set_seed

LOG = get_logger(__name__)


def main() -> None:
    """Launch only configured tasks and leave their output in the run directory."""
    cfg = yaml.safe_load((ROOT / 'configs/rna_followup_pilots_20261111.yaml').read_text())
    set_seed(cfg['seed'])
    out = ROOT / cfg['results_dir'] / cfg['run_name']
    env = os.environ.copy()
    subprocess.run([sys.executable, 'scripts/prepare_followup_pilots.py', '--task', 'frameshift'], cwd=ROOT, env=env, check=True)
    processes = []
    for task, gpu in cfg['training']['task_gpus'].items():
        worker_env = dict(env, CUDA_VISIBLE_DEVICES=str(gpu))
        with (out / f'{task}_worker.log').open('w') as handle:
            process = subprocess.Popen([sys.executable, 'scripts/run_followup_pilots.py', '--task', task],
                                       cwd=ROOT, env=worker_env, stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
        processes.append({'task': task, 'pid': process.pid, 'gpu': gpu})
        LOG.info('launched %s pid=%s gpu=%s', task, process.pid, gpu)
    write_json(out / 'launched.json', processes)
    print(processes)


if __name__ == '__main__':
    main()
