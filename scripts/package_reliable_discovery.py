"""Package verified pilot evidence without copying raw tables or feature matrices."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import zipfile
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def package(cfg: dict[str, Any]) -> dict[str, Any]:
    """Export source-code snapshots, predictions, simulator receipts and audit results."""
    root = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    setup_logging('INFO', log_file=root / 'package.log')
    summary = json.loads((root / 'summary.json').read_text())
    verification = json.loads((root / 'report/verification.json').read_text())
    controller = json.loads((root / 'controller_status.json').read_text())
    if summary['status'] != 'completed' or verification['status'] != 'passed' or controller['status'] != 'completed':
        raise ValueError('only verified completed studies can be packaged')
    files = [p for p in (root / 'report').iterdir() if p.is_file()]
    files += [root / name for name in ['summary.json', 'prepared.json', 'plan.json',
              'input_manifest.json', 'execution_manifest.json', 'controller_status.json',
              'resolved_config.yaml', 'final_tests.xml', 'preflight_tests.xml', 'links_report.txt']]
    for trial in (root / 'trials').glob('*/*'):
        files.extend(p for p in trial.iterdir() if p.is_file() and p.suffix in {'.json', '.npz', '.yaml'})
    for sim in (root / 'simulations').glob('*/*'):
        files.extend(p for p in sim.iterdir() if p.is_file())
    files.extend((root / 'partitions').glob('*/publication_split.json'))
    code = json.loads((root / 'execution_manifest.json').read_text())['files_sha256']
    extra = ['scripts/verify_reliable_discovery.py', 'scripts/package_reliable_discovery.py',
             'tests/test_reliable_discovery_execution.py']
    code_paths = [ROOT / p for p in list(code) + extra]
    archive_path = ROOT / cfg['paths']['results_dir'] / (cfg['run_name'] + '_evidence.zip')
    if archive_path.exists():
        raise RuntimeError('evidence package already exists; preserve it')
    input_hashes = {str(p.relative_to(ROOT)): digest(p) for p in sorted(set(files + code_paths))}
    full_manifest = {'files_sha256': input_hashes,
                     'excluded_large_inputs': ['raw NPInter tables', 'RNA feature matrices',
                                               'source ledger', 'checkpoints retained on SSH'],
                     'full_run': str(root), 'source_code_snapshot': 'source/'}
    write_json(root / 'package_manifest.json', full_manifest)
    with zipfile.ZipFile(archive_path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(files)):
            archive.write(path, 'run/' + str(path.relative_to(root)))
        for path in sorted(set(code_paths)):
            archive.write(path, 'source/' + str(path.relative_to(ROOT)))
        archive.write(root / 'package_manifest.json', 'package_manifest.json')
    result = {'status': 'packaged', 'archive': str(archive_path.relative_to(ROOT)),
              'sha256': digest(archive_path), 'bytes': archive_path.stat().st_size,
              'manifest': str((root / 'package_manifest.json').relative_to(ROOT))}
    write_json(root / 'package_receipt.json', result)
    LOG.info('Packaged %d files: %s', len(input_hashes), archive_path)
    return result


def main() -> None:
    """Package the completed configured suite."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    print(json.dumps(package(cfg)))


if __name__ == '__main__':
    main()
