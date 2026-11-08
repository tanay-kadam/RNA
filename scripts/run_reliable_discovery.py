"""Execute matched discovery pilots, selected-checkpoint replays and simulations."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.graph.reliable_discovery import (binary_metrics, calibrate_claims, capture_propensities,
    claim_metrics, estimate_capture_union, identity_actions, verification_replay)
from src.models.protein_context import mean_adjacency
from src.models.reliable_discovery import ReliablePredictor, observed_risk
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def suite_path(cfg: dict[str, Any]) -> Path:
    """Resolve the configured run without touching historical artifacts."""
    return ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']


def variants(cfg: dict[str, Any]) -> list[tuple[str, float]]:
    """Return locked primary fits and class-prior sensitivity controls."""
    result = []
    for method in cfg['evidence']['methods']:
        priors = cfg['evidence']['prior_sensitivity'] if method in {'nnpu', 'provenance_pu'} else [cfg['evidence']['class_prior']]
        result.extend((method, float(prior)) for prior in priors)
    return result


def score_pairs(model: ReliablePredictor, x: torch.Tensor, adjacency: torch.Tensor,
                pairs: np.ndarray, batch: int) -> np.ndarray:
    """Score all requested pairs in evaluation mode with fixed training topology."""
    model.eval()
    with torch.no_grad():
        embeddings = model.encode(x, adjacency)
        values = [model.score(embeddings, torch.as_tensor(pairs[start:start + batch],
                  device=x.device)).cpu().numpy() for start in range(0, len(pairs), batch)]
    return np.concatenate(values)


def capture_data(data: dict[str, np.ndarray], raw: dict[str, np.ndarray],
                 cfg: dict[str, Any], seed: int) -> dict[str, Any]:
    """Freeze one simulated observation realization shared across all risk conditions."""
    pairs, labels = data['train_pairs'], data['train_labels']
    covariate = raw['log_length'][pairs].mean(1).astype(float)
    covariate = (covariate - covariate.mean()) / max(covariate.std(), 1e-6)
    spec = cfg['evidence']
    propensity = capture_propensities(covariate, spec['capture_intercepts'], spec['capture_slope'])
    rng = np.random.default_rng(seed + 44000)
    captures = (rng.random(propensity.shape) < propensity) & (labels[:, None] == 1)
    observed = captures.any(1)
    estimated, receipt = estimate_capture_union(captures, covariate, spec['capture_bins'],
                         spec['min_capture_overlap'], spec['propensity_floor'])
    union = 1 - np.prod(1 - propensity, axis=1)
    duplicate = rng.choice(spec['duplicate_counts'], size=len(labels)).astype(float)
    return {'captured': observed, 'captures': captures, 'covariate': covariate,
            'estimated': estimated, 'oracle_union': union, 'duplicates': duplicate,
            'receipt': receipt}


def fit(cfg: dict[str, Any], partition: int, seed: int, method: str,
        prior: float, smoke: bool) -> dict[str, Any]:
    """Smoke/full fit, save checkpoint and replay independently selected predictions."""
    root = suite_path(cfg)
    name = f'{method}_prior{prior:g}_s{seed}'
    out = root / 'trials' / str(partition) / ('smoke_' + name if smoke else name)
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'summary.json').exists():
        previous = json.loads((out / 'summary.json').read_text())
        if previous['status'] in {'completed', 'smoke_passed'}:
            if digest(out / 'checkpoint.pt') != previous['checkpoint_sha256']:
                raise ValueError('saved checkpoint changed')
            return previous
        raise RuntimeError('preserve incomplete fit; choose a new run version')
    setup_logging('INFO', log_file=out / 'train.log')
    set_seed(seed)
    spec = cfg['training']
    torch.set_num_threads(spec['threads'])
    device = torch.device(spec['device'])
    if device.type != 'cuda' or not torch.cuda.is_available():
        raise RuntimeError('this study requires CUDA; no CPU fallback')
    data = dict(np.load(root / 'partitions' / str(partition) / 'data.npz'))
    raw = dict(np.load(root / 'rna_inputs.npz'))
    captured = capture_data(data, raw, cfg, seed + partition)
    observed = data['train_labels'].astype(bool) if method == 'fully_observed_bce' else captured['captured']
    weights = np.ones(len(observed), dtype=np.float32)
    if method == 'naive_bce':
        weights[observed] = captured['duplicates'][observed]
    elif method == 'provenance_pu':
        weights[observed] = 1 / captured['estimated'][observed]
    elif method == 'oracle_propensity_pu':
        weights[observed] = 1 / np.maximum(captured['oracle_union'][observed], cfg['evidence']['propensity_floor'])
    x = torch.as_tensor((raw['x'] - data['mean']) / data['std'], device=device)
    adjacency = mean_adjacency(data['message_pairs'], len(x), device)
    pairs = torch.as_tensor(data['train_pairs'], device=device)
    visible = torch.as_tensor(observed, device=device)
    importance = torch.as_tensor(weights, device=device)
    model = ReliablePredictor(x.shape[1], spec['hidden'], spec['layers'], spec['dropout']).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=spec['lr'])
    record = {'status': 'running', 'partition': partition, 'seed': seed, 'method': method,
              'prior': prior, 'smoke': smoke, 'device': torch.cuda.get_device_name(0),
              'gpu': os.environ.get('CUDA_VISIBLE_DEVICES'), 'command': sys.argv,
              'captured_positives': int(observed.sum()), 'training_examples': len(observed),
              'config_sha256': digest(ROOT / 'configs/rna_reliable_discovery.yaml'),
              'data_sha256': digest(root / 'partitions' / str(partition) / 'data.npz'),
              'scope': 'source-separated observed/unlabeled benchmark plus simulated captures'}
    write_json(out / 'summary.json', record)
    write_json(out / 'capture_receipt.json', captured['receipt'])
    np.savez_compressed(out / 'captures.npz', **{k: v for k, v in captured.items() if k != 'receipt'})
    (out / 'resolved_config.yaml').write_text(yaml.safe_dump({**cfg, 'trial': record}, sort_keys=False))
    (out / 'links_report.txt').write_text('Design: ' + cfg['design_file'] + '\nSource-separated pilot; no natural biological truth certification.\n')
    best, best_epoch, checkpoint = -1., 0, None
    history = []
    start = time.time()
    for epoch in range(spec['smoke_epochs'] if smoke else spec['epochs']):
        model.train()
        optimizer.zero_grad()
        logits = model.score(model.encode(x, adjacency), pairs)
        loss = observed_risk(logits, visible, importance, method, prior)
        if not torch.isfinite(loss):
            raise ValueError('nonfinite risk')
        loss.backward()
        if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
            raise ValueError('nonfinite gradient')
        optimizer.step()
        val = score_pairs(model, x, adjacency, data['validation_pairs'], spec['batch_size'])
        metric = binary_metrics(data['validation_labels'], val)['ap']
        history.append({'epoch': epoch + 1, 'risk': float(loss.detach().cpu()), 'validation_ap': metric})
        if metric > best:
            best, best_epoch = metric, epoch + 1
            checkpoint = {'state_dict': copy.deepcopy({k: v.cpu() for k, v in model.state_dict().items()}),
                          'optimizer': copy.deepcopy(optimizer.state_dict()), 'best_epoch': best_epoch,
                          'selected_by': 'validation AP', 'method': method, 'prior': prior}
        if epoch == 0 or (epoch + 1) % 25 == 0:
            LOG.info('%s epoch=%d validation_ap=%.5f loss=%.5f', name, epoch + 1, metric, history[-1]['risk'])
        if not smoke and epoch + 1 >= spec['min_epochs'] and epoch + 1 - best_epoch >= spec['patience']:
            break
    torch.save(checkpoint, out / 'checkpoint.pt')
    write_json(out / 'history.json', history)
    model.load_state_dict(checkpoint['state_dict'])
    if not smoke:
        predictions = {phase: score_pairs(model, x, adjacency, data[phase + '_pairs'], spec['batch_size'])
                       for phase in ['validation', 'test']}
        np.savez_compressed(out / 'predictions.npz', **predictions)
        replay = ReliablePredictor(x.shape[1], spec['hidden'], spec['layers'], spec['dropout']).to(device)
        replay.load_state_dict(torch.load(out / 'checkpoint.pt', map_location=device, weights_only=False)['state_dict'])
        replays = {phase: score_pairs(replay, x, adjacency, data[phase + '_pairs'], 137)
                   for phase in ['validation', 'test']}
        maximum_delta = max(float(np.abs(replays[p] - predictions[p]).max()) for p in replays)
        if maximum_delta > 1e-4:
            raise ValueError('checkpoint replay differs')
        write_json(out / 'replay.json', {'passed': True, 'max_logit_delta': maximum_delta,
                   'replay_batch_size': 137, 'selection': 'validation only'})
        record.update(test=binary_metrics(data['test_labels'], predictions['test']),
                      validation=binary_metrics(data['validation_labels'], predictions['validation']))
    record.update(status='smoke_passed' if smoke else 'completed', best_epoch=best_epoch,
                  stopped_epoch=len(history), elapsed_seconds=time.time() - start,
                  checkpoint_sha256=digest(out / 'checkpoint.pt'))
    write_json(out / 'summary.json', record)
    LOG.info('%s partition=%d seed=%d best_epoch=%d seconds=%.2f', name, partition, seed, best_epoch, record['elapsed_seconds'])
    return record


def identity_candidates(raw: dict[str, np.ndarray], groups: np.ndarray,
                        cfg: dict[str, Any], seed: int) -> dict[str, np.ndarray]:
    """Conceal original identities among same-type neighbors using a synthetic prior."""
    k = cfg['identity']['alternatives']
    pool = cfg['identity']['distractor_pool']
    rng = np.random.default_rng(seed)
    n = len(raw['types'])
    candidates = np.repeat(np.arange(n)[:, None], k, axis=1)
    priors = np.ones((n, k)) / k
    truth = np.zeros(n, dtype=int)
    for kind in np.unique(raw['types'][groups]):
        ids = np.flatnonzero(raw['types'] == kind)
        needed = groups[raw['types'][groups] == kind]
        if len(ids) < k:
            raise ValueError('too few same-type identities')
        nearest = NearestNeighbors(n_neighbors=min(len(ids), pool + 1), metric='cosine').fit(raw['fm'][ids])
        neighbors = nearest.kneighbors(raw['fm'][needed], return_distance=False)
        for node, hits in zip(needed, neighbors):
            alternatives = [int(ids[i]) for i in hits if int(ids[i]) != node]
            selected = rng.choice(alternatives, k - 1, replace=False)
            prior = rng.dirichlet(np.full(k, cfg['identity']['prior_concentration']))
            actual = int(rng.choice(k, p=prior))
            values = list(map(int, selected))
            values.insert(actual, int(node))
            candidates[node], priors[node], truth[node] = values, prior, actual
    return {'candidates': candidates, 'priors': priors, 'truth': truth}


def simulate(cfg: dict[str, Any], partition: int, seed: int) -> dict[str, Any]:
    """Run identity-specificity and verification studies from the fixed full-label reference."""
    root = suite_path(cfg)
    out = root / 'simulations' / str(partition) / str(seed)
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'summary.json').exists():
        return json.loads((out / 'summary.json').read_text())
    setup_logging('INFO', log_file=out / 'simulate.log')
    set_seed(seed)
    device = torch.device(cfg['training']['device'])
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA simulation scoring required')
    data = dict(np.load(root / 'partitions' / str(partition) / 'data.npz'))
    raw = dict(np.load(root / 'rna_inputs.npz'))
    x = torch.as_tensor((raw['x'] - data['mean']) / data['std'], device=device)
    adjacency = mean_adjacency(data['message_pairs'], len(x), device)
    spec = cfg['training']
    model = ReliablePredictor(x.shape[1], spec['hidden'], spec['layers'], spec['dropout']).to(device)
    trial = root / 'trials' / str(partition) / f'fully_observed_bce_prior{cfg["evidence"]["class_prior"]:g}_s{seed}'
    model.load_state_dict(torch.load(trial / 'checkpoint.pt', map_location=device, weights_only=False)['state_dict'])
    previous = dict(np.load(trial / 'predictions.npz'))
    calibrator = LogisticRegression(C=1e3, max_iter=1000).fit(previous['validation'][:, None], data['validation_labels'])
    groups = np.unique(np.r_[data['validation_pairs'][:, 1], data['test_pairs'][:, 1]])
    ambiguity = identity_candidates(raw, groups, cfg, seed + partition)
    k = cfg['identity']['alternatives']
    expanded_scores = {}
    for phase in ['validation', 'test']:
        pairs = data[phase + '_pairs']
        expanded = np.repeat(pairs, k, axis=0)
        expanded[:, 1] = ambiguity['candidates'][pairs[:, 1]].ravel()
        logits = score_pairs(model, x, adjacency, expanded, spec['batch_size'])
        expanded_scores[phase] = calibrator.predict_proba(logits[:, None])[:, 1].reshape(-1, k)
    phase_values = {}
    for phase in ['validation', 'test']:
        ids = data[phase + '_pairs'][:, 1]
        phase_values[phase] = (expanded_scores[phase], ambiguity['priors'][ids], ambiguity['truth'][ids], data[phase + '_labels'])
    records = []
    operating = {}
    for method in cfg['identity']['methods']:
        scores, prior, truth, labels = phase_values['validation']
        selection = calibrate_claims(scores, prior, truth, labels, method,
                    sorted(set(cfg['identity']['score_grid'] + cfg['identity']['confidence_grid'])),
                    cfg['identity']['risk_target'])
        operating[method] = selection
    write_json(out / 'identity_selection.json', operating)
    for method, selection in operating.items():
        scores, prior, truth, labels = phase_values['test']
        levels, choices = identity_actions(scores, prior, method, tuple(selection['thresholds']))
        metrics = claim_metrics(levels, choices, truth, labels)
        records.append({'method': method, **metrics})
        np.savez_compressed(out / (method + '_claims.npz'), levels=levels, choices=choices,
                            truth=truth, labels=labels, groups=data['test_groups'])
    np.savez_compressed(out / 'identity_inputs.npz', **ambiguity,
                        validation_scores=expanded_scores['validation'], test_scores=expanded_scores['test'])
    rng = np.random.default_rng(seed + partition + 61000)
    selected = rng.permutation(len(data['test_pairs']))[:cfg['verification']['max_records']]
    target_groups = data['test_pairs'][selected, 1]
    marginal = (phase_values['test'][0] * phase_values['test'][1]).sum(1)[selected]
    verification = []
    for cost in cfg['verification']['identity_costs']:
        for method in cfg['verification']['methods']:
            for budget in cfg['verification']['budgets']:
                replay = verification_replay(target_groups, marginal, data['test_labels'][selected],
                         {int(g): int(ambiguity['truth'][g]) for g in target_groups}, method,
                         cost, cfg['verification']['edge_cost'], budget,
                         cfg['verification']['horizon_edges'], seed + partition,
                         phase_values['test'][0][selected])
                filename = f'{method}_cost{cost:g}_budget{budget}.json'
                write_json(out / filename, replay)
                verification.append({'method': method, 'identity_cost': cost, 'budget': budget,
                                     'discoveries': replay['discoveries'], 'history_file': filename,
                                     'normalized_area': replay['normalized_area']})
    np.savez_compressed(out / 'verification_inputs.npz', selected=selected, groups=target_groups,
                        probabilities=marginal, labels=data['test_labels'][selected],
                        candidate_probabilities=phase_values['test'][0][selected])
    result = {'status': 'completed', 'partition': partition, 'seed': seed,
              'identity': records, 'verification': verification,
              'calibrator': {'coef': calibrator.coef_.tolist(), 'intercept': calibrator.intercept_.tolist(),
                             'fitted_on': 'validation labels only'},
              'scope': 'controlled identity and oracle simulation; no natural identity adjudication',
              'predictor_sha256': digest(trial / 'checkpoint.pt')}
    write_json(out / 'summary.json', result)
    (out / 'links_report.txt').write_text('Prediction reference: ' + str(trial) + '\n' + result['scope'] + '\n')
    return result


def run_partition(cfg: dict[str, Any], partition: int) -> None:
    """Complete every condition and five seeds on one explicitly assigned GPU."""
    root = suite_path(cfg)
    prepared = json.loads((root / 'prepared.json').read_text())
    gate = next(row for row in prepared['feasibility'] if row['partition'] == partition)
    if not gate['passed']:
        raise ValueError('source-separated feasibility gate failed')
    if prepared['config_sha256'] != digest(ROOT / 'configs/rna_reliable_discovery.yaml'):
        raise ValueError('prepared config differs from current config')
    manifest = json.loads((root / 'execution_manifest.json').read_text())
    for relative, expected in manifest['files_sha256'].items():
        if digest(ROOT / relative) != expected:
            raise ValueError('execution file drift: ' + relative)
    for seed in cfg['training']['seeds']:
        for method, prior in variants(cfg):
            fit(cfg, partition, seed, method, prior, True)
            fit(cfg, partition, seed, method, prior, False)
        simulate(cfg, partition, seed)
    write_json(root / f'partition_{partition}_complete.json', {'status': 'completed', 'partition': partition})


def main() -> None:
    """Execute one partition or an explicitly requested isolated smoke."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    parser.add_argument('--partition', type=int, required=True)
    parser.add_argument('--smoke-only', action='store_true')
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    if args.smoke_only:
        print(json.dumps(fit(cfg, args.partition, cfg['training']['seeds'][0],
                              'fully_observed_bce', cfg['evidence']['class_prior'], True)))
    else:
        run_partition(cfg, args.partition)
        print(json.dumps({'status': 'completed', 'partition': args.partition}))


if __name__ == '__main__':
    main()
