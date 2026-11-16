"""Challenge initial positive project diagnostics with stronger, prespecified controls."""
from __future__ import annotations

import argparse
from itertools import combinations, product
import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
from scipy.stats import rankdata
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_deadline_tests import delta_hash, digest, load_bank, write_json
from src.models.deadline_projects import (BASES, MutationIndex, local_mutation_delta,
    minimum_motif_edit, mutate_sequence, valid_edit)
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def bounded_enumeration(original: str, editable: list[int], banned: str, motifs: Any,
                        maximum_cost: int, seconds: float) -> dict[str, Any]:
    """Search globally in increasing cost, explicitly distinguishing resource bounds."""
    before = motifs.windows(original); start = time.perf_counter(); examined = 0
    for size in range(min(maximum_cost, len(editable)) + 1):
        for positions in combinations(editable, size):
            alternatives = [[b for b in BASES if b != original[p]] for p in positions]
            for values in product(*alternatives):
                if examined % 64 == 0 and time.perf_counter() - start > seconds:
                    return {'status': 'timeout', 'examined': examined, 'cost': None, 'sequence': None}
                letters = list(original)
                for p, b in zip(positions, values):
                    letters[p] = b
                value = ''.join(letters); examined += 1
                if banned not in value and motifs.windows(value) <= before:
                    return {'status': 'optimal', 'examined': examined, 'cost': size, 'sequence': value}
    return {'status': 'infeasible' if maximum_cost >= len(editable) else 'cost_bound',
            'examined': examined, 'cost': None, 'sequence': None}


def lookahead_edit(original: str, editable: list[int], banned: str, motifs: Any,
                   lookahead: int) -> dict[str, Any]:
    """Greedily choose one- or two-base moves without requiring valid intermediate strings."""
    before = motifs.windows(original); current = original
    while banned in current:
        count = sum(current.startswith(banned, p) for p in range(len(current)))
        available = [p for p in editable if current[p] == original[p]]; best = None
        for size in range(1, lookahead + 1):
            for positions in combinations(available, size):
                for values in product(*[[b for b in BASES if b != current[p]] for p in positions]):
                    letters = list(current)
                    for p, b in zip(positions, values):
                        letters[p] = b
                    value = ''.join(letters)
                    remaining = sum(value.startswith(banned, p) for p in range(len(value)))
                    if remaining >= count or not motifs.windows(value) <= before:
                        continue
                    criterion = (remaining, size, positions, values)
                    if best is None or criterion < best[0]:
                        best = (criterion, value)
        if best is None:
            return {'status': 'failed', 'cost': None, 'sequence': None}
        current = best[1]
    return {'status': 'feasible', 'cost': sum(a != b for a, b in zip(original, current)), 'sequence': current}


def edit_controls(cfg: dict[str, Any], root: Path, motifs: Any) -> dict[str, Any]:
    """Check generic search and lookahead against the exact constrained algorithm."""
    records = json.loads((root / 'edit/cases.json').read_text()); rows = []
    for record in records:
        original, editable, banned = record['original'], record['editable'], record['banned']
        timer = time.perf_counter(); exact = minimum_motif_edit(original, editable, banned, motifs)
        exact_seconds = time.perf_counter() - timer
        timer = time.perf_counter(); greedy = lookahead_edit(original, editable, banned, motifs, cfg['edit']['lookahead'])
        greedy_seconds = time.perf_counter() - timer
        timer = time.perf_counter(); generic = bounded_enumeration(original, editable, banned, motifs,
            cfg['edit']['maximum_search_cost'], cfg['edit']['search_seconds_per_case'])
        generic_seconds = time.perf_counter() - timer
        for mode, result in [('lookahead', greedy), ('generic', generic)]:
            if result['sequence'] is not None and not valid_edit(original, result['sequence'], editable, banned, motifs):
                raise ValueError('strong control produced invalid edit')
        if generic['status'] == 'optimal' and (not exact['feasible'] or generic['cost'] != exact['cost']):
            raise ValueError('generic exact search differs from DP optimum')
        if generic['status'] == 'infeasible' and exact['feasible']:
            raise ValueError('generic infeasibility differs from DP')
        rows.append({'node': record['node'], 'exact_feasible': exact['feasible'], 'exact_cost': exact['cost'],
            'exact_seconds': exact_seconds, 'lookahead': {k: v for k, v in greedy.items() if k != 'sequence'},
            'lookahead_seconds': greedy_seconds, 'generic': {k: v for k, v in generic.items() if k != 'sequence'},
            'generic_seconds': generic_seconds})
    common = [r for r in rows if r['lookahead']['cost'] is not None and r['exact_feasible']]
    exact_search = [r for r in rows if r['generic']['status'] == 'optimal']
    write_json(root / 'controls/edit_results.json', rows)
    return {'cases': len(rows), 'exact_feasible': sum(r['exact_feasible'] for r in rows),
        'lookahead_feasible': len(common), 'exact_mean_cost_common': float(np.mean([r['exact_cost'] for r in common])),
        'lookahead_mean_cost_common': float(np.mean([r['lookahead']['cost'] for r in common])),
        'generic_search_optima': len(exact_search),
        'generic_search_statuses': {s: sum(r['generic']['status'] == s for r in rows)
                                   for s in ['optimal', 'infeasible', 'timeout', 'cost_bound']},
        'exact_total_seconds': sum(r['exact_seconds'] for r in rows),
        'lookahead_total_seconds': sum(r['lookahead_seconds'] for r in rows),
        'generic_total_seconds': sum(r['generic_seconds'] for r in rows),
        'exact_seconds_on_generic_optima': sum(r['exact_seconds'] for r in exact_search),
        'generic_seconds_on_optima': sum(r['generic_seconds'] for r in exact_search)}


def ambiguity_controls(primary: dict[str, Any], root: Path) -> dict[str, Any]:
    """Compare to coupled pairwise endpoint intervals and audit heuristic certificates."""
    arrays = dict(np.load(root / 'ambiguity/predictions.npz')); policy = primary['ambiguity']; rows = []
    lo, hi = policy['mixture_range']; k = policy['top_k']
    for row, scores in enumerate(arrays['scores']):
        endpoints = np.stack([p * scores[:, 0] + (1 - p) * scores[:, 1] for p in [lo, hi]])
        differences = endpoints[:, None, :] - endpoints[:, :, None]
        pair_bound = (differences.max(0) >= -1e-10).sum(1)
        exact = arrays['maximum_rank'][row] <= k
        pair = pair_bound <= k
        if np.any(pair & ~exact):
            raise ValueError('coupled pairwise sufficient certificate contradicts exact result')
        endpoint_ranks = rankdata(-np.round(endpoints, 10), method='max', axis=1)
        endpoint = (endpoint_ranks <= k).all(0)
        grid = np.linspace(lo, hi, policy['grid_points'])
        values = grid[:, None] * scores[:, 0] + (1 - grid[:, None]) * scores[:, 1]
        grid_ranks = rankdata(-np.round(values, 10), method='max', axis=1)
        grid_cert = (grid_ranks <= k).all(0)
        rows.append({'query': int(arrays['queries'][row]), 'exact': int(exact.sum()), 'pair_bound': int(pair.sum()),
            'independent_bound': int((arrays['independent_rank_bound'][row] <= k).sum()),
            'exact_additions_over_pair': int((exact & ~pair).sum()),
            'endpoint_false_certificates': int((endpoint & ~exact).sum()),
            'grid_false_certificates': int((grid_cert & ~exact).sum())})
    write_json(root / 'controls/ambiguity_results.json', rows)
    return {'queries': len(rows), 'exact_certificates': sum(r['exact'] for r in rows),
        'pairwise_bound_certificates': sum(r['pair_bound'] for r in rows),
        'independent_bound_certificates': sum(r['independent_bound'] for r in rows),
        'queries_with_exact_additions_over_pairwise': sum(r['exact_additions_over_pair'] > 0 for r in rows),
        'endpoint_false_certificates': sum(r['endpoint_false_certificates'] for r in rows),
        'grid_false_certificates': sum(r['grid_false_certificates'] for r in rows)}


def timing_controls(cfg: dict[str, Any], primary: dict[str, Any], root: Path,
                    bank: dict[str, Any], motifs: Any) -> dict[str, Any]:
    """Replay identical variants after other fits finish, rotating benchmark order."""
    recipes = json.loads((root / 'incremental/recipes.json').read_text()); workloads = {}; setup = 0.
    for recipe in recipes:
        node = recipe['node']
        if node not in workloads:
            original = bank['sequences'][node][:primary['incremental']['prefix_length']]
            timer = time.perf_counter(); index = MutationIndex(original, motifs); setup += time.perf_counter() - timer
            workloads[node] = (original, index, [])
        original, _, variants = workloads[node]
        changes = {int(p): b for p, b in recipe['changes'].items()}
        variants.append((mutate_sequence(original, changes), list(changes)))
    modes = cfg['timing']['modes']; times = {m: [] for m in modes}; target_times = {m: [] for m in modes}
    expected = json.loads((root / 'incremental/summary.json').read_text())['delta_sha256']
    hash_checks = 0
    for repeat in range(-cfg['timing']['warmups'], cfg['timing']['repeats']):
        order = modes[repeat % len(modes):] + modes[:repeat % len(modes)]
        for mode in order:
            results = []; by_target = []; total = time.perf_counter()
            for original, index, variants in workloads.values():
                timer = time.perf_counter()
                for edited, changes in variants:
                    if mode == 'full':
                        new = motifs.scan(edited); delta = (index.matches - new, new - index.matches)
                    elif mode == 'local':
                        delta = local_mutation_delta(original, edited, changes, motifs)
                    else:
                        delta = index.delta(edited, changes)
                    results.append(delta)
                by_target.append(time.perf_counter() - timer)
            elapsed = time.perf_counter() - total
            if delta_hash(results) != expected:
                raise ValueError('isolated timing output differs from original workload')
            hash_checks += 1
            if repeat >= 0:
                times[mode].append(elapsed); target_times[mode].append(by_target)
        LOG.info('isolated timing repetition %s', repeat)
    median = {m: float(np.median(v)) for m, v in times.items()}
    target_median = {m: np.median(v, axis=0) for m, v in target_times.items()}
    rng = np.random.default_rng(cfg['seed']); n = len(workloads)
    selected = rng.integers(n, size=(cfg['timing']['bootstrap_replicates'], n))
    ratios = target_median['local'][selected].sum(1) / target_median['indexed'][selected].sum(1)
    write_json(root / 'controls/timing_results.json', {'times': times, 'target_times': target_times,
        'target_ids': list(workloads), 'order': 'cyclic method rotation; one warm-up'})
    return {'variants': len(recipes), 'output_hash_checks': hash_checks, 'median_seconds': median,
        'local_speedup': median['local'] / median['indexed'], 'full_speedup': median['full'] / median['indexed'],
        'descriptive_target_bootstrap_local_speedup_95': np.quantile(ratios, [.025, .975]).tolist(),
        'index_setup_seconds': setup, 'indexed_setup_plus_workload_seconds': setup + median['indexed'],
        'local_workload_seconds': median['local'],
        'beats_local_including_incremental_index_setup': setup + median['indexed'] < median['local'],
        'dictionary_setup_is_common_and_excluded': True}


def main() -> None:
    """Run only after primary fits and checks have finished, preserving original receipts."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); primary = yaml.safe_load((ROOT / cfg['primary_config']).read_text())
    set_seed(cfg['seed']); root = ROOT / cfg['results_dir'] / cfg['run_name']; folder = root / 'controls'; folder.mkdir(exist_ok=True)
    if json.loads((root / 'orchestration_status.json').read_text())['status'] != 'complete':
        raise ValueError('primary workflow must finish before isolated controls')
    setup_logging('INFO', log_file=folder / 'controls.log')
    paths = [args.config, cfg['plan'], 'scripts/check_deadline_controls.py']
    write_json(folder / 'source_manifest.json', {p: digest(ROOT / p) for p in paths})
    bank, motifs = load_bank(primary)
    summary = {'edit': edit_controls(cfg, root, motifs), 'ambiguity': ambiguity_controls(primary, root),
               'timing': timing_controls(cfg, primary, root, bank, motifs), 'status': 'complete',
               'scope': 'post-primary controls specified after initial diagnostics; unchanged algorithms and cohorts'}
    write_json(folder / 'summary.json', summary)
    LOG.info('Controls complete: %s', summary)


if __name__ == '__main__':
    main()
