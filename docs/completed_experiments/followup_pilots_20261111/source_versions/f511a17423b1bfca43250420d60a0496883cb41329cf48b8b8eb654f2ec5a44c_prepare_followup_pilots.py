"""Build frozen, measured assay cohorts for compact follow-up pilots."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any
import zipfile

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.followup_pilots import clean_sequence, correct_bin_distributions, group_partition, parse_bin_counts, sequence_features
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def write_json(path: Path, value: Any) -> None:
    """Persist a deterministic, human-readable run receipt."""
    path.write_text(json.dumps(value, indent=2, default=str) + '\n')


def hash_file(path: Path) -> str:
    """Hash a source without loading large artifacts into memory."""
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def make_splits(groups: np.ndarray, sequences: list[str], cfg: dict[str, Any], seed: int) -> tuple[dict[str, np.ndarray], dict[str, list[str]]]:
    """Keep independent groups and exact duplicate sequences out of different splits."""
    cohorts = group_partition(groups.tolist(), seed, cfg['validation_fraction'], cfg['test_fraction'])
    indices = {phase: np.flatnonzero(np.isin(groups, names)) for phase, names in cohorts.items()}
    seen: set[str] = set()
    for phase in ['test', 'validation', 'train']:
        indices[phase] = np.asarray([i for i in indices[phase] if sequences[i] not in seen], dtype=np.int64)
        seen.update(sequences[i] for i in indices[phase])
    if any(len(ix) == 0 for ix in indices.values()):
        raise ValueError('empty cohort after exact-sequence exclusions')
    return indices, cohorts


def prepare_splicing(cfg: dict[str, Any], raw: Path, out: Path, kind: str) -> dict[str, Any]:
    """Join source indices to unsmoothed, sorting-corrected observed bin distributions."""
    folder = out / f'splicing_{kind}'
    folder.mkdir(exist_ok=True)
    policy = cfg['splicing']
    frame = pd.read_excel(raw / f'splicing_{kind}.xlsx')
    counts = parse_bin_counts(pd.read_csv(raw / f'{kind}_counts.tab', sep='\t', header=None), policy['bins'], policy[f'{kind}_primers'])
    sorted_cells = pd.read_excel(raw / f'{kind}_sorted.xlsx', index_col='bin')['percentcells'].reindex(range(1, policy['bins'] + 1)).to_numpy(float)
    _, correction = correct_bin_distributions(counts.to_numpy(), sorted_cells)
    full_rows = len(frame)
    frame = frame.dropna(subset=['gene name', 'sequence']).copy()
    frame['parent'] = frame['gene name'].astype(str)
    frame['sequence'] = frame.sequence.map(lambda s: clean_sequence(s)[policy['trim_prefix']:-policy['trim_suffix']])
    if frame.sequence.str.len().min() <= 0:
        raise ValueError('invalid source trimming')
    reference_subset = policy['reference_subsets'][kind]
    reference_sequences = {}
    for parent, group in frame.loc[frame.subset == reference_subset].groupby('parent'):
        observed = group.sequence.value_counts()
        if len(observed) == 1:
            reference_sequences[parent] = observed.index[0]
    rows = []
    for (parent, sequence), group in frame.groupby(['parent', 'sequence'], sort=True):
        if parent not in reference_sequences:
            continue
        ids = group['library index'].astype(int).tolist()
        observed = counts.reindex(ids, fill_value=0).to_numpy().sum(axis=0)
        if observed.sum() < policy['minimum_total_bin_reads']:
            continue
        rows.append({'parent': parent, 'sequence': sequence, 'reference_sequence': reference_sequences[parent],
                     'reference': sequence == reference_sequences[parent], 'ids': ids,
                     'compound': policy['compound_subsets'][kind] in set(group.subset), 'counts': observed})
    reference_parents = {r['parent'] for r in rows if r['reference']}
    rows = [r for r in rows if r['parent'] in reference_parents]
    parent_sizes = pd.Series([r['parent'] for r in rows]).value_counts()
    eligible = set(parent_sizes[parent_sizes > 1].index)
    rows = [r for r in rows if r['parent'] in eligible]
    audit: dict[str, Any] = {'source_rows': full_rows, 'annotated_rows': len(frame), 'unique_observed_sequences': len(rows),
                              'usable_parent_contexts': len(eligible), 'minimum_required': policy['minimum_parent_contexts'],
                              'parent_sizes': parent_sizes.to_dict(), 'normalization': 'cell fractions / whole-assay bin sequencing fractions; unsmoothed counts',
                              'technical_primers': policy[f'{kind}_primers'], 'eligible': len(eligible) >= policy['minimum_parent_contexts']}
    if not audit['eligible']:
        audit['status'] = 'data_blocked'
        write_json(folder / 'summary.json', audit)
        return audit
    sequences = [r['sequence'] for r in rows]
    groups = np.array([r['parent'] for r in rows])
    splits, cohorts = make_splits(groups, sequences, policy, cfg['seed'])
    train_parents = set(cohorts['train'])
    compound = np.array([r['compound'] for r in rows])
    compound_ix = np.flatnonzero(compound & np.isin(groups, list(train_parents)))
    splits['train'] = splits['train'][~compound[splits['train']]]
    heldout = set(splits['test'].tolist()) | set(splits['validation'].tolist())
    train_sequences = {sequences[i] for i in splits['train']}
    compound_ix = np.asarray([i for i in compound_ix if i not in heldout and sequences[i] not in train_sequences], dtype=np.int64)
    if len(compound_ix):
        splits['test_composition'] = compound_ix
    x = sequence_features(sequences, position_length=max(map(len, sequences)))
    reference = sequence_features([r['reference_sequence'] for r in rows], position_length=max(map(len, sequences)))
    features = np.concatenate([reference, x, x - reference], axis=1)
    observed_counts = np.stack([r['counts'] for r in rows]).astype(np.float32)
    corrected = observed_counts * correction
    truth = corrected / corrected.sum(axis=1, keepdims=True)
    raw_probability = observed_counts / observed_counts.sum(axis=1, keepdims=True)
    train_mean = truth[splits['train']].mean(axis=0)
    tail_bins = max(1, int(np.searchsorted(np.cumsum(train_mean), 0.25)) + 1)
    np.savez_compressed(folder / 'inputs.npz', features=features, reference=reference, truth=truth, raw_probability=raw_probability,
                        correction=correction, counts=observed_counts, groups=groups)
    np.savez_compressed(folder / 'splits.npz', **splits)
    write_json(folder / 'rows.json', [{k: v for k, v in r.items() if k != 'counts'} for r in rows])
    audit.update(status='prepared', splits={p: len(ix) for p, ix in splits.items()}, cohorts=cohorts, tail_bins=tail_bins,
                 feature_dimensions=features.shape[1], reference_dimensions=reference.shape[1])
    write_json(folder / 'summary.json', audit)
    return audit


def prepare_decay(cfg: dict[str, Any], raw: Path, out: Path) -> dict[str, Any]:
    """Construct early-time training targets with source spike-in normalization."""
    policy = cfg['decay']
    folder = out / 'decay'
    folder.mkdir(exist_ok=True)
    columns = ['Index', 'Design_Group', 'UTR_Designed_Sequence', 'DNA_Counts'] + [f'RNA_T{t}_Counts' for t in policy['times']]
    frames = []
    for name in ['decay_training.zip', 'decay_testing.zip']:
        with zipfile.ZipFile(raw / name) as archive:
            member = [n for n in archive.namelist() if n.endswith('.csv')][0]
            frames.append(pd.read_csv(archive.open(member), usecols=columns))
    frame = pd.concat(frames, ignore_index=True).drop_duplicates('Index')
    total_rows = len(frame)
    frame['sequence'] = frame.UTR_Designed_Sequence.map(clean_sequence)
    ambiguous = set(frame.groupby('sequence').Design_Group.nunique().loc[lambda s: s > 1].index)
    frame = frame.loc[~frame.sequence.isin(ambiguous)]
    rows = []
    for sequence, group in frame.groupby('sequence', sort=True):
        dna = float(group.DNA_Counts.sum())
        if dna < policy['minimum_dna_reads']:
            continue
        rows.append({'sequence': sequence, 'group': str(group.Design_Group.iloc[0]), 'dna': dna,
                     'counts': group[[f'RNA_T{t}_Counts' for t in policy['times']]].sum().to_numpy(float),
                     'ids': group.Index.astype(int).tolist()})
    sizes = pd.Series([r['group'] for r in rows]).value_counts()
    eligible = set(sizes.loc[sizes >= policy['minimum_group_size']].index)
    rows = [r for r in rows if r['group'] in eligible]
    audit: dict[str, Any] = {'source_rows': total_rows, 'ambiguous_cross_group_sequences_excluded': len(ambiguous),
                             'unique_sequences': len(rows), 'design_groups': len(eligible), 'group_sizes': sizes.to_dict(),
                             'eligible': len(eligible) >= policy['minimum_groups'], 'source_original_split_reused': False}
    if not audit['eligible']:
        audit['status'] = 'data_blocked'
        write_json(folder / 'summary.json', audit)
        return audit
    sequences = [r['sequence'] for r in rows]
    groups = np.asarray([r['group'] for r in rows])
    splits, cohorts = make_splits(groups, sequences, policy, cfg['seed'])
    counts = np.stack([r['counts'] for r in rows])
    dna = np.asarray([r['dna'] for r in rows])
    spikes = np.array(policy['spikein_reads'], float)
    truth = np.log((counts + policy['pseudocount']) / (dna[:, None] + policy['pseudocount'])) - np.log(spikes / spikes[0])
    if not np.isfinite(truth).all():
        raise ValueError('nonfinite decay outcome')
    x = sequence_features(sequences, policy['feature_k'], policy['feature_position_length'])
    np.savez_compressed(folder / 'inputs.npz', features=x, truth=truth.astype(np.float32), groups=groups,
                        counts=counts, dna=dna, times=np.asarray(policy['times'], np.float32))
    np.savez_compressed(folder / 'splits.npz', **splits)
    write_json(folder / 'rows.json', [{k: v for k, v in r.items() if k != 'counts'} for r in rows])
    audit.update(status='prepared', cohorts=cohorts, splits={p: len(ix) for p, ix in splits.items()}, features=x.shape[1],
                 normalization='log(RNA/DNA) minus log(relative spike-in depth); pseudocount configured',
                 identifiability_limit='No biological replicate time series; count noise is only a lower bound on uncertainty')
    write_json(folder / 'summary.json', audit)
    return audit


def prepare_frameshift(cfg: dict[str, Any], raw: Path, out: Path) -> dict[str, Any]:
    """Build measured variant/reference pairs while keeping parent events disjoint."""
    policy = cfg['frameshift']
    folder = out / 'frameshift'
    folder.mkdir(exist_ok=True)
    frame = pd.read_csv(raw / 'frameshift.csv')
    initial = len(frame)
    frame = frame.dropna(subset=['fsevent', 'varseq162', 'gfpm_wt', 'numberreadsm_wt', 'peaksm_wt'])
    frame = frame.loc[(frame.numberreadsm_wt >= policy['minimum_reads']) & (frame.peaksm_wt <= policy['maximum_peaks']) & (frame.gfpm_wt >= 0)]
    frame = frame.loc[frame.fractionnumbersplicedreads.fillna(0) <= policy['maximum_spliced_fraction']]
    frame['sequence'] = frame.varseq162.map(clean_sequence)
    reference_rows = frame.loc[frame.subset == policy['reference_subset']]
    references = {}
    for parent, group in reference_rows.groupby('fsevent'):
        if group.sequence.nunique() == 1:
            references[parent] = {'sequence': group.sequence.iloc[0], 'log_output': float(np.log1p(group.gfpm_wt).mean())}
    frame = frame.loc[~frame.subset.isin(policy['excluded_subsets']) & frame.fsevent.isin(references)]
    rows = []
    for (parent, sequence), group in frame.groupby(['fsevent', 'sequence'], sort=True):
        rows.append({'parent': parent, 'sequence': sequence, 'reference_sequence': references[parent]['sequence'],
                     'truth': float(np.log1p(group.gfpm_wt).mean()), 'reference_truth': references[parent]['log_output'],
                     'subsets': sorted(set(group.subset)), 'changes': sorted(set(group.changes.dropna().astype(str))),
                     'ids': group['Unnamed: 0'].astype(int).tolist()})
    sizes = pd.Series([r['parent'] for r in rows]).value_counts()
    eligible = set(sizes.loc[sizes >= policy['minimum_rows_per_event']].index)
    rows = [r for r in rows if r['parent'] in eligible]
    audit: dict[str, Any] = {'source_rows': initial, 'usable_parent_events': len(eligible), 'unique_variant_pairs': len(rows),
                             'parent_sizes': sizes.to_dict(), 'reference_events': list(references),
                             'eligible': len(eligible) >= policy['minimum_parent_events'], 'outcome': 'log1p measured minus-one-frame GFP reporter'}
    if not audit['eligible']:
        audit['status'] = 'data_blocked'
        write_json(folder / 'summary.json', audit)
        return audit
    sequences = [r['sequence'] for r in rows]
    groups = np.array([r['parent'] for r in rows])
    splits, cohorts = make_splits(groups, sequences, policy, cfg['seed'])
    boundaries = [0] + policy['module_boundaries'] + [len(sequences[0])]
    dimensions = []
    parts, reference_parts = [], []
    for start, end in zip(boundaries[:-1], boundaries[1:]):
        part = sequence_features([r['sequence'][start:end] for r in rows], policy['feature_k'], end - start)
        reference_part = sequence_features([r['reference_sequence'][start:end] for r in rows], policy['feature_k'], end - start)
        parts.append(part)
        reference_parts.append(reference_part)
        dimensions.append(part.shape[1])
    np.savez_compressed(folder / 'inputs.npz', features=np.concatenate(parts, axis=1), reference=np.concatenate(reference_parts, axis=1),
                        truth=np.asarray([r['truth'] for r in rows], np.float32), reference_truth=np.asarray([r['reference_truth'] for r in rows], np.float32), groups=groups)
    np.savez_compressed(folder / 'splits.npz', **splits)
    write_json(folder / 'rows.json', rows)
    audit.update(status='prepared', cohorts=cohorts, dimensions=dimensions, splits={p: len(ix) for p, ix in splits.items()})
    write_json(folder / 'summary.json', audit)
    return audit


def main() -> None:
    """Prepare eligible cohorts and preserve actual input/code hashes."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_followup_pilots_20261111.yaml')
    parser.add_argument('--task', choices=['all', 'splicing', 'decay', 'frameshift'], default='all')
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    out = ROOT / cfg['results_dir'] / cfg['run_name']
    raw = ROOT / cfg['raw_dir']
    setup_logging('INFO', out / f'prepare_{args.task}.log')
    results = {}
    if args.task in ['all', 'splicing']:
        for kind in ['ir', 'five']:
            results[f'splicing_{kind}'] = prepare_splicing(cfg, raw, out, kind)
            LOG.info('splicing_%s: %s', kind, results[f'splicing_{kind}'])
    if args.task in ['all', 'decay']:
        results['decay'] = prepare_decay(cfg, raw, out)
        LOG.info('decay: %s', results['decay'])
    if args.task in ['all', 'frameshift']:
        results['frameshift'] = prepare_frameshift(cfg, raw, out)
        LOG.info('frameshift: %s', results['frameshift'])
    write_json(out / f'prepared_{args.task}.json', results)
    files = [Path(__file__), ROOT / 'src/models/followup_pilots.py', ROOT / args.config]
    write_json(out / f'prepare_{args.task}_manifest.json', {str(p.relative_to(ROOT)): hash_file(p) for p in files})


if __name__ == '__main__':
    main()
