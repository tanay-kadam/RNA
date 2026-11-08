"""Freeze an alias-aware, publication-separated RNA discovery pilot dataset."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit_rna_candidate_sources import identifier_keys, endpoint_matches
from scripts.build_kg_explorer import registry_names
from src.datasets.evidence import publication_ids
from src.datasets.npinter import iter_npinter_rows
from src.graph.evidence import classify_evidence
from src.graph.reliable_discovery import pair_key, sample_unlabeled, source_partitions
from src.models.rna_pairing import unary_composition
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def resolve_endpoint(accession: str, name: str, kind: str, aliases: dict[str, set[int]],
                     types: np.ndarray, prefixes: list[str]) -> int | None:
    """Prefer accessions; names cannot override a missing/conflicting accession match."""
    hits: set[int] = set()
    for key in identifier_keys(accession or name, prefixes):
        hits.update(aliases.get(key, set()))
    hits = {i for i in hits if kind == 'ncRNA' or types[i] in {kind, 'ncRNA'}}
    if len(hits) != 1:
        return None
    return next(iter(hits))


def prepare(cfg: dict[str, Any], config_path: Path) -> dict[str, Any]:
    """Create a new dataset and fail explicit gates without rewriting old studies."""
    out = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'prepared.json').exists():
        prior = json.loads((out / 'prepared.json').read_text())
        if prior['config_sha256'] != digest(config_path):
            raise RuntimeError('configuration changed; use a new run version')
        return prior
    setup_logging('INFO', log_file=out / 'prepare.log')
    coverage_path = ROOT / cfg['paths']['coverage']
    coverage = json.loads(coverage_path.read_text())
    if coverage.get('rna_fm_used') is not True:
        raise ValueError('verified RNA-FM coverage required')
    source_path = ROOT / cfg['paths']['source_config']
    source = yaml.safe_load(source_path.read_text())
    manifest = {str(p.relative_to(ROOT)): digest(p) for p in [config_path, coverage_path,
                ROOT / cfg['design_file'], ROOT / cfg['paths']['nodes'], source_path,
                ROOT / cfg['paths']['covered_inputs'], ROOT / cfg['paths']['sequence_bank'],
                ROOT / cfg['paths']['registry'], Path(__file__),
                ROOT / 'src/graph/reliable_discovery.py', ROOT / 'src/models/reliable_discovery.py']}
    write_json(out / 'plan.json', {'config': cfg, 'files_sha256': manifest,
               'test_accessed': False, 'scope': 'real features and evidence; controlled simulations'})
    (out / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    with (ROOT / cfg['paths']['nodes']).open() as handle:
        original_nodes = list(csv.DictReader(handle, delimiter='\t'))
    with np.load(ROOT / cfg['paths']['covered_inputs']) as data:
        features = data['rna_features'].copy()
        original_ids = data['original_ids'][:len(features)].copy()
        types = data['subtypes'][:len(features)].copy()
        sequence_groups = data['sequence_groups'].copy()
        inherited_pairs = set(map(tuple, data['rri'].tolist()))
    nodes = [original_nodes[int(i)] for i in original_ids]
    names = registry_names(ROOT / cfg['paths']['registry'], cfg['data']['taxonomy_id'])
    aliases: dict[str, set[int]] = defaultdict(set)
    for i, node in enumerate(nodes):
        for value in [node['node_id'], node['name'], names.get(node['node_id'], '')]:
            for key in identifier_keys(value, cfg['data']['version_prefixes']):
                aliases[key].add(i)
    counts = Counter()
    ledger: dict[tuple[int, int], dict[str, Any]] = {}
    forbidden: set[tuple[int, int]] = set(inherited_pairs)
    for filename in source['graph']['npinter_files']:
        path = ROOT / source['paths']['npinter_dir'] / filename
        manifest[str(path.relative_to(ROOT))] = digest(path)
        for edge in iter_npinter_rows(path):
            counts['raw_rows'] += 1
            if edge.organism != cfg['data']['organism'] or edge.pair_category.casefold() != 'rna-rna':
                continue
            if any(t not in cfg['data']['allowed_types'] for t in [edge.mol_a_type, edge.mol_b_type]):
                continue
            possible_a = endpoint_matches(edge.mol_a_id, edge.mol_a_name, aliases, cfg['data']['version_prefixes'])
            possible_b = endpoint_matches(edge.mol_b_id, edge.mol_b_name, aliases, cfg['data']['version_prefixes'])
            forbidden.update(pair_key(a, b) for a in possible_a for b in possible_b if a != b)
            a = resolve_endpoint(edge.mol_a_id, edge.mol_a_name, edge.mol_a_type, aliases,
                                 types, cfg['data']['version_prefixes'])
            b = resolve_endpoint(edge.mol_b_id, edge.mol_b_name, edge.mol_b_type, aliases,
                                 types, cfg['data']['version_prefixes'])
            if a is None or b is None or a == b:
                counts['unresolved_or_self_rows'] += 1
                continue
            key = pair_key(a, b)
            forbidden.add(key)
            if any(nodes[i]['node_id'] in cfg['data']['quarantine'] for i in key):
                counts['quarantined_rows'] += 1
                continue
            tier = classify_evidence(edge.data_source, edge.methods, edge.level)
            pubs = publication_ids(edge.pubmed)
            record = ledger.setdefault(key, {'a': key[0], 'b': key[1], 'publications': set(),
                      'eligible_publications': set(), 'events': {}, 'tiers': set(), 'raw_rows': 0})
            record['raw_rows'] += 1
            record['publications'].update(pubs)
            record['tiers'].add(tier)
            if tier in cfg['data']['evidence_tiers']:
                record['eligible_publications'].update(pubs)
            event = edge.interaction_id + '|' + ','.join(pubs)
            witness = record['events'].setdefault(event, {'interaction_id': edge.interaction_id,
                      'publications': list(pubs), 'tier': tier, 'method': edge.methods,
                      'context': edge.tissue_or_cell, 'files': set()})
            witness['files'].add(filename)
        LOG.info('Scanned %s: %d mapped pairs', filename, len(ledger))
    rows = []
    for key in sorted(ledger):
        row = ledger[key]
        rows.append({**row, 'publications': sorted(row['publications']),
                     'eligible_publications': sorted(row['eligible_publications']),
                     'tiers': sorted(row['tiers']),
                     'events': [{**v, 'files': sorted(v['files'])} for v in row['events'].values()]})
    write_json(out / 'source_ledger.json', rows)
    primary = [r for r in rows if r['eligible_publications']]
    if not primary:
        raise ValueError('no primary pairs with publication provenance')
    degrees = np.zeros(len(nodes), dtype=int)
    for a, b in forbidden:
        degrees[a] += 1
        degrees[b] += 1
    bank = json.loads((ROOT / cfg['paths']['sequence_bank']).read_text())
    if len(bank['sequences']) != len(features):
        raise ValueError('sequence bank alignment mismatch')
    composition = unary_composition(bank['sequences'], bank['arms'])
    type_order = sorted(set(map(str, types)))
    type_features = np.asarray([[t == label for label in type_order] for t in types], dtype=np.float32)
    x = np.concatenate([features, composition, type_features], 1)
    np.savez_compressed(out / 'rna_inputs.npz', x=x, original_ids=original_ids,
                        types=types, sequence_groups=sequence_groups, degrees=degrees,
                        fm=features, log_length=composition[:, 0])
    write_json(out / 'nodes.json', nodes)
    feasibility = []
    for seed in cfg['data']['partition_seeds']:
        folder = out / 'partitions' / str(seed)
        folder.mkdir(parents=True, exist_ok=True)
        phases, receipt = source_partitions(primary, cfg['data']['fractions'], seed)
        write_json(folder / 'publication_split.json', receipt)
        rng = np.random.default_rng(seed)
        arrays: dict[str, np.ndarray] = {}
        phase_counts = {}
        phase_publications = {}
        used: set[tuple[int, int]] = set()
        phase_pairs = {}
        by_pair = {pair_key(r['a'], r['b']): r for r in primary}
        for phase, cap in zip(['train', 'validation', 'test'], cfg['data']['max_positive_pairs']):
            keys = sorted(key for key, value in phases.items() if value == phase)
            phase_counts[phase] = len(keys)
            phase_publications[phase] = len({p for k in keys for p in by_pair[k]['publications']})
            rng.shuffle(keys)
            keys = keys[:cap]
            phase_pairs[phase] = np.asarray(keys, dtype=np.int64).reshape(-1, 2)
        train_all = phase_pairs['train']
        cut = int(len(train_all) * cfg['data']['supervised_fraction'])
        arrays['message_pairs'] = train_all[cut:]
        phase_pairs['train'] = train_all[:cut]
        for phase in ['train', 'validation', 'test']:
            positives = phase_pairs[phase]
            negatives = sample_unlabeled(positives, types, degrees, forbidden, rng,
                                         cfg['data']['degree_bins'], used)
            used.update(map(tuple, negatives.tolist()))
            arrays[phase + '_pairs'] = np.concatenate([positives, negatives])
            arrays[phase + '_labels'] = np.r_[np.ones(len(positives)), np.zeros(len(negatives))].astype(np.float32)
            weights = [len(by_pair[tuple(k)]['events']) for k in positives]
            arrays[phase + '_events'] = np.r_[weights, np.zeros(len(negatives))].astype(np.float32)
            arrays[phase + '_publications'] = np.asarray([
                '|'.join(by_pair[tuple(k)]['publications']) for k in positives] + [''] * len(negatives))
            component_ids = [receipt['publication_component_ids'][by_pair[tuple(k)]['publications'][0]] for k in positives]
            arrays[phase + '_groups'] = np.asarray(component_ids + component_ids)
        train_nodes = np.unique(np.r_[train_all.ravel(), arrays['train_pairs'].ravel()])
        mean, std = x[train_nodes].mean(0), x[train_nodes].std(0)
        std[std < 1e-6] = 1
        arrays['mean'], arrays['std'], arrays['training_nodes'] = mean, std, train_nodes
        np.savez_compressed(folder / 'data.npz', **arrays)
        actual = {phase: int(len(phase_pairs[phase])) for phase in phase_pairs}
        gate = all(actual[p] >= minimum for p, minimum in zip(
                   ['train', 'validation', 'test'], cfg['data']['min_positive_pairs']))
        gate = gate and all(phase_publications[p] >= minimum for p, minimum in zip(
                           ['train', 'validation', 'test'], cfg['data']['min_publications']))
        entry = {'partition': seed, 'passed': gate, 'available_pairs': phase_counts,
                 'supervised_positive_pairs': actual, 'publications': phase_publications,
                 'publication_components': receipt['publication_components'],
                 'largest_component_assertions': receipt['largest_component_assertions'],
                 'message_pairs': len(arrays['message_pairs']),
                 'source_disjoint': True, 'entity_disjoint': False,
                 'data_sha256': digest(folder / 'data.npz')}
        feasibility.append(entry)
        LOG.info('Partition %d: %s', seed, entry)
    result = {'status': 'prepared', 'config_sha256': digest(config_path),
              'counts': dict(counts), 'mapped_pairs': len(rows), 'primary_pairs': len(primary),
              'known_forbidden_pairs': len(forbidden), 'feasibility': feasibility,
              'natural_identity_truth_available': False, 'biological_negative_truth_available': False,
              'publication_provenance_available': True,
              'all_gates_passed': all(r['passed'] for r in feasibility)}
    write_json(out / 'input_manifest.json', manifest)
    write_json(out / 'prepared.json', result)
    write_json(out / 'summary.json', result)
    (out / 'links_report.txt').write_text('Plan: ' + cfg['design_file'] + '\n'
        'Real RNA features and publication-separated records; identity/capture/verification truth is simulated.\n')
    return result


def main() -> None:
    """Prepare the configured immutable discovery suite."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    path = ROOT / args.config
    cfg = yaml.safe_load(path.read_text())
    set_seed(cfg['seed'])
    print(json.dumps(prepare(cfg, path)))


if __name__ == '__main__':
    main()
