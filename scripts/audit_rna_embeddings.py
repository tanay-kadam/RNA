"""Trace saved encoder features to training inputs and fresh RNA-FM forwards."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any

import numpy as np
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.rna_encoder import RNAFMEncoder
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def digest(path: Path) -> str:
    """Hash large artifacts without loading them into memory."""
    value = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def audit(cfg: dict[str, Any]) -> dict[str, Any]:
    """Verify coverage, saved provenance, feature alignment and sampled forwards."""
    folder = ROOT / cfg['features_dir']
    coverage = json.loads((folder / 'feature_coverage.json').read_text())
    assert coverage['rna_fm_used'] is True
    assert digest(ROOT / cfg['checkpoint']) == coverage['checkpoint_sha256']
    assert digest(folder / 'rna_features.npy') == coverage['rna_features_sha256']
    matrix = np.load(folder / 'rna_features.npy')
    mask = np.load(folder / 'rna_has_sequence.npy').astype(bool)
    assert np.isfinite(matrix).all()
    assert int(mask.sum()) == coverage['encoded']
    assert np.all(matrix[~mask] == 0)
    assert np.all(np.linalg.norm(matrix[mask], axis=1) > 0)
    data = dict(np.load(ROOT / cfg['covered_inputs']))
    original = data['original_ids'][:len(data['rna_features'])]
    assert np.array_equal(np.sort(original), np.flatnonzero(mask))
    np.testing.assert_array_equal(data['rna_features'], matrix[original])
    cold = ROOT / cfg['cold_run']
    plan = json.loads((cold / 'plan.json').read_text())
    path = ROOT / cfg['covered_inputs']
    assert digest(path) == plan['files_sha256'][cfg['covered_inputs']]
    training_checks = []
    for partition in cfg['partitions']:
        part = cold / 'partitions' / str(partition)
        inp = part / 'inputs.npz'
        assert digest(inp) == plan['files_sha256'][str(inp.relative_to(ROOT))]
        p = dict(np.load(part / 'protocol.npz'))
        warm = p['warm_nodes']
        raw = data['rna_features']
        mean, std = raw[warm].mean(0), raw[warm].std(0)
        std[std < 1e-6] = 1
        expected = (raw - mean) / std
        actual = np.load(inp)['x'][:, :raw.shape[1]]
        delta = float(np.abs(expected - actual).max())
        assert delta < 1e-6
        training_checks.append({'partition': partition, 'embedding_columns': raw.shape[1],
                                'max_abs_difference': delta, 'input_sha256_verified': True})
    LOG.info('Historical RNA-FM matrix, coverage mask and training inputs verified')

    comparison = ROOT / cfg['comparison_run']
    cplan = json.loads((comparison / 'plan.json').read_text())
    sequences_path = ROOT / cfg['extraction_run'] / 'sequences.json'
    sequences_hash = digest(sequences_path)
    sequences = json.loads(sequences_path.read_text())
    np.testing.assert_array_equal([s['node'] for s in sequences], original)
    extraction_checks = []
    for encoder, count in cfg['encoders'].items():
        cp = cplan['pretrained_checkpoints'][encoder]
        assert digest(ROOT / cp['path']) == cp['sha256']
        ids = []
        for shard in range(count):
            base = ROOT / cfg['embeddings_dir'] / encoder / f'shard{shard}'
            receipt = json.loads((base / 'complete.json').read_text())
            assert receipt['status'] == 'completed'
            assert receipt['identity']['sequence_sha256'] == sequences_hash
            row_path = base / 'row_ids.npy'
            assert digest(row_path) == cplan['files_sha256'][str(row_path.relative_to(ROOT))]
            row_ids = np.load(row_path)
            ids.extend(row_ids.tolist())
            for treatment in cfg['treatments']:
                path = base / f'{treatment}.npy'
                observed_hash = digest(path)
                assert observed_hash == receipt['sha256'][path.name]
                assert observed_hash == cplan['files_sha256'][str(path.relative_to(ROOT))]
                arr = np.load(path, mmap_mode='r')
                assert len(arr) == len(row_ids) == receipt['rows']
                assert np.isfinite(arr).all()
                assert np.all(np.linalg.norm(arr, axis=1) > 0)
                extraction_checks.append({'encoder': encoder, 'shard': shard, 'treatment': treatment,
                    'shape': list(arr.shape), 'sha256_verified': True, 'finite_nonzero_rows': True})
        assert sorted(ids) == list(range(len(original)))
    LOG.info('All three encoder extraction matrices and checkpoints match saved manifests')

    with (ROOT / cfg['node_table']).open() as handle:
        nodes = list(csv.DictReader(handle, delimiter='\t'))
    lookup = {nodes[int(old)]['node_id']: i for i, old in enumerate(original)}
    selected = [lookup[value] for value in cfg['sample_ids']]
    pool = np.setdiff1d(np.arange(len(original)), selected)
    selected.extend(np.random.default_rng(cfg['seed']).choice(pool, cfg['additional_samples'], replace=False).tolist())
    resolved = json.loads((folder / 'resolved_sequences.json').read_text())
    verify = cfg['verification']
    encoder = RNAFMEncoder(max_len=verify['max_length'], batch_size=1, device=verify['device'],
                           checkpoint=ROOT / cfg['checkpoint'], cache_dir=None)
    checks = []
    for i in selected:
        old = int(original[i])
        seq = resolved[str(old)]['sequence']
        identifier = nodes[old]['node_id']
        fresh = encoder.encode([identifier], [seq])[0]
        assert not encoder._load_failed and bool(encoder.encoded_mask[0])
        saved = data['rna_features'][i]
        delta = float(np.abs(fresh - saved).max())
        cosine = float(np.dot(fresh, saved) / (np.linalg.norm(fresh) * np.linalg.norm(saved)))
        assert delta <= verify['absolute_tolerance'] and cosine >= verify['minimum_cosine']
        checks.append({'id': identifier, 'name': nodes[old]['name'], 'sequence_length': len(seq),
            'encoded_length': min(len(seq), verify['max_length']), 'source': resolved[str(old)]['source'],
            'sequence_sha256': hashlib.sha256(seq.encode()).hexdigest(),
            'max_abs_difference': delta, 'cosine_similarity': cosine, 'passed': True})
        LOG.info('Fresh uncached RNA-FM match %s max_abs=%g cosine=%.9f', identifier, delta, cosine)
    return {'status': 'passed', 'claim': 'Genuine pretrained RNA-FM features in the covered training cohort',
        'checkpoint_sha256': coverage['checkpoint_sha256'], 'full_matrix_shape': list(matrix.shape),
        'covered_matrix_shape': list(data['rna_features'].shape), 'unencoded_zero_rows': int((~mask).sum()),
        'unencoded_rows_excluded_from_covered_cohort': True, 'training_input_checks': training_checks,
        'extraction_checks': extraction_checks, 'fresh_forward_checks': checks,
        'limitations': ['Fresh forwards sample RNA-FM rows; alternative encoders checked by artifacts and provenance only.',
                       'Real encoder output does not validate the biological identity assigned to its input sequence.',
                       'Historical features truncate sequences to 1022 nucleotides.']}


def main() -> None:
    """Write a versioned audit without modifying embedding or training artifacts."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    cfg_path = ROOT / args.config
    cfg = yaml.safe_load(cfg_path.read_text())
    set_seed(cfg['seed'])
    torch.set_num_threads(cfg['verification']['threads'])
    out = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    out.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=out / 'audit.log')
    shutil.copyfile(cfg_path, out / 'resolved_config.yaml')
    summary = audit(cfg)
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (out / 'links_report.txt').write_text('Genuine encoder audit; biological transcript identity is a separate check.\n')
    inputs = {str(p.relative_to(ROOT)): digest(p) for p in [cfg_path, Path(__file__)]}
    outputs = {p.name: digest(p) for p in out.iterdir() if p.is_file() and p.name not in ['manifest.json', 'audit.log']}
    (out / 'manifest.json').write_text(json.dumps({'inputs_sha256': inputs, 'outputs_sha256': outputs}, indent=2) + '\n')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
