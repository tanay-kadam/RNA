"""Execute all five authorized project tests with durable evidence and bounded stages."""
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
from scripts.run_deadline_tests import write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def checked(command: list[str], log: Path, env: dict[str, str], timeout: float) -> None:
    """Preserve both successful and failed stage output."""
    with log.open('w') as output:
        subprocess.run(command, cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT,
                       check=True, timeout=timeout)


def main() -> None:
    """Run actual datasets after correctness checks, then verify and run the full suite."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); set_seed(cfg['seed'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']; root.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=root / 'orchestration.log')
    env = dict(os.environ)
    env.update({k: str(cfg['execution']['threads']) for k in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']})
    state: dict[str, Any] = {'status': 'running', 'pid': os.getpid(),
                             'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    write_json(root / 'orchestration_status.json', state)
    children, handles = [], []
    try:
        LOG.info('Checking exact algorithms before real-data tasks')
        checked([sys.executable, '-m', 'pytest', 'tests/test_deadline_projects.py', '-q',
                 '--junitxml=' + str(root / 'focused_tests.xml')], root / 'focused_tests.log', env,
                cfg['execution']['check_timeout_seconds'])
        checked([sys.executable, 'scripts/run_deadline_tests.py', '--config', args.config, '--task', 'initialize'],
                root / 'initialize_console.log', env, cfg['execution']['check_timeout_seconds'])
        for task in cfg['execution']['tasks']:
            output = (root / (task + '_console.log')).open('w'); handles.append(output)
            child = subprocess.Popen([sys.executable, 'scripts/run_deadline_tests.py', '--config', args.config,
                                      '--task', task], cwd=ROOT, env=env, stdout=output,
                                     stderr=subprocess.STDOUT, start_new_session=True)
            children.append((task, child)); LOG.info('Started %s PID=%s', task, child.pid)
        deadline = time.monotonic() + cfg['execution']['task_timeout_seconds']
        while any(child.poll() is None for _, child in children):
            if time.monotonic() > deadline:
                for _, child in children:
                    if child.poll() is None:
                        child.terminate()
                raise TimeoutError('configured task runtime bound reached')
            time.sleep(5)
        state['task_exit_codes'] = {task: child.returncode for task, child in children}
        if any(state['task_exit_codes'].values()):
            raise RuntimeError('project task failed: ' + str(state['task_exit_codes']))
        LOG.info('Verifying all outputs and fitted policy checkpoints')
        checked([sys.executable, 'scripts/verify_deadline_tests.py', '--config', args.config],
                root / 'verify_console.log', env, cfg['execution']['check_timeout_seconds'])
        LOG.info('Running complete repository tests')
        checked([sys.executable, '-m', 'pytest', 'tests/', '-q', '--junitxml=' + str(root / 'full_tests.xml')],
                root / 'full_tests.log', env, cfg['execution']['check_timeout_seconds'])
        state['status'] = 'complete'
    except Exception as error:
        state.update(status='failed', error=repr(error)); LOG.exception('Deadline project workflow failed')
        raise
    finally:
        for handle in handles:
            handle.close()
        state['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        write_json(root / 'orchestration_status.json', state)


if __name__ == '__main__':
    main()
