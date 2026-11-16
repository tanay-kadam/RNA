"""Replay completed checkpoints, recompute metrics, and apply frozen pilot gates."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.prepare_followup_pilots import hash_file, write_json
from scripts.run_followup_pilots import assay_metrics, make_model, selection_score
from src.models.followup_pilots import correct_bin_distributions, parse_bin_counts
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def require_close(actual: Any, expected: Any, location: str) -> None:
    """Fail verification if recorded numeric results cannot be reproduced."""
    if isinstance(expected, dict):
        for key, value in expected.items():
            require_close(actual[key], value, location + '/' + key)
    else:
        np.testing.assert_allclose(actual, expected, atol=3e-6, rtol=3e-5, err_msg=location)


def verify_task(cfg: dict[str, Any], run: Path, task: str) -> dict[str, Any]:
    """Check disjoint inputs, source labels, all saved metrics, and selected models."""
    base = run / task
    audit = json.loads((base / 'summary.json').read_text())
    arrays = dict(np.load(base / 'inputs.npz'))
    splits = dict(np.load(base / 'splits.npz'))
    rows = json.loads((base / 'rows.json').read_text())
    train_groups = set(arrays['groups'][splits['train']])
    all_indices = np.concatenate(list(splits.values()))
    assert len(set(all_indices.tolist())) == len(all_indices)
    for phase in ['test', 'validation']:
        assert train_groups.isdisjoint(arrays['groups'][splits[phase]])
        assert set(arrays['groups'][splits['validation']]).isdisjoint(arrays['groups'][splits['test']])
    sequences = [r['sequence'] for r in rows]
    train_sequences = {sequences[i] for i in splits['train']}
    for phase, ix in splits.items():
        if phase != 'train':
            assert train_sequences.isdisjoint(sequences[i] for i in ix)
    raw = ROOT / cfg['raw_dir']
    if task.startswith('splicing'):
        kind = task.rsplit('_', 1)[1]
        observed = parse_bin_counts(pd.read_csv(raw / f'{kind}_counts.tab', sep='\t', header=None), cfg['splicing']['bins'], cfg['splicing'][f'{kind}_primers'])
        for j, row in enumerate(rows):
            np.testing.assert_array_equal(observed.reindex(row['ids'], fill_value=0).sum(axis=0), arrays['counts'][j])
        cell_percentages = pd.read_excel(raw / f'{kind}_sorted.xlsx', index_col='bin')['percentcells'].to_numpy(float)
        _, correction = correct_bin_distributions(observed.to_numpy(), cell_percentages)
        require_close(correction, arrays['correction'], task + '/correction')
        corrected = arrays['counts'] * correction
        require_close(corrected / corrected.sum(axis=1, keepdims=True), arrays['truth'], task + '/labels')
    elif task == 'decay':
        p = cfg['decay']['pseudocount']
        spikes = np.asarray(cfg['decay']['spikein_reads'])
        labels = np.log((arrays['counts'] + p) / (arrays['dna'][:, None] + p)) - np.log(spikes / spikes[0])
        require_close(labels, arrays['truth'], task + '/labels')
    else:
        source = pd.read_csv(raw / 'frameshift.csv').set_index('Unnamed: 0')
        for j, row in enumerate(rows):
            selected = source.loc[row['ids']]
            assert set(selected.fsevent) == {row['parent']}
            require_close(float(np.log1p(selected.gfpm_wt).mean()), arrays['truth'][j], task + '/label')
    by_model: dict[str, list[dict[str, Any]]] = {}
    prediction_files, fit_count, replays, source_checks = 0, 0, [], 0
    for seed in cfg['training']['seeds']:
        folder = base / f'seed_{seed}'
        assert json.loads((folder / 'status.json').read_text())['status'] == 'complete'
        manifest = json.loads((folder / 'manifest.json').read_text())
        for name, digest in manifest['files'].items():
            assert hash_file(ROOT / name) == digest, name
            source_checks += 1
        preprocess = np.load(folder / 'preprocessing.npz')
        np.testing.assert_allclose(preprocess['mean'], arrays['features'][splits['train']].mean(axis=0, dtype=np.float64), atol=1e-10)
        x = ((arrays['features'] - preprocess['mean']) / preprocess['scale']).astype(np.float32)
        reference = arrays.get('reference')
        if task.startswith('splicing'):
            reference = ((reference - preprocess['reference_mean']) / preprocess['reference_scale']).astype(np.float32)
        elif reference is not None:
            reference = ((reference - preprocess['mean']) / preprocess['scale']).astype(np.float32)
        summary = json.loads((folder / 'summary.json').read_text())
        fits = json.loads((folder / 'fits.json').read_text())
        fit_count += len(fits)
        for mode, record in summary.items():
            prediction = dict(np.load(folder / f'{mode}_predictions.npz'))
            p = prediction['prediction']
            r = prediction['reference_prediction'] if prediction['reference_prediction'].size else None
            assert np.isfinite(p).all()
            actual = {phase: assay_metrics(task, arrays, p, r, ix, audit) for phase, ix in splits.items()}
            require_close(actual, record['metrics'], f'{task}/{seed}/{mode}')
            by_model.setdefault(mode, []).append(actual)
            prediction_files += 1
            checkpoint = torch.load(folder / f'{mode}.pt', map_location='cpu', weights_only=False)
            model = make_model(task, arrays, audit, checkpoint['hidden'], mode)
            model.load_state_dict(checkpoint['state_dict'])
            model.eval()
            ix = np.unique(np.linspace(0, len(p) - 1, 64, dtype=int))
            with torch.no_grad():
                if task.startswith('splicing'):
                    replay = model(torch.from_numpy(x[ix]), torch.from_numpy(reference[ix])).numpy()
                elif task == 'decay':
                    replay = model(torch.from_numpy(x[ix]), torch.from_numpy(arrays['times'])).numpy()
                else:
                    replay = model(torch.from_numpy(x[ix])).numpy()
                    reference_replay = model(torch.from_numpy(reference[ix])).numpy()
                    np.testing.assert_allclose(reference_replay, r[ix], atol=3e-5, rtol=3e-5)
            error = float(np.max(np.abs(replay - p[ix])))
            np.testing.assert_allclose(replay, p[ix], atol=3e-5, rtol=3e-5)
            replays.append({'seed': seed, 'mode': mode, 'rows': len(ix), 'maximum_error': error})
        if (folder / 'classical_summary.json').exists():
            classical = json.loads((folder / 'classical_summary.json').read_text())
            for mode, record in classical.items():
                prediction = dict(np.load(folder / f'{mode}_predictions.npz'))
                r = prediction['reference_prediction'] if prediction['reference_prediction'].size else None
                actual = {phase: assay_metrics(task, arrays, prediction['prediction'], r, ix, audit) for phase, ix in splits.items()}
                require_close(actual, record['metrics'], f'{task}/{mode}')
                by_model[mode] = [actual]
                prediction_files += 1
    means = {mode: {phase: {key: float(np.mean([r[phase][key] for r in records])) for key in records[0][phase]} for phase in splits} for mode, records in by_model.items()}
    candidate = 'transport' if task.startswith('splicing') else ('phase' if task == 'decay' else 'register')
    control = min([m for m in means if m != candidate], key=lambda m: selection_score(task, means[m]['validation']))
    primary = 'wasserstein' if task.startswith('splicing') else ('t8_mae' if task == 'decay' else 'contrast_mae')
    gain = 1 - means[candidate]['validation'][primary] / means[control]['validation'][primary]
    policy = cfg['splicing' if task.startswith('splicing') else task]
    threshold = policy['relative_distribution_gain' if task.startswith('splicing') else 'relative_error_gain']
    passed = gain >= threshold
    if task.startswith('splicing'):
        passed &= means[candidate]['validation']['tail_mae'] < means[control]['validation']['tail_mae']
    if task == 'frameshift':
        passed &= means[candidate]['validation']['direction_accuracy'] > means[control]['validation']['direction_accuracy']
        passed &= means[candidate]['validation']['absolute_mae'] <= means[control]['validation']['absolute_mae']
    if task == 'decay':
        passed &= all(means[candidate]['validation'][f't{t}_mae'] <= means[control]['validation'][f't{t}_mae'] for t in cfg['decay']['train_times'])
    result = {'status': 'pilot_pass_requires_stronger_controls' if passed else 'validation_gate_failed',
              'candidate': candidate, 'validation_selected_control': control, 'relative_validation_gain': gain,
              'required_gain': threshold, 'mean_seed_metrics': means, 'prediction_files_verified': prediction_files,
              'neural_fits': fit_count, 'checkpoint_replays': replays, 'source_hash_checks': source_checks,
              'eligible_cohort': audit}
    write_json(base / 'verified_results.json', result)
    return result


def main() -> None:
    """Produce verified aggregate results without modifying frozen model decisions."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_followup_pilots_20261111.yaml')
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    torch.set_num_threads(cfg['training']['threads'])
    run = ROOT / cfg['results_dir'] / cfg['run_name']
    setup_logging('INFO', run / 'verification.log')
    receipts = []
    for path in run.glob('source_receipts*.json'):
        for row in json.loads(path.read_text()):
            if row['downloaded']:
                assert hash_file(ROOT / row['path']) == row['sha256'], row['name'] if 'name' in row else row['path']
                receipts.append(row['path'])
    results = {}
    for task in ['splicing_ir', 'splicing_five', 'decay', 'frameshift']:
        results[task] = verify_task(cfg, run, task)
        LOG.info('%s %s gain=%.3f', task, results[task]['status'], results[task]['relative_validation_gain'])
    for task in ['adar', 'nanopore']:
        if (run / task / 'summary.json').exists():
            results[task] = json.loads((run / task / 'summary.json').read_text())
    summary = {'status': 'completed_pilots_with_bounded_data_audits', 'tasks': results,
               'neural_fits': sum(r.get('neural_fits', 0) for r in results.values()),
               'prediction_files_verified': sum(r.get('prediction_files_verified', 0) for r in results.values()),
               'download_hashes_verified': len(receipts)}
    write_json(run / 'summary.json', summary)
    write_json(run / 'verification.json', {k: v for k, v in summary.items() if k != 'tasks'})
    print(json.dumps({task: {k: r[k] for k in ['status', 'relative_validation_gain'] if k in r} for task, r in results.items()}, indent=2))


if __name__ == '__main__':
    main()
