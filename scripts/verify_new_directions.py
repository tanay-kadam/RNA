"""Recompute saved experimental results and verify purchased-label path certificates."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tarfile
from typing import Any

import numpy as np
import pandas as pd
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_new_directions import sha256, write_json
from scripts.run_new_function_pilots import scores
from src.models.new_directions import TranslationPredictor, translation_tensors
from src.models.new_function_pilots import FunctionalRegressor
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def require_close(actual: Any, expected: Any, context: str) -> None:
    """Reject mismatched saved metrics with a useful location."""
    if isinstance(expected, dict):
        for key, value in expected.items():
            require_close(actual[key], value, context + '/' + str(key))
    else:
        np.testing.assert_allclose(actual, expected, rtol=2e-5, atol=2e-6, err_msg=context)


def check_splits(splits: dict[str, np.ndarray], size: int) -> None:
    """Reject overlap, duplication and invalid row references."""
    collected = []
    for indexes in splits.values():
        assert len(set(indexes.tolist())) == len(indexes)
        assert np.all((indexes >= 0) & (indexes < size))
        collected.extend(indexes.tolist())
    assert len(collected) == len(set(collected))


def verify_sources(folder: Path, run: Path) -> dict[str, Any]:
    """Match executable sources against current files or preserved historical snapshots."""
    manifest = json.loads((folder / 'manifest.json').read_text())
    sources = {}
    for archive_path in (run / 'source_snapshots').glob('*.tar.gz'):
        with tarfile.open(archive_path) as archive:
            for member in archive.getmembers():
                if member.isfile():
                    payload = archive.extractfile(member).read()
                    sources[hashlib.sha256(payload).hexdigest()] = archive_path.name + ':' + member.name
    recovered = run / 'source_versions'
    recovered.mkdir(exist_ok=True)
    cfg_path = ROOT / 'configs/rna_new_directions_20261110.yaml'
    current = cfg_path.read_text()
    remove = {'paths': {'threshold', 'viability_fraction_of_weaker_endpoint', 'posterior_dimensions', 'prior_precision', 'observation_variance', 'confidence_multiplier'},
              'terminator': {'desired_efficiencies', 'validation_context_count', 'test_context_count'},
              'switch': {'temperature_c', 'flank_5prime', 'flank_3prime', 'reference_sequence', 'reference_constraint', 'ligand_bonus', 'training_datasets', 'validation_datasets', 'test_datasets'}}
    section, lines = '', []
    for line in current.splitlines(keepends=True):
        if line and not line[0].isspace() and ':' in line:
            section = line.split(':')[0]
        key = line.strip().split(':')[0]
        if key.startswith('Janzen_') or key in remove.get(section, set()):
            continue
        lines.append(line)
    variants = [(cfg_path.name, ''.join(lines).encode())]
    plan = ROOT / 'docs/new_directions_tests_plan_20261110.md'
    variants.append((plan.name, plan.read_text().split('\nPre-fit source expansion for paths:')[0].rstrip().encode() + b'\n'))
    for name, payload in variants:
        digest = hashlib.sha256(payload).hexdigest()
        (recovered / (digest + '_' + name)).write_bytes(payload)
        sources[digest] = 'reconstructed-and-hash-matched source_versions/' + digest + '_' + name
    matches, metadata = {}, {}
    for path, digest in manifest['code_sha256'].items():
        current_path = ROOT / path
        location = 'current' if current_path.exists() and sha256(current_path) == digest else sources.get(digest)
        if location is None:
            if path.endswith(('.py',)):
                raise AssertionError(f'executable source not preserved: {folder.name} {path}')
            metadata[path] = digest
        else:
            matches[path] = location
    return {'matched_sources': matches, 'unrecovered_metadata_hashes': metadata}


def main() -> None:
    """Verify every completed fit and produce a compact auditable run summary."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_new_directions_20261110.yaml')
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    run = ROOT / cfg['results_dir'] / cfg['run_name']
    setup_logging('INFO', run / 'verification.log')
    summary: dict[str, Any] = {'fit_count': 0, 'prediction_files_checked': 0, 'source_checks': {}}
    translation = []
    for seed in cfg['training']['seeds']:
        folder = run / f'translation/seed_{seed}'
        record = json.loads((folder / 'summary.json').read_text())
        split = dict(np.load(folder / 'splits.npz'))
        cohort = pd.read_csv(folder / 'cohort.csv.gz')
        check_splits(split, len(cohort))
        for phase in ['validation_layout', 'test_layout']:
            assert not set(cohort.iloc[split['train']]['layout']) & set(cohort.iloc[split[phase]]['layout'])
        for mode, model in record['models'].items():
            prediction = np.load(folder / f'{mode}_predictions.npz')
            require_close(prediction['labels'], cohort['rl'].to_numpy(), 'translation/labels')
            assert np.isfinite(prediction['prediction']).all()
            for phase, indexes in split.items():
                actual = float(np.mean(np.abs(prediction['labels'][indexes] - prediction['prediction'][indexes])))
                require_close(actual, model['metrics'][phase]['mae'], f'translation/{seed}/{mode}/{phase}')
            summary['prediction_files_checked'] += 1
        summary['fit_count'] += record['fit_count']
        summary['source_checks'][str(folder.relative_to(run))] = verify_sources(folder, run)
        translation.append(record)
    summary['translation'] = {'seeds': cfg['training']['seeds'], 'passed': all(row['passed'] for row in translation),
        'mean_metrics': {mode: {phase: float(np.mean([row['models'][mode]['metrics'][phase]['mae'] for row in translation]))
                               for phase in translation[0]['models'][mode]['metrics']} for mode in translation[0]['models']}}
    for task in ['terminator', 'switch']:
        folder = run / task
        record = json.loads((folder / 'summary.json').read_text())
        if record['status'] != 'complete':
            summary[task] = record
            continue
        split = dict(np.load(folder / 'splits.npz'))
        cohort = pd.read_csv(folder / 'cohort.csv')
        groups = cohort['Dataset'].to_numpy(dtype=str) if task == 'switch' else None
        check_splits(split, len(cohort))
        for mode, model in record['models'].items():
            predictions = np.load(folder / f'{mode}_predictions.npz')
            prediction, target = predictions['prediction'], predictions['labels']
            assert np.isfinite(prediction).all()
            for phase, ix in split.items():
                require_close(scores(target[ix], prediction[ix], None if groups is None else groups[ix]),
                              model['metrics'][phase], f'{task}/{mode}/{phase}')
            if 'selected_fits' in model:
                copies = [np.load(folder / f"{mode}_seed_{fit['seed']}_predictions.npz")['prediction'] for fit in model['selected_fits']]
                require_close(np.mean(copies, axis=0), prediction, f'{task}/{mode}/seed-average')
            summary['prediction_files_checked'] += 1
        summary['fit_count'] += len(json.loads((folder / 'fits.json').read_text()))
        summary[task] = record
        summary['source_checks'][task] = verify_sources(folder, run)
    folder = run / 'paths'
    record = json.loads((folder / 'summary.json').read_text())
    trajectories = json.loads((folder / 'trajectories.json').read_text())
    assays = {}
    for row in trajectories:
        if row['assay'] not in assays:
            assays[row['assay']] = pd.read_csv(run / 'paths_audit' / (row['assay'] + '.csv'))
        frame = assays[row['assay']]
        observed = [point['node'] for point in row['trajectory']]
        assert len(observed) == len(set(observed)) == row['queries']
        assert observed[:2] == [row['source'], row['target']]
        for point in row['trajectory']:
            require_close(point['activity'], frame.iloc[point['node']]['activity'], 'path/purchased-label')
        if row['success']:
            assert row['path'][0] == row['source'] and row['path'][-1] == row['target']
            assert set(row['path']) <= set(observed)
            assert all(frame.iloc[node]['activity'] >= row['viability_floor'] for node in row['path'])
            for left, right in zip(row['path'][:-1], row['path'][1:]):
                assert sum(a != b for a, b in zip(frame.iloc[left]['normalized'], frame.iloc[right]['normalized'])) == 1
    for phase, modes in record['metrics'].items():
        for mode, metric in modes.items():
            rows = [row for row in trajectories if row['phase'] == phase and row['mode'] == mode]
            actual = {'cases': len(rows), 'success_rate': float(np.mean([row['success'] for row in rows])),
                'restricted_mean_queries': float(np.mean([row['queries'] if row['success'] else max(cfg['paths']['budgets']) + 1 for row in rows])),
                'success_by_budget': {str(b): float(np.mean([row['success'] and row['queries'] <= b for row in rows])) for b in cfg['paths']['budgets']}}
            require_close(actual, metric, f'paths/{phase}/{mode}')
    summary['paths'] = record
    summary['paths']['verified_trajectories'] = len(trajectories)
    summary['source_checks']['paths'] = verify_sources(folder, run)
    summary['probing'] = json.loads((run / 'probing_audit/summary.json').read_text())
    for task in ['probing_audit', 'paths_audit', 'switch_states']:
        summary['source_checks'][task] = verify_sources(run / task, run)
    torch.set_num_threads(cfg['training']['threads'])
    replay = []
    folder = run / 'translation/seed_11'
    cohort = pd.read_csv(folder / 'cohort.csv.gz')
    ix = np.linspace(0, len(cohort) - 1, 64, dtype=int)
    info = json.loads((folder / 'cohort_summary.json').read_text())
    preprocessing = np.load(folder / 'preprocessing.npz')
    arrays = translation_tensors(cohort.iloc[ix]['sequence'].tolist(), cfg['translation']['test_length_range'][1], info['maximum_aug_events'])
    arrays['features'] = ((arrays['features'] - preprocessing['mean']) / preprocessing['scale']).astype(np.float32)
    tensors = {key: torch.from_numpy(value) for key, value in arrays.items()}
    for mode in ['scan', 'framepool']:
        model = TranslationPredictor(arrays['features'].shape[1], cfg['training']['hidden'], mode)
        model.load_state_dict(torch.load(folder / f'{mode}.pt', map_location='cpu', weights_only=True))
        model.eval()
        with torch.no_grad():
            actual = model(tensors).numpy() * preprocessing['target_std'] + preprocessing['target_mean']
        expected = np.load(folder / f'{mode}_predictions.npz')['prediction'][ix]
        require_close(actual, expected, f'checkpoint-replay/translation/{mode}')
        replay.append({'task': 'translation', 'mode': mode, 'seed': 11, 'rows': len(ix), 'maximum_error': float(np.max(np.abs(actual - expected)))})
    for task, mode in [('terminator', 'boundary'), ('switch', 'switch_coupled')]:
        folder = run / task
        inputs = dict(np.load(folder / 'inputs.npz'))
        target = inputs.pop('labels')
        ix = np.linspace(0, len(target) - 1, min(64, len(target)), dtype=int)
        if task == 'terminator':
            a, c = inputs['upstream'].shape[1], inputs['core'].shape[1]
            dimensions = [a, inputs['features'].shape[1] - a - c, c]
        else:
            dimensions = [inputs['features'].shape[1]]
        model = FunctionalRegressor(dimensions, cfg['training']['hidden'], mode)
        model.load_state_dict(torch.load(folder / f'{mode}_seed_11.pt', map_location='cpu', weights_only=True))
        model.eval()
        with torch.no_grad():
            actual = model({key: torch.from_numpy(value[ix]) for key, value in inputs.items()}).numpy()
        expected = np.load(folder / f'{mode}_seed_11_predictions.npz')['prediction'][ix]
        require_close(actual, expected, f'checkpoint-replay/{task}/{mode}')
        replay.append({'task': task, 'mode': mode, 'seed': 11, 'rows': len(ix), 'maximum_error': float(np.max(np.abs(actual - expected)))})
    summary['checkpoint_replays'] = replay
    log = (run / 'pytest_final.log').read_text()
    if '492 passed' not in log:
        raise AssertionError('final complete test suite has not passed')
    summary['pytest'] = {'passed': 492, 'log_sha256': sha256(run / 'pytest_final.log')}
    summary['status'] = 'complete'
    write_json(run / 'summary.json', summary)
    write_json(run / 'verification.json', {'status': 'passed', 'fits': summary['fit_count'],
        'prediction_files_checked': summary['prediction_files_checked'], 'path_trajectories_checked': len(trajectories),
        'source_checks': summary['source_checks'], 'checkpoint_replays': replay,
        'limitation': 'Same-author artifact verification, not independent scientific replication.'})
    LOG.info('verified fits=%s prediction_files=%s trajectories=%s', summary['fit_count'], summary['prediction_files_checked'], len(trajectories))


if __name__ == '__main__':
    main()
