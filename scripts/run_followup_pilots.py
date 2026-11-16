"""Fit bounded, source-separated distribution and dynamics pilot comparisons."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import pickle
import sys
import time
from typing import Any

import numpy as np
from scipy.special import softmax
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.prepare_followup_pilots import hash_file, write_json
from src.models.followup_pilots import DecayPredictor, DistributionPredictor, RegisterPredictor, distribution_scores, macro_error
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def assay_metrics(task: str, arrays: dict[str, np.ndarray], prediction: np.ndarray, reference_prediction: np.ndarray | None,
                  indices: np.ndarray, audit: dict[str, Any]) -> dict[str, float]:
    """Evaluate only observable assay outcomes, averaging independent groups equally."""
    y, groups = arrays['truth'][indices], arrays['groups'][indices]
    p = prediction[indices]
    if task.startswith('splicing'):
        return distribution_scores(y, p, groups, audit['tail_bins'])
    if task == 'decay':
        return {f't{int(t)}_mae': macro_error(np.abs(y[:, k] - p[:, k]), groups) for k, t in enumerate(arrays['times'])}
    delta = arrays['truth'][indices] - arrays['reference_truth'][indices]
    predicted_delta = p - reference_prediction[indices]
    active = np.abs(delta) > 1e-7
    direction = np.full(len(indices), np.nan)
    direction[active] = np.sign(delta[active]) == np.sign(predicted_delta[active])
    direction_by_group = [float(np.nanmean(direction[groups == g])) for g in np.unique(groups) if np.isfinite(direction[groups == g]).any()]
    return {'absolute_mae': macro_error(np.abs(y - p), groups),
            'contrast_mae': macro_error(np.abs(delta - predicted_delta), groups),
            'direction_accuracy': float(np.mean(direction_by_group))}


def selection_score(task: str, metric: dict[str, float]) -> float:
    """Select fits using the frozen validation endpoint only."""
    return metric['wasserstein' if task.startswith('splicing') else ('t8_mae' if task == 'decay' else 'contrast_mae')]


def make_model(task: str, arrays: dict[str, np.ndarray], audit: dict[str, Any], hidden: int, mode: str) -> torch.nn.Module:
    """Instantiate the declared compact prototype or matched neural control."""
    if task.startswith('splicing'):
        return DistributionPredictor(arrays['features'].shape[1], arrays['reference'].shape[1], hidden, arrays['truth'].shape[1], mode)
    if task == 'decay':
        return DecayPredictor(arrays['features'].shape[1], hidden, mode)
    return RegisterPredictor(audit['dimensions'], hidden, mode)


def run_task(cfg: dict[str, Any], task: str, requested_seed: int | None = None) -> None:
    """Train and retain checkpoints, all hyperparameter fits and final predictions."""
    base = ROOT / cfg['results_dir'] / cfg['run_name'] / task
    audit = json.loads((base / 'summary.json').read_text())
    if not audit['eligible']:
        LOG.info('%s data gate blocked; no fitting', task)
        return
    training = cfg['training']
    torch.set_num_threads(training['threads'])
    device = torch.device(training['device'] if torch.cuda.is_available() else 'cpu')
    arrays = dict(np.load(base / 'inputs.npz'))
    splits = dict(np.load(base / 'splits.npz'))
    train = splits['train']
    scaler = StandardScaler().fit(arrays['features'][train])
    arrays['features'] = scaler.transform(arrays['features']).astype(np.float32)
    if task == 'frameshift':
        arrays['reference'] = scaler.transform(arrays['reference']).astype(np.float32)
    elif task.startswith('splicing'):
        reference_scaler = StandardScaler().fit(arrays['reference'][train])
        arrays['reference'] = reference_scaler.transform(arrays['reference']).astype(np.float32)
    coverage = json.loads((ROOT / cfg['feature_coverage']).read_text())
    if coverage.get('rna_fm_used') is not True:
        raise ValueError('historical RNA-FM coverage receipt is not true')
    modes = ['direct', 'location_scale', 'transport'] if task.startswith('splicing') else (['single', 'mixture', 'quadratic', 'phase'] if task == 'decay' else ['direct', 'additive', 'register'])
    seeds = [requested_seed] if requested_seed is not None else training['seeds']
    for seed in seeds:
        folder = base / f'seed_{seed}'
        folder.mkdir(exist_ok=True)
        setup_logging('INFO', folder / 'fit.log')
        np.savez_compressed(folder / 'preprocessing.npz', mean=scaler.mean_, scale=scaler.scale_,
                            reference_mean=reference_scaler.mean_ if task.startswith('splicing') else np.array([]),
                            reference_scale=reference_scaler.scale_ if task.startswith('splicing') else np.array([]))
        source_files = [Path(__file__), ROOT / 'src/models/followup_pilots.py', ROOT / 'configs/rna_followup_pilots_20261111.yaml']
        write_json(folder / 'manifest.json', {'files': {str(p.relative_to(ROOT)): hash_file(p) for p in source_files}, 'historical_rna_fm_used': True,
                                            'functional_model_uses_rna_fm_features': False, 'device': str(device)})
        tensors = {k: torch.as_tensor(v, dtype=torch.float32, device=device) for k, v in arrays.items() if k != 'groups'}
        y = tensors['truth']
        train_groups = arrays['groups'][train]
        frequencies = {g: int(np.sum(train_groups == g)) for g in np.unique(train_groups)}
        weights = np.array([1 / frequencies[g] if g in frequencies else 0 for g in arrays['groups']], np.float32)
        weights *= len(train) / weights[train].sum()
        weight = torch.as_tensor(weights, device=device)
        scale = torch.as_tensor(np.maximum(arrays['truth'][train].std(axis=0), 0.1), device=device)
        records, fit_records = {}, []

        def predict(model: torch.nn.Module) -> tuple[np.ndarray, np.ndarray | None]:
            model.eval()
            chunks, reference_chunks = [], []
            with torch.no_grad():
                for start in range(0, len(y), 4096):
                    ix = slice(start, start + 4096)
                    if task.startswith('splicing'):
                        value = model(tensors['features'][ix], tensors['reference'][ix])
                    elif task == 'decay':
                        value = model(tensors['features'][ix], tensors['times'])
                    else:
                        value = model(tensors['features'][ix])
                        reference_chunks.append(model(tensors['reference'][ix]).cpu().numpy())
                    chunks.append(value.cpu().numpy())
            return np.concatenate(chunks), np.concatenate(reference_chunks) if reference_chunks else None

        def score(prediction: np.ndarray, reference_prediction: np.ndarray | None, phases: list[str]) -> dict[str, dict[str, float]]:
            return {p: assay_metrics(task, arrays, prediction, reference_prediction, splits[p], audit) for p in phases}

        for mode in modes:
            best = (float('inf'), None, None, None)
            for decay in training['weight_decays']:
                set_seed(seed)
                model = make_model(task, arrays, audit, training['hidden'], mode).to(device)
                optimizer = torch.optim.AdamW(model.parameters(), lr=training['learning_rate'], weight_decay=decay)
                best_epoch_score, best_state, stale, chosen_epoch = float('inf'), None, 0, -1
                history = []
                started = time.monotonic()
                for epoch in range(training['epochs']):
                    model.train()
                    order = train[torch.randperm(len(train)).numpy()]
                    for start in range(0, len(order), training['batch_size']):
                        ix = order[start:start + training['batch_size']]
                        optimizer.zero_grad(set_to_none=True)
                        if task.startswith('splicing'):
                            probability = model(tensors['features'][ix], tensors['reference'][ix])
                            observed_log_probability = torch.log_softmax(probability.clamp_min(1e-20).log() - tensors['correction'].log(), dim=1)
                            errors = -(tensors['raw_probability'][ix] * observed_log_probability).sum(dim=1)
                        elif task == 'decay':
                            value = model(tensors['features'][ix], tensors['times'][:3])
                            errors = (((value - y[ix, :3]) / scale[:3]) ** 2).mean(dim=1)
                        else:
                            value = model(tensors['features'][ix])
                            reference_value = model(tensors['reference'][ix])
                            errors = ((value - y[ix]) / scale) ** 2 + ((value - reference_value - y[ix] + tensors['reference_truth'][ix]) / scale) ** 2
                        loss = (errors * weight[ix]).mean()
                        if not torch.isfinite(loss):
                            raise ValueError(f'nonfinite loss in {mode}, epoch {epoch}')
                        loss.backward()
                        torch.nn.utils.clip_grad_norm_(model.parameters(), 10)
                        optimizer.step()
                    prediction, reference_prediction = predict(model)
                    metric = score(prediction, reference_prediction, ['validation'])['validation']
                    criterion = selection_score(task, metric)
                    history.append({'epoch': epoch, 'validation': metric})
                    if criterion < best_epoch_score - 1e-7:
                        best_epoch_score, chosen_epoch, stale = criterion, epoch, 0
                        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                    else:
                        stale += 1
                    if epoch + 1 >= training['minimum_epochs'] and stale >= training['patience']:
                        break
                record = {'mode': mode, 'weight_decay': decay, 'seed': seed, 'selected_epoch': chosen_epoch,
                          'validation_score': best_epoch_score, 'seconds': time.monotonic() - started, 'history': history}
                fit_records.append(record)
                write_json(folder / 'fits.json', fit_records)
                LOG.info('%s seed=%s mode=%s wd=%s val=%s epoch=%s seconds=%.1f', task, seed, mode, decay, best_epoch_score, chosen_epoch, record['seconds'])
                if best_epoch_score < best[0]:
                    best = (best_epoch_score, best_state, decay, chosen_epoch)
            model.load_state_dict(best[1])
            prediction, reference_prediction = predict(model)
            np.savez_compressed(folder / f'{mode}_predictions.npz', prediction=prediction,
                                reference_prediction=reference_prediction if reference_prediction is not None else np.array([]))
            torch.save({'state_dict': best[1], 'mode': mode, 'hidden': training['hidden'], 'weight_decay': best[2], 'epoch': best[3]}, folder / f'{mode}.pt')
            records[mode] = {'selected_weight_decay': best[2], 'selected_epoch': best[3], 'metrics': score(prediction, reference_prediction, list(splits))}
            write_json(folder / 'summary.json', records)
        if seed == training['seeds'][0]:
            run_classical(task, arrays, splits, audit, folder, records)
        write_json(folder / 'status.json', {'status': 'complete', 'fits': len(fit_records)})


def run_classical(task: str, arrays: dict[str, np.ndarray], splits: dict[str, np.ndarray], audit: dict[str, Any], folder: Path, records: dict[str, Any]) -> None:
    """Check elementary controls before investing in expensive published comparisons."""
    x, y, train = arrays['features'], arrays['truth'], splits['train']
    classical = {}
    if task.startswith('splicing'):
        target = np.log(y[train] + 0.001)
        target -= target.mean(axis=1, keepdims=True)
        for alpha in [0.1, 10.0, 1000.0]:
            model = Ridge(alpha=alpha).fit(x[train], target)
            prediction = softmax(model.predict(x), axis=1)
            name = f'ridge_{alpha}'
            classical[name] = {'metrics': {p: assay_metrics(task, arrays, prediction, None, ix, audit) for p, ix in splits.items()}}
            np.savez_compressed(folder / f'{name}_predictions.npz', prediction=prediction, reference_prediction=np.array([]))
            with (folder / f'{name}.pkl').open('wb') as handle:
                pickle.dump(model, handle)
    elif task == 'frameshift':
        for penalty in [0.1, 1.0, 10.0]:
            model = HistGradientBoostingRegressor(max_iter=119, max_leaf_nodes=31, max_depth=5, l2_regularization=penalty, random_state=11)
            model.fit(x[train], y[train])
            prediction, reference = model.predict(x), model.predict(arrays['reference'])
            name = f'boosting_{penalty}'
            classical[name] = {'metrics': {p: assay_metrics(task, arrays, prediction, reference, ix, audit) for p, ix in splits.items()}}
            np.savez_compressed(folder / f'{name}_predictions.npz', prediction=prediction, reference_prediction=reference)
            with (folder / f'{name}.pkl').open('wb') as handle:
                pickle.dump(model, handle)
    write_json(folder / 'classical_summary.json', classical)


def main() -> None:
    """Run a configured task with three independent initialization seeds."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_followup_pilots_20261111.yaml')
    parser.add_argument('--task', required=True, choices=['splicing_ir', 'splicing_five', 'decay', 'frameshift'])
    parser.add_argument('--seed', type=int)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    run_task(cfg, args.task, args.seed)


if __name__ == '__main__':
    main()
