"""Replay selected RNA checkpoints and measure mature-arm ranking sensitivity."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_rna_cold_training import job_path, load_trial
from src.models.arm_sensitivity import ArmCurve, certify_curve, pessimistic_ranks
from src.models.protein_context import mean_adjacency
from src.models.rna_pairing import PairingPredictor, SeedEvidence, pairing_channels
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def digest(path: Path) -> str:
    """Hash an input without loading a large file at once."""
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Serialize experiment receipts with strict finite numeric values."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def ordered_nodes(nodes: list[int], seed: int, limit: int) -> list[int]:
    """Choose nodes without using labels, model scores or arm composition."""
    return sorted(nodes, key=lambda n: hashlib.sha256(f'{seed}:{n}'.encode()).hexdigest())[:limit]


def run(config_path: Path) -> dict[str, Any]:
    """Run an outcome-free frozen-model sensitivity study with direct replay."""
    cfg = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    set_seed(cfg['seed']); torch.set_num_threads(cfg['threads'])
    out = ROOT / cfg['results_dir'] / cfg['run_name']
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'summary.json').exists():
        raise FileExistsError('preserving existing final-project attempt')
    setup_logging('INFO', log_file=out / 'analysis.log')
    coverage_path = ROOT / cfg['feature_coverage']
    if json.loads(coverage_path.read_text())['rna_fm_used'] is not True:
        raise ValueError('genuine RNA-FM coverage receipt required')
    scfg = yaml.safe_load((ROOT / cfg['source_config']).read_text())
    source = ROOT / scfg['paths']['results_dir'] / 'runs' / scfg['run_name']
    selection = json.loads((source / 'selection.json').read_text())
    selected = next(row for row in selection['selected'] if row['condition'] == cfg['source_condition'])
    if selected['condition'] != 'raw_seed':
        raise ValueError('analysis currently supports the raw observed-channel branch')
    bank_path = ROOT / cfg['sequence_bank']; bank_data = json.loads(bank_path.read_text())
    bank = SeedEvidence(bank_data['sequences'], bank_data['arms'],
                        yaml.safe_load((ROOT / scfg['source_config']).read_text())['features']['prefix_length'],
                        3, cfg['seed'])
    protocol_path = source / 'partitions' / str(cfg['source_partition']) / 'protocol.npz'
    p = dict(np.load(protocol_path))
    query_nodes = p[cfg['query_partition'] + '_nodes']
    eligible = [int(i) for i in query_nodes if len(set(bank_data['arms'][i])) == 2]
    queries = ordered_nodes(eligible, cfg['seed'], cfg['maximum_queries'])
    candidates = [int(i) for i in p[cfg['target_partition'] + '_nodes']
                  if len(bank_data['arms'][i]) == cfg['target_arms'] and
                  len(bank_data['sequences'][i]) >= cfg['minimum_target_length']]
    targets = ordered_nodes(candidates, cfg['seed'] + 1, cfg['maximum_targets'])
    if not queries or len(targets) < cfg['top_k']:
        raise ValueError('insufficient prespecified eligible nodes')
    assert not set(queries) & set(p['message_rri'].ravel())
    assert set(targets) <= set(p['warm_nodes'])
    plan_files = [config_path, ROOT / cfg['design_file'], ROOT / 'src/models/arm_sensitivity.py',
                  ROOT / 'scripts/run_final_project.py', ROOT / 'tests/test_arm_sensitivity.py',
                  ROOT / 'src/models/rna_pairing.py', ROOT / cfg['source_config'],
                  source / 'selection.json', protocol_path, bank_path, coverage_path,
                  source / 'partitions' / str(cfg['source_partition']) / 'inputs.npz']
    manifest = {str(path.relative_to(ROOT)): digest(path) for path in plan_files}
    write_json(out / 'plan.json', {'config': cfg, 'inputs_sha256': manifest,
        'queries': queries, 'targets': targets, 'eligible_queries': len(eligible),
        'selection_rule': 'SHA256(seed:node index), no scores or outcomes',
        'started_utc': datetime.now(timezone.utc).isoformat()})
    (out / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    (out / 'links_report.txt').write_text('https://github.com/tanay-kadam/RNA\n'
        'https://www.vldb.org/pvldb/vol11/p866-mouratidis.pdf\n'
        'https://arxiv.org/abs/1702.01135\n'
        'Exploratory frozen-model sensitivity, not biological validation.\n')
    rows, saved = [], {'queries': np.array(queries), 'targets': np.array(targets)}
    tolerance = cfg['rank_tolerance']; verification = {'replayed_checkpoints': 0,
        'direct_probe_scores': 0, 'witness_ranks': 0, 'max_score_error': 0.,
        'validation_replays': 0, 'query_message_disjoint': True, 'targets_warm': True,
        'rna_fm_used': True}
    started = time.perf_counter()
    for seed in cfg['initialization_seeds']:
        lock = next(r for r in selected['runs'] if r['job']['seed'] == seed)
        job = {**lock['job'], 'partition': cfg['source_partition']}
        checkpoint_path = job_path(scfg, job) / 'checkpoint.pt'
        if digest(checkpoint_path) != lock['checkpoint_sha256']:
            raise ValueError('checkpoint does not match locked development selection')
        manifest[str(checkpoint_path.relative_to(ROOT))] = digest(checkpoint_path)
        protocol, inputs, tensors, normal = load_trial(scfg, job, torch.device('cpu'))
        state = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
        np.testing.assert_array_equal(state['mean'], normal['mean'])
        np.testing.assert_array_equal(state['std'], normal['std'])
        model = PairingPredictor(inputs['x'].shape[1], job['hidden'], scfg['training']['layers'],
                                 scfg['experiments']['dropout'])
        model.load_state_dict(state['state_dict']); model.eval()
        adjacency = mean_adjacency(protocol['message_rri'], len(inputs['x']), torch.device('cpu'))
        with torch.no_grad():
            z = model.encode(tensors['x'], adjacency)
            val = model.score(z, torch.as_tensor(protocol['val_pairs']), tensors['val_channels'], tensors['flags'])
        reference = np.load(job_path(scfg, job) / 'validation_predictions.npz')['scores']
        np.testing.assert_allclose(val.numpy(), reference, atol=2e-5, rtol=2e-5)
        verification['validation_replays'] += 1
        model = model.double(); z = model.encode(tensors['x'].double(), adjacency.double()).detach()
        flags = tensors['flags'].double()
        for query in queries:
            pairs = torch.tensor([[query, target] for target in targets])
            arms = sorted(set(bank_data['arms'][query]))
            raw = [np.asarray([bank.scan(target, arm) for target in targets]) for arm in arms]
            endpoint = [np.pad(v, ((0, 0), (0, 36))) for v in raw]
            channels = [(v - normal['mean']) / normal['std'] for v in endpoint]
            with torch.no_grad():
                a, b = z[pairs[:, 0]], z[pairs[:, 1]]
                rep = torch.cat([a * b, (a - b).abs()], dim=1)
                f = flags[pairs]
                gate = (f.max(1).values * torch.sigmoid(model.gate(torch.cat([
                    rep, f.sum(1, keepdim=True), (f[:, :1] - f[:, 1:]).abs()], dim=1))).squeeze(1)).numpy()
                first, last = model.evidence[0], model.evidence[3]
                w1, b1 = first.weight.numpy(), first.bias.numpy()
                w2, b2 = last.weight.numpy().ravel(), float(last.bias[0])
                base = model.decoder(rep).numpy().ravel() + gate * b2
                offset = channels[1] @ w1.T + b1
                slope = (channels[0] - channels[1]) @ w1.T
                curve = ArmCurve(base, offset, slope, gate[:, None] * w2)
                rng = np.random.default_rng(cfg['seed'] + query + seed)
                probes = np.r_[0., 1., .5, rng.uniform(0, 1, 17)]
                direct = np.stack([model.score(z, pairs, torch.as_tensor(
                    pval * channels[0] + (1 - pval) * channels[1]), flags).numpy() for pval in probes])
                error = float(np.abs(direct - curve.evaluate(probes)).max())
                np.testing.assert_allclose(direct, curve.evaluate(probes), atol=1e-10, rtol=1e-10)
                verification['max_score_error'] = max(verification['max_score_error'], error)
                verification['direct_probe_scores'] += direct.size
            prefix = f's{seed}_q{query}'
            saved.update({prefix + '_base': base, prefix + '_offset': offset,
                          prefix + '_slope': slope, prefix + '_weight': curve.weight})
            for interval in cfg['intervals']:
                timer = time.perf_counter()
                result = certify_curve(curve, tuple(interval), cfg['top_k'], tolerance)
                seconds = time.perf_counter() - timer
                points = np.linspace(*interval, cfg['grid_points'])
                grid_values = curve.evaluate(points)
                grid_max = pessimistic_ranks(grid_values, tolerance).max(0)
                endpoint_max = pessimistic_ranks(curve.evaluate(np.array(interval)), tolerance).max(0)
                assert np.all(grid_max <= result['maximum_rank'])
                with torch.no_grad():
                    witness_values = np.stack([model.score(z, pairs, torch.as_tensor(
                        pval * channels[0] + (1 - pval) * channels[1]), flags).numpy()
                        for pval in result['witness']])
                witness = pessimistic_ranks(witness_values, tolerance).diagonal()
                np.testing.assert_array_equal(witness, result['maximum_rank'])
                verification['witness_ranks'] += len(targets)
                affine_endpoints = curve.evaluate(np.array([0., 1.]))
                affine_values = ((1 - points[:, None]) * affine_endpoints[0] +
                                 points[:, None] * affine_endpoints[1])
                affine_error = np.abs(grid_values - affine_values)
                row = {'seed': seed, 'query': query, 'interval': interval,
                    'targets': len(targets), 'activation_regions': result['activation_regions'],
                    'certified': int(result['guaranteed'].sum()),
                    'pairwise_certified': int((result['pairwise_rank_bound'] <= cfg['top_k']).sum()),
                    'independent_certified': int((result['independent_rank_bound'] <= cfg['top_k']).sum()),
                    'endpoint_false_certificates': int(((endpoint_max <= cfg['top_k']) & ~result['guaranteed']).sum()),
                    'grid_false_certificates': int(((grid_max <= cfg['top_k']) & ~result['guaranteed']).sum()),
                    'maximum_endpoint_blend_score_error': float(affine_error.max()),
                    'seconds': seconds}
                rows.append(row)
                suffix = prefix + '_interval_' + str(interval[0]) + '_' + str(interval[1])
                saved.update({suffix + '_' + key: value for key, value in result.items()
                              if isinstance(value, np.ndarray)})
                saved[suffix + '_grid_maximum_rank'] = grid_max
                saved[suffix + '_endpoint_maximum_rank'] = endpoint_max
            LOG.info('seed=%s query=%s complete', seed, query)
        verification['replayed_checkpoints'] += 1
    np.savez_compressed(out / 'curves.npz', **saved)
    aggregate = []
    for interval in cfg['intervals']:
        subset = [r for r in rows if r['interval'] == interval]
        keys = ['certified', 'pairwise_certified', 'independent_certified',
                'endpoint_false_certificates', 'grid_false_certificates']
        aggregate.append({'interval': interval, 'query_seed_runs': len(subset),
            **{key: sum(r[key] for r in subset) for key in keys},
            'runs_with_certificates': sum(r['certified'] > 0 for r in subset),
            'median_seconds': float(np.median([r['seconds'] for r in subset])),
            'maximum_endpoint_blend_score_error': max(r['maximum_endpoint_blend_score_error'] for r in subset)})
    summary = {'status': 'complete', 'queries': len(queries), 'eligible_queries': len(eligible),
        'targets_per_query': len(targets), 'seeds': cfg['initialization_seeds'], 'rows': rows,
        'aggregate': aggregate, 'verification': verification,
        'elapsed_seconds': time.perf_counter() - started, 'inputs_sha256': manifest,
        'curves_sha256': digest(out / 'curves.npz'),
        'scope': 'counterfactual input-feature mixtures for frozen learned scores; no accuracy or biological guarantee',
        'arithmetic': 'finite-region complete in real arithmetic; float64 with conservative tie margin, not interval proof'}
    write_json(out / 'verification.json', verification)
    write_json(out / 'summary.json', summary)
    return summary


def main() -> None:
    """Run the frozen final-project analysis from YAML."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_final_project.yaml')
    args = parser.parse_args()
    result = run(ROOT / args.config)
    print(json.dumps({k: result[k] for k in ['status', 'queries', 'targets_per_query', 'aggregate', 'verification']}))


if __name__ == '__main__':
    main()
