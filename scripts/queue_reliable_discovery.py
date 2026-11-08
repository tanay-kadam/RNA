"""Detached multi-GPU controller with fixed execution hashes and exit receipts."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def controller(cfg: dict[str, Any], path: Path) -> dict[str, Any]:
    """Wait for GPU processes, recording failures before any claim report is generated."""
    out = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    setup_logging('INFO', log_file=out / 'controller.log')
    prepared = json.loads((out / 'prepared.json').read_text())
    if not prepared['all_gates_passed'] or prepared['config_sha256'] != digest(path):
        raise ValueError('unprepared or changed study')
    files = [str(path.relative_to(ROOT)), cfg['design_file'], 'scripts/queue_reliable_discovery.py',
             'scripts/run_reliable_discovery.py', 'scripts/report_reliable_discovery.py',
             'scripts/prepare_reliable_discovery.py', 'src/graph/reliable_discovery.py',
             'src/models/reliable_discovery.py', 'tests/test_reliable_discovery.py']
    manifest = {'files_sha256': {p: digest(ROOT / p) for p in files},
                'created_at_utc': datetime.now(timezone.utc).isoformat(),
                'preparation_manifest_sha256': digest(out / 'input_manifest.json'),
                'pretraining_amendments': 'Before full fits: explicit fully observed reference, cost/positive-count-normalized discovery area, candidate-score updates after paid identity queries. Data/config unchanged; original preparation hashes retained.'}
    if (out / 'execution_manifest.json').exists():
        raise RuntimeError('existing controller manifest retained; no duplicate launch')
    write_json(out / 'execution_manifest.json', manifest)
    processes = []
    for partition, gpu in zip(cfg['data']['partition_seeds'], cfg['training']['gpus']):
        command = [sys.executable, '-u', 'scripts/run_reliable_discovery.py', '--config',
                   str(path.relative_to(ROOT)), '--partition', str(partition)]
        log = (out / f'gpu{gpu}_partition{partition}.log').open('w')
        env = {**os.environ, 'CUDA_VISIBLE_DEVICES': str(gpu), 'OMP_NUM_THREADS': str(cfg['training']['threads'])}
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        processes.append((partition, gpu, process, log, command))
        LOG.info('Launched partition %d gpu=%d pid=%d', partition, gpu, process.pid)
    write_json(out / 'controller_status.json', {'status': 'running', 'pid': os.getpid(),
               'jobs': [{'partition': p, 'gpu': g, 'pid': proc.pid, 'command': cmd}
                        for p, g, proc, _, cmd in processes]})
    results = []
    for partition, gpu, process, log, command in processes:
        code = process.wait()
        log.close()
        results.append({'partition': partition, 'gpu': gpu, 'exit_code': code, 'command': command})
    report_command = [sys.executable, 'scripts/report_reliable_discovery.py', '--config', str(path.relative_to(ROOT))]
    with (out / 'report_console.log').open('w') as log:
        report_code = subprocess.call(report_command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    result = {'status': 'completed' if report_code == 0 and all(r['exit_code'] == 0 for r in results) else 'failed',
              'jobs': results, 'report_exit_code': report_code}
    write_json(out / 'controller_status.json', result)
    return result


def main() -> None:
    """Launch the complete controller detached from SSH or run its foreground body."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    parser.add_argument('--foreground', action='store_true')
    args = parser.parse_args()
    path = ROOT / args.config
    cfg = yaml.safe_load(path.read_text())
    set_seed(cfg['seed'])
    out = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    if args.foreground:
        print(json.dumps(controller(cfg, path)))
    else:
        if (out / 'controller_status.json').exists() or (out / 'execution_manifest.json').exists():
            raise RuntimeError('controller already launched')
        with (out / 'launcher.log').open('w') as log:
            process = subprocess.Popen([sys.executable, '-u', str(Path(__file__)), '--config',
                       args.config, '--foreground'], cwd=ROOT, stdin=subprocess.DEVNULL,
                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        (out / 'controller.pid').write_text(str(process.pid) + '\n')
        print(json.dumps({'status': 'launched', 'pid': process.pid, 'run': cfg['run_name']}))


if __name__ == '__main__':
    main()
