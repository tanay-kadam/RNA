"""Replay exact outputs, assay reconstructions, frozen choices and fitted policies."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import pickle
import sys
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_deadline_tests import (TASKS, bin_metric, delta_hash, digest, group_folds,
                                        load_bank, write_json)
from src.models.deadline_projects import (MutationIndex, enumerate_partition, group_metrics,
    histogram_kl, local_mutation_delta, merge_histograms, motif_seed_score, mutate_sequence,
    reconstruct_merged, segment_costs, valid_edit)
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def assert_metrics(expected: dict[str, Any], actual: dict[str, Any], tolerance: float = 1e-9) -> int:
    """Recursively recompute numerical receipts without accepting missing keys."""
    count = 0
    if expected.keys() != actual.keys():
        raise ValueError('metric keys differ')
    for key in expected:
        if isinstance(expected[key], dict):
            count += assert_metrics(expected[key], actual[key], tolerance)
        else:
            if not np.isclose(expected[key], actual[key], rtol=0, atol=tolerance):
                raise ValueError(f'metric mismatch for {key}: {expected[key]} vs {actual[key]}')
            count += 1
    return count


def verify_edit(root: Path, bank: dict[str, Any], motifs: Any) -> dict[str, Any]:
    """Check constraints against full independent scans and actual original bank fragments."""
    records = json.loads((root / 'edit/cases.json').read_text()); checked = 0; exact = 0
    for record in records:
        original = bank['sequences'][record['node']][record['fragment_start']:record['fragment_start'] + len(record['original'])]
        if original != record['original']:
            raise ValueError('edit source fragment differs from bank')
        for mode in ['exact', 'coverage', 'preserve', 'adjacent', 'exhaustive']:
            if mode not in record:
                continue
            outcome = record[mode]
            if outcome['feasible']:
                if not valid_edit(original, outcome['sequence'], record['editable'], record['banned'], motifs):
                    raise ValueError('invalid saved edit output')
                if outcome['cost'] != sum(a != b for a, b in zip(original, outcome['sequence'])):
                    raise ValueError('saved edit cost mismatch')
                checked += 1
        if 'exhaustive' in record:
            exact += 1
            if (record['exact']['feasible'], record['exact']['cost']) != (record['exhaustive']['feasible'], record['exhaustive']['cost']):
                raise ValueError('saved exact-reference mismatch')
    return {'real_fragments': len(records), 'feasible_output_checks': checked, 'independent_exact_reference_checks': exact}


def verify_ambiguity(cfg: dict[str, Any], root: Path, bank: dict[str, Any]) -> dict[str, Any]:
    """Verify every rank bound by per-target crossing enumeration, independently of global cells."""
    arrays = dict(np.load(root / 'ambiguity/predictions.npz')); policy = cfg['ambiguity']
    checked = 0; scores_checked = 0
    for row, query in enumerate(arrays['queries']):
        arms = sorted(set(bank['arms'][query])); scores = arrays['scores'][row]
        expected = np.array([[motif_seed_score(a, bank['sequences'][t][:policy['prefix_length']], policy['weights'])
                              for a in arms] for t in arrays['targets']])
        np.testing.assert_array_equal(scores, expected); scores_checked += scores.size
        for span, key in [(policy['mixture_range'], 'maximum_rank'), ([0., 1.], 'full_maximum_rank')]:
            for i in range(len(scores)):
                intercept = scores[:, 1] - scores[i, 1]
                slope = scores[:, 0] - scores[:, 1] - scores[i, 0] + scores[i, 1]
                points = [float(span[0]), float(span[1])]
                for j in range(len(scores)):
                    if slope[j] != 0:
                        cross = -intercept[j] / slope[j]
                        if span[0] < cross < span[1]:
                            points.append(float(cross))
                points = sorted(set(points)); points += [(a + b) / 2 for a, b in zip(points[:-1], points[1:])]
                worst = max(int(np.sum(intercept + p * slope >= -1e-8)) for p in points)
                if worst != arrays[key][row, i]:
                    raise ValueError('shared-arm certificate differs from per-target crossing check')
                checked += 1
    return {'sequence_score_checks': scores_checked, 'independent_rank_checks': checked}


def verify_bins(cfg: dict[str, Any], root: Path) -> dict[str, Any]:
    """Reconstruct only from merged masses, refit training templates and rescore all arrays."""
    predictions = dict(np.load(root / 'bins/predictions.npz'))
    summary = json.loads((root / 'bins/summary.json').read_text()); checks = 0; optima = 0; arrays_checked = 0
    for task in cfg['bins']['tasks']:
        source = ROOT / cfg['inputs']['assays'] / task
        arrays, splits = dict(np.load(source / 'inputs.npz')), dict(np.load(source / 'splits.npz'))
        counts = arrays['counts'].astype(np.float64); raw = counts / counts.sum(1, keepdims=True)
        template, edges, costs = segment_costs(raw[splits['train']], arrays['groups'][splits['train']], cfg['bins']['smoothing'])
        np.testing.assert_allclose(template, predictions[task + '_template'], rtol=0, atol=1e-12)
        for k in cfg['bins']['budgets']:
            entry = summary['tasks'][task]['budgets'][str(k)]; selection = entry['selection']
            val_metrics = selection['validation']
            expected_control = min([m for m in val_metrics if m != 'minimax'], key=lambda m: val_metrics[m]['raw_kl']['worst'])
            if selection['control'] != expected_control:
                raise ValueError('bin control not chosen by validation')
            if k == cfg['bins']['primary_budget']:
                ref = enumerate_partition(edges, costs, raw.shape[1], k, 'minimax')
                if not np.isclose(ref['objective'], selection['minimax_solver']['objective'], rtol=0, atol=1e-7):
                    raise ValueError('bin exact optimum mismatch')
                optima += 1
            for phase, modes in entry['results'].items():
                ix = splits[phase]
                for mode, expected in modes.items():
                    cuts = selection['partitions'][mode]
                    restored = reconstruct_merged(merge_histograms(raw[ix], cuts), template, cuts)
                    np.testing.assert_allclose(restored, predictions[f'{task}_k{k}_{phase}_{mode}'], rtol=0, atol=1e-12)
                    actual = bin_metric(raw[ix], restored, arrays['truth'][ix], arrays['correction'], arrays['groups'][ix])
                    checks += assert_metrics(expected, actual); arrays_checked += 1
    return {'reconstructed_prediction_arrays': arrays_checked, 'metric_values': checks, 'independent_partition_optima': optima}


def verify_incremental(cfg: dict[str, Any], root: Path, bank: dict[str, Any], motifs: Any) -> dict[str, Any]:
    """Reconstruct every synthetic variant from real source coordinates and rescan independently."""
    recipes = json.loads((root / 'incremental/recipes.json').read_text()); values = []; cached = {}
    for recipe in recipes:
        node = recipe['node']
        if node not in cached:
            original = bank['sequences'][node][:cfg['incremental']['prefix_length']]
            cached[node] = (original, MutationIndex(original, motifs))
        original, indexed = cached[node]
        changes = {int(p): b for p, b in recipe['changes'].items()}
        edited = mutate_sequence(original, changes)
        after = motifs.windows(edited)
        expected = (indexed.matches - after, after - indexed.matches)
        if indexed.delta(edited, changes) != expected or local_mutation_delta(original, edited, changes, motifs) != expected:
            raise ValueError('independent variant delta mismatch')
        values.append(expected)
    summary = json.loads((root / 'incremental/summary.json').read_text())
    if delta_hash(values) != summary['delta_sha256']:
        raise ValueError('variant output hash mismatch')
    return {'independent_full_variant_scans': len(values), 'hash_verified': True}


def verify_decay(cfg: dict[str, Any], root: Path) -> dict[str, Any]:
    """Replay selected and disclosed fitted policies using exactly their allowed observations."""
    policy = cfg['decay']; source = ROOT / cfg['inputs']['assays'] / 'decay'
    arrays, splits = dict(np.load(source / 'inputs.npz')), dict(np.load(source / 'splits.npz'))
    saved = dict(np.load(root / 'decay/predictions.npz')); summary = json.loads((root / 'decay/summary.json').read_text())
    lock = json.loads((root / 'decay/selection_lock.json').read_text())
    if lock['test_outcomes_scored']:
        raise ValueError('selections were not locked before scoring')
    times = arrays['times'].tolist(); y0 = arrays['truth'][:, times.index(policy['initial_time'])].astype(np.float64)
    truth = arrays['truth'][:, times.index(policy['outcome_time'])].astype(np.float64)
    features = np.c_[arrays['features'], y0]
    action_features = [np.c_[features, arrays['truth'][:, times.index(t)] - y0] for t in policy['action_times']]
    models_checked, metric_checks, arrays_checked, oof_groups = 0, 0, 0, 0
    for entry in summary['seeds']:
        seed = entry['seed']; folder = root / 'decay' / f'seed_{seed}'
        with (folder / 'models.pkl').open('rb') as handle:
            checkpoint = pickle.load(handle)
        if checkpoint['selection'] != entry['selection']:
            raise ValueError('serialized choice differs from published selection')
        selection = entry['selection']; val_metrics = selection['validation']
        candidate = min([m for m in val_metrics if m.startswith('hgb_')], key=lambda m: val_metrics[m]['mean'])
        control = min([m for m in val_metrics if not m.startswith('hgb_')], key=lambda m: val_metrics[m]['mean'])
        if (candidate, control) != (selection['candidate'], selection['control']):
            raise ValueError('decay model not selected by validation')
        oof = dict(np.load(folder / 'oof.npz')); train = splits['train']
        np.testing.assert_array_equal(train, oof['train_indices'])
        np.testing.assert_allclose(oof['errors'], np.abs(truth[train, None] - y0[train, None] - oof['predictions']), rtol=0, atol=1e-12)
        for fold, (fit, heldout) in enumerate(group_folds(arrays['groups'][train], policy['folds'], seed)):
            np.testing.assert_array_equal(np.flatnonzero(oof['fold_index'] == fold), heldout)
            if set(arrays['groups'][train[fit]]) & set(arrays['groups'][train[heldout]]):
                raise ValueError('OOF group leakage')
            oof_groups += 1
        for phase in ['validation', 'test']:
            ix = splits[phase]
            matrix = np.stack([y0[ix] + m.predict(action_features[a][ix]) for a, m in enumerate(checkpoint['downstream'])], axis=1)
            np.testing.assert_allclose(matrix, saved[f'{seed}_{phase}_action_predictions'], rtol=0, atol=1e-10)
            models_checked += len(checkpoint['downstream']); choices = {}
            for mode, model in checkpoint['policies'].items():
                loss = (np.stack([m.predict(features[ix]) for m in model], axis=1)
                        if isinstance(model, list) else model.predict(features[ix]))
                choices[mode] = loss.argmin(1); models_checked += len(model) if isinstance(model, list) else 1
            for action, t in enumerate(policy['action_times']):
                choices[f'fixed_{t}'] = np.full(len(ix), action, dtype=int)
            choices['random'] = np.random.default_rng(seed + (phase == 'test')).integers(len(policy['action_times']), size=len(ix))
            choices['oracle'] = np.abs(matrix - truth[ix, None]).argmin(1)
            for mode, choice in choices.items():
                prediction = matrix[np.arange(len(ix)), choice]
                np.testing.assert_array_equal(choice, saved[f'{seed}_{phase}_{mode}_action'])
                np.testing.assert_allclose(prediction, saved[f'{seed}_{phase}_{mode}_prediction'], rtol=0, atol=1e-10)
                metric_checks += assert_metrics(entry['results'][phase][mode], group_metrics(np.abs(truth[ix] - prediction), arrays['groups'][ix]))
                arrays_checked += 1
    return {'checkpoint_component_replays': models_checked, 'prediction_action_array_pairs': arrays_checked,
            'metric_values': metric_checks, 'oof_group_fold_checks': oof_groups}


def main() -> None:
    """Verify all task receipts before emitting a completed aggregate."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); set_seed(cfg['seed'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']; setup_logging('INFO', log_file=root / 'verification.log')
    hashes = 0
    for name in ['source_manifest.json', 'input_manifest.json']:
        for path, expected in json.loads((root / name).read_text()).items():
            if digest(ROOT / path) != expected:
                raise ValueError(f'changed frozen file {path}')
            hashes += 1
    bank, motifs = load_bank(cfg)
    verification = {'frozen_hashes': hashes}
    for task, function in [('edit', lambda: verify_edit(root, bank, motifs)),
                           ('ambiguity', lambda: verify_ambiguity(cfg, root, bank)),
                           ('bins', lambda: verify_bins(cfg, root)),
                           ('incremental', lambda: verify_incremental(cfg, root, bank, motifs)),
                           ('decay', lambda: verify_decay(cfg, root))]:
        if json.loads((root / task / 'status.json').read_text())['status'] != 'complete':
            raise ValueError('task not complete')
        verification[task] = function(); LOG.info('Verified %s: %s', task, verification[task])
    verification['status'] = 'complete'; write_json(root / 'verification.json', verification)
    write_json(root / 'summary.json', {'status': 'complete', 'verification': verification,
        'tasks': {t: json.loads((root / t / 'summary.json').read_text()) for t in TASKS},
        'interpretation': 'correctness and usefulness do not establish literature-first novelty or biological intervention success'})


if __name__ == '__main__':
    main()
