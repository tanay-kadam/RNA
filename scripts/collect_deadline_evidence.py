"""Verify a downloaded experiment archive and its local score-consistency receipts."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_deadline_tests import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def suite_receipt(path: Path) -> dict[str, int]:
    """Read complete JUnit counts, including failures, errors and skips."""
    suites = list(ET.parse(path).getroot().iter('testsuite'))
    return {k: sum(int(s.attrib.get(k, 0)) for s in suites) for k in ['tests', 'failures', 'errors', 'skipped']}


def score_checks(folder: Path) -> dict[str, int]:
    """Independently check mixture ranks and saved action-to-prediction correspondence."""
    cfg = yaml.safe_load((folder / 'resolved_config.yaml').read_text())
    ambiguity = dict(np.load(folder / 'ambiguity/predictions.npz')); rank_checks = 0
    for row, scores in enumerate(ambiguity['scores']):
        for span, key in [(cfg['ambiguity']['mixture_range'], 'maximum_rank'), ([0., 1.], 'full_maximum_rank')]:
            for i in range(len(scores)):
                offset = scores[:, 1] - scores[i, 1]
                slope = scores[:, 0] - scores[:, 1] - scores[i, 0] + scores[i, 1]
                points = [float(span[0]), float(span[1])]
                active = np.flatnonzero(slope)
                crosses = -offset[active] / slope[active]
                points += crosses[(crosses > span[0]) & (crosses < span[1])].tolist()
                points = sorted(set(points)); points += [(a + b) / 2 for a, b in zip(points[:-1], points[1:])]
                maximum = int((offset[None] + np.array(points)[:, None] * slope[None] >= -1e-8).sum(1).max())
                if maximum != ambiguity[key][row, i]:
                    raise ValueError('local independent rank mismatch')
                rank_checks += 1
    decay = dict(np.load(folder / 'decay/predictions.npz')); prediction_checks = 0
    for name, prediction in decay.items():
        if not name.endswith('_prediction'):
            continue
        prefix = name[:-len('_prediction')]; seed, phase = prefix.split('_')[:2]
        actions = decay[prefix + '_action']; matrix = decay[f'{seed}_{phase}_action_predictions']
        np.testing.assert_allclose(matrix[np.arange(len(actions)), actions], prediction, rtol=0, atol=1e-10)
        prediction_checks += 1
    bins = dict(np.load(folder / 'bins/predictions.npz')); distributions = 0
    for name, probability in bins.items():
        if name.endswith('_template'):
            continue
        if (probability < 0).any() or not np.isfinite(probability).all():
            raise ValueError('invalid reconstructed probability')
        np.testing.assert_allclose(probability.sum(1), 1, rtol=0, atol=1e-10)
        distributions += 1
    return {'independent_mixture_rank_checks': rank_checks,
            'decay_action_prediction_array_pairs': prediction_checks, 'normalized_bin_prediction_arrays': distributions}


def main() -> None:
    """Extract only a hash-verified archive inside the explicitly configured workspace path."""
    parser = argparse.ArgumentParser(); parser.add_argument('--archive', required=True)
    parser.add_argument('--receipt', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); setup_logging('INFO')
    archive = (ROOT / args.archive).resolve(); output = (ROOT / args.output).resolve()
    if not output.is_relative_to(ROOT):
        raise ValueError('evidence output must remain inside repository')
    receipt = json.loads((ROOT / args.receipt).read_text())
    if digest(archive) != receipt['sha256'] or archive.stat().st_size != receipt['bytes']:
        raise ValueError('downloaded archive does not match remote receipt')
    with zipfile.ZipFile(archive) as handle:
        set_seed(yaml.safe_load(handle.read('resolved_config.yaml'))['seed'])
        for name in handle.namelist():
            if not (output / name).resolve().is_relative_to(output):
                raise ValueError('unsafe evidence entry')
        manifest = json.loads(handle.read('evidence_manifest.json'))['files']
        for name, expected in manifest.items():
            value = handle.read(name)
            if len(value) != expected['bytes'] or hashlib.sha256(value).hexdigest() != expected['sha256']:
                raise ValueError('evidence payload hash mismatch')
        output.mkdir(parents=True, exist_ok=True); handle.extractall(output)
    sources = {}
    for path in [output / 'source_manifest.json', output / 'controls/source_manifest.json']:
        for name, expected in json.loads(path.read_text()).items():
            if digest(ROOT / name) != expected:
                raise ValueError('local source differs from fitted source: ' + name)
            sources[name] = 'exact_bytes'
    inventory = json.loads((output / 'final_test_inventory.json').read_text())
    local = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
             for p in (ROOT / 'tests').glob('test_*.py')}
    if set(local) != set(inventory) or any(h != inventory[p]['normalized_sha256'] for p, h in local.items()):
        raise ValueError('final server test inventory differs from current checkout')
    tests = {name: suite_receipt(output / name) for name in ['focused_tests.xml', 'full_tests.xml', 'final_tests.xml']}
    if any(t[k] for t in tests.values() for k in ['failures', 'errors', 'skipped']):
        raise ValueError('test receipt contains failures, errors or skips')
    verification: dict[str, Any] = {'status': 'verified_locally', 'archive': receipt,
        'manifested_payload_hashes': len(manifest), 'source_checks': sources,
        'normalized_test_inventory_files': len(local), 'tests': tests, **score_checks(output),
        'limitation': 'local score consistency and hash verification; full input-based metric and checkpoint replay performed on Seeklab'}
    write_json(output / 'local_verification.json', verification)
    LOG.info('Verified archive, %s payloads, %s test files and local score checks', len(manifest), len(local))
    print(json.dumps({k: v for k, v in verification.items() if k not in ['source_checks', 'limitation']}))


if __name__ == '__main__':
    main()
