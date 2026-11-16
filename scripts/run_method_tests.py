"""Prepare, fit and evaluate five bounded RNA methodology prototypes."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
from scipy import sparse
from scipy.special import expit
from sklearn.decomposition import PCA
from sklearn.metrics import average_precision_score, roc_auc_score
import torch
import torch.nn.functional as F
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.method_tests import (ArmPredictor, EditPredictor, FamilyPredictor, SitePredictor,
    assign_unreported, edit_quartets, family_neighborhoods, interval_predecessors, onehot_local,
    quartet_contrast, seed_sites, small_network)
from src.models.rna_pairing import SeedEvidence, unary_composition
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
TASKS = ['edit', 'arm', 'family', 'sampling', 'sites']


def digest(path: Path) -> str:
    """Hash a file without loading it in memory."""
    value = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''): value.update(chunk)
    return value.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Write finite reproducible JSON records."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def standardize(arrays: dict[str, np.ndarray], key: str, mask: np.ndarray | None = None) -> dict[str, np.ndarray]:
    """Fit an affine transform on training records only."""
    train = arrays['train_' + key]
    selected = train if mask is None else train[mask]
    mean = selected.astype(np.float64).mean(0).astype(np.float32)
    std = selected.astype(np.float64).std(0).astype(np.float32); std[std < 1e-5] = 1
    for phase in ['train', 'val', 'test']:
        arrays[phase + '_' + key] = ((arrays[phase + '_' + key] - mean) / std).astype(np.float32)
    return {key + '_mean': mean, key + '_std': std}


def original_context(cfg: dict[str, Any], protocol: dict[str, np.ndarray], bank: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    """Compress genuine original-RNA features using training RNAs only."""
    data = np.load(ROOT / cfg['inputs']['graph'])
    raw = data['rna_features']; warm = protocol['warm_nodes']; count = len(bank['sequences'])
    if len(raw) != count: raise ValueError('feature/sequence node order differs')
    mean, std = raw[warm].mean(0), raw[warm].std(0); std[std < 1e-6] = 1
    pca = PCA(n_components=cfg['training']['pca_components'], random_state=cfg['seed'])
    pca.fit((raw[warm] - mean) / std)
    z = pca.transform((raw - mean) / std).astype(np.float32)
    zstd = z[warm].std(0); zstd[zstd < 1e-6] = 1; z /= zstd
    edges = protocol['message_rri']
    a, b = edges[:, 0], edges[:, 1]
    adjacency = sparse.coo_matrix((np.ones(2 * len(edges)), (np.r_[a, b], np.r_[b, a])), shape=(count, count)).tocsr()
    degrees = np.asarray(adjacency.sum(1)).ravel()
    context = np.asarray(adjacency @ z) / np.maximum(degrees[:, None], 1)
    unary = unary_composition(bank['sequences'], bank['arms'])
    umean, ustd = unary[warm].mean(0), unary[warm].std(0); ustd[ustd < 1e-6] = 1
    nodes = np.c_[z, (unary - umean) / ustd].astype(np.float32)
    combined = np.c_[nodes, context].astype(np.float32)
    transforms = {'rna_mean': mean, 'rna_std': std, 'pca_components': pca.components_, 'pca_mean': pca.mean_,
                  'pca_output_std': zstd, 'unary_mean': umean, 'unary_std': ustd}
    return nodes, combined, transforms


def witness_list(pair: np.ndarray, bank: dict[str, Any], maximum: int) -> list[tuple[int, int, str]]:
    """Keep complete deduplicated accession-mapped arm/orientation alternatives."""
    a, b = map(int, pair)
    output = [(q, t, m) for q, t in [(a, b), (b, a)] for m in sorted(set(bank['arms'][q]))]
    if len(output) > maximum: raise ValueError('configured witness maximum would truncate mapped arms')
    return output


def prepare_edit(cfg: dict[str, Any], common: dict[str, np.ndarray], protocol: dict[str, np.ndarray],
                 bank: dict[str, Any], folder: Path) -> None:
    """Prepare local windows and audited synthetic quartets without pseudo-labels."""
    fc, ec = cfg['features'], cfg['edit']; width = 4 * (fc['local_guide_length'] + fc['local_window'])
    arrays, coverage, metadata = {}, {}, {}
    for pi, phase in enumerate(['train', 'val', 'test']):
        pairs = protocol[phase + '_pairs']; n = len(pairs)
        local = np.zeros((n, fc['maximum_witnesses'], width), dtype=np.float32)
        mask = np.zeros(local.shape[:2], dtype=bool)
        quartets, records = [], []
        for row, pair in enumerate(pairs):
            for w, (q, t, guide) in enumerate(witness_list(pair, bank, fc['maximum_witnesses'])):
                intervals, features = seed_sites(guide, bank['sequences'][t], fc['seed_start'], fc['seed_end'], cfg['sites']['flank'])
                if len(intervals):
                    chosen = int(np.argmax(features[:, :4] @ np.arange(4)))
                    anchor = int(intervals[chosen, 0] + (np.argmax(features[chosen, :4]) // 2))
                    local[row, w] = onehot_local(guide, bank['sequences'][t], anchor,
                        fc['local_guide_length'], fc['local_window'], fc['local_left']); mask[row, w] = True
                if len(quartets) >= ec['maximum_quartets']: continue
                generated, trace = edit_quartets(guide, bank['sequences'][t], fc, ec['maximum_quartets_per_pair'],
                                               cfg['seed'] + pi * 100000 + row * 7 + w)
                for values, record in zip(generated, trace):
                    if len(quartets) >= ec['maximum_quartets']: break
                    quartets.append(values); records.append({**record, 'pair_row': row, 'guide_node': q,
                                                            'target_node': t, 'guide': guide})
        arrays.update({phase + '_base': common[phase + '_base'], phase + '_local': local,
                       phase + '_mask': mask, phase + '_quartets': np.array(quartets, dtype=np.float32).reshape(-1, 8, width),
                       phase + '_labels': protocol[phase + '_labels'], phase + '_pairs': pairs})
        coverage[phase] = {'pairs': n, 'with_local_match': int(mask.any(-1).sum()), 'quartets': len(quartets),
                           'quartet_pairs': len({r['pair_row'] for r in records})}
        metadata[phase] = records
    if coverage['train']['quartets'] < ec['minimum_quartets']: raise ValueError('too few valid training quartets')
    np.savez_compressed(folder / 'inputs.npz', **arrays)
    write_json(folder / 'coverage.json', coverage); write_json(folder / 'quartet_metadata.json', metadata)


def prepare_arm(cfg: dict[str, Any], common: dict[str, np.ndarray], protocol: dict[str, np.ndarray],
                saved: dict[str, Any], bank: SeedEvidence, folder: Path) -> None:
    """Prepare coherent complete records and matched arm-specific references."""
    fc = cfg['features']; arrays, raw_arrays, coverage = {}, {}, {}
    for phase in ['train', 'val', 'test']:
        pairs = protocol[phase + '_pairs']; n = len(pairs); wmax, d = fc['maximum_witnesses'], fc['decoys']
        real = np.zeros((n, wmax, 12), dtype=np.float32)
        refs = np.zeros((n, wmax, d, 12), dtype=np.float32); mask = np.zeros((n, wmax), dtype=bool)
        for row, pair in enumerate(pairs):
            for w, (_, target, guide) in enumerate(witness_list(pair, saved, wmax)):
                real[row, w] = bank.scan(target, guide); mask[row, w] = True
                refs[row, w] = [bank.scan(target, m) for m in bank.scrambled[guide]]
        mean, sd = refs.mean(-2), refs.std(-2, ddof=1)
        null = np.concatenate([real, mean, sd, np.clip((real - mean) / np.maximum(sd, .1), -10, 10)], -1)
        aggregate = real.max(1); aggregate_refs = refs.max(1)
        mu, sigma = aggregate_refs.mean(1), aggregate_refs.std(1, ddof=1)
        legacy = np.c_[aggregate, mu, sigma, np.clip((aggregate - mu) / np.maximum(sigma, .1), -10, 10)]
        raw_arrays.update({phase + '_real': real, phase + '_references': refs, phase + '_null': null,
                           phase + '_aggregate': aggregate, phase + '_legacy': legacy})
        arrays.update({phase + '_base': common[phase + '_base'][:, :-12], phase + '_mask': mask,
                       phase + '_labels': protocol[phase + '_labels'], phase + '_pairs': pairs})
        hybrid = ~np.any(np.all(np.isclose(real, aggregate[:, None], atol=1e-8, rtol=1e-6), -1) & mask, -1) & mask.any(-1)
        coverage[phase] = {'pairs': n, 'mapped': int(mask.any(-1).sum()), 'multiple': int((mask.sum(-1) > 1).sum()),
                           'hybrid': int(hybrid.sum())}
        arrays[phase + '_hybrid'] = hybrid
    valid = arrays['train_mask']; original = raw_arrays['train_real'][valid].astype(np.float64)
    mean, std = original.mean(0).astype(np.float32), original.std(0).astype(np.float32); std[std < 1e-5] = 1
    transforms = {'raw_mean': mean, 'raw_std': std}
    for key in ['null', 'legacy']:
        transforms.update(standardize(raw_arrays, key, valid if key == 'null' else None))
    for phase in ['train', 'val', 'test']:
        real, refs = raw_arrays[phase + '_real'], raw_arrays[phase + '_references']
        arrays[phase + '_raw'] = np.pad((real - mean) / std, ((0, 0), (0, 0), (0, 36)))
        arrays[phase + '_references'] = np.pad((refs - mean) / std, ((0, 0), (0, 0), (0, 0), (0, 36)))
        arrays[phase + '_aggregate'] = np.pad((raw_arrays[phase + '_aggregate'] - mean) / std, ((0, 0), (0, 36)))
        arrays[phase + '_null_features'] = raw_arrays[phase + '_null']
        arrays[phase + '_legacy'] = raw_arrays[phase + '_legacy']
    np.savez_compressed(folder / 'inputs.npz', **arrays); np.savez_compressed(folder / 'transforms.npz', **transforms)
    write_json(folder / 'coverage.json', coverage)


def prepare_family(cfg: dict[str, Any], common: dict[str, np.ndarray], protocol: dict[str, np.ndarray],
                   bank: dict[str, Any], folder: Path) -> None:
    """Build equal neighborhoods and valid overlapping family constraints."""
    fc = cfg['features']; nc = cfg['family']
    neighborhood = family_neighborhoods(protocol['message_rri'], bank['arms'], nc['neighbors'], cfg['seed'], fc['seed_start'], fc['seed_end'])
    arrays = {'nodes': common['nodes'], **neighborhood}
    for phase in ['train', 'val', 'test']:
        arrays.update({phase + '_pairs': protocol[phase + '_pairs'], phase + '_labels': protocol[phase + '_labels'],
                       phase + '_channels': common[phase + '_base'][:, -12:]})
    np.savez_compressed(folder / 'inputs.npz', **arrays)
    repeated = ((neighborhood['membership'].sum(-1) > 1) & neighborhood['known']).any(-1)
    write_json(folder / 'coverage.json', {'nodes': len(bank['arms']), 'with_neighbor': int(neighborhood['mask'].any(-1).sum()),
        'with_repeated_known_seed_in_sampled_neighborhood': int(repeated.sum()), 'cap': nc['cap'],
        'operator': 'simultaneous feasible contraction; not an exact KL projection'})


def symmetric_base(pairs: np.ndarray, representations: np.ndarray, bank: SeedEvidence) -> np.ndarray:
    """Build symmetric original-RNA context and full-sequence seed covariates."""
    a, b = representations[pairs[:, 0]], representations[pairs[:, 1]]
    observed, _ = bank.features(pairs)
    return np.c_[a * b, np.abs(a - b), observed].astype(np.float32)


def orient_mapped(pairs: np.ndarray, arms: list[list[str]]) -> tuple[np.ndarray, np.ndarray]:
    """Orient pairs toward a mapped miRNA without changing pair membership."""
    selected, rows = [], []
    for i, (a, b) in enumerate(pairs):
        a, b = int(a), int(b)
        if not arms[a] and not arms[b]: continue
        if not arms[a] or (bool(arms[b]) and b < a): a, b = b, a
        selected.append((a, b)); rows.append(i)
    return np.array(selected, dtype=np.int64).reshape(-1, 2), np.array(rows, dtype=np.int64)


def alternate_candidates(positive: np.ndarray, warm: np.ndarray, cold: np.ndarray, forbidden: set[tuple[int, int]],
                         subtypes: np.ndarray, nuisance: np.ndarray, seed: int) -> np.ndarray:
    """Create a fixed nuisance-matched evaluation pool without fitting on outcomes."""
    rng = np.random.default_rng(seed); chosen = []; used = set(); warm_set = set(map(int, warm)); cold_set = set(map(int, cold))
    for g, t in positive:
        if int(t) not in warm_set | cold_set: raise ValueError('target is outside declared evaluation partitions')
        candidates = warm if int(t) in warm_set else cold
        pool = [int(v) for v in candidates if subtypes[v] == subtypes[t] and v != g and
                tuple(sorted((int(g), int(v)))) not in forbidden and (int(g), int(v)) not in used]
        if not pool: raise ValueError('no alternate evaluation candidate')
        costs = np.abs(nuisance[pool] - nuisance[t]).mean(-1)
        order = np.argsort(costs, kind='stable'); shortlist = order[:max(1, int(np.sqrt(len(order))))]
        selected = pool[int(rng.choice(shortlist))]; used.add((int(g), selected)); chosen.append((int(g), selected))
    return np.r_[positive, np.array(chosen, dtype=np.int64)]


def prepare_sampling(cfg: dict[str, Any], common: dict[str, np.ndarray], protocol: dict[str, np.ndarray],
                     saved: dict[str, Any], bank: SeedEvidence, representations: np.ndarray,
                     folder: Path, transforms: dict[str, np.ndarray]) -> None:
    """Construct a common cohort and independently audited unreported-pair samples."""
    sc = cfg['sampling']; graph = np.load(ROOT / cfg['inputs']['graph']); arms = saved['arms']; sequences = saved['sequences']
    forbidden = {tuple(sorted(map(int, pair))) for pair in graph['rri']}
    raw_nuisance = np.array([[np.log1p(len(s)), (s.count('G') + s.count('C')) / len(s),
                              s.count('A') / len(s), s.count('U') / len(s)] for s in sequences], dtype=np.float32)
    warm = protocol['warm_nodes']; mu, sd = raw_nuisance[warm].mean(0), raw_nuisance[warm].std(0); sd[sd < 1e-5] = 1
    nuisance = (raw_nuisance - mu) / sd
    length_edges = np.quantile(raw_nuisance[warm, 0], np.linspace(0, 1, sc['length_bins'] + 1)[1:-1])
    gc_edges = np.quantile(raw_nuisance[warm, 1], np.linspace(0, 1, sc['gc_bins'] + 1)[1:-1])
    rna_subtypes = graph['subtypes'][:len(sequences)]
    if len(rna_subtypes) != len(sequences): raise ValueError('RNA subtype prefix is incomplete')
    _, type_codes = np.unique(rna_subtypes.astype(str), return_inverse=True)
    stratum = type_codes.astype(np.int64) * (sc['length_bins'] * sc['gc_bins'])
    stratum += np.searchsorted(length_edges, raw_nuisance[:, 0]) * sc['gc_bins'] + np.searchsorted(gc_edges, raw_nuisance[:, 1])
    oriented, rows = orient_mapped(protocol['train_pairs'], arms)
    positives = oriented[protocol['train_labels'][rows] == 1]
    if len(positives) < sc['minimum_pairs']: raise ValueError('insufficient sampling cohort')
    arrays, audits = {}, {}
    mean, std = transforms['base_mean'], transforms['base_std']
    for mi, mode in enumerate(sc['modes']):
        started = time.monotonic()
        negative, audit = assign_unreported(positives, forbidden, nuisance, stratum, mode, sc, cfg['seed'] + mi)
        pairs = np.r_[positives, negative]
        arrays[mode + '_train_pairs'] = pairs
        arrays[mode + '_train_base'] = (symmetric_base(pairs, representations, bank) - mean) / std
        arrays[mode + '_train_labels'] = np.r_[np.ones(len(positives)), np.zeros(len(negative))].astype(np.float32)
        audits[mode] = {**audit, 'wall_seconds': time.monotonic() - started}
    for pi, phase in enumerate(['val', 'test']):
        pairs, rows = orient_mapped(protocol[phase + '_pairs'], arms)
        labels = protocol[phase + '_labels'][rows]
        arrays.update({phase + '_pairs': pairs, phase + '_labels': labels, phase + '_base': common[phase + '_base'][rows]})
        alt = alternate_candidates(pairs[labels == 1], warm, protocol[phase + '_nodes'], forbidden, rna_subtypes, nuisance, cfg['seed'] + 800 + pi)
        arrays[phase + '_alternate_pairs'] = alt
        arrays[phase + '_alternate_labels'] = np.r_[np.ones(len(alt) // 2), np.zeros(len(alt) // 2)].astype(np.float32)
        arrays[phase + '_alternate_base'] = (symmetric_base(alt, representations, bank) - mean) / std
    arrays['strata'] = stratum; arrays['nuisance'] = nuisance
    np.savez_compressed(folder / 'inputs.npz', **arrays)
    write_json(folder / 'coverage.json', {'training_positives': len(positives), 'assignments': audits,
        'evaluation': {p: {'fixed_candidates': len(arrays[p + '_labels']), 'alternate_candidates': len(arrays[p + '_alternate_labels'])} for p in ['val', 'test']},
        'scope': 'recorded versus unreported; per-guide strata imply corresponding seed-family marginals; exact assignment is established optimization'})


def pack_site_record(guide: str, target: str, cfg: dict[str, Any], seed: int) -> tuple[np.ndarray, ...]:
    """Pack deterministic candidate intervals and coordinate-shuffled controls."""
    fc, sc = cfg['features'], cfg['sites']; maximum = sc['maximum_sites']
    intervals, features = seed_sites(guide, target, fc['seed_start'], fc['seed_end'], sc['flank'])
    total = len(intervals); rng = np.random.default_rng(seed)
    if total > maximum:
        priorities = features[:, :4] @ np.arange(4)
        ordered = np.lexsort((rng.random(total), -priorities))[:maximum]
        ordered = sorted(ordered, key=lambda i: (intervals[i, 1], intervals[i, 0]))
        intervals, features = intervals[ordered], features[ordered]
    n = len(intervals)
    x = np.zeros((maximum, 10), dtype=np.float32); previous = np.zeros(maximum, dtype=np.int64)
    mask = np.zeros(maximum, dtype=bool); sx = x.copy(); sp = previous.copy()
    x[:n] = features; previous[:n] = interval_predecessors(intervals); mask[:n] = True
    shuffled_intervals, shuffled_features = [], []
    for (lo, hi), row in zip(intervals, features):
        length = int(hi - lo); begin = int(rng.integers(max(1, len(target) - length + 1)))
        shuffled_intervals.append((begin, begin + length))
        copied = row.copy(); copied[4] = begin / max(1, len(target) - 1); shuffled_features.append(copied)
    order = sorted(range(n), key=lambda i: (shuffled_intervals[i][1], shuffled_intervals[i][0]))
    if n:
        si = np.array([shuffled_intervals[i] for i in order], dtype=np.int64)
        sx[:n] = np.array([shuffled_features[i] for i in order]); sp[:n] = interval_predecessors(si)
    overlap = any(previous[i] < i for i in range(n))
    return x, previous, mask, sx, sp, np.array([total, n, int(overlap)], dtype=np.int64)


def prepare_sites(cfg: dict[str, Any], common: dict[str, np.ndarray], protocol: dict[str, np.ndarray],
                  saved: dict[str, Any], bank: SeedEvidence, folder: Path) -> None:
    """Prepare shared site records for exclusion and unconstrained pooling controls."""
    fc, sc = cfg['features'], cfg['sites']; arrays, coverage = {}, {}
    for pi, phase in enumerate(['train', 'val', 'test']):
        pairs = protocol[phase + '_pairs']; n = len(pairs)
        shape = (n, fc['maximum_witnesses'], sc['references'] + 1, sc['maximum_sites'])
        features = np.zeros(shape + (10,), dtype=np.float32); previous = np.zeros(shape, dtype=np.int64)
        mask = np.zeros(shape, dtype=bool); shuffled = features.copy(); shuffled_previous = previous.copy()
        arm_mask = np.zeros(shape[:2], dtype=bool); stats = np.zeros((n, shape[1], shape[2], 3), dtype=np.int64)
        for row, pair in enumerate(pairs):
            for w, (_, target, guide) in enumerate(witness_list(pair, saved, fc['maximum_witnesses'])):
                arm_mask[row, w] = True
                guides = [guide] + bank.scrambled[guide][:sc['references']]
                for r, sequence in enumerate(guides):
                    packed = pack_site_record(sequence, saved['sequences'][target], cfg, cfg['seed'] + pi * 100000 + row * 17 + w * 3 + r)
                    features[row, w, r], previous[row, w, r], mask[row, w, r], shuffled[row, w, r], shuffled_previous[row, w, r], stats[row, w, r] = packed
        arrays.update({phase + '_base': common[phase + '_base'], phase + '_features': features,
            phase + '_previous': previous, phase + '_mask': mask, phase + '_shuffled_features': shuffled,
            phase + '_shuffled_previous': shuffled_previous, phase + '_arm_mask': arm_mask,
            phase + '_labels': protocol[phase + '_labels'], phase + '_pairs': pairs,
            phase + '_overlap': stats[..., 0, 2].any(-1)})
        coverage[phase] = {'pairs': n, 'observed_sites': int(stats[:, :, 0, 0].sum()),
            'retained_observed_sites': int(stats[:, :, 0, 1].sum()), 'observed_records_truncated': int((stats[:, :, 0, 0] > sc['maximum_sites']).sum()),
            'pairs_with_overlap': int(arrays[phase + '_overlap'].sum())}
    length_scale = max(1., float(arrays['train_features'][..., 8].max()))
    for phase in ['train', 'val', 'test']:
        arrays[phase + '_features'][..., 8] /= length_scale
        arrays[phase + '_shuffled_features'][..., 8] /= length_scale
    np.savez_compressed(folder / 'inputs.npz', **arrays)
    write_json(folder / 'coverage.json', {**coverage, 'length_scale': length_scale, 'declared_footprint': 'strongest canonical seed interval, not measured Ago footprint'})


def prepare(cfg: dict[str, Any], root: Path) -> None:
    """Verify immutable inputs and build all bounded prototype cohorts."""
    if (root / 'prepared.json').exists(): raise RuntimeError('preserving completed preparation')
    coverage = json.loads((ROOT / cfg['inputs']['feature_coverage']).read_text())
    if coverage.get('rna_fm_used') is not True: raise ValueError('genuine RNA-FM receipt required')
    protocol = dict(np.load(ROOT / cfg['inputs']['protocol']))
    saved = json.loads((ROOT / cfg['inputs']['sequence_bank']).read_text())
    groups = np.load(ROOT / cfg['inputs']['groups'])['combined_groups']
    node_sets = [set(map(int, protocol[key + '_nodes'])) for key in ['warm', 'val', 'test']]
    if any(node_sets[i] & node_sets[j] for i in range(3) for j in range(i)): raise ValueError('node partitions overlap')
    group_sets = [set(map(int, groups[list(s)])) for s in node_sets]
    if any(group_sets[i] & group_sets[j] for i in range(3) for j in range(i)): raise ValueError('group partitions overlap')
    message = {tuple(sorted(map(int, pair))) for pair in protocol['message_rri']}
    for phase in ['train', 'val', 'test']:
        if message & {tuple(sorted(map(int, pair))) for pair in protocol[phase + '_pairs']}: raise ValueError('supervised query in topology')
    if not set(map(int, protocol['message_rri'].ravel())) <= node_sets[0]: raise ValueError('cold node in training topology')
    fc = cfg['features']; bank = SeedEvidence(saved['sequences'], saved['arms'], fc['prefix_length'], fc['decoys'], cfg['seed'])
    nodes, representations, transforms = original_context(cfg, protocol, saved)
    common = {'nodes': nodes}
    for phase in ['train', 'val', 'test']:
        LOG.info('Preparing shared covariates: %s', phase)
        common[phase + '_base'] = symmetric_base(protocol[phase + '_pairs'], representations, bank)
    transforms.update(standardize(common, 'base'))
    np.savez_compressed(root / 'common.npz', **common)
    np.savez_compressed(root / 'transforms.npz', **transforms)
    for task in TASKS:
        folder = root / task; folder.mkdir(exist_ok=True)
        (folder / 'links_report.txt').write_text((root / 'links_report.txt').read_text())
        LOG.info('Preparing %s', task)
        if task == 'edit': prepare_edit(cfg, common, protocol, saved, folder)
        elif task == 'arm': prepare_arm(cfg, common, protocol, saved, bank, folder)
        elif task == 'family': prepare_family(cfg, common, protocol, saved, folder)
        elif task == 'sampling': prepare_sampling(cfg, common, protocol, saved, bank, representations, folder, transforms)
        else: prepare_sites(cfg, common, protocol, saved, bank, folder)
        write_json(folder / 'status.json', {'status': 'prepared'})
    write_json(root / 'prepared.json', {'status': 'complete', 'tasks': TASKS,
        'rna_fm_used': True, 'group_boundaries_checked': True, 'supervised_queries_absent_from_topology': True,
        'input_sha256': {k: digest(ROOT / value) for k, value in cfg['inputs'].items()},
        'prepared_sha256': {task: digest(root / task / 'inputs.npz') for task in TASKS}})


def metric(labels: np.ndarray, logits: np.ndarray) -> dict[str, float]:
    """Evaluate the fixed observed/unreported candidate task."""
    return {'ap': float(average_precision_score(labels, logits)), 'auroc': float(roc_auc_score(labels, logits))}


def subset_metric(labels: np.ndarray, logits: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    """Report subgroup sizes even when discrimination metrics are undefined."""
    result: dict[str, Any] = {'candidates': int(mask.sum()), 'observed': int(labels[mask].sum())}
    if mask.any() and len(np.unique(labels[mask])) == 2: result.update(metric(labels[mask], logits[mask]))
    return result


def repeated_family_inputs(tensors: dict[str, torch.Tensor], repetitions: int) -> dict[str, torch.Tensor]:
    """Append known-family neighbor copies without removing original neighbors."""
    result = dict(tensors)
    known_neighbors = (tensors['membership'] & tensors['known'].unsqueeze(-1)).any(1)
    active = known_neighbors.any(-1)
    first = known_neighbors.to(torch.int64).argmax(-1, keepdim=True)
    copies = tensors['indices'].gather(1, first).expand(-1, repetitions)
    result['indices'] = torch.cat([tensors['indices'], copies], -1)
    result['mask'] = torch.cat([tensors['mask'], active[:, None].expand(-1, repetitions)], -1)
    for key in ['membership', 'shuffled_membership']:
        selected = tensors[key].gather(-1, first[:, None].expand(-1, tensors[key].shape[1], 1))
        selected = selected & active[:, None, None]
        result[key] = torch.cat([tensors[key], selected.expand(-1, -1, repetitions)], -1)
    return result


def paired_group_interval(labels: np.ndarray, candidate: np.ndarray, control: np.ndarray,
                           groups: np.ndarray, replicates: int, seed: int) -> list[float]:
    """Conditionally bootstrap head-group blocks with paired initialization scores."""
    rng = np.random.default_rng(seed); ids = np.unique(groups)
    indexes = [np.flatnonzero(groups == group) for group in ids]; differences = []
    for _ in range(replicates):
        selected = np.concatenate([indexes[i] for i in rng.integers(len(ids), size=len(ids))])
        if len(np.unique(labels[selected])) < 2: continue
        differences.append(np.mean([average_precision_score(labels[selected], a[selected]) - average_precision_score(labels[selected], b[selected])
                                    for a, b in zip(candidate, control)]))
    return list(map(float, np.quantile(differences, [.025, .975]))) if differences else []


def make_model(task: str, mode: str, arrays: dict[str, np.ndarray], cfg: dict[str, Any]) -> torch.nn.Module:
    """Instantiate a task's shared-width candidate or comparator."""
    tc = cfg['training']; h, dropout = tc['hidden'], tc['dropout']
    if task == 'edit': return EditPredictor(arrays['train_base'].shape[-1], arrays['train_local'].shape[-1], h, dropout, mode)
    if task == 'arm': return ArmPredictor(arrays['train_base'].shape[-1], h, dropout, mode)
    if task == 'family': return FamilyPredictor(arrays['nodes'].shape[-1], h, 12, dropout, mode, cfg['family']['cap'])
    if task == 'sampling': return small_network(arrays[mode + '_train_base'].shape[-1], h, dropout)
    return SitePredictor(arrays['train_base'].shape[-1], h, dropout, mode, cfg['sites']['score_bound'])


def tensor_inputs(arrays: dict[str, np.ndarray], device: torch.device) -> dict[str, torch.Tensor]:
    """Transfer numeric prepared covariates without rescaling or reshuffling."""
    return {k: torch.as_tensor(v, device=device) for k, v in arrays.items()}


def predict(model: torch.nn.Module, task: str, mode: str, a: dict[str, torch.Tensor], phase: str,
            alternate: bool = False) -> torch.Tensor:
    """Run the declared predictor on an immutable phase."""
    if task == 'sampling': return model(a[mode + '_train_base'] if phase == 'train' else a[phase + ('_alternate_base' if alternate else '_base')]).squeeze(-1)
    if task == 'edit': return model(a[phase + '_base'], a[phase + '_local'], a[phase + '_mask'])
    if task == 'arm': return model(*[a[phase + '_' + k] for k in ['base', 'raw', 'references', 'null_features', 'aggregate', 'legacy', 'mask']])
    if task == 'family': return model(*[a[k] for k in ['nodes', 'indices', 'mask', 'membership', 'shuffled_membership', 'known']], a[phase + '_pairs'], a[phase + '_channels'])
    return model(*[a[phase + '_' + k] for k in ['base', 'features', 'previous', 'mask', 'shuffled_features', 'shuffled_previous', 'arm_mask']])


def fit(cfg: dict[str, Any], root: Path, task: str) -> None:
    """Fit every declared mode equally, locking validation choices before test scoring."""
    folder = root / task
    if (folder / 'selection.json').exists(): raise RuntimeError('preserving completed fit')
    setup_logging('INFO', log_file=folder / 'fit.log')
    arrays = dict(np.load(folder / 'inputs.npz')); tc = cfg['training']; device = torch.device(tc['device'])
    tensors = tensor_inputs(arrays, device)
    records, val_predictions = [], {'labels': arrays['val_labels']}
    write_json(folder / 'status.json', {'status': 'fitting', 'task': task})
    for mode in cfg[task]['modes']:
        for setting, recipe in enumerate(tc['settings']):
            for seed in tc['seeds']:
                set_seed(seed)
                model = make_model(task, mode, arrays, cfg).to(device)
                optimizer = torch.optim.AdamW(model.parameters(), lr=tc['learning_rate'], weight_decay=recipe['weight_decay'])
                labels = tensors[mode + '_train_labels'] if task == 'sampling' else tensors['train_labels']
                best, best_epoch, state, history = -np.inf, -1, None, []
                started = time.monotonic()
                for epoch in range(tc['epochs']):
                    model.train(); optimizer.zero_grad(set_to_none=True)
                    logits = predict(model, task, mode, tensors, 'train')
                    loss = F.binary_cross_entropy_with_logits(logits, labels.float())
                    if task == 'edit': loss = loss + recipe['regularizer'] * model.penalty(tensors['train_quartets'], cfg['edit']['margin'])
                    if not torch.isfinite(loss): raise ValueError('nonfinite training loss')
                    loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), tc['gradient_clip']); optimizer.step()
                    model.eval()
                    with torch.no_grad(): validation = predict(model, task, mode, tensors, 'val').cpu().numpy()
                    score = metric(arrays['val_labels'], validation)['ap']
                    history.append([epoch + 1, float(loss.detach()), score])
                    if score > best + 1e-8:
                        best, best_epoch = score, epoch
                        state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                    if epoch + 1 >= tc['minimum_epochs'] and epoch - best_epoch >= tc['patience']: break
                if state is None: raise RuntimeError('no validation checkpoint')
                model.load_state_dict(state); model.eval()
                with torch.no_grad(): values = predict(model, task, mode, tensors, 'val').cpu().numpy()
                key = f'{mode}_{setting}_{seed}'
                torch.save(state, folder / (key + '.pt')); val_predictions[key] = values
                record = {'mode': mode, 'setting': setting, 'seed': seed, 'epoch': best_epoch + 1, 'validation': metric(arrays['val_labels'], values),
                          'wall_seconds': time.monotonic() - started, 'parameters': sum(p.numel() for p in model.parameters()), 'history': history}
                records.append(record)
                write_json(folder / 'trials.json', records)
                LOG.info('%s mode=%s setting=%d seed=%d val_AP=%.6f epoch=%d seconds=%.1f', task, mode, setting, seed, best, best_epoch + 1, record['wall_seconds'])
    settings = {mode: max(range(len(tc['settings'])), key=lambda s: np.mean([r['validation']['ap'] for r in records if r['mode'] == mode and r['setting'] == s])) for mode in cfg[task]['modes']}
    means = {mode: float(np.mean([r['validation']['ap'] for r in records if r['mode'] == mode and r['setting'] == settings[mode]])) for mode in settings}
    control = max(cfg[task]['controls'], key=lambda mode: means[mode]); candidate = cfg[task]['candidate']
    differences = [next(r['validation']['ap'] for r in records if (r['mode'], r['setting'], r['seed']) == (candidate, settings[candidate], seed)) -
                   next(r['validation']['ap'] for r in records if (r['mode'], r['setting'], r['seed']) == (control, settings[control], seed)) for seed in tc['seeds']]
    decision = means[candidate] - means[control] >= cfg['decision']['minimum_validation_ap_gain'] and min(differences) > 0
    selection = {'task': task, 'settings': settings, 'mean_validation_ap': means, 'candidate': candidate, 'control': control,
                 'paired_validation_differences': differences, 'validation_ap_gain': means[candidate] - means[control],
                 'accuracy_screen_passed': bool(decision), 'selection_basis': 'validation only; final test scores not computed',
                 'selected_checkpoint_sha256': {f'{m}_{seed}': digest(folder / f'{m}_{s}_{seed}.pt') for m, s in settings.items() for seed in tc['seeds']}}
    np.savez_compressed(folder / 'validation_predictions.npz', **val_predictions)
    write_json(folder / 'selection.json', selection)
    write_json(folder / 'status.json', {'status': 'fit_complete_test_unscored', 'task': task})


def evaluate(cfg: dict[str, Any], root: Path) -> None:
    """Score selected checkpoints only after all five validation decisions exist."""
    if not all((root / task / 'selection.json').exists() for task in TASKS): raise ValueError('all five selections must precede final test scoring')
    write_json(root / 'selection_lock.json', {task: digest(root / task / 'selection.json') for task in TASKS})
    node_groups = np.load(ROOT / cfg['inputs']['groups'])['combined_groups']
    for task in TASKS:
        folder = root / task
        if (folder / 'summary.json').exists(): continue
        arrays = dict(np.load(folder / 'inputs.npz')); tensors = tensor_inputs(arrays, torch.device(cfg['training']['device']))
        selection = json.loads((folder / 'selection.json').read_text()); rows, predictions, diagnostics = [], {}, []
        old = dict(np.load(folder / 'validation_predictions.npz'))
        for mode, setting in selection['settings'].items():
            for seed in cfg['training']['seeds']:
                set_seed(seed); model = make_model(task, mode, arrays, cfg).to(cfg['training']['device'])
                model.load_state_dict(torch.load(folder / f'{mode}_{setting}_{seed}.pt', map_location='cpu', weights_only=True)); model.eval()
                record = {'mode': mode, 'seed': seed, 'setting': setting}
                with torch.no_grad():
                    for phase in ['val', 'test']:
                        values = predict(model, task, mode, tensors, phase).cpu().numpy()
                        if phase == 'val': np.testing.assert_allclose(values, old[f'{mode}_{setting}_{seed}'], atol=1e-5, rtol=1e-5)
                        predictions[f'{mode}_{seed}_{phase}'] = values
                        record[phase] = metric(arrays[phase + '_labels'], values)
                        if task == 'arm':
                            for name, mask in [('multiple', arrays[phase + '_mask'].sum(-1) > 1), ('hybrid', arrays[phase + '_hybrid']),
                                               ('unmapped', ~arrays[phase + '_mask'].any(-1))]:
                                record[phase + '_' + name] = subset_metric(arrays[phase + '_labels'], values, mask)
                        if task == 'sites':
                            record[phase + '_overlap'] = subset_metric(arrays[phase + '_labels'], values, arrays[phase + '_overlap'])
                        if task == 'sampling':
                            alt = predict(model, task, mode, tensors, phase, True).cpu().numpy()
                            predictions[f'{mode}_{seed}_{phase}_alternate'] = alt
                            record[phase + '_alternate'] = metric(arrays[phase + '_alternate_labels'], alt)
                        if task == 'edit':
                            q = model.local(tensors[phase + '_quartets']).squeeze(-1)
                            curv = (quartet_contrast(q[:, :4]) - quartet_contrast(q[:, 4:])).cpu().numpy()
                            predictions[f'{mode}_{seed}_{phase}_curvature'] = curv
                            diagnostics.append({'mode': mode, 'seed': seed, 'phase': phase, 'quartets': len(curv),
                                'mean_paired_minus_sham': float(curv.mean()) if len(curv) else 0.,
                                'margin_violation': float((curv < cfg['edit']['margin']).mean()) if len(curv) else 1.})
                    if task == 'family':
                        _, weights = model.encode(*[tensors[k] for k in ['nodes', 'indices', 'mask', 'membership', 'shuffled_membership', 'known']])
                        masses = (tensors['membership'] * tensors['known'].unsqueeze(-1) * weights[:, None, :-1]).sum(-1)
                        diagnostics.append({'mode': mode, 'seed': seed, 'maximum_known_family_mass': float(masses.max()),
                                            'cap_violation': float((masses - cfg['family']['cap']).clamp_min(0).max())})
                        repeated = repeated_family_inputs(tensors, cfg['family']['stress_repetitions'])
                        for phase in ['val', 'test']:
                            changed = predict(model, task, mode, repeated, phase).cpu().numpy()
                            predictions[f'{mode}_{seed}_{phase}_repeated'] = changed
                            clean = predictions[f'{mode}_{seed}_{phase}']
                            diagnostics.append({'mode': mode, 'seed': seed, 'phase': phase,
                                'repeated_neighbor_ap': metric(arrays[phase + '_labels'], changed)['ap'],
                                'mean_probability_change': float(np.abs(expit(changed) - expit(clean)).mean()),
                                'exact_deduplication_reference_probability_change': 0.,
                                'stress_scope': 'four postconstruction copies of one known-family neighbor; synthetic'})
                rows.append(record)
        for phase in ['val', 'test']:
            predictions[phase + '_labels'] = arrays[phase + '_labels']; predictions[phase + '_pairs'] = arrays[phase + '_pairs']
            if task == 'sampling': predictions[phase + '_alternate_labels'] = arrays[phase + '_alternate_labels']
        np.savez_compressed(folder / 'predictions.npz', **predictions)
        write_json(folder / 'diagnostics.json', diagnostics)
        candidate, control = selection['candidate'], selection['control']
        intervals = {}
        for phase in ['val', 'test']:
            ca = np.stack([predictions[f'{candidate}_{seed}_{phase}'] for seed in cfg['training']['seeds']])
            co = np.stack([predictions[f'{control}_{seed}_{phase}'] for seed in cfg['training']['seeds']])
            intervals[phase] = paired_group_interval(arrays[phase + '_labels'], ca, co,
                node_groups[arrays[phase + '_pairs'][:, 0]], cfg['decision']['bootstrap_replicates'], cfg['seed'] + TASKS.index(task))
        write_json(folder / 'summary.json', {'status': 'complete', 'task': task, 'selection': selection, 'results': rows,
            'fixture_only': bool(cfg.get('fixture_only', False)),
            'coverage': json.loads((folder / 'coverage.json').read_text()), 'diagnostics': diagnostics,
            'descriptive_head_group_bootstrap_95_interval_ap_difference': intervals,
            'bootstrap_scope': 'conditional on reused split and weak labels; head groups only; shared tails/sources remain dependencies',
            'limitation': 'compact prototype on reused internal recorded/unreported candidate cohorts; no independent external or literature-first validation'})
        write_json(folder / 'status.json', {'status': 'complete', 'task': task})
        LOG.info('Evaluated %s; validation gain %.6f', task, selection['validation_ap_gain'])
    write_json(root / 'summary.json', {'status': 'complete', 'tasks': {t: json.loads((root / t / 'summary.json').read_text()) for t in TASKS},
        'fixture_only': bool(cfg.get('fixture_only', False)),
        'fits': sum(len(json.loads((root / t / 'trials.json').read_text())) for t in TASKS)})


def main() -> None:
    """Run one configured, resumable experiment stage."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True)
    parser.add_argument('--stage', choices=['prepare', 'fit', 'evaluate'], required=True)
    parser.add_argument('--task', choices=TASKS)
    args = parser.parse_args(); cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed']); torch.set_num_threads(cfg['training']['threads'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']; root.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=root / (args.stage + '.log'))
    if args.stage == 'prepare':
        (root / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
        (root / 'links_report.txt').write_text('Plan: ' + cfg['design_file'] + '\nProposals: docs/method_ideas_20261112.md\nInternal RNA methodology pilots.\n')
        sources = ['scripts/run_method_tests.py', 'src/models/method_tests.py', 'src/models/rna_pairing.py', args.config, cfg['design_file']]
        write_json(root / 'source_manifest.json', {'sha256': {p: digest(ROOT / p) for p in sources}})
        prepare(cfg, root)
    elif args.stage == 'fit':
        if not args.task: parser.error('--task required for fit')
        fit(cfg, root, args.task)
    else: evaluate(cfg, root)
    LOG.info('Completed stage=%s task=%s', args.stage, args.task)


if __name__ == '__main__': main()
