"""Package small method-test evidence without sequences, embeddings or checkpoints."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_method_tests import TASKS, digest, write_json
from src.utils import get_logger, set_seed

LOG = get_logger(__name__)


def main() -> None:
    """Create an explicitly bounded evidence archive for a completed run."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); set_seed(cfg['seed'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']
    if not (root / 'verification.json').exists(): raise ValueError('verification required before packaging')
    selected = []
    for name in ['summary.json', 'verification.json', 'prepared.json', 'selection_lock.json', 'source_manifest.json',
                 'resolved_config.yaml', 'links_report.txt', 'orchestration_status.json', 'focused_tests.xml',
                 'full_tests.xml', 'focused_tests.log', 'full_tests.log', 'orchestration.log', 'verify.log']:
        path = root / name
        if path.exists(): selected.append(path)
    for task in TASKS:
        for name in ['coverage.json', 'summary.json', 'diagnostics.json', 'selection.json', 'status.json', 'trials.json',
                     'predictions.npz', 'fit.log', 'links_report.txt']:
            path = root / task / name
            if path.exists(): selected.append(path)
    manifest = {str(p.relative_to(root)): {'sha256': digest(p), 'bytes': p.stat().st_size} for p in selected}
    write_json(root / 'evidence_manifest.json', {'files': manifest,
        'scope': 'small summaries and score arrays only; no raw sequences, prepared features, embeddings or model weights'})
    archive = ROOT / cfg['results_dir'] / (cfg['run_name'] + '_evidence.zip')
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as handle:
        for path in selected + [root / 'evidence_manifest.json']:
            handle.write(path, str(path.relative_to(root)))
    receipt = {'archive': str(archive.relative_to(ROOT)), 'sha256': digest(archive), 'bytes': archive.stat().st_size,
               'files': len(selected) + 1}
    write_json(root / 'archive_receipt.json', receipt)
    print(json.dumps(receipt))


if __name__ == '__main__': main()
