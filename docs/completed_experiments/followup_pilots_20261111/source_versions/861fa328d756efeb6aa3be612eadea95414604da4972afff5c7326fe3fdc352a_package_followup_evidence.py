"""Package compact experiment receipts without copying raw data or model weights."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.prepare_followup_pilots import hash_file, write_json
from src.utils import get_logger, set_seed

LOG = get_logger(__name__)


def main() -> None:
    """Preserve small reports, source versions and hashes for remote large artifacts."""
    cfg = yaml.safe_load((ROOT / 'configs/rna_followup_pilots_20261111.yaml').read_text())
    set_seed(cfg['seed'])
    run = ROOT / cfg['results_dir'] / cfg['run_name']
    summary = json.loads((run / 'summary.json').read_text())
    log = (run / 'pytest_full.log').read_text()
    if 'failed' in log.lower() or 'error' in log.lower() or '[100%]' not in log:
        raise ValueError('full test log does not indicate success')
    summary['software_checks'] = {'full_suite_passed': True, 'log': 'pytest_full.log', 'log_tail': log.splitlines()[-5:]}
    summary['checkpoint_replays'] = sum(len(r.get('checkpoint_replays', [])) for r in summary['tasks'].values())
    summary['maximum_checkpoint_replay_error'] = max(c['maximum_error'] for r in summary['tasks'].values() for c in r.get('checkpoint_replays', []))
    summary['classical_fits'] = sum(len(json.loads(path.read_text())) for path in run.glob('*/seed_11/classical_summary.json'))
    write_json(run / 'summary.json', summary)
    verification = json.loads((run / 'verification.json').read_text())
    verification.update({k: summary[k] for k in ['software_checks', 'checkpoint_replays', 'maximum_checkpoint_replay_error', 'classical_fits']})
    write_json(run / 'verification.json', verification)
    sources = run / 'source_versions'
    sources.mkdir(exist_ok=True)
    paths = [ROOT / 'configs/rna_followup_pilots_20261111.yaml', ROOT / 'configs/rna_followup_data_audit_20261111.yaml',
             ROOT / 'src/models/followup_pilots.py', ROOT / 'tests/test_followup_pilots.py',
             ROOT / 'docs/followup_pilots_plan_20261111.md']
    paths.extend(ROOT.glob('scripts/*followup*.py'))
    for path in paths:
        shutil.copyfile(path, sources / (hash_file(path) + '_' + path.name))
    write_json(run / 'remote_artifact_manifest.json', {str(p.relative_to(run)): {'bytes': p.stat().st_size, 'sha256': hash_file(p)}
        for p in run.rglob('*') if p.is_file() and p.suffix in {'.npz', '.pt', '.pkl'} and 'source_versions' not in p.parts})
    included = [p for p in run.rglob('*') if p.is_file() and p.suffix in {'.json', '.log', '.yaml', '.md', '.py'}
                and p.name != 'rows.json' and p.name != 'evidence_manifest.json']
    manifest = {str(p.relative_to(run)): {'bytes': p.stat().st_size, 'sha256': hash_file(p)} for p in included}
    write_json(run / 'evidence_manifest.json', manifest)
    destination = run.parent.parent / 'followup_pilots_evidence_20261111.zip'
    with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in included + [run / 'evidence_manifest.json']:
            archive.write(path, path.relative_to(run))
    print(json.dumps({'archive': str(destination.relative_to(ROOT)), 'sha256': hash_file(destination),
                      'files': len(included) + 1, 'verification': verification, 'pytest_tail': log.splitlines()[-12:]}, indent=2))


if __name__ == '__main__':
    main()
