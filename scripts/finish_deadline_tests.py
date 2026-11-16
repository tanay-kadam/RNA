"""Run stronger controls, final exact-checkout tests and the evidence export."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_deadline_tests import digest, write_json
from src.utils import set_seed


def main() -> None:
    """Preserve primary results while checking the full final source inventory."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); set_seed(cfg['seed'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']
    state: dict[str, Any] = {'status': 'running', 'pid': os.getpid()}
    write_json(root / 'final_status.json', state)
    try:
        commands = [([sys.executable, '-m', 'pytest', 'tests/test_deadline_controls.py', '-q',
                      '--junitxml=' + str(root / 'controls_focused_tests.xml')], 'controls_focused_tests.log'),
                    ([sys.executable, 'scripts/check_deadline_controls.py', '--config', args.config], 'controls_console.log'),
                    ([sys.executable, '-m', 'pytest', 'tests/', '-q', '--junitxml=' + str(root / 'final_tests.xml')], 'final_tests.log')]
        for command, name in commands:
            with (root / name).open('w') as output:
                subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT, check=True, timeout=600)
        inventory = {str(p.relative_to(ROOT)): {'sha256': digest(p),
                     'normalized_sha256': hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()}
                     for p in (ROOT / 'tests').glob('test_*.py')}
        write_json(root / 'final_test_inventory.json', inventory)
        state['status'] = 'complete'; write_json(root / 'final_status.json', state)
        with (root / 'package_console.log').open('w') as output:
            subprocess.run([sys.executable, 'scripts/package_deadline_tests.py', '--config', cfg['primary_config']],
                           cwd=ROOT, stdout=output, stderr=subprocess.STDOUT, check=True, timeout=600)
    except Exception as error:
        state.update(status='failed', error=repr(error)); write_json(root / 'final_status.json', state)
        raise


if __name__ == '__main__':
    main()
