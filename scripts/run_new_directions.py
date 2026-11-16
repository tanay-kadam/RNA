"""Run configured measured-assay pilots and preserve ineligible-data decisions."""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import time
from typing import Any
import zipfile

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.preprocessing import StandardScaler
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.new_directions import (TranslationPredictor, aug_events, connected_components,
    layout_signature, measured_adjacency, normalized_sequence, parse_rdat, sequence_bucket,
    structure_pairs, translation_tensors)
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def write_json(path: Path, value: Any) -> None:
    """Write strict JSON for recomputable experimental decisions."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def sha256(path: Path) -> str:
    """Hash large source files incrementally."""
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for part in iter(lambda: handle.read(1 << 20), b''):
            digest.update(part)
    return digest.hexdigest()


def open_task(cfg: dict[str, Any], task: str) -> Path:
    """Start a task with source receipts and a verified historical coverage receipt."""
    folder = ROOT / cfg['results_dir'] / cfg['run_name'] / task
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / 'summary.json').exists():
        raise RuntimeError(f'preserving completed task: {folder}')
    setup_logging('INFO', folder / 'run.log')
    receipt = json.loads((ROOT / cfg['feature_coverage']).read_text())
    if receipt.get('rna_fm_used') is not True:
        raise ValueError('historical RNA-FM coverage receipt is missing')
    write_json(folder / 'manifest.json', {'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'code_sha256': {str(p.relative_to(ROOT)): sha256(p) for p in [Path(__file__), ROOT / 'src/models/new_directions.py', ROOT / cfg['design_file'], ROOT / cfg['_config']]},
        'coverage_sha256': sha256(ROOT / cfg['feature_coverage']),
        'assay_features': 'Explicit sequence/assay features; historical RNA-FM receipt does not cover new assay sequences.'})
    (folder / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    (folder / 'links_report.txt').write_text('\n'.join(cfg['fetch']['sources'].values()) + '\nhttps://github.com/DasLab/rmdb.github.io\n')
    write_json(folder / 'status.json', {'status': 'running'})
    return folder


def load_translation(cfg: dict[str, Any]) -> pd.DataFrame:
    """Read the actual variable-length unmodified RNA assay from its archive member."""
    path = ROOT / cfg['raw_dir'] / 'translation.tar'
    with tarfile.open(path) as archive:
        members = [m for m in archive.getmembers() if 'varying_length_25to100' in m.name and m.name.endswith('.csv.gz')]
        if len(members) != 1:
            raise ValueError('expected one varying-length assay')
        with gzip.GzipFile(fileobj=archive.extractfile(members[0])) as handle:
            frame = pd.read_csv(handle)
    policy = cfg['translation']
    frame = frame[(frame['set'] == 'random') & (frame['total_reads'] >= policy['minimum_reads']) & frame['rl'].notna()].copy()
    frame['sequence'] = frame['utr'].map(normalized_sequence)
    frame = frame.groupby('sequence', as_index=False).agg(rl=('rl', 'mean'), total_reads=('total_reads', 'sum'))
    frame['length'] = frame['sequence'].str.len()
    frame['layout'] = frame['sequence'].map(layout_signature)
    frame['layout_bucket'] = frame['layout'].map(sequence_bucket)
    frame.loc[frame['layout'].isin(policy['baseline_layouts']), 'layout_bucket'] = 0
    frame['stable_order'] = frame['sequence'].map(lambda s: hashlib.sha256(s.encode()).hexdigest())
    return frame.sort_values('stable_order').head(policy['maximum_rows']).reset_index(drop=True)


def predict(model: torch.nn.Module, tensors: dict[str, torch.Tensor], indexes: np.ndarray, batch_size: int) -> np.ndarray:
    """Predict without exposing outcomes to the fitted model."""
    model.eval()
    output = []
    with torch.no_grad():
        for start in range(0, len(indexes), batch_size):
            ix = indexes[start:start + batch_size]
            output.append(model({key: value[ix] for key, value in tensors.items()}).cpu().numpy())
    return np.concatenate(output)


def translation(cfg: dict[str, Any], seed: int) -> None:
    """Fit matched sequence controls and a learned scanning recursion on frozen shifts."""
    folder = open_task(cfg, f'translation/seed_{seed}')
    frame = load_translation(cfg)
    policy, training = cfg['translation'], cfg['training']
    short = frame['length'].to_numpy() <= policy['training_maximum_length']
    buckets = frame['layout_bucket'].to_numpy()
    splits = {'train': np.flatnonzero(short & (buckets < 8)),
              'validation_layout': np.flatnonzero(short & (buckets == 8)),
              'test_layout': np.flatnonzero(short & (buckets == 9))}
    for phase, key in [('validation_length', 'validation_length_range'), ('test_length', 'test_length_range')]:
        lo, hi = policy[key]
        splits[phase] = np.flatnonzero(frame['length'].between(lo, hi).to_numpy())
    if min(map(len, splits.values())) < 100:
        write_json(folder / 'summary.json', {'status': 'data_blocked', 'counts': {k: len(v) for k, v in splits.items()}, 'reason': 'insufficient examples for a frozen shift'})
        return
    train = splits['train']
    set_seed(seed)
    torch.set_num_threads(training['threads'])
    device = torch.device(training['device'] if torch.cuda.is_available() else 'cpu')
    maximum_events = max(1, max(len(aug_events(s)) for s in frame['sequence']))
    if maximum_events > policy['maximum_aug_events']:
        raise ValueError('observed event count exceeds configured bound')
    arrays = translation_tensors(frame['sequence'].tolist(), policy['test_length_range'][1], maximum_events)
    scaler = StandardScaler().fit(arrays['features'][train])
    arrays['features'] = scaler.transform(arrays['features']).astype(np.float32)
    tensors = {key: torch.from_numpy(value).to(device) for key, value in arrays.items()}
    target = frame['rl'].to_numpy(dtype=np.float32)
    mean, std = float(target[train].mean()), float(target[train].std())
    labels = torch.from_numpy((target - mean) / std).to(device)
    validation = np.concatenate([splits['validation_layout'], splits['validation_length']])
    validations = ['validation_layout', 'validation_length']
    frame.to_csv(folder / 'cohort.csv.gz', index=False)
    np.savez_compressed(folder / 'splits.npz', **splits)
    write_json(folder / 'cohort_summary.json', {'rows': len(frame), 'counts': {k: len(v) for k, v in splits.items()},
        'layout_counts': {k: int(frame.iloc[v]['layout'].nunique()) for k, v in splits.items()},
        'maximum_aug_events': maximum_events, 'target_training_mean': mean, 'target_training_std': std,
        'source_sha256': sha256(ROOT / cfg['raw_dir'] / 'translation.tar'), 'unique_full_sequences': True,
        'near_identity_filter': 'not performed; random synthetic library, exact sequence exclusion only'})
    np.savez_compressed(folder / 'preprocessing.npz', mean=scaler.mean_, scale=scaler.scale_, target_mean=mean, target_std=std)
    results, histories = {}, []
    for mode in ['ridge', 'features', 'cnn', 'framepool', 'no_reinit', 'scan']:
        candidates = []
        penalties = [0.01, 1.0, 100.0] if mode == 'ridge' else training['weight_decays']
        for penalty in penalties:
            set_seed(seed)
            best_state, best_score, best_epoch = None, float('inf'), -1
            if mode == 'ridge':
                model = Ridge(alpha=penalty).fit(arrays['features'][train], target[train])
                scores = {phase: float(mean_absolute_error(target[splits[phase]], model.predict(arrays['features'][splits[phase]]))) for phase in validations}
                best_score = sum(scores.values()) / len(scores)
                best_state = model
            else:
                model = TranslationPredictor(arrays['features'].shape[1], training['hidden'], mode).to(device)
                optimizer = torch.optim.AdamW(model.parameters(), lr=training['learning_rate'], weight_decay=penalty)
                stale = 0
                for epoch in range(training['epochs']):
                    model.train()
                    order = train[torch.randperm(len(train)).numpy()]
                    for start in range(0, len(order), training['batch_size']):
                        ix = order[start:start + training['batch_size']]
                        optimizer.zero_grad(set_to_none=True)
                        prediction = model({key: value[ix] for key, value in tensors.items()})
                        loss = torch.mean((prediction - labels[ix]) ** 2)
                        loss.backward()
                        torch.nn.utils.clip_grad_norm_(model.parameters(), 5)
                        optimizer.step()
                    vp = predict(model, tensors, validation, training['batch_size']) * std + mean
                    first = len(splits['validation_layout'])
                    scores = {'validation_layout': float(mean_absolute_error(target[splits['validation_layout']], vp[:first])),
                              'validation_length': float(mean_absolute_error(target[splits['validation_length']], vp[first:]))}
                    score = sum(scores.values()) / len(scores)
                    if score < best_score:
                        best_score, best_epoch = score, epoch
                        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                        stale = 0
                    else:
                        stale += 1
                    if epoch % 10 == 0:
                        LOG.info('seed=%s mode=%s decay=%s epoch=%s validation_mae=%0.5f', seed, mode, penalty, epoch, score)
                    if epoch + 1 >= training['minimum_epochs'] and stale >= training['patience']:
                        break
                model.load_state_dict(best_state)
                scores = {phase: float(mean_absolute_error(target[splits[phase]], predict(model, tensors, splits[phase], training['batch_size']) * std + mean)) for phase in validations}
            candidates.append((best_score, penalty, best_epoch, best_state, scores))
            histories.append(dict(mode=mode, penalty=penalty, epoch=best_epoch, validation=scores))
            write_json(folder / 'fits.json', histories)
        selected = min(candidates, key=lambda item: item[0])
        _, penalty, epoch, state, _ = selected
        saved = {'labels': target}
        record = {'penalty': penalty, 'epoch': epoch, 'metrics': {}}
        if mode == 'ridge':
            full_prediction = state.predict(arrays['features']).astype(np.float32)
            np.savez_compressed(folder / 'ridge_parameters.npz', coefficient=state.coef_, intercept=state.intercept_)
        else:
            model.load_state_dict(state)
            torch.save(state, folder / f'{mode}.pt')
            full_prediction = predict(model, tensors, np.arange(len(frame)), training['batch_size']) * std + mean
            record['parameters_total'] = sum(p.numel() for p in model.parameters())
        saved['prediction'] = full_prediction
        for phase, indexes in splits.items():
            record['metrics'][phase] = {'mae': float(mean_absolute_error(target[indexes], full_prediction[indexes]))}
        np.savez_compressed(folder / f'{mode}_predictions.npz', **saved)
        results[mode] = record
        LOG.info('completed seed=%s mode=%s metrics=%s', seed, mode, record['metrics'])
        write_json(folder / 'partial_results.json', results)
    gates = {}
    for phase in validations:
        control = min(results[mode]['metrics'][phase]['mae'] for mode in ['ridge', 'features', 'cnn', 'framepool', 'no_reinit'])
        candidate = results['scan']['metrics'][phase]['mae']
        gates[phase] = {'best_control_mae': control, 'candidate_mae': candidate,
                        'relative_gain': 1 - candidate / control, 'passed': bool(candidate <= (1 - policy['relative_error_gain']) * control)}
    write_json(folder / 'summary.json', {'status': 'complete', 'seed': seed, 'models': results,
        'validation_gates': gates, 'passed': all(g['passed'] for g in gates.values()), 'fit_count': len(histories)})
    write_json(folder / 'status.json', {'status': 'complete'})


def audit_probing(cfg: dict[str, Any]) -> None:
    """Audit independently mutated profiles with PDB-supported structural annotations."""
    folder = open_task(cfg, 'probing_audit')
    records = []
    policy = cfg['active_probing']
    for path in sorted((ROOT / cfg['raw_dir'] / 'rmdb').glob('*.rdat')):
        try:
            text = path.read_text()
            for assay in parse_rdat(text):
                single, wt = [], []
                for index, annotation in assay.annotations.items():
                    mutations = re.findall(r'mutation:([^\s]+)', annotation)
                    if 'badQuality' in annotation or index not in assay.profiles:
                        continue
                    if mutations == ['WT']:
                        wt.append(index)
                    if len(mutations) == 1 and re.fullmatch(r'[ACGU]-?\d+[ACGU]', mutations[0]):
                        single.append(index)
                if len(single) < policy['minimum_profiles']:
                    continue
                pooled = any(word in text.lower() for word in ['mutate-and-map-seq', 'm2-seq', 'm2seq', 'error-prone pcr'])
                pdb = 'sequenceSource:PDB' in assay.metadata
                try:
                    pairs = structure_pairs(assay.structure)
                    structural = bool(pairs) and len(assay.structure) == len(assay.sequence)
                except ValueError:
                    structural = False
                records.append(dict(file=path.name, name=assay.name, sequence=assay.sequence.upper().replace('T', 'U'),
                    single_profiles=len(single), wildtype_profiles=len(wt), pdb_reference=pdb, pooled=pooled,
                    structural_reference_valid=structural, eligible=bool(wt and pdb and structural and not pooled),
                    sha256=sha256(path)))
        except Exception as exc:
            LOG.warning('RDAT parse failed %s: %s', path.name, exc)
    eligible = [record for record in records if record['eligible']]
    systems = {record['name'].lower().strip() for record in eligible}
    write_json(folder / 'assays.json', records)
    write_json(folder / 'summary.json', {'status': 'eligible' if len(systems) >= policy['minimum_systems'] else 'data_blocked',
        'candidate_assays': len(records), 'eligible_assays': len(eligible), 'independent_system_names': sorted(systems),
        'systems': len(systems), 'required': policy['minimum_systems'],
        'note': 'Header reference and experimental-unit audit only; reference pairing verification still required before structure-recovery replay.'})


def main() -> None:
    """Dispatch a configured task without overwriting any completed evidence."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_new_directions_20261110.yaml')
    parser.add_argument('--task', required=True, choices=['translation', 'probing_audit'])
    parser.add_argument('--seed', type=int, default=11)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    cfg['_config'] = args.config
    set_seed(cfg['seed'])
    if args.task == 'translation':
        translation(cfg, args.seed)
    elif args.task == 'probing_audit':
        audit_probing(cfg)


if __name__ == '__main__':
    main()
