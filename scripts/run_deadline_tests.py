"""Run five bounded algorithmic and measured-assay project evaluations."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import pickle
import sys
import time
from typing import Any

import numpy as np
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.deadline_projects import (BASES, MotifIndex, MutationIndex, canonical_motifs,
    enumerate_partition, exhaustive_motif_edit, greedy_motif_edit, group_metrics, group_weights,
    histogram_kl, local_mutation_delta, merge_histograms, minimum_motif_edit, mixture_certificates,
    motif_seed_score, mutate_sequence, normalize_rna, optimal_partition, reconstruct_merged,
    segment_costs, valid_edit)
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
TASKS = ['edit', 'ambiguity', 'bins', 'incremental', 'decay']


def digest(path: Path) -> str:
    """Stream SHA256 without loading large assay matrices into memory."""
    value = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            value.update(chunk)
    return value.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Persist finite human-readable evidence."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def ordered_ids(ids: list[int], seed: int) -> list[int]:
    """Select deterministic RNA cohorts without consulting any outcome."""
    return sorted(ids, key=lambda j: hashlib.sha256(f'{seed}:{j}'.encode()).digest())


def load_bank(cfg: dict[str, Any]) -> tuple[dict[str, Any], MotifIndex]:
    """Load existing real sequence order and index all mapped canonical motifs."""
    bank = json.loads((ROOT / cfg['inputs']['sequence_bank']).read_text())
    bank['sequences'] = [normalize_rna(s) for s in bank['sequences']]
    bank['arms'] = [[normalize_rna(a) for a in arms] for arms in bank['arms']]
    return bank, MotifIndex(canonical_motifs(a for arms in bank['arms'] for a in arms))


def run_edit(cfg: dict[str, Any], folder: Path) -> None:
    """Compare exact constrained motif removal with strong restricted/greedy controls."""
    policy = cfg['edit']; started = time.perf_counter()
    bank, index = load_bank(cfg)
    index_seconds = time.perf_counter() - started
    sixes = {j for j, m in enumerate(index.motifs) if len(m) == policy['seed_length']}
    candidates = ordered_ids([j for j, s in enumerate(bank['sequences'])
                              if not bank['arms'][j] and len(s) >= policy['fragment_length']], cfg['seed'])
    records, cases, checks = [], [], []
    for node in candidates:
        sequence = bank['sequences'][node][:cfg['ambiguity']['prefix_length']]
        hits = sorted((p, m) for p, m in index.scan(sequence) if m in sixes)
        if not hits:
            continue
        hit, motif = hits[int(hashlib.sha256(str(node).encode()).hexdigest()[:8], 16) % len(hits)]
        start = max(0, min(hit - policy['fragment_length'] // 2, len(sequence) - policy['fragment_length']))
        original = sequence[start:start + policy['fragment_length']]
        banned = index.motifs[motif]
        occurrences = [p for p in range(len(original) - len(banned) + 1) if original[p:p + len(banned)] == banned]
        editable = sorted({p + z for p in occurrences for z in range(len(banned))
                           if (p + z) % policy['protected_every'] != 0})
        if not editable or len(editable) > policy['maximum_editable']:
            continue
        case = {'node': node, 'fragment_start': start, 'original': original, 'banned': banned, 'editable': editable}
        row: dict[str, Any] = {'node': node, 'fragment_start': start, 'length': len(original),
                               'editable': len(editable), 'original_occurrences': len(occurrences), 'modes': {}}
        for mode in ['exact', 'coverage', 'preserve', 'adjacent']:
            timer = time.perf_counter()
            result = (minimum_motif_edit(original, editable, banned, index) if mode == 'exact' else
                      greedy_motif_edit(original, editable, banned, index, mode))
            result['seconds'] = time.perf_counter() - timer
            if result['feasible'] and not valid_edit(original, result['sequence'], editable, banned, index):
                raise ValueError(f'invalid {mode} solution')
            case[mode] = result
            row['modes'][mode] = {k: v for k, v in result.items() if k != 'sequence'}
        if len(checks) < policy['exhaustive_cases'] and len(editable) <= policy['exhaustive_editable']:
            timer = time.perf_counter()
            result = exhaustive_motif_edit(original, editable, banned, index)
            result['seconds'] = time.perf_counter() - timer
            if (result['feasible'], result['cost']) != (case['exact']['feasible'], case['exact']['cost']):
                raise ValueError('shortest-path optimum differs from complete enumeration')
            case['exhaustive'] = result
            checks.append({'node': node, **{k: v for k, v in result.items() if k != 'sequence'}})
        records.append(row); cases.append(case)
        if len(records) % 20 == 0:
            LOG.info('edit: %s cases, %s independent optima', len(records), len(checks))
        if len(records) >= policy['cases']:
            break
    if not records or len(checks) < min(policy['exhaustive_cases'], len(records)):
        raise ValueError('insufficient real-sequence edit or exhaustive cases')
    modes = {}
    for mode in ['exact', 'coverage', 'preserve', 'adjacent']:
        successful = [r['modes'][mode] for r in records if r['modes'][mode]['feasible']]
        common = [r for r in records if r['modes'][mode]['feasible'] and r['modes']['exact']['feasible']]
        modes[mode] = {'feasible': len(successful), 'mean_cost_on_own_feasible':
                      float(np.mean([r['cost'] for r in successful])) if successful else None,
                      'total_seconds': float(sum(r['modes'][mode]['seconds'] for r in records)),
                      'common_with_exact': len(common),
                      'mean_cost_common': float(np.mean([r['modes'][mode]['cost'] for r in common])) if common else None,
                      'exact_mean_cost_common': float(np.mean([r['modes']['exact']['cost'] for r in common])) if common else None}
    greedy = min(['coverage', 'preserve'], key=lambda m: (-modes[m]['feasible'], modes[m]['mean_cost_on_own_feasible'] or float('inf')))
    control_cost, exact_cost = modes[greedy]['mean_cost_common'], modes[greedy]['exact_mean_cost_common']
    gain = 1 - exact_cost / control_cost if control_cost else 0.
    write_json(folder / 'cases.json', cases)
    write_json(folder / 'results.json', records)
    write_json(folder / 'summary.json', {'status': 'complete', 'cases': len(records), 'modes': modes,
        'exhaustive_checks': checks, 'invalid_outputs': 0, 'index_seconds': index_seconds,
        'motifs': len(index.motifs), 'states': len(index.transition), 'control': greedy,
        'relative_edit_gain_common': gain, 'advantage_screen': gain >= policy['minimum_relative_edit_gain'],
        'functional': True, 'scope': 'substitution-only constrained real RNA fragments; seed motifs, not binding outcomes'})


def run_ambiguity(cfg: dict[str, Any], folder: Path) -> None:
    """Compute exact shared-arm mixture sensitivity using fixed sequence-only scores."""
    policy = cfg['ambiguity']; bank, _ = load_bank(cfg)
    queries = ordered_ids([j for j, a in enumerate(bank['arms']) if len(set(a)) == 2], cfg['seed'])[:policy['precursors']]
    targets = ordered_ids([j for j, s in enumerate(bank['sequences']) if not bank['arms'][j] and
                           len(s) >= policy['minimum_target_length']], cfg['seed'] + 1)[:policy['targets']]
    if not queries or len(targets) < policy['top_k']:
        raise ValueError('insufficient mapped arms or target sequences')
    scores, maximum, independent, full, records = [], [], [], [], []
    grid_checks = 0
    for q in queries:
        arms = sorted(set(bank['arms'][q]))
        value = np.array([[motif_seed_score(arm, bank['sequences'][t][:policy['prefix_length']], policy['weights'])
                           for arm in arms] for t in targets])
        timer = time.perf_counter()
        result = mixture_certificates(value, tuple(policy['mixture_range']), policy['top_k'])
        elapsed = time.perf_counter() - timer
        whole = mixture_certificates(value, (0., 1.), policy['top_k'])
        grid = np.linspace(*policy['mixture_range'], policy['grid_points'])
        grid_values = grid[:, None] * value[:, 0] + (1 - grid[:, None]) * value[:, 1]
        grid_rank = rankdata(-np.round(grid_values, 10), method='max', axis=1)
        if np.any(grid_rank.max(0) > result['maximum_rank']):
            raise ValueError('mixture certificate contradicted by independent grid')
        if np.any(result['independent_guaranteed'] & ~result['guaranteed']):
            raise ValueError('shared-mixture bound weaker than independent sufficient bound')
        grid_checks += len(grid) * len(targets)
        scores.append(value); maximum.append(result['maximum_rank']); independent.append(result['independent_rank_bound'])
        full.append(whole['maximum_rank'])
        records.append({'query': q, 'nonconstant': bool(np.ptp(value, axis=0).max() > 0),
                        'certified': int(result['guaranteed'].sum()),
                        'independent_certified': int(result['independent_guaranteed'].sum()),
                        'full_range_certified': int(whole['guaranteed'].sum()),
                        'crossings': result['crossings'], 'seconds': elapsed})
    active = [r for r in records if r['nonconstant']]
    fraction = sum(r['certified'] > 0 for r in active) / max(1, len(active))
    stronger = sum(r['certified'] > r['independent_certified'] for r in records)
    np.savez_compressed(folder / 'predictions.npz', scores=scores, maximum_rank=maximum,
                        independent_rank_bound=independent, full_maximum_rank=full, queries=queries, targets=targets)
    write_json(folder / 'results.json', records)
    write_json(folder / 'summary.json', {'status': 'complete', 'queries': len(queries), 'targets': len(targets),
        'nonconstant_queries': len(active), 'fraction_nonconstant_with_strict_certificate': fraction,
        'queries_stronger_than_independent': stronger, 'certified_targets': sum(r['certified'] for r in records),
        'independent_certified_targets': sum(r['independent_certified'] for r in records),
        'full_range_certified_targets': sum(r['full_range_certified'] for r in records),
        'grid_rank_checks': grid_checks, 'functional': True,
        'usefulness_screen': fraction >= policy['minimum_queries_with_certificate'] and stronger > 0,
        'scope': 'pessimistic tie-aware ranks of an assumed shared affine mixture; no measured arm proportions or biological accuracy labels'})


def equal_mass_cuts(template: np.ndarray, budget: int) -> list[int]:
    """Choose valid contiguous cuts near equal training mass, without duplicate edges."""
    bins = len(template); cumulative = np.cumsum(template)
    cuts = [0]
    for j in range(1, budget):
        choices = range(cuts[-1] + 1, bins - (budget - j) + 1)
        cuts.append(min(choices, key=lambda b: abs(cumulative[b - 1] - j / budget)))
    return cuts + [bins]


def bin_metric(raw: np.ndarray, reconstruction: np.ndarray, truth: np.ndarray,
               correction: np.ndarray, groups: np.ndarray) -> dict[str, Any]:
    """Evaluate raw information loss and corrected ordinal histogram displacement."""
    corrected = reconstruction * correction
    corrected /= corrected.sum(1, keepdims=True)
    ordinal = np.abs(np.cumsum(corrected - truth, axis=1)[:, :-1]).mean(1)
    return {'raw_kl': group_metrics(histogram_kl(raw, reconstruction), groups),
            'corrected_ordinal_cdf_error': group_metrics(ordinal, groups)}


def run_bins(cfg: dict[str, Any], folder: Path) -> None:
    """Optimize and evaluate contiguous reporter partitions with train-only templates."""
    policy = cfg['bins']; all_results = {}; saved = {}
    for task in policy['tasks']:
        source = ROOT / cfg['inputs']['assays'] / task
        arrays, splits = dict(np.load(source / 'inputs.npz')), dict(np.load(source / 'splits.npz'))
        counts = arrays['counts'].astype(np.float64)
        raw = counts / counts.sum(1, keepdims=True); groups = arrays['groups']; train = splits['train']
        template, edges, costs = segment_costs(raw[train], groups[train], policy['smoothing'])
        budgets = {}
        for k in policy['budgets']:
            timer = time.perf_counter()
            minimax = optimal_partition(edges, costs, raw.shape[1], k, 'minimax', policy['solver_seconds'])
            mean = optimal_partition(edges, costs, raw.shape[1], k, 'mean')
            if not minimax['optimal']:
                raise ValueError('minimax segmentation did not reach optimality')
            if k == policy['primary_budget']:
                enumeration = enumerate_partition(edges, costs, raw.shape[1], k, 'minimax')
                if abs(enumeration['objective'] - minimax['objective']) > 1e-7:
                    raise ValueError('partition MILP disagrees with exhaustive enumeration')
            else:
                enumeration = None
            partitions = {'minimax': minimax['cuts'], 'mean_optimal': mean['cuts'],
                          'equal_width': np.rint(np.linspace(0, raw.shape[1], k + 1)).astype(int).tolist(),
                          'equal_mass': equal_mass_cuts(template, k)}
            validation = {}
            val = splits['validation']
            for mode, cuts in partitions.items():
                p = reconstruct_merged(merge_histograms(raw[val], cuts), template, cuts)
                validation[mode] = bin_metric(raw[val], p, arrays['truth'][val], arrays['correction'], groups[val])
            control = min([m for m in partitions if m != 'minimax'],
                          key=lambda m: validation[m]['raw_kl']['worst'])
            selection = {'candidate': 'minimax', 'control': control, 'criterion': 'validation worst-parent raw KL',
                         'validation': validation, 'partitions': partitions, 'minimax_solver': minimax,
                         'enumeration': enumeration, 'optimization_seconds': time.perf_counter() - timer}
            write_json(folder / f'{task}_k{k}_selection.json', selection)
            budgets[str(k)] = {'selection': selection}
        write_json(folder / f'{task}_selection_lock.json', {'budgets': budgets})
        for k in policy['budgets']:
            entry = budgets[str(k)]; selection = entry['selection']; result = {}
            for phase in ['validation', 'test', 'test_composition']:
                if phase not in splits:
                    continue
                ix = splits[phase]; result[phase] = {}
                for mode, cuts in selection['partitions'].items():
                    merged = merge_histograms(raw[ix], cuts)
                    prediction = reconstruct_merged(merged, template, cuts)
                    result[phase][mode] = bin_metric(raw[ix], prediction, arrays['truth'][ix], arrays['correction'], groups[ix])
                    saved[f'{task}_k{k}_{phase}_{mode}'] = prediction.astype(np.float64)
            gains, noninferior = {}, {}
            for phase in ['validation', 'test']:
                a = result[phase]['minimax']['raw_kl']; b = result[phase][selection['control']]['raw_kl']
                gains[phase] = 1 - a['worst'] / max(b['worst'], 1e-20)
                noninferior[phase] = a['mean'] <= (1 + policy['maximum_mean_relative_loss']) * b['mean']
            entry.update(results=result, relative_worst_group_gain=gains, mean_noninferior=noninferior,
                         advantage_screen=all(g >= policy['minimum_worst_group_relative_gain'] for g in gains.values())
                                          and all(noninferior.values()))
            LOG.info('bins %s K=%s validation worst gain=%.3f test=%.3f', task, k, gains['validation'], gains['test'])
        saved[task + '_template'] = template
        all_results[task] = {'budgets': budgets, 'records': {p: len(ix) for p, ix in splits.items()},
                             'groups': {p: len(np.unique(groups[ix])) for p, ix in splits.items()}}
    np.savez_compressed(folder / 'predictions.npz', **saved)
    write_json(folder / 'summary.json', {'status': 'complete', 'tasks': all_results, 'functional': True,
        'primary_budget': policy['primary_budget'],
        'scope': 'retrospective raw-count merging and fixed historical correction, not a newly calibrated physical assay'})


def delta_hash(values: list[tuple[set[tuple[int, int]], set[tuple[int, int]]]]) -> str:
    """Hash ordered variant deltas independently of Python set iteration order."""
    return hashlib.sha256(json.dumps([[sorted(a), sorted(b)] for a, b in values], separators=(',', ':')).encode()).hexdigest()


def run_incremental(cfg: dict[str, Any], folder: Path) -> None:
    """Check every mutation delta and benchmark against two competent scan controls."""
    policy = cfg['incremental']; started = time.perf_counter(); bank, motifs = load_bank(cfg)
    dictionary_seconds = time.perf_counter() - started
    nodes = ordered_ids([j for j, s in enumerate(bank['sequences']) if len(s) >= policy['minimum_target_length']],
                        cfg['seed'])[:policy['targets']]
    rng = np.random.default_rng(cfg['seed']); workloads = []; recipes = []; index_times = []
    for node in nodes:
        original = bank['sequences'][node][:policy['prefix_length']]
        timer = time.perf_counter(); indexed = MutationIndex(original, motifs)
        index_times.append(time.perf_counter() - timer)
        variants = []
        for j in range(policy['variants_per_target']):
            size = policy['edits_per_variant'][j % len(policy['edits_per_variant'])]
            positions = sorted(rng.choice(len(original), size=size, replace=False).tolist())
            changes = {p: str(rng.choice([b for b in BASES if b != original[p]])) for p in positions}
            edited = mutate_sequence(original, changes)
            variants.append((edited, positions))
            recipes.append({'node': node, 'changes': changes})
        workloads.append((original, indexed, variants))
    timings = {m: [] for m in ['full', 'local', 'indexed']}; reference_hash = None; independent_checks = 0
    for repeat in range(policy['repeats']):
        for mode in ['full', 'local', 'indexed']:
            timer = time.perf_counter(); results = []
            for original, indexed, variants in workloads:
                for edited, changes in variants:
                    if mode == 'full':
                        new = motifs.scan(edited)
                        delta = (indexed.matches - new, new - indexed.matches)
                    elif mode == 'local':
                        delta = local_mutation_delta(original, edited, changes, motifs)
                    else:
                        delta = indexed.delta(edited, changes)
                    results.append(delta)
            timings[mode].append(time.perf_counter() - timer)
            current_hash = delta_hash(results)
            if reference_hash is None:
                reference_hash = current_hash
            if current_hash != reference_hash:
                raise ValueError('variant methods disagree')
        LOG.info('incremental repetition %s: %s', repeat, {m: round(v[-1], 3) for m, v in timings.items()})
    expected = []
    for original, indexed, variants in workloads:
        if indexed.matches != motifs.windows(original):
            raise ValueError('original automaton differs from independent window scan')
        for edited, changes in variants:
            independent = motifs.windows(edited)
            removed, added = indexed.delta(edited, changes)
            if (indexed.matches - removed) | added != independent:
                raise ValueError('indexed reconstruction differs from independent full scan')
            expected.append((removed, added)); independent_checks += 1
    median = {m: float(np.median(v)) for m, v in timings.items()}
    speedup = median['local'] / median['indexed']
    setup = dictionary_seconds + sum(index_times)
    saving_per_variant = (median['local'] - median['indexed']) / max(1, independent_checks)
    write_json(folder / 'recipes.json', recipes)
    write_json(folder / 'summary.json', {'status': 'complete', 'targets': len(nodes), 'variants': independent_checks,
        'mismatches': 0, 'delta_sha256': delta_hash(expected), 'timings': timings, 'median_seconds': median,
        'dictionary_seconds': dictionary_seconds, 'target_index_seconds': sum(index_times),
        'indexed_speedup_over_local': speedup, 'indexed_speedup_over_full': median['full'] / median['indexed'],
        'indexed_vs_local_break_even_variants_including_all_setup': setup / saving_per_variant if saving_per_variant > 0 else None,
        'shallow_index_bytes': sum(sys.getsizeof(i.covered) + sum(sys.getsizeof(s) for s in i.covered) for _, i, _ in workloads),
        'functional': True, 'advantage_screen': speedup >= policy['minimum_speedup_over_local'],
        'scope': 'exact canonical motif substitution deltas; synthetic variant batches of existing real RNA sequences'})


def group_folds(groups: np.ndarray, folds: int, seed: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """Construct outcome-blind OOF cohorts with complete design groups held out."""
    unique = sorted(np.unique(groups).tolist(), key=lambda g: hashlib.sha256(f'{seed}:{g}'.encode()).digest())
    if len(unique) < folds:
        raise ValueError('fewer groups than folds')
    result = []
    for k in range(folds):
        val = np.isin(groups, unique[k::folds])
        result.append((np.flatnonzero(~val), np.flatnonzero(val)))
    return result


def downstream_model(setting: dict[str, Any], policy: dict[str, Any], seed: int) -> Any:
    """Create an equally budgeted action-specific endpoint predictor."""
    if setting['kind'] == 'ridge':
        return make_pipeline(StandardScaler(), Ridge(alpha=setting['alpha']))
    return HistGradientBoostingRegressor(max_iter=policy['downstream_iterations'],
        max_leaf_nodes=setting['leaves'], l2_regularization=policy['downstream_l2'],
        early_stopping=False, random_state=seed)


def fit_weighted(model: Any, x: np.ndarray, y: np.ndarray, weights: np.ndarray) -> Any:
    """Fit sklearn pipelines and regressors with equal total group weight."""
    if hasattr(model, 'named_steps'):
        model.fit(x, y, ridge__sample_weight=weights)
    else:
        model.fit(x, y, sample_weight=weights)
    return model


def bootstrap_gain(candidate: np.ndarray, control: np.ndarray, groups: np.ndarray,
                   replicates: int, seed: int) -> list[float]:
    """Conditionally resample design-group MAE differences, averaging seed errors first."""
    unique = np.unique(groups)
    difference = np.array([np.mean(control[:, groups == g] - candidate[:, groups == g]) for g in unique])
    rng = np.random.default_rng(seed)
    values = difference[rng.integers(len(unique), size=(replicates, len(unique)))].mean(1)
    return np.quantile(values, [.025, .975]).tolist()


def run_decay(cfg: dict[str, Any], folder: Path) -> None:
    """Learn an action-loss policy from group-disjoint OOF errors and lock on validation."""
    policy = cfg['decay']; source = ROOT / cfg['inputs']['assays'] / 'decay'
    arrays, splits = dict(np.load(source / 'inputs.npz')), dict(np.load(source / 'splits.npz'))
    times = arrays['times'].tolist(); initial = times.index(policy['initial_time'])
    endpoint = times.index(policy['outcome_time']); actions = [times.index(t) for t in policy['action_times']]
    y0 = arrays['truth'][:, initial].astype(np.float64); truth = arrays['truth'][:, endpoint].astype(np.float64)
    residual = truth - y0; features = np.c_[arrays['features'], y0]
    action_features = [np.c_[features, arrays['truth'][:, action] - y0] for action in actions]
    train, val, test = [splits[p] for p in ['train', 'validation', 'test']]
    groups = arrays['groups']; weights = group_weights(groups[train])
    if any(set(groups[splits[a]]) & set(groups[splits[b]]) for a, b in [('train', 'validation'), ('train', 'test'), ('validation', 'test')]):
        raise ValueError('decay group leakage')
    settings = ([{'kind': 'ridge', 'alpha': a} for a in policy['ridge_alphas']] +
                [{'kind': 'hgb', 'leaves': leaves} for leaves in policy['downstream_leaves']])
    fit_count = 0; trials = []; saved = {}; seeds = []; replay_checks = 0
    for seed in policy['seeds']:
        set_seed(seed); seed_folder = folder / f'seed_{seed}'; seed_folder.mkdir(exist_ok=True)
        folds = group_folds(groups[train], policy['folds'], seed)
        downstream = []; selected_settings = []; oof_predictions = []; predictions = {}
        for action, x in enumerate(action_features):
            candidates = []
            for setting in settings:
                oof = np.full(len(train), np.nan)
                for inner_train, inner_val in folds:
                    model = downstream_model(setting, policy, seed)
                    fit_weighted(model, x[train[inner_train]], residual[train[inner_train]],
                                 group_weights(groups[train[inner_train]]))
                    oof[inner_val] = model.predict(x[train[inner_val]]); fit_count += 1
                if not np.isfinite(oof).all():
                    raise ValueError('incomplete OOF predictions')
                metric = group_metrics(np.abs(residual[train] - oof), groups[train])
                candidates.append((metric['mean'], setting, oof))
                trials.append({'seed': seed, 'action_time': policy['action_times'][action], 'setting': setting,
                               'oof': metric})
            _, setting, oof = min(candidates, key=lambda r: r[0])
            model = downstream_model(setting, policy, seed)
            fit_weighted(model, x[train], residual[train], weights); fit_count += 1
            downstream.append(model); selected_settings.append(setting); oof_predictions.append(oof)
            for phase in ['validation', 'test']:
                ix = splits[phase]
                predictions.setdefault(phase, []).append(y0[ix] + model.predict(x[ix]))
            LOG.info('decay seed=%s action=%s selected=%s fits=%s', seed, policy['action_times'][action], setting, fit_count)
        oof = np.stack(oof_predictions, axis=1)
        losses = np.abs(residual[train, None] - oof)
        val_predictions = np.stack(predictions['validation'], axis=1)
        # Test outputs are computed by fitted action heads, but their outcomes are not scored before locking.
        test_predictions = np.stack(predictions['test'], axis=1)
        policies: dict[str, Any] = {}; validation = {}; val_choices = {}
        for leaves in policy['policy_leaves']:
            mode = f'hgb_{leaves}'
            models = []
            for action in range(len(actions)):
                model = HistGradientBoostingRegressor(max_iter=policy['policy_iterations'], max_leaf_nodes=leaves,
                    l2_regularization=policy['downstream_l2'], early_stopping=False, random_state=seed)
                fit_weighted(model, features[train], losses[:, action], weights); fit_count += 1
                models.append(model)
            policies[mode] = models
            val_choices[mode] = np.stack([m.predict(features[val]) for m in models], axis=1).argmin(1)
        for depth in policy['tree_depths']:
            mode = f'tree_{depth}'
            model = DecisionTreeRegressor(max_depth=depth, min_samples_leaf=policy['tree_minimum_leaf'], random_state=seed)
            fit_weighted(model, features[train], losses, weights); fit_count += 1
            policies[mode] = model; val_choices[mode] = model.predict(features[val]).argmin(1)
        model = make_pipeline(StandardScaler(), Ridge(alpha=policy['policy_ridge_alpha']))
        fit_weighted(model, features[train], losses, weights); fit_count += 1
        policies['linear'] = model; val_choices['linear'] = model.predict(features[val]).argmin(1)
        for action, timepoint in enumerate(policy['action_times']):
            val_choices[f'fixed_{timepoint}'] = np.full(len(val), action, dtype=int)
        val_choices['random'] = np.random.default_rng(seed).integers(len(actions), size=len(val))
        for mode, choice in val_choices.items():
            validation[mode] = group_metrics(np.abs(truth[val] - val_predictions[np.arange(len(val)), choice]), groups[val])
        candidate = min([m for m in policies if m.startswith('hgb_')], key=lambda m: validation[m]['mean'])
        control = min([m for m in validation if not m.startswith('hgb_')], key=lambda m: validation[m]['mean'])
        selection = {'candidate': candidate, 'control': control, 'validation': validation,
                     'downstream_settings': selected_settings, 'seed': seed,
                     'fit_count_so_far': fit_count, 'criterion': 'mean validation design-group MAE'}
        write_json(seed_folder / 'selection.json', selection)
        checkpoint = {'downstream': downstream, 'policies': policies, 'selection': selection,
                      'features_allowed': 'sequence and time0 only for policy; one chosen early value for endpoint head'}
        with (seed_folder / 'models.pkl').open('wb') as handle:
            pickle.dump(checkpoint, handle)
        with (seed_folder / 'models.pkl').open('rb') as handle:
            restored = pickle.load(handle)
        results = {}; counts = {}
        saved[f'{seed}_test_action_predictions'] = test_predictions
        for phase, ix, matrix in [('validation', val, val_predictions)]:
            choices = {}
            for mode, model in policies.items():
                loss_prediction = (np.stack([m.predict(features[ix]) for m in model], axis=1)
                                   if isinstance(model, list) else model.predict(features[ix]))
                choices[mode] = loss_prediction.argmin(1)
            for action, t in enumerate(policy['action_times']):
                choices[f'fixed_{t}'] = np.full(len(ix), action, dtype=int)
            choices['random'] = np.random.default_rng(seed + (phase == 'test')).integers(len(actions), size=len(ix))
            if phase == 'validation':
                choices['random'] = val_choices['random']
            choices['oracle'] = np.abs(matrix - truth[ix, None]).argmin(1)
            results[phase] = {}; counts[phase] = {}
            for mode, choice in choices.items():
                prediction = matrix[np.arange(len(ix)), choice]
                results[phase][mode] = group_metrics(np.abs(truth[ix] - prediction), groups[ix])
                counts[phase][mode] = np.bincount(choice, minlength=len(actions)).tolist()
                saved[f'{seed}_{phase}_{mode}_prediction'] = prediction
                saved[f'{seed}_{phase}_{mode}_action'] = choice
            saved[f'{seed}_{phase}_action_predictions'] = matrix
            replay = np.stack([y0[ix] + m.predict(action_features[a][ix]) for a, m in enumerate(restored['downstream'])], axis=1)
            if not np.allclose(replay, matrix, rtol=0, atol=1e-10):
                raise ValueError('downstream checkpoint replay mismatch')
            replay_checks += len(actions)
            for mode in [candidate, control]:
                if mode in restored['policies']:
                    model = restored['policies'][mode]
                    loss_prediction = (np.stack([m.predict(features[ix]) for m in model], axis=1)
                                       if isinstance(model, list) else model.predict(features[ix]))
                    if not np.array_equal(loss_prediction.argmin(1), choices[mode]):
                        raise ValueError('policy checkpoint replay mismatch')
                    replay_checks += 1
        fold_index = np.full(len(train), -1, dtype=int)
        for fold, (_, inner_val) in enumerate(folds):
            fold_index[inner_val] = fold
        np.savez_compressed(seed_folder / 'oof.npz', predictions=oof, errors=losses,
                            fold_index=fold_index, train_indices=train)
        entry = {'seed': seed, 'selection': selection, 'results': results, 'action_counts': counts,
                 'relative_gain': {phase: 1 - results[phase][candidate]['mean'] / results[phase][control]['mean']
                                   for phase in ['validation']}}
        write_json(seed_folder / 'summary.json', entry)
        seeds.append(entry); write_json(folder / 'trials.json', trials)
        LOG.info('decay seed=%s candidate=%s control=%s gains=%s', seed, candidate, control, entry['relative_gain'])
    write_json(folder / 'selection_lock.json', {'seeds': [r['selection'] for r in seeds],
        'test_outcomes_scored': False, 'fits': fit_count})
    for entry in seeds:
        seed = entry['seed']; ix = test; matrix = saved[f'{seed}_test_action_predictions']
        with (folder / f'seed_{seed}' / 'models.pkl').open('rb') as handle:
            restored = pickle.load(handle)
        choices = {}
        for mode, model in restored['policies'].items():
            loss_prediction = (np.stack([m.predict(features[ix]) for m in model], axis=1)
                               if isinstance(model, list) else model.predict(features[ix]))
            choices[mode] = loss_prediction.argmin(1)
        for action, timepoint in enumerate(policy['action_times']):
            choices[f'fixed_{timepoint}'] = np.full(len(ix), action, dtype=int)
        choices['random'] = np.random.default_rng(seed + 1).integers(len(actions), size=len(ix))
        choices['oracle'] = np.abs(matrix - truth[ix, None]).argmin(1)
        entry['results']['test'] = {}; entry['action_counts']['test'] = {}
        for mode, choice in choices.items():
            prediction = matrix[np.arange(len(ix)), choice]
            entry['results']['test'][mode] = group_metrics(np.abs(truth[ix] - prediction), groups[ix])
            entry['action_counts']['test'][mode] = np.bincount(choice, minlength=len(actions)).tolist()
            saved[f'{seed}_test_{mode}_prediction'] = prediction
            saved[f'{seed}_test_{mode}_action'] = choice
        replay = np.stack([y0[ix] + m.predict(action_features[a][ix]) for a, m in enumerate(restored['downstream'])], axis=1)
        if not np.allclose(replay, matrix, rtol=0, atol=1e-10):
            raise ValueError('test checkpoint replay mismatch')
        replay_checks += len(actions) + sum(m in restored['policies'] for m in
                                           [entry['selection']['candidate'], entry['selection']['control']])
        ca, co = entry['selection']['candidate'], entry['selection']['control']
        entry['relative_gain']['test'] = 1 - entry['results']['test'][ca]['mean'] / entry['results']['test'][co]['mean']
        write_json(folder / f'seed_{seed}' / 'summary.json', entry)
        LOG.info('decay locked seed=%s test gain=%.4f', seed, entry['relative_gain']['test'])
    np.savez_compressed(folder / 'predictions.npz', **saved)
    intervals = {}
    for phase in ['validation', 'test']:
        ix = splits[phase]
        ca = np.stack([np.abs(truth[ix] - saved[f"{r['seed']}_{phase}_{r['selection']['candidate']}_prediction"]) for r in seeds])
        co = np.stack([np.abs(truth[ix] - saved[f"{r['seed']}_{phase}_{r['selection']['control']}_prediction"]) for r in seeds])
        intervals[phase] = bootstrap_gain(ca, co, groups[ix], policy['bootstrap_replicates'], cfg['seed'])
    gains = {p: float(np.mean([r['relative_gain'][p] for r in seeds])) for p in ['validation', 'test']}
    write_json(folder / 'summary.json', {'status': 'complete', 'seeds': seeds, 'fits': fit_count,
        'checkpoint_replay_checks': replay_checks, 'relative_gain_mean_per_seed': gains,
        'descriptive_group_bootstrap_mae_improvement_95': intervals,
        'advantage_screen': gains['validation'] >= policy['minimum_relative_mae_gain'] and
                            all(r['relative_gain']['validation'] > 0 for r in seeds),
        'functional': True, 'records': {p: len(splits[p]) for p in ['train', 'validation', 'test']},
        'scope': 'retrospective one-early-measurement selection; reused parent splits; no biological replicate noise validation'})


def initialize(cfg: dict[str, Any], root: Path, config_path: str) -> None:
    """Freeze code/config hashes and receipts before evaluating any new task."""
    root.mkdir(parents=True, exist_ok=True)
    (root / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    paths = [config_path, cfg['plan'], 'src/models/deadline_projects.py', 'scripts/run_deadline_tests.py',
             'scripts/verify_deadline_tests.py', 'tests/test_deadline_projects.py']
    write_json(root / 'source_manifest.json', {p: digest(ROOT / p) for p in paths})
    inputs = [cfg['inputs']['sequence_bank'], cfg['inputs']['feature_coverage']]
    for task in cfg['bins']['tasks'] + ['decay']:
        inputs += [f"{cfg['inputs']['assays']}/{task}/{f}" for f in ['inputs.npz', 'splits.npz']]
    write_json(root / 'input_manifest.json', {p: digest(ROOT / p) for p in inputs})
    receipt = json.loads((ROOT / cfg['inputs']['feature_coverage']).read_text())
    if receipt.get('rna_fm_used') is not True:
        raise ValueError('saved genuine RNA-FM receipt missing')
    (root / 'links_report.txt').write_text('Frozen protocol: ' + cfg['plan'] + '\n'
        'Sources: existing NPInter/mature-arm sequence bank; Mikl splicing MPRA; Cetnar RNA decay.\n'
        'https://www.nature.com/articles/s41467-019-12642-3\nhttps://www.nature.com/articles/s41467-024-54059-7\n'
        'https://pmc.ncbi.nlm.nih.gov/articles/PMC4848830/\nhttps://pmc.ncbi.nlm.nih.gov/articles/PMC5903666/\n')


def main() -> None:
    """Run one configured task, preserving completed outcomes."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True)
    parser.add_argument('--task', choices=['initialize', *TASKS], required=True)
    args = parser.parse_args(); cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed']); root = ROOT / cfg['results_dir'] / cfg['run_name']; root.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=root / (args.task + '.log'))
    if args.task == 'initialize':
        initialize(cfg, root, args.config); return
    if not (root / 'source_manifest.json').exists():
        raise ValueError('initialize frozen run before launching tasks')
    frozen = json.loads((root / 'source_manifest.json').read_text())
    if any(digest(ROOT / p) != h for p, h in frozen.items()):
        raise ValueError('source changed after initialization; use a new run name')
    folder = root / args.task; folder.mkdir(exist_ok=True)
    if (folder / 'summary.json').exists():
        raise ValueError('preserving completed task')
    write_json(folder / 'status.json', {'status': 'running', 'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())})
    functions = dict(zip(TASKS, [run_edit, run_ambiguity, run_bins, run_incremental, run_decay]))
    try:
        functions[args.task](cfg, folder)
    except Exception as error:
        write_json(folder / 'status.json', {'status': 'failed', 'error': repr(error)})
        raise
    write_json(folder / 'status.json', {'status': 'complete'})
    LOG.info('Completed %s', args.task)


if __name__ == '__main__':
    main()
