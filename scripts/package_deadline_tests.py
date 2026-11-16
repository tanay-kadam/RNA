"""Export bounded verification evidence without raw sequences or fitted model weights."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_deadline_tests import TASKS, digest, write_json
from src.utils import set_seed


def main() -> None:
    """Package only an explicitly verified and fully tested run."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); set_seed(cfg['seed'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']
    if json.loads((root / 'orchestration_status.json').read_text())['status'] != 'complete':
        raise ValueError('complete verified workflow required')
    selected = []
    for name in ['summary.json', 'verification.json', 'source_manifest.json', 'input_manifest.json',
                 'resolved_config.yaml', 'links_report.txt', 'orchestration_status.json', 'focused_tests.xml',
                 'full_tests.xml', 'focused_tests.log', 'full_tests.log', 'orchestration.log',
                 'verification.log', 'verify_console.log', 'final_tests.xml', 'final_tests.log',
                 'final_status.json', 'final_test_inventory.json', 'controls_focused_tests.xml',
                 'controls_focused_tests.log']:
        path = root / name
        if path.exists():
            selected.append(path)
    for task in TASKS:
        selected += [p for p in (root / task).rglob('*') if p.is_file() and
                     (p.name in {'summary.json', 'status.json', 'results.json', 'selection.json',
                                 'selection_lock.json', 'trials.json', 'predictions.npz'} or
                      p.name.endswith('_selection.json') or p.name.endswith('_selection_lock.json'))]
    if (root / 'controls').exists():
        selected += [p for p in (root / 'controls').rglob('*') if p.is_file() and p.suffix in {'.json', '.log', '.xml'}]
    files = {str(p.relative_to(root)): {'sha256': digest(p), 'bytes': p.stat().st_size} for p in selected}
    write_json(root / 'evidence_manifest.json', {'files': files,
        'scope': 'summaries, choices, tests and predictions; no raw sequences/count matrices, OOF arrays or fitted model weights'})
    archive = ROOT / cfg['results_dir'] / (cfg['run_name'] + '_evidence.zip')
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as handle:
        for path in selected + [root / 'evidence_manifest.json']:
            handle.write(path, str(path.relative_to(root)))
    receipt = {'archive': str(archive.relative_to(ROOT)), 'sha256': digest(archive),
               'bytes': archive.stat().st_size, 'files': len(selected) + 1}
    write_json(root / 'archive_receipt.json', receipt)
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
