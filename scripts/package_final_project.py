"""Package the reviewed course deliverables and a compact source snapshot."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def digest(path: Path) -> str:
    """Fingerprint the bytes included in the submission."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package(config_path: Path) -> dict[str, Any]:
    """Create a whitelist-only ZIP and verify every member after writing it."""
    cfg = yaml.safe_load(config_path.read_text(encoding='utf-8')); set_seed(cfg['seed'])
    out = ROOT / cfg['output_dir']; run = ROOT / 'results/runs' / cfg['run_name']
    setup_logging('INFO', log_file=run / 'package.log')
    archive = out / 'RNA_Course_Project_Submission.zip'
    required = ['final_report.pdf', 'presentation.pptx', 'demo.html',
                'START_HERE.md', 'cold_results.csv', 'grouped_results.csv', 'sensitivity_results.csv', 'arm_training_results.csv']
    members = {name: out / name for name in required}
    for prefix in ['src', 'scripts', 'tests', 'configs']:
        for path in (ROOT / prefix).rglob('*'):
            if path.is_file() and path.suffix in {'.py', '.yaml', '.yml', '.mjs', '.ps1', '.html'}:
                members['code/' + path.relative_to(ROOT).as_posix()] = path
    for name in ['AGENTS.md', 'README.md', '.gitignore', 'pyproject.toml', 'requirements.txt', 'requirements-final-cpu.txt']:
        members['code/' + name] = ROOT / name
    for path in (ROOT / 'docs').glob('*.md'):
        members['code/' + path.relative_to(ROOT).as_posix()] = path
    for name in ['main.tex', 'course_project.tex', 'generated_results.tex', 'arm_training_results.tex', 'neurips_2024.sty', 'style_source.json']:
        members['code/paper/' + name] = ROOT / 'paper' / name
    for path in (ROOT / 'paper/figures/final_project').glob('*.pdf'):
        members['code/' + path.relative_to(ROOT).as_posix()] = path
    for directory in ['rna_pairing', 'rna_cold_training', 'one_week_tests_20261110', 'final_project_20261114', 'arm_training_20261114']:
        for path in (ROOT / 'docs/completed_experiments' / directory).rglob('*'):
            if path.is_file() and path.suffix in {'.json', '.csv', '.xml', '.log', '.txt', '.yaml'}:
                members['code/' + path.relative_to(ROOT).as_posix()] = path
    curves = ROOT / cfg['evidence_dir'] / 'curves.npz'
    members['code/' + curves.relative_to(ROOT).as_posix()] = curves
    scores = ROOT / cfg['arm_training_evidence'] / 'predictions.npz'
    members['code/' + scores.relative_to(ROOT).as_posix()] = scores
    fitted_source = ROOT / cfg['arm_training_evidence'] / 'source_snapshot/run_arm_training.py'
    members['code/' + fitted_source.relative_to(ROOT).as_posix()] = fitted_source
    for path in (ROOT / cfg['arm_training_evidence'] / 'trials').glob('*/validation.npz'):
        members['code/' + path.relative_to(ROOT).as_posix()] = path
    forbidden = ['data/raw/', 'data/processed/', 'data/embeddings/', '.ssh/', '.venv/', '.method_env/', 'third_party/']
    for name, path in members.items():
        if not path.is_file():
            raise FileNotFoundError(path)
        if any(part in name for part in forbidden) or path.suffix in {'.pt', '.ckpt', '.pem', '.key'}:
            raise ValueError('forbidden submission artifact: ' + name)
    original = json.loads((ROOT / cfg['source_inventory']).read_text())
    for relative, expected in original['files'].items():
        actual = hashlib.sha256((ROOT / relative).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
        if actual != expected:
            raise ValueError('packaged model/test source differs from passed checkout: ' + relative)
    hashes = {name: digest(path) for name, path in sorted(members.items())}
    try:
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True)
        base_commit = commit.stdout.strip() if commit.returncode == 0 else None
    except OSError:
        base_commit = None
    manifest = {'created_utc': datetime.now(timezone.utc).isoformat(),
        'repository': cfg['repository'], 'base_commit': base_commit,
        'snapshot': 'working source snapshot; no commit, Git push or LMS upload implied',
        'files_sha256': hashes, 'model_and_test_sources_verified': len(original['files']),
        'raw_data_embeddings_checkpoints_credentials_included': False}
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zipped:
        for name, path in sorted(members.items()):
            zipped.write(path, name)
        zipped.writestr('MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        for name, expected in hashes.items():
            if hashlib.sha256(zipped.read(name)).hexdigest() != expected:
                raise ValueError('archive verification failed: ' + name)
    receipt = {'status': 'complete', 'archive': str(archive.relative_to(ROOT)),
        'sha256': digest(archive), 'bytes': archive.stat().st_size,
        'payload_files': len(hashes), 'verified_payload_hashes': len(hashes),
        'model_and_test_sources_verified': len(original['files']),
        'contains_raw_data_or_credentials': False}
    (out / 'submission_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    (run / 'package_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    LOG.info('Packaged and verified %s source/deliverable files', len(hashes))
    return receipt


def main() -> None:
    """Create the final submission archive from YAML-defined locations."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', default='configs/final_submission.yaml')
    args = parser.parse_args(); print(json.dumps(package(ROOT / args.config)))


if __name__ == '__main__':
    main()
