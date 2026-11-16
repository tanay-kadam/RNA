"""Freeze, replay and verify stronger controls for measured RNA path acquisition."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.fetch_new_directions import download
from scripts.run_new_directions import sha256, write_json
from src.models.new_directions import connected_components, measured_adjacency, normalized_sequence
from src.models.new_function_pilots import choose_path_query
from src.models.path_controls import (choose_control_query, observed_safe_path, optimistic_shortest_path,
    topology_distances, viability_probabilities)
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def task_root(cfg: dict[str, Any]) -> Path:
    """Return the fresh result directory without touching historical runs."""
    return ROOT / cfg['results_dir'] / cfg['run_name']


def load_activity_table(path: Path) -> pd.DataFrame:
    """Read named activity fields by ordinal despite duplicate unused parquet columns."""
    import pyarrow.parquet as pq
    table = pq.ParquetFile(path).read()
    for name in ['sequence', 'dms_score']:
        if table.column_names.count(name) != 1:
            raise ValueError(f'expected exactly one {name} column')
    frame = pd.DataFrame({name: table.column(table.column_names.index(name)).to_pylist() for name in ['sequence', 'dms_score']})
    frame['activity'] = pd.to_numeric(frame['dms_score'], errors='coerce')
    return frame


def endpoint_pairs(sequences: list[str], neighbors: list[list[int]], cfg: dict[str, Any]) -> list[list[int]]:
    """Select nontrivial endpoints by sequence hash on the largest eligible component."""
    rule = cfg['endpoints']
    for component in connected_components(neighbors):
        if len(component) < rule['minimum_component']:
            continue
        ordered = sorted(component, key=lambda i: hashlib.sha256(sequences[i].encode()).hexdigest())
        pairs = []
        for offset, source in enumerate(ordered):
            for target in ordered[offset + 1:]:
                distance = sum(a != b for a, b in zip(sequences[source], sequences[target]))
                if distance >= rule['minimum_distance']:
                    pairs.append([source, target, distance])
                    break
            if len(pairs) >= rule['pairs_per_assay']:
                return pairs
    return []


def prepare(cfg: dict[str, Any]) -> None:
    """Preserve the frozen plan, fetch unused assays and audit measured connectivity."""
    root = task_root(cfg)
    root.mkdir(parents=True, exist_ok=True)
    if (root / 'prepared.json').exists():
        raise RuntimeError('preserving an existing prepared run')
    setup_logging('INFO', root / 'prepare.log')
    coverage = json.loads((ROOT / cfg['feature_coverage']).read_text())
    if coverage.get('rna_fm_used') is not True:
        raise ValueError('historical coverage receipt missing')
    (root / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    source_paths = [Path(__file__), ROOT / 'src/models/path_controls.py', ROOT / 'src/models/new_function_pilots.py',
                    ROOT / 'src/models/new_directions.py', ROOT / cfg['_config'], ROOT / cfg['design_file']]
    snapshots = root / 'sources'
    snapshots.mkdir(exist_ok=True)
    manifest = {}
    for path in source_paths:
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        (snapshots / (digest + '_' + path.name)).write_bytes(payload)
        manifest[str(path.relative_to(ROOT))] = digest
    write_json(root / 'source_manifest.json', manifest)
    (root / 'links_report.txt').write_text('\n'.join(cfg['sources'] + list(cfg['fetch']['sources'].values())) + '\n')
    historical = ROOT / cfg['historical_run']
    previous = json.loads((historical / 'paths_audit/summary.json').read_text())
    assays = []
    old_sequences = set()
    for index, record in enumerate(previous['assays']):
        name = record['assay']
        csv = historical / 'paths_audit' / f'{name}.csv'
        graph_path = historical / 'paths_audit' / f'{name}_graph.json'
        old_sequences.update(pd.read_csv(csv)['normalized'])
        assays.append({'name': name, 'phase': 'control_selection' if index < 2 else 'reused_comparison',
                       'csv': str(csv.relative_to(ROOT)), 'graph': str(graph_path.relative_to(ROOT)),
                       'csv_sha256': sha256(csv), 'graph_sha256': sha256(graph_path), 'status': 'eligible'})
    raw = ROOT / cfg['raw_dir']
    receipts = []
    for filename, url in cfg['fetch']['sources'].items():
        receipts.append(download(url, raw / filename, cfg['fetch']['timeout'], cfg['fetch']['maximum_bytes']))
        write_json(root / 'source_receipts.json', receipts)
    for name in cfg['fresh_assays']:
        path = raw / (name + '.parquet')
        record: dict[str, Any] = {'name': name, 'phase': 'fresh', 'status': 'data_blocked'}
        try:
            frame = load_activity_table(path)
            record['source_rows'] = len(frame)
            finite = np.isfinite(frame['activity'].to_numpy(dtype=float))
            record['missing_nonfinite_scores'] = int((~finite).sum())
            frame = frame[finite].copy()
            frame['normalized'] = frame['sequence'].map(normalized_sequence)
            frame = frame.groupby('normalized', as_index=False)['activity'].mean()
            record.update(nodes=len(frame), negative_activities=int((frame['activity'] < 0).sum()),
                          exact_sequence_overlap_with_old=len(set(frame['normalized']) & old_sequences))
            if (cfg['fresh_validation']['require_nonnegative_activity'] and record['negative_activities']) or record['exact_sequence_overlap_with_old']:
                raise ValueError('negative outcome or overlap with prior path assay')
            if len(frame) > cfg['fresh_validation']['maximum_nodes']:
                raise ValueError('assay exceeds frozen node cap')
            if frame['normalized'].str.len().nunique() != 1:
                raise ValueError('single-substitution assay requires common sequence length')
            neighbors = measured_adjacency(frame['normalized'].tolist())
            pairs = endpoint_pairs(frame['normalized'].tolist(), neighbors, cfg)
            record.update(components=[len(component) for component in connected_components(neighbors)], pairs=len(pairs))
            if len(pairs) < cfg['endpoints']['pairs_per_assay']:
                raise ValueError('insufficient nontrivial endpoint pairs')
            folder = root / 'prepared'
            folder.mkdir(exist_ok=True)
            csv, graph_path = folder / f'{name}.csv', folder / f'{name}_graph.json'
            frame.to_csv(csv, index=False)
            write_json(graph_path, {'neighbors': neighbors, 'pairs': pairs})
            record.update(csv=str(csv.relative_to(ROOT)), graph=str(graph_path.relative_to(ROOT)),
                          csv_sha256=sha256(csv), graph_sha256=sha256(graph_path), source_sha256=sha256(path), status='eligible')
        except Exception as exc:
            record['reason'] = f'{type(exc).__name__}: {exc}'
        assays.append(record)
        LOG.info('fresh audit %s status=%s nodes=%s pairs=%s', name, record['status'], record.get('nodes'), record.get('pairs'))
    write_json(root / 'prepared.json', assays)
    write_json(root / 'status.json', {'status': 'prepared'})


def sequence_basis(sequences: list[str], cfg: dict[str, Any]) -> np.ndarray:
    """Reproduce the original transductive sequence-only posterior representation."""
    from sklearn.decomposition import TruncatedSVD
    length = len(sequences[0])
    onehot = np.zeros((len(sequences), length * 4), dtype=np.float64)
    for i, sequence in enumerate(sequences):
        for j, base in enumerate(sequence):
            onehot[i, j * 4 + 'ACGT'.index(base)] = 1
    varying = onehot.std(axis=0) > 1e-6
    x = onehot[:, varying]
    x = x - x.mean(axis=0)
    dimensions = min(cfg['posterior']['dimensions'], x.shape[1] - 1)
    features = TruncatedSVD(dimensions, random_state=cfg['seed']).fit_transform(x)
    features /= np.maximum(features.std(axis=0), 1e-6)
    return np.column_stack([np.ones(len(features)), features / np.sqrt(dimensions)])


def run_assay(cfg: dict[str, Any], name: str) -> None:
    """Run every frozen policy on one assay, preserving every purchased observation."""
    from threadpoolctl import threadpool_limits
    threadpool_limits(cfg['threads'])
    root = task_root(cfg)
    records = json.loads((root / 'prepared.json').read_text())
    assay = next(record for record in records if record['name'] == name)
    if assay['status'] != 'eligible':
        return
    folder = root / 'assays' / name
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / 'summary.json').exists():
        raise RuntimeError('preserving completed assay')
    setup_logging('INFO', folder / 'run.log')
    frame = pd.read_csv(ROOT / assay['csv'])
    graph = json.loads((ROOT / assay['graph']).read_text())
    neighbors, pairs = graph['neighbors'], graph['pairs']
    sorted_neighbors = [sorted(row) for row in neighbors]
    features = sequence_basis(frame['normalized'].tolist(), cfg)
    activity = frame['activity'].to_numpy()
    posterior = cfg['posterior']
    trajectories, ineligible = [], []
    old_lookup = {}
    if assay['phase'] != 'fresh':
        old = json.loads((ROOT / cfg['historical_run'] / 'paths/trajectories.json').read_text())
        old_lookup = {(row['pair'], row['seed'], row['mode']): row for row in old if row['assay'] == name}
    replayed = 0
    for pair_index, (source, target, distance) in enumerate(pairs):
        if min(activity[source], activity[target]) <= 0:
            ineligible.append({'pair': pair_index, 'source': source, 'target': target, 'endpoint_measurements': 2,
                               'endpoint_activities': [float(activity[source]), float(activity[target])], 'reason': 'nonpositive endpoint'})
            continue
        floor = float(min(activity[source], activity[target]) * cfg['endpoints']['viability_fraction'])
        labels = np.full(len(activity), posterior['inactive_log_value'], dtype=np.float64)
        positive = activity > 0
        labels[positive] = np.log(activity[positive] / floor)
        endpoint_distances = (topology_distances(sorted_neighbors, source), topology_distances(sorted_neighbors, target))
        for seed in cfg['seeds']:
            for mode in cfg['policies']:
                case_start = time.perf_counter()
                needs_posterior = mode in {'frontier', 'optimistic', 'thompson', 'lazy_failfast', 'lazy_probability_failfast'}
                rng = np.random.default_rng(seed + pair_index)
                observations: dict[int, float] = {}
                covariance = np.eye(features.shape[1]) / posterior['prior_precision']
                weights = np.zeros(features.shape[1])
                trajectory = []
                planning_seconds = 0.

                def purchase(node: int) -> None:
                    nonlocal covariance, weights
                    if node in observations:
                        raise AssertionError('duplicate purchase')
                    value = float(labels[node])
                    observations[node] = value
                    if needs_posterior:
                        row = features[node]
                        projected = covariance @ row
                        denominator = posterior['observation_variance'] + row @ projected
                        weights = weights + projected * (value - row @ weights) / denominator
                        covariance = covariance - np.outer(projected, projected) / denominator
                    trajectory.append({'node': node, 'activity': float(activity[node])})

                purchase(source)
                purchase(target)
                while len(observations) < cfg['budget']:
                    if observed_safe_path(neighbors, observations, source, target):
                        break
                    start = time.perf_counter()
                    if mode in {'frontier', 'optimistic', 'thompson'}:
                        query = choose_path_query(features, covariance, weights, observations, neighbors, source, target,
                                                  mode, rng, posterior['confidence_multiplier'])
                    else:
                        probabilities = viability_probabilities(features, covariance, weights, posterior['observation_variance'], observations) if 'failfast' in mode else None
                        query = choose_control_query(sorted_neighbors, observations, source, target, mode, probabilities, endpoint_distances)
                    planning_seconds += time.perf_counter() - start
                    if query is None:
                        break
                    purchase(query)
                certificate = observed_safe_path(neighbors, observations, source, target)
                result = {'assay': name, 'phase': assay['phase'], 'pair': pair_index, 'seed': seed, 'mode': mode,
                    'source': source, 'target': target, 'endpoint_distance': distance, 'floor': floor,
                    'success': bool(certificate), 'queries': len(observations), 'path': certificate,
                    'planning_seconds': planning_seconds, 'runtime_seconds': time.perf_counter() - case_start, 'trajectory': trajectory}
                if mode in {'frontier', 'optimistic', 'thompson'} and old_lookup:
                    previous = old_lookup[(pair_index, seed, mode)]
                    if [row['node'] for row in previous['trajectory']] != [row['node'] for row in trajectory] or previous['success'] != result['success']:
                        raise AssertionError(f'historical replay mismatch {name}/{pair_index}/{seed}/{mode}')
                    replayed += 1
                trajectories.append(result)
        LOG.info('completed pair=%s trajectories=%s', pair_index, len(trajectories))
        write_json(folder / 'trajectories.json', trajectories)
    write_json(folder / 'summary.json', {'status': 'complete', 'phase': assay['phase'], 'eligible_pairs': len(pairs) - len(ineligible),
        'ineligible_pairs': ineligible, 'trajectories': len(trajectories), 'historical_replays_matched': replayed,
        'csv_sha256': sha256(ROOT / assay['csv']), 'graph_sha256': sha256(ROOT / assay['graph'])})


def aggregate(rows: list[dict[str, Any]], cfg: dict[str, Any]) -> dict[str, Any]:
    """Average RNG seeds within pairs, pairs within assays and assays equally."""
    families = {}
    for name in sorted({row['assay'] for row in rows}):
        subset = [row for row in rows if row['assay'] == name]
        costs, successes, timing = [], [], []
        for pair in sorted({row['pair'] for row in subset}):
            cases = [row for row in subset if row['pair'] == pair]
            costs.append(float(np.mean([row['queries'] if row['success'] else cfg['budget'] + 1 for row in cases])))
            successes.append(float(np.mean([row['success'] for row in cases])))
            timing.append(float(np.mean([row['runtime_seconds'] for row in cases])))
        families[name] = {'pairs': len(costs), 'success': float(np.mean(successes)), 'restricted_mean_queries': float(np.mean(costs)),
            'mean_runtime_seconds': float(np.mean(timing)), 'pair_costs': costs,
            'success_by_budget': {str(b): float(np.mean([r['success'] and r['queries'] <= b for r in subset])) for b in cfg['report_budgets']}}
    return {'assays': families, 'success': float(np.mean([value['success'] for value in families.values()])),
            'restricted_mean_queries': float(np.mean([value['restricted_mean_queries'] for value in families.values()]))}


def finish(cfg: dict[str, Any]) -> None:
    """Verify trajectory certificates and summarize the untouched confirmation separately."""
    root = task_root(cfg)
    setup_logging('INFO', root / 'finish.log')
    prepared = json.loads((root / 'prepared.json').read_text())
    combined, assay_records = [], []
    for assay in prepared:
        if assay['status'] != 'eligible':
            continue
        folder = root / 'assays' / assay['name']
        record = json.loads((folder / 'summary.json').read_text())
        rows = json.loads((folder / 'trajectories.json').read_text())
        frame = pd.read_csv(ROOT / assay['csv'])
        graph = json.loads((ROOT / assay['graph']).read_text())
        activity = frame['activity'].to_numpy()
        oracle = {}
        for row in rows:
            purchased = [item['node'] for item in row['trajectory']]
            assert purchased[:2] == [row['source'], row['target']]
            assert len(set(purchased)) == len(purchased) == row['queries'] <= cfg['budget']
            assert row['floor'] == min(activity[row['source']], activity[row['target']]) * cfg['endpoints']['viability_fraction']
            for item in row['trajectory']:
                np.testing.assert_allclose(item['activity'], activity[item['node']], rtol=1e-12)
            if row['pair'] not in oracle:
                oracle[row['pair']] = bool(observed_safe_path(graph['neighbors'], {i: 1. if value >= row['floor'] else -1. for i, value in enumerate(activity)}, row['source'], row['target']))
            if row['success']:
                assert row['path'][0] == row['source'] and row['path'][-1] == row['target']
                assert set(row['path']) <= set(purchased)
                assert all(activity[node] >= row['floor'] for node in row['path'])
                assert all(right in graph['neighbors'][left] for left, right in zip(row['path'][:-1], row['path'][1:]))
        combined.extend(rows)
        assay_records.append({'assay': assay['name'], **record, 'oracle_feasible_pairs': sum(oracle.values())})
    metrics = {}
    for phase in ['control_selection', 'reused_comparison', 'fresh']:
        metrics[phase] = {}
        for mode in cfg['policies']:
            selected = [row for row in combined if row['phase'] == phase and row['mode'] == mode]
            if selected:
                metrics[phase][mode] = aggregate(selected, cfg)
    controls = [mode for mode in cfg['policies'] if mode != 'frontier']
    selected = min(controls, key=lambda mode: (-metrics['control_selection'][mode]['success'],
        metrics['control_selection'][mode]['restricted_mean_queries'], cfg['policies'].index(mode)))
    comparisons = {}
    for phase, policies in metrics.items():
        if not policies:
            continue
        comparisons[phase] = {'control': selected, 'relative_query_gain': 1 - policies['frontier']['restricted_mean_queries'] / policies[selected]['restricted_mean_queries'],
                             'success_not_lower': policies['frontier']['success'] >= policies[selected]['success']}
    fresh_gates = {}
    rng = np.random.default_rng(cfg['seed'])
    for name in cfg['fresh_assays']:
        family = [row for row in assay_records if row['assay'] == name]
        if not family or family[0]['eligible_pairs'] < cfg['endpoints']['minimum_positive_pairs']:
            fresh_gates[name] = {'status': 'data_blocked'}
            continue
        candidate = metrics['fresh']['frontier']['assays'][name]
        control = metrics['fresh'][selected]['assays'][name]
        gain = 1 - candidate['restricted_mean_queries'] / control['restricted_mean_queries']
        strongest = min(controls, key=lambda mode: (-metrics['fresh'][mode]['assays'][name]['success'], metrics['fresh'][mode]['assays'][name]['restricted_mean_queries']))
        a, b = np.asarray(candidate['pair_costs']), np.asarray(control['pair_costs'])
        samples = rng.integers(0, len(a), size=(cfg['bootstrap_samples'], len(a)))
        bootstrap = 1 - a[samples].mean(axis=1) / b[samples].mean(axis=1)
        fresh_gates[name] = {'status': 'complete', 'fixed_control': selected, 'relative_query_gain': gain,
            'candidate_success': candidate['success'], 'control_success': control['success'], 'strongest_descriptive_control': strongest,
            'paired_bootstrap_interval': np.quantile(bootstrap, [.025, .975]).tolist(),
            'passed': bool(gain >= cfg['relative_query_gain'] and candidate['success'] >= control['success'])}
    old_gate = comparisons['control_selection']
    passed = old_gate['relative_query_gain'] >= cfg['relative_query_gain'] and old_gate['success_not_lower'] and all(g.get('passed', False) for g in fresh_gates.values())
    write_json(root / 'summary.json', {'status': 'complete', 'selected_control': selected, 'metrics': metrics,
        'comparisons': comparisons, 'fresh_gates': fresh_gates, 'passed': bool(passed), 'assays': assay_records,
        'trajectories_verified': len(combined), 'historical_replays_matched': sum(row['historical_replays_matched'] for row in assay_records),
        'limitation': 'Fixed node-query adaptations of known search policies; two fresh assays, shared endpoint nodes and related experimental lineage limit inference. No exact BISECT replication or novel algorithm is claimed.'})
    write_json(root / 'status.json', {'status': 'complete'})
    LOG.info('verified trajectories=%s selected_control=%s passed=%s', len(combined), selected, passed)


def main() -> None:
    """Execute one explicit stage without rerunning completed experiments."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_path_controls_20261111.yaml')
    parser.add_argument('--stage', choices=['prepare', 'run', 'finish'], required=True)
    parser.add_argument('--assay')
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    cfg['_config'] = args.config
    set_seed(cfg['seed'])
    if args.stage == 'prepare':
        prepare(cfg)
    elif args.stage == 'run':
        if args.assay is None:
            raise ValueError('run requires --assay')
        run_assay(cfg, args.assay)
    else:
        finish(cfg)


if __name__ == '__main__':
    main()
