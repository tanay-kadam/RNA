"""Run correctness tests and all five GPU pilots with durable independent logs."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def checked(command: list[str], path: Path, env: dict[str, str]) -> None:
    """Run a stage while preserving its complete output on failure."""
    with path.open('w') as handle:
        subprocess.run(command, cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT, check=True)


def main() -> None:
    """Execute the frozen workflow, retaining all failed stage receipts."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); set_seed(cfg['seed'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']; root.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=root / 'orchestration.log')
    env = dict(os.environ); env.update({k: str(cfg['training']['threads']) for k in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']})
    state: dict[str, Any] = {'status': 'running', 'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'pid': os.getpid()}
    (root / 'orchestration_status.json').write_text(json.dumps(state, indent=2))
    try:
        LOG.info('Running focused correctness tests')
        checked([sys.executable, '-m', 'pytest', 'tests/test_method_tests.py', '-q', '--junitxml=' + str(root / 'focused_tests.xml')], root / 'focused_tests.log', env)
        if not (root / 'prepared.json').exists():
            LOG.info('Preparing cohorts and all assignments')
            checked([sys.executable, 'scripts/run_method_tests.py', '--config', args.config, '--stage', 'prepare'], root / 'prepare_console.log', env)
        children, handles = [], []
        for task, gpu in cfg['execution']['gpu_by_task'].items():
            if (root / task / 'selection.json').exists(): continue
            child_env = {**env, 'CUDA_VISIBLE_DEVICES': str(gpu)}
            output = (root / (task + '_console.log')).open('w'); handles.append(output)
            child = subprocess.Popen([sys.executable, 'scripts/run_method_tests.py', '--config', args.config, '--stage', 'fit', '--task', task],
                cwd=ROOT, env=child_env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
            children.append((task, child)); LOG.info('Started %s PID=%d GPU=%s', task, child.pid, gpu)
        statuses = {task: process.wait() for task, process in children}
        for handle in handles: handle.close()
        state['fit_exit_codes'] = statuses
        if any(statuses.values()): raise RuntimeError('one or more fit tasks failed: ' + str(statuses))
        LOG.info('All validation decisions locked; scoring selected models')
        checked([sys.executable, 'scripts/run_method_tests.py', '--config', args.config, '--stage', 'evaluate'], root / 'evaluate_console.log', env)
        LOG.info('Replaying checkpoints and metrics')
        checked([sys.executable, 'scripts/verify_method_tests.py', '--config', args.config], root / 'verify_console.log', env)
        LOG.info('Running complete repository suite')
        checked([sys.executable, '-m', 'pytest', 'tests/', '-q', '--junitxml=' + str(root / 'full_tests.xml')], root / 'full_tests.log', env)
        state['status'] = 'complete'
    except Exception as error:
        state.update({'status': 'failed', 'error': repr(error)}); LOG.exception('Method workflow failed')
        raise
    finally:
        state['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        (root / 'orchestration_status.json').write_text(json.dumps(state, indent=2))


if __name__ == '__main__': main()
