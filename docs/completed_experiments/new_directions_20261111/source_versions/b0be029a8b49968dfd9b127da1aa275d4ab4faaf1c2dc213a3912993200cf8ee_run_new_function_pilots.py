"""Measured terminator, riboswitch and mutation-landscape follow-up pilots."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any
import zipfile

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_new_directions import open_task as base_open_task, sha256, write_json
from src.models.new_directions import (connected_components, measured_adjacency, normalized_sequence,
    sequence_bucket, sequence_features)
from src.models.new_function_pilots import FunctionalRegressor, canonical_module, choose_path_query, parse_valve_modules, widest_path
from src.utils import get_logger, set_seed

LOG = get_logger(__name__)


def open_task(cfg: dict[str, Any], name: str) -> Path:
    """Extend shared provenance with the code that actually executes functional tasks."""
    folder = base_open_task(cfg, name)
    manifest = json.loads((folder / 'manifest.json').read_text())
    for path in [Path(__file__), ROOT / 'src/models/new_function_pilots.py']:
        manifest['code_sha256'][str(path.relative_to(ROOT))] = sha256(path)
    write_json(folder / 'manifest.json', manifest)
    return folder


def zipped_frame(path: Path) -> pd.DataFrame:
    """Read the author's column-oriented JSON without altering construct IDs."""
    with zipfile.ZipFile(path) as archive:
        members = [name for name in archive.namelist() if not name.endswith('/') and not name.startswith('__MACOSX')]
        if len(members) != 1:
            raise ValueError('expected one JSON data table')
        return pd.DataFrame(json.loads(archive.read(members[0])))


def scores(y: np.ndarray, prediction: np.ndarray, groups: np.ndarray | None = None) -> dict[str, Any]:
    """Measure errors, weighting independent source groups equally when provided."""
    if y.ndim == 1:
        return {'mae': float(np.mean(np.abs(y - prediction)))}
    pieces = [np.arange(len(y))] if groups is None else [np.flatnonzero(groups == group) for group in sorted(set(groups))]
    endpoints = [np.mean(np.abs(y[ix] - prediction[ix]), axis=0) for ix in pieces]
    ratios = [np.mean(np.abs((y[ix, 1] - y[ix, 0]) - (prediction[ix, 1] - prediction[ix, 0]))) for ix in pieces]
    return {'ratio_mae': float(np.mean(ratios)), 'endpoint_mae': np.mean(endpoints, axis=0).tolist()}


def fit_assay(cfg: dict[str, Any], folder: Path, arrays: dict[str, np.ndarray], target: np.ndarray,
              splits: dict[str, np.ndarray], dimensions: list[int], modes: list[str], groups: np.ndarray | None = None) -> dict[str, Any]:
    """Use identical validation access and tuning budgets for each declared neural condition."""
    training = cfg['training']
    torch.set_num_threads(training['threads'])
    device = torch.device(training['device'] if torch.cuda.is_available() else 'cpu')
    train = splits['train']
    scaler = StandardScaler().fit(arrays['features'][train])
    original = arrays['features'].copy()
    arrays['features'] = scaler.transform(original).astype(np.float32)
    if 'upstream' in arrays:
        arrays['upstream'] = arrays['features'][:, :dimensions[0]].copy()
        arrays['core'] = arrays['features'][:, -dimensions[-1]:].copy()
    tensors = {key: torch.from_numpy(value).to(device) for key, value in arrays.items()}
    truth = torch.as_tensor(target, dtype=torch.float32, device=device)
    scale = torch.as_tensor(np.maximum(target[train].std(axis=0), 1e-3), dtype=torch.float32, device=device)
    validations = [phase for phase in splits if phase.startswith('validation')]
    records, fit_records = {}, []
    np.savez_compressed(folder / 'inputs.npz', **arrays, labels=target)
    np.savez_compressed(folder / 'splits.npz', **splits)
    np.savez_compressed(folder / 'preprocessing.npz', mean=scaler.mean_, scale=scaler.scale_)

    def evaluate(prediction: np.ndarray, phases: list[str] | None = None) -> dict[str, Any]:
        return {phase: scores(target[ix], prediction[ix], None if groups is None else groups[ix]) for phase, ix in splits.items()
                if phases is None or phase in phases}

    def criterion(metrics: dict[str, Any]) -> float:
        return float(np.mean([metrics[p]['ratio_mae' if target.ndim == 2 else 'mae'] for p in validations]))

    for mode in modes:
        seed_predictions = []
        mode_fits = []
        seeds = training['seeds'] if mode not in {'ridge', 'boosting'} else [training['seeds'][0]]
        for seed in seeds:
            best = (float('inf'), None, None, None)
            penalties = [0.01, 1.0, 100.0] if mode == 'ridge' else ([0.1, 1.0, 10.0] if mode == 'boosting' else training['weight_decays'])
            for penalty in penalties:
                set_seed(seed)
                if mode in {'ridge', 'boosting'}:
                    model = Ridge(alpha=penalty) if mode == 'ridge' else HistGradientBoostingRegressor(max_iter=150, max_leaf_nodes=15, l2_regularization=penalty, random_state=seed)
                    model.fit(arrays['features'][train], target[train])
                    prediction = model.predict(arrays['features'])
                    metric = evaluate(prediction, validations)
                    state, epoch = model, None
                else:
                    model = FunctionalRegressor(dimensions, training['hidden'], mode).to(device)
                    optimizer = torch.optim.AdamW(model.parameters(), lr=training['learning_rate'], weight_decay=penalty)
                    best_epoch_score, best_state, best_epoch, stale = float('inf'), None, 0, 0
                    for epoch in range(training['epochs']):
                        model.train()
                        order = train[torch.randperm(len(train)).numpy()]
                        for start in range(0, len(order), training['batch_size']):
                            ix = order[start:start + training['batch_size']]
                            batch = {key: value[ix] for key, value in tensors.items()}
                            if mode == 'boundary_shuffled':
                                batch['core'] = batch['core'][torch.randperm(len(ix), device=device)]
                            optimizer.zero_grad(set_to_none=True)
                            output = model(batch)
                            loss = (((output - truth[ix]) / scale) ** 2).mean()
                            if target.ndim == 2:
                                loss = loss + (((output[:, 1] - output[:, 0]) - (truth[ix, 1] - truth[ix, 0])) ** 2).mean()
                            loss.backward()
                            torch.nn.utils.clip_grad_norm_(model.parameters(), 5)
                            optimizer.step()
                        model.eval()
                        with torch.no_grad():
                            prediction = model(tensors).cpu().numpy()
                        metric = evaluate(prediction, validations)
                        score = criterion(metric)
                        if score < best_epoch_score:
                            best_epoch_score, best_epoch, stale = score, epoch, 0
                            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                        else:
                            stale += 1
                        if epoch + 1 >= training['minimum_epochs'] and stale >= training['patience']:
                            break
                    model.load_state_dict(best_state)
                    model.eval()
                    with torch.no_grad():
                        prediction = model(tensors).cpu().numpy()
                    metric, state, epoch = evaluate(prediction, validations), best_state, best_epoch
                record = {'mode': mode, 'seed': seed, 'penalty': penalty, 'epoch': epoch,
                          'validation': {p: metric[p] for p in validations}}
                fit_records.append(record)
                write_json(folder / 'fits.json', fit_records)
                if criterion(metric) < best[0]:
                    best = (criterion(metric), prediction.copy(), copy.deepcopy(state), record)
            _, prediction, state, record = best
            seed_predictions.append(prediction)
            np.savez_compressed(folder / f'{mode}_seed_{seed}_predictions.npz', labels=target, prediction=prediction)
            if mode not in {'ridge', 'boosting'}:
                torch.save(state, folder / f'{mode}_seed_{seed}.pt')
            mode_fits.append({**record, 'metrics': evaluate(prediction)})
            LOG.info('selected %s seed=%s validation=%s', mode, seed, record['validation'])
        mean_prediction = np.mean(seed_predictions, axis=0)
        np.savez_compressed(folder / f'{mode}_predictions.npz', labels=target, prediction=mean_prediction)
        records[mode] = {'metrics': evaluate(mean_prediction), 'selected_fits': mode_fits}
        write_json(folder / 'partial_results.json', records)
    return records


def terminator(cfg: dict[str, Any]) -> None:
    """Join exact annotated modules and test quantitative transfer across contexts/combinations."""
    import RNA
    folder = open_task(cfg, 'terminator')
    raw = ROOT / cfg['raw_dir']
    frame = pd.read_excel(raw / 'terminator_publisher.xlsx')
    grouped = frame.groupby(['Spacer', 'Modifier', 'Terminator'], as_index=False).agg(outcome=('Corrected Te', 'mean'), replicates=('Corrected Te', 'count'))
    module_versions: dict[str, set[str]] = {}
    with zipfile.ZipFile(raw / 'terminator_sequences_publisher.zip') as archive:
        for name in archive.namelist():
            if not name.endswith('.gff') or name.startswith('__MACOSX'):
                continue
            fasta_name = name.replace('/_gff/', '/_plasmids/').replace('.gff', '.fasta')
            if fasta_name not in archive.namelist():
                continue
            modules = parse_valve_modules(archive.read(fasta_name).decode(), archive.read(name).decode())
            for identifier, sequence in modules.items():
                module_versions.setdefault(identifier, set()).add(sequence)
    modules = {key: next(iter(value)) for key, value in module_versions.items() if len(value) == 1}
    valid = grouped.apply(lambda row: all(row[key] in modules for key in ['Spacer', 'Modifier', 'Terminator'])
        and bool(modules.get(row['Terminator'], ''))
        and bool(modules.get(row['Spacer'], '') + modules.get(row['Modifier'], '')), axis=1)
    grouped = grouped[valid & grouped['outcome'].notna()].reset_index(drop=True)
    policy = cfg['terminator']
    repeated = grouped.groupby(['Modifier', 'Terminator'])['Spacer'].nunique()
    audit = {'source_measurements': len(frame), 'joined_unique_constructs': len(grouped), 'module_ids': len(modules),
             'ambiguous_module_ids': sorted(key for key, value in module_versions.items() if len(value) > 1),
             'repeated_core_modifier_pairs_across_contexts': int((repeated > 1).sum()),
             'contexts': grouped['Spacer'].value_counts().to_dict(), 'source_sha256': {p.name: sha256(p) for p in [raw / 'terminator_publisher.xlsx', raw / 'terminator_sequences_publisher.zip']}}
    write_json(folder / 'data_audit.json', audit)
    if len(grouped) < policy['minimum_crossed_measurements'] or (repeated > 1).sum() < policy['minimum_repeated_cores']:
        write_json(folder / 'summary.json', {'status': 'data_blocked', 'reason': 'insufficient joined crossed contexts', **audit})
        return
    contexts = sorted(grouped['Spacer'].unique(), key=lambda value: hashlib.sha256(value.encode()).hexdigest())
    nv, nt = policy['validation_context_count'], policy['test_context_count']
    validation_contexts, test_contexts = set(contexts[:nv]), set(contexts[nv:nv + nt])
    ordinary = ~grouped['Spacer'].isin(validation_contexts | test_contexts).to_numpy()
    bucket = np.asarray([sequence_bucket(m + ':' + t) for m, t in zip(grouped['Modifier'], grouped['Terminator'])])
    splits = {'train': np.flatnonzero(ordinary & (bucket < 8)),
              'validation_combination': np.flatnonzero(ordinary & (bucket == 8)), 'test_combination': np.flatnonzero(ordinary & (bucket == 9)),
              'validation_context': np.flatnonzero(grouped['Spacer'].isin(validation_contexts).to_numpy()),
              'test_context': np.flatnonzero(grouped['Spacer'].isin(test_contexts).to_numpy())}
    if min(map(len, splits.values())) < 10:
        write_json(folder / 'summary.json', {'status': 'data_blocked', 'reason': 'too few examples for a frozen validation/test phase', 'counts': {k: len(v) for k, v in splits.items()}, **audit})
        return
    upstream = [modules[s] + modules[m] for s, m in zip(grouped['Spacer'], grouped['Modifier'])]
    core = [modules[t] for t in grouped['Terminator']]
    up_features, core_features = sequence_features(upstream), sequence_features(core)
    physical = np.asarray([[RNA.fold(u.replace('T', 'U'))[1], RNA.fold(c.replace('T', 'U'))[1],
                           RNA.duplexfold(u.replace('T', 'U'), c.replace('T', 'U')).energy,
                           RNA.fold((u + c).replace('T', 'U'))[1]] for u, c in zip(upstream, core)], dtype=np.float32)
    arrays = {'features': np.concatenate([up_features, physical, core_features], axis=1), 'upstream': up_features, 'core': core_features}
    target = grouped['outcome'].to_numpy(dtype=np.float32)
    grouped.to_csv(folder / 'cohort.csv', index=False)
    records = fit_assay(cfg, folder, arrays, target, splits, [up_features.shape[1], physical.shape[1], core_features.shape[1]], ['ridge', 'boosting', 'direct', 'boundary'])
    gates = {}
    for phase in ['validation_combination', 'validation_context']:
        control = min(records[mode]['metrics'][phase]['mae'] for mode in ['ridge', 'boosting', 'direct'])
        candidate = records['boundary']['metrics'][phase]['mae']
        gates[phase] = {'candidate_mae': candidate, 'control_mae': control, 'relative_gain': 1 - candidate / control,
                        'passed': bool(candidate <= (1 - policy['relative_error_gain']) * control)}
    selection = {}
    for mode in records:
        prediction = np.load(folder / f'{mode}_predictions.npz')['prediction']
        selection[mode] = {}
        for phase, ix in splits.items():
            errors = []
            cohort = grouped.iloc[ix]
            for _, sub in cohort.groupby(['Spacer', 'Terminator']):
                if len(sub) < 3:
                    continue
                indexes = sub.index.to_numpy()
                for desired in policy['desired_efficiencies']:
                    chosen = indexes[np.argmin(np.abs(prediction[indexes] - desired))]
                    errors.append(abs(float(target[chosen]) - desired))
            selection[mode][phase] = {'choices': len(errors), 'mean_target_error': float(np.mean(errors)) if errors else None}
    write_json(folder / 'repair_selection.json', selection)
    write_json(folder / 'summary.json', {'status': 'complete', 'data': audit, 'counts': {k: len(v) for k, v in splits.items()},
        'models': records, 'validation_gates': gates, 'passed': all(g['passed'] for g in gates.values()),
        'limitation': 'Bilinear boundary prototype; no shuffled-boundary ablation or new wet-lab validation. Passing prediction gates alone is insufficient.'})


def switch_states(cfg: dict[str, Any]) -> None:
    """Compute four constrained ensemble partition functions using source assay settings."""
    import RNA
    folder = open_task(cfg, 'switch_states')
    raw = ROOT / cfg['raw_dir']
    frame = zipped_frame(raw / 'switch.zip')
    policy = cfg['switch']
    md = RNA.md()
    md.temperature = policy['temperature_c']
    rt = (273.15 + md.temperature) * 0.00198717

    def log_partition(sequence: str, constraint: str | None = None) -> float:
        compound = RNA.fold_compound(sequence, md)
        if constraint is not None:
            compound.constraints_add(constraint, RNA.CONSTRAINT_DB_DEFAULT | RNA.CONSTRAINT_DB_ENFORCE_BP)
        _, energy = compound.pf()
        if not np.isfinite(energy) or energy > 1e4:
            return -1e4
        return -float(energy) / rt

    reference = log_partition(policy['reference_sequence']) - log_partition(policy['reference_sequence'], policy['reference_constraint'])
    rows, kept, failures = [], [], []
    for index, row in frame.iterrows():
        try:
            sequence = policy['flank_5prime'] + row['sequence'] + policy['flank_3prime']
            blank = '.' * len(policy['flank_5prime'])
            suffix = '.' * len(policy['flank_3prime'])
            masks = [None] + [blank + row[key] + suffix for key in ['MS2_aptamer', 'lig_aptamer', 'MS2_lig_aptamer']]
            if any(mask is not None and len(mask) != len(sequence) for mask in masks):
                raise ValueError('constraint length mismatch')
            state = [log_partition(sequence, mask) for mask in masks]
            if min(state[:3]) <= -1e4:
                raise ValueError('required aptamer state infeasible')
            rows.append(state)
            kept.append(str(index))
        except Exception as exc:
            failures.append({'index': str(index), 'error': str(exc)})
        if len(rows) % 500 == 0:
            LOG.info('four-state calculations completed=%s failures=%s', len(rows), len(failures))
    np.savez_compressed(folder / 'states.npz', states=np.asarray(rows, np.float32), indexes=np.asarray(kept), reference=np.asarray(reference, np.float32))
    write_json(folder / 'summary.json', {'status': 'complete', 'rows': len(rows), 'failures': failures, 'reference': reference,
        'ViennaRNA': RNA.__version__, 'source_sha256': sha256(raw / 'switch.zip'),
        'note': 'New ViennaRNA version; compare directly computed baseline as well as archived author models.'})


def switch(cfg: dict[str, Any]) -> None:
    """Test learned coupling corrections against archived and fitted thermodynamic controls."""
    folder = open_task(cfg, 'switch')
    raw = ROOT / cfg['raw_dir']
    energy = np.load(folder.parent / 'switch_states/states.npz')
    frame = zipped_frame(raw / 'switch.zip').loc[energy['indexes'].tolist()].copy()
    states = energy['states']
    frame['normalized'] = frame['sequence'].map(normalized_sequence)
    duplicate = frame['normalized'].duplicated(keep=False).to_numpy()
    valid = np.isfinite(frame[['logkd_nolig_scaled', 'logkd_lig_scaled']].to_numpy(dtype=float)).all(axis=1) & ~duplicate
    frame, states = frame[valid].copy(), states[valid]
    policy = cfg['switch']
    splits = {}
    for phase, key in [('train', 'training_datasets'), ('validation_round', 'validation_datasets'), ('test_round', 'test_datasets')]:
        splits[phase] = np.flatnonzero(frame['Dataset'].isin(policy[key]).to_numpy())
    if min(map(len, splits.values())) < policy['minimum_group_size']:
        write_json(folder / 'summary.json', {'status': 'data_blocked', 'counts': {k: len(v) for k, v in splits.items()}})
        return
    target = frame[['logkd_nolig_scaled', 'logkd_lig_scaled']].to_numpy(dtype=np.float32)
    bonus = np.log([policy['ligand_bonus'][ligand] for ligand in frame['ligand']]).astype(np.float32)
    reference = np.full(len(frame), energy['reference'], dtype=np.float32)
    baseline = np.stack([states[:, 0] - states[:, 1] - reference,
                         np.logaddexp(states[:, 0], bonus + states[:, 2]) - np.logaddexp(states[:, 1], bonus + states[:, 3]) - reference], axis=1)
    features = sequence_features(frame['normalized'].tolist())
    arrays = {'features': np.concatenate([features, baseline], axis=1), 'states': states,
              'bonus': bonus, 'reference': reference, 'baseline': baseline.astype(np.float32)}
    frame.reset_index(names='construct_id').to_csv(folder / 'cohort.csv', index=False)
    groups = frame['Dataset'].to_numpy(dtype=str)
    records = fit_assay(cfg, folder, arrays, target, splits, [arrays['features'].shape[1]],
        ['ridge', 'switch_direct', 'switch_residual', 'switch_shared_only', 'switch_coupled'], groups)
    for name, prediction in [('new_vienna', baseline)]:
        np.savez_compressed(folder / f'{name}_predictions.npz', labels=target, prediction=prediction)
        records[name] = {'metrics': {phase: scores(target[ix], prediction[ix], groups[ix]) for phase, ix in splits.items()}}
    for name, file, suffix in [('author_vienna', 'switch_vienna.zip', 'vienna_2'), ('author_eternafold', 'switch_eternafold.zip', 'eternafold_B')]:
        archived = zipped_frame(raw / file).loc[frame.index]
        prediction = archived[[f'log_kfold_est_nolig_Z_{suffix}', f'log_kfold_est_lig_Z_{suffix}']].to_numpy(dtype=np.float32)
        if np.isfinite(prediction).all():
            np.savez_compressed(folder / f'{name}_predictions.npz', labels=target, prediction=prediction)
            records[name] = {'metrics': {phase: scores(target[ix], prediction[ix], groups[ix]) for phase, ix in splits.items()}}
    phase = 'validation_round'
    controls = [name for name in records if name != 'switch_coupled']
    best = min(controls, key=lambda name: records[name]['metrics'][phase]['ratio_mae'])
    control, candidate = records[best]['metrics'][phase], records['switch_coupled']['metrics'][phase]
    gain = 1 - candidate['ratio_mae'] / control['ratio_mae']
    endpoints = bool(np.all(np.asarray(candidate['endpoint_mae']) <= np.asarray(control['endpoint_mae'])))
    write_json(folder / 'summary.json', {'status': 'complete', 'counts': {k: len(v) for k, v in splits.items()},
        'source_groups': {phase: sorted(set(groups[ix])) for phase, ix in splits.items()}, 'models': records,
        'validation_gate': {'best_control': best, 'relative_ratio_gain': gain, 'constituent_endpoints_not_worse': endpoints,
                            'passed': bool(gain >= policy['relative_error_gain'] and endpoints)},
        'limitation': 'Round-disjoint pilot with exact sequence exclusion; scaffold-family separation and pretraining-exposure audit remain necessary. No identifiable mechanistic-rate claim.'})


def paths_audit(cfg: dict[str, Any]) -> None:
    """Check measured single-edit connectivity and nontrivial endpoints on explicit alternate assays."""
    import pyarrow.parquet as pq
    folder = open_task(cfg, 'paths_audit')
    records = []
    for path in sorted((ROOT / cfg['raw_dir']).glob('Janzen*.parquet')):
        table = pq.ParquetFile(path).read()
        indexes = {name: table.column_names.index(name) for name in ['mutant', 'dms_score', 'sequence']}
        frame = pd.DataFrame({name: table.column(index).to_pylist() for name, index in indexes.items()})
        frame['activity'] = pd.to_numeric(frame['dms_score'], errors='coerce')
        frame = frame[frame['activity'].notna()].copy()
        frame['normalized'] = frame['sequence'].map(normalized_sequence)
        unique = frame.groupby('normalized', as_index=False)['activity'].mean()
        sequences = unique['normalized'].tolist()
        adjacency = measured_adjacency(sequences)
        components = connected_components(adjacency)
        distances = []
        for component in components:
            if len(component) < cfg['paths']['minimum_component']:
                continue
            endpoints = sorted(component, key=lambda i: hashlib.sha256(sequences[i].encode()).hexdigest())
            pairs = []
            for a, source in enumerate(endpoints):
                for target in endpoints[a + 1:]:
                    distance = sum(x != y for x, y in zip(sequences[source], sequences[target]))
                    if distance >= cfg['paths']['minimum_endpoint_distance']:
                        pairs.append((source, target, distance))
                        break
                if len(pairs) >= cfg['paths']['pairs_per_component']:
                    break
            distances.extend(pairs)
        unique.to_csv(folder / f'{path.stem}.csv', index=False)
        write_json(folder / f'{path.stem}_graph.json', {'neighbors': adjacency, 'pairs': distances})
        records.append({'assay': path.stem, 'rows': len(frame), 'unique_sequences': len(unique), 'components': [len(c) for c in components],
            'nontrivial_endpoint_pairs': len(distances), 'minimum_activity': float(unique['activity'].min()), 'maximum_activity': float(unique['activity'].max()),
            'fraction_above_configured_threshold': float((unique['activity'] >= cfg['paths']['threshold']).mean()), 'source_sha256': sha256(path)})
    eligible = [record for record in records if record['nontrivial_endpoint_pairs'] >= cfg['paths']['pairs_per_component']]
    write_json(folder / 'summary.json', {'status': 'eligible' if len(eligible) >= cfg['paths']['minimum_components'] else 'data_blocked',
        'assays': records, 'connected_eligible_assays': len(eligible),
        'reason': 'Use the prespecified fraction of the weaker measured endpoint as the viability floor; zero activity is an uninformative diagnostic only.'})


def paths(cfg: dict[str, Any]) -> None:
    """Replay path acquisitions with a shared correlated posterior and a strict label oracle."""
    from sklearn.decomposition import TruncatedSVD
    folder = open_task(cfg, 'paths')
    audit_folder = folder.parent / 'paths_audit'
    audit = json.loads((audit_folder / 'summary.json').read_text())
    if audit['status'] != 'eligible':
        write_json(folder / 'summary.json', {'status': 'data_blocked', 'audit': audit})
        return
    policy = cfg['paths']
    modes = ['random', 'uncertainty', 'optimistic', 'thompson', 'frontier']
    all_records = []
    for assay_index, assay in enumerate(audit['assays']):
        if assay['nontrivial_endpoint_pairs'] < policy['pairs_per_component']:
            continue
        name = assay['assay']
        frame = pd.read_csv(audit_folder / f'{name}.csv')
        graph = json.loads((audit_folder / f'{name}_graph.json').read_text())
        neighbors, pairs = graph['neighbors'], graph['pairs']
        sequences = frame['normalized'].tolist()
        length = len(sequences[0])
        onehot = np.zeros((len(sequences), length * 4), dtype=np.float64)
        for i, seq in enumerate(sequences):
            for j, nucleotide in enumerate(seq):
                onehot[i, j * 4 + 'ACGT'.index(nucleotide)] = 1
        varying = onehot.std(axis=0) > 1e-6
        x = onehot[:, varying]
        x = x - x.mean(axis=0)
        dimensions = min(policy['posterior_dimensions'], x.shape[1] - 1)
        features = TruncatedSVD(dimensions, random_state=cfg['seed']).fit_transform(x)
        features /= np.maximum(features.std(axis=0), 1e-6)
        features = np.column_stack([np.ones(len(features)), features / np.sqrt(dimensions)])
        raw_activity = frame['activity'].to_numpy()
        for pair_index, (source, target, _) in enumerate(pairs):
            floor = max(float(min(raw_activity[source], raw_activity[target]) * policy['viability_fraction_of_weaker_endpoint']), 1e-12)
            hidden_labels = np.log(np.maximum(raw_activity, 1e-12) / floor)
            _, oracle_value = widest_path(neighbors, hidden_labels, source, target)
            for seed in cfg['training']['seeds']:
                for mode in modes:
                    rng = np.random.default_rng(seed + pair_index)
                    observations: dict[int, float] = {}
                    covariance = np.eye(features.shape[1]) / policy['prior_precision']
                    weights = np.zeros(features.shape[1])
                    trajectory = []

                    def purchase(node: int) -> None:
                        nonlocal covariance, weights
                        value = float(hidden_labels[node])
                        observations[node] = value
                        row = features[node]
                        projected = covariance @ row
                        denominator = policy['observation_variance'] + row @ projected
                        weights = weights + projected * (value - row @ weights) / denominator
                        covariance = covariance - np.outer(projected, projected) / denominator
                        trajectory.append({'node': node, 'activity': float(raw_activity[node])})

                    purchase(source)
                    purchase(target)
                    success, final_path = False, []
                    for _ in range(max(policy['budgets']) - 2):
                        safe_weights = np.full(len(features), -np.inf)
                        for node, value in observations.items():
                            safe_weights[node] = value
                        final_path, bottleneck = widest_path(neighbors, safe_weights, source, target)
                        if final_path and bottleneck >= 0:
                            success = True
                            break
                        query = choose_path_query(features, covariance, weights, observations, neighbors, source, target,
                                                  mode, rng, policy['confidence_multiplier'])
                        purchase(query)
                    safe_weights = np.full(len(features), -np.inf)
                    for node, value in observations.items():
                        safe_weights[node] = value
                    final_path, bottleneck = widest_path(neighbors, safe_weights, source, target)
                    success = bool(final_path and bottleneck >= 0)
                    all_records.append({'assay': name, 'phase': 'validation' if assay_index < 2 else 'test',
                        'pair': pair_index, 'source': source, 'target': target, 'seed': seed, 'mode': mode,
                        'viability_floor': floor, 'oracle_feasible': bool(oracle_value >= 0), 'success': success,
                        'queries': len(observations), 'path': final_path if success else [], 'trajectory': trajectory})
        LOG.info('completed path replay assay=%s records=%s', name, len(all_records))
        write_json(folder / 'trajectories.json', all_records)
    metrics = {}
    for phase in ['validation', 'test']:
        metrics[phase] = {}
        for mode in modes:
            selected = [row for row in all_records if row['phase'] == phase and row['mode'] == mode]
            metrics[phase][mode] = {'cases': len(selected), 'success_rate': float(np.mean([r['success'] for r in selected])),
                'restricted_mean_queries': float(np.mean([r['queries'] if r['success'] else max(policy['budgets']) + 1 for r in selected])),
                'success_by_budget': {str(b): float(np.mean([r['success'] and r['queries'] <= b for r in selected])) for b in policy['budgets']}}
    best = min(modes[:-1], key=lambda mode: (-metrics['validation'][mode]['success_rate'], metrics['validation'][mode]['restricted_mean_queries']))
    candidate, control = metrics['validation']['frontier'], metrics['validation'][best]
    gain = 1 - candidate['restricted_mean_queries'] / control['restricted_mean_queries']
    write_json(folder / 'summary.json', {'status': 'complete', 'metrics': metrics,
        'validation_gate': {'best_control': best, 'relative_query_gain': gain,
            'passed': bool(gain >= policy['relative_budget_gain'] and candidate['success_rate'] >= control['success_rate'])},
        'limitation': 'Existing-style bidirectional frontier prototype; no general regret bound or novel acquisition theorem. Related ribozyme families and overlapping endpoint pairs limit independent evidence.'})


def main() -> None:
    """Run one non-overwriting assay task."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_new_directions_20261110.yaml')
    parser.add_argument('--task', required=True, choices=['terminator', 'switch_states', 'switch', 'paths_audit', 'paths'])
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    cfg['_config'] = args.config
    set_seed(cfg['seed'])
    globals()[args.task](cfg)


if __name__ == '__main__':
    main()
