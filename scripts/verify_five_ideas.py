"""Recalculate five-idea results from saved artifacts and exact reference problems."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
from itertools import combinations
import json
from pathlib import Path
import sys
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
from sklearn.metrics import average_precision_score
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def load_member(archive: zipfile.ZipFile, suffix: str) -> dict[str, np.ndarray]:
    """Load one explicitly matched stored prediction/protocol array."""
    hits = [name for name in archive.namelist() if name.endswith(suffix)]
    if len(hits) != 1:
        raise AssertionError(f'archive member ambiguous: {suffix}')
    with np.load(io.BytesIO(archive.read(hits[0])), allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def verify_sources(cfg: dict[str, Any], run: Path, summary: dict[str, Any]) -> dict[str, Any]:
    """Independently recompute stress scores and pair/publication separation."""
    ledger = json.loads((run / 'source_ledger.json').read_text(encoding='utf-8'))
    primary = {(r['a'], r['b']): r for r in ledger if r['eligible_publications']}
    checks = []
    for entry in summary['A']['rows']:
        if entry['status'] != 'completed':
            continue
        folder = run / 'A' / str(entry['seed'])
        split = json.loads((folder / 'split.json').read_text(encoding='utf-8'))['publication_phase']
        support = {p: set(r['eligible_publications']) for p, r in primary.items()
                   if {split[w] for w in r['publications']} == {'train'}}
        with np.load(folder / 'queries.npz') as data:
            pairs, labels, tie = data['pairs'], data['labels'], data['tie']
        assert not set(map(tuple, pairs)) & support.keys()
        for pair in pairs[labels == 1]:
            assert {split[w] for w in primary[tuple(pair)]['publications']} == {'test'}
        metrics = json.loads((folder / 'metrics.json').read_text())
        failures = list(dict.fromkeys(r['failure'] for r in metrics))
        with np.load(folder / 'scores.npz') as scores:
            for number, failure in enumerate(failures):
                adjacency: dict[int, set[int]] = defaultdict(set)
                for (a, b), witnesses in support.items():
                    if witnesses - {failure}:
                        adjacency[a].add(b)
                        adjacency[b].add(a)
                reference = np.asarray([len(adjacency[int(a)] & adjacency[int(b)]) for a, b in pairs])
                np.testing.assert_array_equal(reference, scores[f'{number}_common_neighbors'])
                lower = scores[f'{number}_source_lower_bound']
                assert np.all(lower >= 0) and np.all(lower <= reference)
                for metric in [r for r in metrics if r['failure'] == failure]:
                    predicted = scores[f'{number}_{metric["method"]}']
                    assert abs(average_precision_score(labels, predicted) - metric['ap']) < 1e-12
                    for k in cfg['source_robustness']['top_k']:
                        selected = np.lexsort((tie, -predicted))[:min(k, len(labels))]
                        assert abs(labels[selected].sum() / labels.sum() - metric[f'recovery_at_{k}']) < 1e-12
        worst = {method: min(r['recovery_at_20'] for r in metrics if r['method'] == method)
                 for method in ['common_neighbors', 'source_lower_bound', 'degree_product', 'constant']}
        for method, value in worst.items():
            assert abs(value - entry['worst_evaluated_recovery'][method]) < 1e-12
        checks.append({'partition': entry['seed'], 'scenario_methods_checked': len(metrics),
                       'query_pairs': len(pairs), 'publication_separation': True})
    return {'passed': True, 'checks': checks}


def verify_worlds(cfg: dict[str, Any], run: Path) -> dict[str, Any]:
    """Exhaustively verify every MILP result over all size-K candidate subsets."""
    saved = json.loads((run / 'B_worlds.json').read_text())
    lookup = {(r['seed'], r['trial'], r['uncertainty']): r for r in saved}
    spec = cfg['ranking']
    subsets = np.asarray(list(combinations(range(spec['candidates']), spec['shortlist'])))
    reconstructed = {}
    checks = []
    for seed in spec['seeds']:
        rng = np.random.default_rng(seed)
        for trial in range(spec['replicates_per_seed']):
            membership = rng.integers(0, spec['source_groups'], spec['candidates'])
            recorded = rng.uniform(.05, .30, spec['candidates'])
            capture = np.full((spec['source_groups'], spec['candidates']), spec['high_capture'])
            for group in range(spec['source_groups']):
                capture[group, membership == group] = spec['low_capture']
            for label, worlds in [('coupled_one_low_capture_group', recorded / capture),
                                  ('rectangular', np.vstack([recorded / spec['high_capture'], recorded / spec['low_capture']]))]:
                row = lookup[seed, trial, label]
                optimum = float(worlds[:, subsets].sum(2).min(0).max() / spec['shortlist'])
                for policy, selected in row['selected'].items():
                    assert len(selected) == len(set(selected)) == spec['shortlist']
                    value = float(worlds[:, selected].sum(1).min() / spec['shortlist'])
                    assert abs(value - row['worst_expected_yield_per_selection'][policy]) < 1e-10
                assert abs(optimum - row['worst_expected_yield_per_selection']['maximin']) < 1e-8
                reconstructed[f'{seed}_{trial}_{label}'] = worlds
                checks.append({'seed': seed, 'trial': trial, 'uncertainty': label,
                               'optimal_worst_expected_yield': optimum})
    verification = run / 'verification'
    verification.mkdir(exist_ok=True)
    np.savez_compressed(verification / 'B_reconstructed_worlds.npz', **reconstructed)
    write_json(verification / 'B_exhaustive_checks.json', checks)
    return {'passed': True, 'problems': len(checks), 'subsets_per_problem': len(subsets),
            'scope': 'reconstructed seeded worlds; not experimental biology'}


def verify_computation(cfg: dict[str, Any], run: Path) -> dict[str, Any]:
    """Recompute model AP, checkpoint hashes, acquisition visibility and replay scores."""
    matched = json.loads((run / 'C_matched_models.json').read_text())
    replay = json.loads((run / 'C_acquisition_replay.json').read_text())
    original = list(csv.DictReader((ROOT / 'docs/completed_experiments/rna_encoder_comparison/per_seed.csv').open()))
    archived = {(r['encoder'], r['treatment'], int(r['partition']), int(r['seed'])): r for r in original}
    checks = []
    with zipfile.ZipFile(ROOT / cfg['paths']['encoder_archive']) as archive:
        for row in matched:
            partition, seed = row['partition'], row['seed']
            protocol = load_member(archive, f'/rna_cold_training_20261102_v1/partitions/{partition}/protocol.npz')
            pairs, labels = protocol['test_pairs'], protocol['test_labels']
            predictions = {}
            for treatment, key in [('prefix', 'prefix_ap'), ('windows', 'full_ap')]:
                suffix = f'/{cfg["computation"]["encoder"]}_{treatment}/trials/p{partition}_raw_seed_expanded_masked_h64_s{seed}/'
                predicted = load_member(archive, suffix + 'predictions.npz')['test']
                predictions[treatment] = predicted
                metric = float(average_precision_score(labels, predicted))
                historical = archived[cfg['computation']['encoder'], treatment, partition, seed]
                assert abs(metric - row[key]) < 1e-12 and abs(metric - float(historical['ap'])) < 1e-12
                checkpoint = next(n for n in archive.namelist() if n.endswith(suffix + 'checkpoint.pt'))
                assert sha256(archive.read(checkpoint)).hexdigest() == historical['checkpoint_sha256']
            for entry in [r for r in replay if r['partition'] == partition and r['seed'] == seed]:
                path = run / 'C' / f'{partition}_{seed}_{entry["budget_fraction"]}_{entry["policy"]}' / 'replay.npz'
                with np.load(path) as data:
                    acquired, revealed = data['acquired'], data['revealed']
                    assert len(acquired) == len(set(acquired)) == entry['nodes_acquired']
                    assert len(acquired) <= int(len(np.unique(pairs)) * entry['budget_fraction'])
                    np.testing.assert_array_equal(revealed, np.isin(pairs, acquired).all(1))
                    expected = predictions['prefix'].copy()
                    expected[revealed] = predictions['windows'][revealed]
                    np.testing.assert_array_equal(data['scores'], expected)
                    np.testing.assert_array_equal(data['labels'], labels)
                    assert abs(average_precision_score(labels, expected) - entry['ap']) < 1e-12
            checks.append({'partition': partition, 'seed': seed, 'checkpoint_hashes_checked': 2})
    return {'passed': True, 'matched_pairs': len(checks), 'checkpoints_checked': 2 * len(checks),
            'proxy_replays_checked': len(replay), 'scope': 'saved-score replay, not new neural forward passes'}


def repository_test_counts(path: Path) -> dict[str, Any]:
    """Distinguish unavailable optional author environments from passed checks."""
    tree = ET.parse(path)
    cases = list(tree.iter('testcase'))
    errors = Counter()
    for case in cases:
        node = case.find('failure')
        if node is None:
            node = case.find('error')
        if node is not None:
            errors[node.get('message', '')] += 1
    return {'total': len(cases), 'passed': sum(all(c.find(t) is None for t in ['failure', 'error', 'skipped']) for c in cases),
            'failures': sum(c.find('failure') is not None for c in cases),
            'errors': sum(c.find('error') is not None for c in cases),
            'skipped': sum(c.find('skipped') is not None for c in cases),
            'new_test_failures': sum((c.find('failure') is not None or c.find('error') is not None)
                                     and 'five_ideas' in c.get('classname', '') for c in cases),
            'new_tests': sum('five_ideas' in c.get('classname', '') for c in cases),
            'failure_messages': dict(errors), 'artifact': str(path.relative_to(ROOT))}


def main() -> None:
    """Verify saved outputs without tuning policies or changing claim thresholds."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_five_ideas_v2.yaml')
    args = parser.parse_args()
    config_path = ROOT / args.config
    cfg = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    set_seed(cfg['seed'])
    run = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    setup_logging('INFO', log_file=run / 'verification.log')
    record = json.loads((run / 'manifest.json').read_text())
    assert digest(config_path) == record['config_sha256']
    assert digest(ROOT / cfg['design_file']) == record['design_sha256']
    for name, expected in record['code'].items():
        assert digest(ROOT / name) == expected
    for key, expected in record['archives'].items():
        assert digest(ROOT / cfg['paths'][key]) == expected
    for name, expected in record['source_inputs'].items():
        assert digest(ROOT / cfg['paths']['raw_dir'] / name) == expected
    summary = json.loads((run / 'summary.json').read_text())
    assert summary['status'] == 'completed_feasible_stages'
    checks = {'source_pilot': verify_sources(cfg, run, summary),
              'finite_world_optimization': verify_worlds(cfg, run),
              'archived_computation': verify_computation(cfg, run)}
    test_artifact = run / 'repository_tests_final.xml'
    if not test_artifact.exists():
        test_artifact = run / 'repository_tests_python311.xml'
    tests = repository_test_counts(test_artifact)
    claims = {key: {'broad_claim': summary[key]['claim'], 'reason': summary[key]['reason']} for key in 'ABCDE'}
    claims['A']['tested_structural_prototype'] = summary['A']['prototype_claim']
    claims['B']['finite_constructed_worlds'] = 'SUPPORTED WITH CAVEAT'
    claims['C']['tested_full_pooling_branch'] = summary['C']['tested_pooling_branch_claim']
    result = {'status': 'artifact_checks_passed', 'checks': checks, 'claims': claims,
              'verifier_sha256': digest(Path(__file__)),
              'repository_tests': tests, 'new_neural_fits': 0,
              'limits': ['main-agent audit, not independent external verification',
                         'old partitions are development evidence',
                         'optional repository test environments are incomplete',
                         'no experimental biological negatives or intervention outcomes were invented']}
    write_json(run / 'verification.json', result)
    output_files = [p for p in run.rglob('*') if p.is_file() and p.suffix in {'.json', '.npz', '.yaml', '.xml'}
                    and p.name != 'artifact_hashes.json']
    write_json(run / 'artifact_hashes.json', {str(p.relative_to(run)): digest(p) for p in output_files})
    LOG.info('Artifact checks passed: %s. Repository tests: %s', checks, tests)


if __name__ == '__main__':
    main()
