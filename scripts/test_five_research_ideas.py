"""Run bounded feasibility, mechanism, and archived-score tests of five ideas."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import io
from itertools import combinations
import json
from pathlib import Path
import platform
import sys
import time
from typing import Any
import zipfile

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.datasets.evidence import publication_ids
from src.datasets.npinter import iter_npinter_rows
from src.graph.evidence import classify_evidence
from src.graph.five_ideas import (acquire_shared_nodes, assay_design, canonical_pair,
    common_neighbor_bounds, enumerate_failure_scores, maximin_shortlist,
    mutation_inventory, reference_average_precision, select_top, witness_adjacency)
from src.graph.reliable_discovery import source_partitions
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def npz_member(archive: zipfile.ZipFile, suffix: str) -> dict[str, np.ndarray]:
    """Read an unambiguously identified archive member without extracting code."""
    hits = [n for n in archive.namelist() if n.endswith(suffix)]
    if len(hits) != 1:
        raise ValueError(f'expected exactly one archive member for {suffix}: {len(hits)}')
    with np.load(io.BytesIO(archive.read(hits[0])), allow_pickle=False) as data:
        return {k: data[k] for k in data.files}


def unpack_source(path: Path) -> Path:
    """Handle NPInter's ZIP-with-gz-suffix convention without trusting member paths."""
    target = path.with_suffix('')
    if target.exists():
        return target
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith('.txt') and not n.startswith('__MACOSX/')]
            if len(names) != 1:
                raise ValueError(f'expected one NPInter text table: {path}')
            contents = archive.read(names[0])
    elif path.read_bytes()[:2] == b'\x1f\x8b':
        with gzip.open(path, 'rb') as handle:
            contents = handle.read()
    else:
        raise ValueError('unrecognized archive magic')
    target.write_bytes(contents)
    return target


def prepare_sources(cfg: dict[str, Any], run: Path) -> dict[str, Any]:
    """Build an explicit accession-based publication ledger from retrieved tables."""
    raw = ROOT / cfg['paths']['raw_dir']
    counts: Counter[str] = Counter()
    ledger: dict[tuple[str, str], dict[str, Any]] = {}
    node_types: dict[str, set[str]] = defaultdict(set)
    source_paths = []
    for name in cfg['sources']['npinter_files']:
        path = raw / name
        if not path.exists():
            continue
        receipt = json.loads(path.with_suffix(path.suffix + '.receipt.json').read_text(encoding='utf-8'))
        if receipt.get('sha256') != digest(path):
            raise ValueError(f'downloaded source changed: {path}')
        source_paths.append(str(path.relative_to(ROOT)))
        for edge in iter_npinter_rows(unpack_source(path)):
            counts['raw_rows'] += 1
            if edge.organism != cfg['data']['organism'] or edge.pair_category.casefold() != 'rna-rna':
                continue
            if edge.mol_a_type not in cfg['data']['allowed_types'] or edge.mol_b_type not in cfg['data']['allowed_types']:
                continue
            values = [(edge.mol_a_id, edge.mol_a_name, edge.mol_a_type),
                      (edge.mol_b_id, edge.mol_b_name, edge.mol_b_type)]
            if any(accession in cfg['data']['quarantine'] for accession, _, _ in values):
                counts['quarantined_rows'] += 1
                continue
            keys = []
            for accession, name_value, kind in values:
                key = 'id:' + accession if accession else 'name:' + name_value.casefold()
                keys.append(key)
                node_types[key].add(kind)
            if keys[0] == keys[1] or any(k == 'name:' for k in keys):
                continue
            key = tuple(sorted(keys))
            row = ledger.setdefault(key, {'publications': set(), 'eligible_publications': set(),
                                         'cells': set(), 'raw_rows': 0})
            row['raw_rows'] += 1
            pubs = set(publication_ids(edge.pubmed))
            row['publications'].update(pubs)
            if classify_evidence(edge.data_source, edge.methods, edge.level) in cfg['data']['evidence_tiers']:
                row['eligible_publications'].update(pubs)
                method = ' '.join(edge.methods.casefold().split())
                context = ' '.join(edge.tissue_or_cell.casefold().split())
                if method and context:
                    row['cells'].add((method, context))
    nodes = sorted(node_types)
    indices = {key: i for i, key in enumerate(nodes)}
    ambiguous = {k for k, kinds in node_types.items() if len(kinds - {'ncRNA'}) > 1}
    rows = []
    forbidden = set()
    for (left, right), row in sorted(ledger.items()):
        pair = canonical_pair(indices[left], indices[right])
        forbidden.add(pair)
        if left in ambiguous or right in ambiguous:
            counts['conflicting_type_pairs'] += 1
            continue
        rows.append({'a': pair[0], 'b': pair[1], 'publications': sorted(row['publications']),
                     'eligible_publications': sorted(row['eligible_publications']),
                     'cells': sorted(row['cells']), 'raw_rows': row['raw_rows']})
    primary = [r for r in rows if r['eligible_publications']]
    types = [next(iter(sorted(node_types[n] - {'ncRNA'})), 'ncRNA') for n in nodes]
    write_json(run / 'source_ledger.json', rows)
    write_json(run / 'nodes.json', {'ids': nodes, 'types': types})
    record = {'counts': dict(counts), 'source_paths': source_paths, 'nodes': len(nodes),
              'mapped_pairs': len(rows), 'primary_pairs': len(primary),
              'ambiguous_type_nodes': len(ambiguous),
              'identity_scope': 'literal accession or namespaced exact name; not alias-adjudicated',
              'source_scope': 'publication witness proxies, not verified independent experiments'}
    write_json(run / 'source_inventory.json', record)
    return {'rows': rows, 'primary': primary, 'forbidden': forbidden, 'types': np.asarray(types),
            'inventory': record}


def source_reference(cfg: dict[str, Any], smoke: bool) -> dict[str, Any]:
    """Check source bounds against exhaustive failures without calling it RNA evidence."""
    spec = cfg['source_robustness']
    rows = []
    for seed in spec['exact_reference_seeds'][:1 if smoke else None]:
        rng = np.random.default_rng(seed)
        groups = [str(i) for i in range(spec['reference_groups'])]
        support = {p: frozenset(rng.choice(groups, int(rng.integers(1, 4)), replace=False))
                   for p in combinations(range(spec['reference_nodes']), 2) if rng.random() < .35}
        pairs = np.asarray(list(combinations(range(spec['reference_nodes']), 2)))
        for budget in spec['reference_failures']:
            start = time.perf_counter()
            lower, upper = common_neighbor_bounds(support, pairs, budget)
            bound_seconds = time.perf_counter() - start
            start = time.perf_counter()
            failures, exact = enumerate_failure_scores(support, pairs, budget)
            reference_seconds = time.perf_counter() - start
            sound = bool(np.all(lower <= exact.min(0)) and np.all(upper >= exact.max(0)))
            if not sound:
                raise AssertionError('source bound violated by exact enumeration')
            rows.append({'seed': seed, 'budget': budget, 'pairs': len(pairs),
                         'failure_sets': len(failures), 'sound': sound,
                         'exact_lower_fraction': float(np.mean(lower == exact.min(0))),
                         'mean_bound_gap': float(np.mean(exact.min(0) - lower)),
                         'bound_seconds': bound_seconds, 'reference_seconds': reference_seconds})
    return {'status': 'completed', 'scope': 'synthetic mathematical reference only', 'rows': rows}


def matched_unlabeled(positive: np.ndarray, types: np.ndarray, forbidden: set[tuple[int, int]],
                      rng: np.random.Generator) -> np.ndarray:
    """Sample same-tail-type unlabeled pairs, excluding all recorded source pairs."""
    used = set(forbidden)
    result = []
    pools = {kind: np.flatnonzero(types == kind) for kind in np.unique(types)}
    for a, b in positive:
        pool = pools[types[b]]
        for c in rng.permutation(pool):
            pair = canonical_pair(a, c)
            if a != c and pair not in used:
                result.append(pair)
                used.add(pair)
                break
        else:
            raise ValueError('no matched unlabeled pair')
    return np.asarray(result, dtype=int)


def source_pilot(cfg: dict[str, Any], sources: dict[str, Any], run: Path, smoke: bool) -> dict[str, Any]:
    """Stress a structural prototype with entire publication-witness losses."""
    primary, types = sources['primary'], sources['types']
    if not primary:
        return {'status': 'unverified', 'reason': 'no retrieved eligible source records'}
    by_pair = {canonical_pair(r['a'], r['b']): r for r in primary}
    records = []
    spec = cfg['source_robustness']
    for seed in cfg['data']['split_seeds'][:1 if smoke else None]:
        phases, split = source_partitions(primary, cfg['data']['split_fractions'], seed)
        rng = np.random.default_rng(seed)
        support = {p: frozenset(by_pair[p]['eligible_publications']) for p, phase in phases.items() if phase == 'train'}
        positives = np.asarray([p for p, phase in phases.items() if phase == 'test'], dtype=int).reshape(-1, 2)
        if len(positives) < cfg['data']['min_query_positives'] or len(support) < cfg['data']['min_message_edges']:
            records.append({'seed': seed, 'status': 'insufficient_data', 'test_positives': len(positives), 'graph_edges': len(support)})
            continue
        cap = min(40 if smoke else cfg['data']['max_query_positives'], len(positives))
        positives = positives[rng.permutation(len(positives))[:cap]]
        negatives = matched_unlabeled(positives, types, sources['forbidden'], rng)
        pairs = np.concatenate([positives, negatives])
        labels = np.r_[np.ones(len(positives)), np.zeros(len(negatives))]
        tie = rng.permutation(len(pairs))
        assert not set(map(tuple, pairs.tolist())) & support.keys()
        count = Counter(p for pubs in support.values() for p in pubs)
        largest = [p for p, _ in count.most_common(spec['stress_largest_sources'])]
        others = sorted(set(count) - set(largest))
        randoms = rng.choice(others, min(len(others), spec['stress_random_sources']), replace=False).tolist()
        failed_groups = [None] + list(dict.fromkeys(largest + randoms))
        if smoke:
            failed_groups = failed_groups[:3]
        phase_dir = run / 'A' / str(seed)
        phase_dir.mkdir(parents=True, exist_ok=True)
        write_json(phase_dir / 'split.json', split)
        np.savez_compressed(phase_dir / 'queries.npz', pairs=pairs, labels=labels, tie=tie)
        metrics = []
        arrays = {}
        for failure_number, group in enumerate(failed_groups):
            changed = {p: pubs - {group} for p, pubs in support.items() if pubs - {group}}
            lower, clean = common_neighbor_bounds(changed, pairs)
            adjacency = witness_adjacency(changed)
            degree = np.asarray([len(adjacency.get(int(a), set())) * len(adjacency.get(int(b), set())) for a, b in pairs], float)
            for method, scores in [('common_neighbors', clean), ('source_lower_bound', lower),
                                   ('degree_product', degree), ('constant', np.zeros(len(pairs)))]:
                arrays[f'{failure_number}_{method}'] = scores
                row = {'failure': group, 'method': method, 'removed_edges': len(support) - len(changed),
                       'ap': reference_average_precision(labels, scores), 'positive_score_fraction': float(np.mean(scores > 0))}
                for k in spec['top_k']:
                    chosen = select_top(scores, min(k, len(scores)), tie)
                    row[f'recovery_at_{k}'] = float(labels[chosen].sum() / labels.sum())
                if method == 'source_lower_bound':
                    k = min(spec['top_k'][0], len(scores) - 1)
                    chosen = select_top(scores, k, tie)
                    outside = np.setdiff1d(np.arange(len(scores)), chosen)
                    row['top_set_strictly_certified'] = bool(len(outside) and lower[chosen].min() > clean[outside].max())
                metrics.append(row)
        np.savez_compressed(phase_dir / 'scores.npz', **arrays)
        write_json(phase_dir / 'metrics.json', metrics)
        primary_k = spec['top_k'][0]
        worst = {m: min(r[f'recovery_at_{primary_k}'] for r in metrics if r['method'] == m)
                 for m in ['common_neighbors', 'source_lower_bound', 'degree_product', 'constant']}
        records.append({'seed': seed, 'status': 'completed', 'test_positives': len(positives),
                        'graph_edges': len(support), 'training_publications': len(count),
                        'stress_scenarios': len(failed_groups), 'worst_evaluated_recovery': worst,
                        'difference': worst['source_lower_bound'] - worst['common_neighbors']})
        LOG.info('A partition %d: %s', seed, records[-1])
    valid = [r for r in records if r['status'] == 'completed']
    differences = np.asarray([r['difference'] for r in valid])
    gate = bool(len(valid) == len(cfg['data']['split_seeds']) and differences.mean() >= spec['minimum_gain']
                and (differences > 0).mean() + 1e-9 >= spec['required_positive_partition_fraction'])
    return {'status': 'completed' if valid else 'unverified', 'rows': records, 'pilot_gate_passed': gate,
            'mean_difference': float(differences.mean()) if len(valid) else None,
            'claim': 'UNVERIFIED', 'reason': 'structural prototype; no learned GNN, sequence-only comparator or independent experiment validation',
            'prototype_claim': 'SUPPORTED WITH CAVEAT' if gate else ('UNSUPPORTED' if valid else 'UNVERIFIED')}


def ranking_pilot(cfg: dict[str, Any], run: Path, smoke: bool) -> dict[str, Any]:
    """Separate finite-world optimization from unidentified biological probabilities."""
    spec = cfg['ranking']
    records = []
    for seed in spec['seeds'][:1 if smoke else None]:
        rng = np.random.default_rng(seed)
        for trial in range(1 if smoke else spec['replicates_per_seed']):
            n, groups, k = spec['candidates'], spec['source_groups'], spec['shortlist']
            membership = rng.integers(0, groups, n)
            observed = rng.uniform(.05, .30, n)
            capture = np.full((groups, n), spec['high_capture'])
            for group in range(groups):
                capture[group, membership == group] = spec['low_capture']
            coupled = observed / capture
            rectangular = np.vstack([observed / spec['high_capture'], observed / spec['low_capture']])
            for label, worlds in [('coupled_one_low_capture_group', coupled), ('rectangular', rectangular)]:
                proposed, receipt = maximin_shortlist(worlds, k)
                policies = {'maximin': proposed, 'recorded_positive': select_top(observed, k),
                            'marginal_lower': select_top(worlds.min(0), k), 'world_mean': select_top(worlds.mean(0), k)}
                values = {name: float(worlds[:, chosen].sum(1).min() / k) for name, chosen in policies.items()}
                records.append({'seed': seed, 'trial': trial, 'uncertainty': label,
                                'worst_expected_yield_per_selection': values,
                                'gain_over_lower': values['maximin'] - values['marginal_lower'],
                                'solver': receipt, 'selected': {name: c.tolist() for name, c in policies.items()}})
    write_json(run / 'B_worlds.json', records)
    equivalence = {'recorded_positive_probabilities': [.2, .2], 'world1_truth': [.25, .5],
                   'world1_capture': [.8, .4], 'world2_truth': [.5, .25], 'world2_capture': [.4, .8],
                   'observation_law_identical': True, 'true_ranking_reversed': True}
    write_json(run / 'B_nonidentifiability.json', equivalence)
    diagnostics = []
    with zipfile.ZipFile(ROOT / cfg['paths']['reliable_archive']) as archive:
        for partition in spec['archived_partitions'][:1 if smoke else None]:
            for seed in spec['archived_seeds'][:1 if smoke else None]:
                verification = npz_member(archive, f'/simulations/{partition}/{seed}/verification_inputs.npz')
                labels = verification['labels']
                scores = {str(prior): npz_member(archive, f'/trials/{partition}/nnpu_prior{prior:g}_s{seed}/predictions.npz')['test'][verification['selected']]
                          for prior in spec['class_priors']}
                if any(len(s) != len(labels) for s in scores.values()):
                    raise ValueError('archived sensitivity arrays do not align')
                aps = {p: reference_average_precision(labels, s) for p, s in scores.items()}
                sets = [set(select_top(s, min(20, len(s)))) for s in scores.values()]
                diagnostics.append({'partition': partition, 'seed': seed, 'ap_by_supplied_prior': aps,
                                    'ap_range': max(aps.values()) - min(aps.values()),
                                    'top20_all_prior_intersection': len(set.intersection(*sets)),
                                    'scope': 'old-model supplied-prior sensitivity, not new-method evaluation'})
    write_json(run / 'B_archived_sensitivity.json', diagnostics)
    coupled_gain = [r['gain_over_lower'] for r in records if r['uncertainty'].startswith('coupled')]
    rectangle_gain = [r['gain_over_lower'] for r in records if r['uncertainty'] == 'rectangular']
    return {'status': 'completed', 'claim': 'UNVERIFIED', 'toy_problems': len(records),
            'coupled_mean_gain': float(np.mean(coupled_gain)), 'rectangular_mean_gain': float(np.mean(rectangle_gain)),
            'mechanism_gate_passed': bool(np.mean(coupled_gain) >= spec['minimum_worst_case_gain']),
            'archived_diagnostics': len(diagnostics), 'reason': 'optimization evidence is conditional on constructed worlds; no identified RNA probabilities or external outcomes'}


def computation_pilot(cfg: dict[str, Any], run: Path, smoke: bool) -> dict[str, Any]:
    """Replay aligned saved models; proxy acquisition costs never become GPU timings."""
    spec = cfg['computation']
    records, replay = [], []
    with zipfile.ZipFile(ROOT / cfg['paths']['encoder_archive']) as archive:
        for partition in spec['partitions'][:1 if smoke else None]:
            protocol = npz_member(archive, f'/rna_cold_training_20261102_v1/partitions/{partition}/protocol.npz')
            pairs, labels = protocol['test_pairs'], protocol['test_labels']
            if len(labels) > spec['maximum_replay_examples']:
                raise ValueError('archive exceeds prespecified replay cap')
            for seed in spec['seeds'][:1 if smoke else None]:
                suffix = f'/trials/p{partition}_raw_seed_expanded_masked_h64_s{seed}/predictions.npz'
                prefix = npz_member(archive, f'/{spec["encoder"]}_prefix' + suffix)
                full = npz_member(archive, f'/{spec["encoder"]}_windows' + suffix)
                if len(prefix['test']) != len(labels) or len(full['test']) != len(labels):
                    raise ValueError('prediction/protocol mismatch')
                cheap, expensive = prefix['test'], full['test']
                ap0, ap1 = reference_average_precision(labels, cheap), reference_average_precision(labels, expensive)
                if max(abs(ap0 - average_precision_score(labels, cheap)), abs(ap1 - average_precision_score(labels, expensive))) > 1e-10:
                    raise AssertionError('independent AP recomputation failed')
                records.append({'partition': partition, 'seed': seed, 'prefix_ap': ap0, 'full_ap': ap1, 'difference': ap1 - ap0})
                total_nodes = len(np.unique(pairs))
                for fraction in spec['node_budget_fractions'][:1 if smoke else None]:
                    for policy in ['uncertainty', 'group_size', 'score_cascade', 'random']:
                        acquired, revealed = acquire_shared_nodes(pairs, cheap, int(total_nodes * fraction), policy, seed)
                        output = cheap.copy()
                        output[revealed] = expensive[revealed]
                        row = {'partition': partition, 'seed': seed, 'policy': policy, 'budget_fraction': fraction,
                               'nodes_acquired': len(acquired), 'unique_nodes': total_nodes,
                               'expensive_pairs_revealed': int(revealed.sum()), 'pairs': len(pairs),
                               'ap': reference_average_precision(labels, output), 'delta_from_prefix': reference_average_precision(labels, output) - ap0,
                               'cost_scope': 'uniform cached-node proxy; no claim about wall-clock or partial-window execution'}
                        replay.append(row)
                        folder = run / 'C' / f'{partition}_{seed}_{fraction}_{policy}'
                        folder.mkdir(parents=True, exist_ok=True)
                        np.savez_compressed(folder / 'replay.npz', acquired=acquired, revealed=revealed, scores=output, labels=labels)
                LOG.info('C partition %d seed %d full-minus-prefix AP %.6f', partition, seed, ap1 - ap0)
    write_json(run / 'C_matched_models.json', records)
    write_json(run / 'C_acquisition_replay.json', replay)
    grouped = {p: float(np.mean([r['difference'] for r in records if r['partition'] == p])) for p in sorted({r['partition'] for r in records})}
    passed = bool(len(grouped) == len(spec['partitions']) and np.mean(list(grouped.values())) >= spec['minimum_full_ap_gain']
                  and np.mean(np.asarray(list(grouped.values())) > 0) + 1e-9 >= spec['required_positive_partition_fraction'])
    return {'status': 'completed', 'claim': 'UNVERIFIED', 'full_quality_gate_passed': passed,
            'tested_pooling_branch_claim': 'SUPPORTED WITH CAVEAT' if passed else 'UNSUPPORTED',
            'mean_full_ap_gain': float(np.mean(list(grouped.values()))), 'partition_differences': grouped,
            'matched_model_pairs': len(records), 'proxy_replays': len(replay),
            'reason': 'archived development scores and uniform cost replay do not test new computation algorithm or GPU savings'}


def mutation_pilot(cfg: dict[str, Any], run: Path) -> dict[str, Any]:
    """Apply the measured-label feasibility gate to the retrieved primary source."""
    path = ROOT / cfg['paths']['raw_dir'] / 'copomus.xml'
    if not path.exists():
        return {'status': 'unverified', 'claim': 'UNVERIFIED', 'reason': 'primary mutation source unavailable'}
    inventory = mutation_inventory(path.read_text(encoding='utf-8'))
    write_json(run / 'D_mutation_inventory.json', inventory)
    passed = (inventory['parent_pairs'] >= cfg['mutation']['minimum_parent_pairs'] and
              inventory['rna1_families'] >= cfg['mutation']['minimum_families'] and
              inventory['measured_four_state_response_columns_in_design_tables'] and
              inventory['unsuccessful_rescue_outcomes_in_design_tables'])
    return {'status': 'feasibility_completed', 'claim': 'UNVERIFIED', 'data_gate_passed': bool(passed),
            'designs': inventory['designs'], 'parent_pairs': inventory['parent_pairs'],
            'families': inventory['rna1_families'],
            'reason': 'retrieved design tables lack four measured response values and failed-rescue outcomes; no graph-transfer fit performed'}


def assay_pilot(cfg: dict[str, Any], sources: dict[str, Any], run: Path) -> dict[str, Any]:
    """Check metadata crossings without treating record absence as an assay outcome."""
    rows = sources['primary']
    design = assay_design(cell for row in rows for cell in row['cells'])
    pair_designs = [assay_design(row['cells']) for row in rows if len(row['cells']) > 1]
    design['same_pair_crossed_rectangles'] = sum(d['crossed_rectangles'] > 0 for d in pair_designs)
    design['pairs_with_multiple_annotated_cells'] = len(pair_designs)
    design['scope'] = 'method annotation groups may combine assays; broad tissue strings are not resolved cell states'
    path = ROOT / cfg['paths']['raw_dir'] / 'rime_metadata.json'
    if path.exists():
        metadata = json.loads(path.read_text(encoding='utf-8'))
        design['public_rime_files'] = [{'key': f['key'], 'size': f.get('size'), 'checksum': f.get('checksum')}
                                       for f in metadata.get('files', [])]
    write_json(run / 'E_assay_design.json', design)
    necessary_gate = design['same_pair_crossed_rectangles'] >= cfg['assay']['minimum_same_pair_crossed_cells']
    return {'status': 'feasibility_completed', 'claim': 'UNVERIFIED', 'necessary_design_gate_passed': necessary_gate,
            **{k: design[k] for k in ['assays', 'contexts', 'observed_cells', 'connected_components',
                                      'additive_design_rank', 'crossed_rectangles', 'same_pair_crossed_rectangles']},
            'reason': 'metadata crossings do not supply measured negative/non-detection outcomes or identify latent biology; no transport fit performed'}


def main() -> None:
    """Run every feasible stage while preserving explicit incomplete claim status."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_five_ideas.yaml')
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    config_path = ROOT / args.config
    cfg = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    set_seed(cfg['seed'])
    run = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    if args.smoke:
        run = run / 'smoke'
    run.mkdir(parents=True, exist_ok=True)
    if (run / 'summary.json').exists():
        raise RuntimeError('preserve existing run; choose a new version')
    setup_logging('INFO', log_file=run / 'tests.log')
    manifest = {'config_sha256': digest(config_path), 'design_sha256': digest(ROOT / cfg['design_file']),
                'code': {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__), ROOT / 'src/graph/five_ideas.py']},
                'archives': {key: digest(ROOT / cfg['paths'][key]) for key in ['reliable_archive', 'encoder_archive']},
                'command': sys.argv, 'python': sys.version, 'platform': platform.platform(),
                'device': cfg['evaluation']['device'], 'seed': cfg['seed'], 'smoke': args.smoke,
                'scope': 'new structural/synthetic pilots and archive replay; no new GPU neural fits'}
    raw = ROOT / cfg['paths']['raw_dir']
    manifest['source_inputs'] = {name: digest(raw / name) for name in
        cfg['sources']['npinter_files'] + ['copomus.xml', 'rime_metadata.json'] if (raw / name).exists()}
    with zipfile.ZipFile(ROOT / cfg['paths']['encoder_archive']) as archive:
        manifest['archived_test_sizes'] = {str(p): len(npz_member(archive,
            f'/rna_cold_training_20261102_v1/partitions/{p}/protocol.npz')['test_labels'])
            for p in cfg['computation']['partitions']}
        if max(manifest['archived_test_sizes'].values()) > cfg['computation']['maximum_replay_examples']:
            raise ValueError('preflight: archive exceeds resource guard')
    write_json(run / 'manifest.json', manifest)
    (run / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False), encoding='utf-8')
    (run / 'links_report.txt').write_text('Design: ' + cfg['design_file'] + '\nPrimary source URLs and hashes: ../source_receipts.json (smoke) or source_receipts.json\nNo biological discovery or global novelty certificate.\n', encoding='utf-8')
    start = time.perf_counter()
    results: dict[str, Any] = {'status': 'running', 'smoke': args.smoke}
    write_json(run / 'summary.json', results)
    try:
        results['A_reference'] = source_reference(cfg, args.smoke)
        sources = prepare_sources(cfg, run)
        results['A'] = source_pilot(cfg, sources, run, args.smoke)
        write_json(run / 'summary.json', results)
        results['B'] = ranking_pilot(cfg, run, args.smoke)
        write_json(run / 'summary.json', results)
        results['C'] = computation_pilot(cfg, run, args.smoke)
        write_json(run / 'summary.json', results)
        results['D'] = mutation_pilot(cfg, run)
        results['E'] = assay_pilot(cfg, sources, run)
        results.update(status='smoke_passed' if args.smoke else 'completed_feasible_stages',
                       elapsed_seconds=time.perf_counter() - start, gpu_neural_fits=0)
    except Exception as exc:
        results.update(status='failed', error=f'{type(exc).__name__}: {exc}', elapsed_seconds=time.perf_counter() - start)
        write_json(run / 'summary.json', results)
        raise
    write_json(run / 'summary.json', results)
    LOG.info('Finished %s: A=%s B=%s C=%s D=%s E=%s', results['status'],
             *[results[k]['claim'] for k in 'ABCDE'])


if __name__ == '__main__':
    main()
