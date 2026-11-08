"""Read-only audit of frozen code/data, checkpoints and simulator artifacts."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def verify(cfg: dict[str, Any]) -> dict[str, Any]:
    """Audit immutable inputs, selection records, masked labels and saved outputs."""
    out = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    setup_logging('INFO', log_file=out / 'verify.log')
    execution = json.loads((out / 'execution_manifest.json').read_text())
    for relative, expected in execution['files_sha256'].items():
        if digest(ROOT / relative) != expected:
            raise ValueError('frozen execution file changed: ' + relative)
    inputs = json.loads((out / 'input_manifest.json').read_text())
    amendments = []
    for relative, expected in inputs.items():
        if digest(ROOT / relative) != expected:
            if relative in {cfg['design_file'], 'src/graph/reliable_discovery.py'}:
                amendments.append(relative)
            else:
                raise ValueError('unexpected input drift: ' + relative)
    actual_counts = Counter()
    validation_roundoff = []
    captures_by_run: dict[tuple[int, int], list[np.ndarray]] = {}
    ledger = json.loads((out / 'source_ledger.json').read_text())
    known = {(r['a'], r['b']) for r in ledger}
    with np.load(ROOT / cfg['paths']['covered_inputs']) as inherited:
        known.update(map(tuple, inherited['rri'].tolist()))
    prior = float(cfg['evidence']['class_prior'])
    topk = []
    tests = ET.parse(out / 'final_tests.xml').getroot()
    suites = list(tests.iter('testsuite'))
    test_counts = {key: sum(int(s.get(key, 0)) for s in suites)
                   for key in ['tests', 'failures', 'errors', 'skipped']}
    if test_counts['failures'] or test_counts['errors']:
        raise ValueError('final repository tests failed')
    for partition in cfg['data']['partition_seeds']:
        data_path = out / 'partitions' / str(partition) / 'data.npz'
        data = dict(np.load(data_path))
        seen = set()
        for phase in ['train', 'validation', 'test']:
            pairs, labels = data[phase + '_pairs'], data[phase + '_labels']
            phase_set = set(map(tuple, pairs.tolist()))
            if seen & phase_set:
                raise ValueError('candidate-pair split leakage')
            seen.update(phase_set)
            if known & set(map(tuple, pairs[labels == 0].tolist())):
                raise ValueError('known-source pair sampled as unlabeled')
        if seen & set(map(tuple, data['message_pairs'].tolist())):
            raise ValueError('supervised pairs leaked into topology')
        for seed in cfg['training']['seeds']:
            captures_by_run[(partition, seed)] = []
            for trial in sorted((out / 'trials' / str(partition)).glob('*_s' + str(seed))):
                record = json.loads((trial / 'summary.json').read_text())
                if record['data_sha256'] != digest(data_path):
                    raise ValueError('trial was trained on different data')
                if record['config_sha256'] != digest(ROOT / 'configs/rna_reliable_discovery.yaml'):
                    raise ValueError('trial config changed')
                if digest(trial / 'checkpoint.pt') != record['checkpoint_sha256']:
                    raise ValueError('checkpoint hash changed')
                if trial.name.startswith('smoke_'):
                    if record['status'] != 'smoke_passed':
                        raise ValueError('smoke missing')
                    actual_counts['smokes'] += 1
                    continue
                actual_counts['fits'] += 1
                captures = dict(np.load(trial / 'captures.npz'))
                if np.any(captures['captured'][data['train_labels'] == 0]):
                    raise ValueError('capture simulation revealed false positives')
                captures_by_run[(partition, seed)].append(captures['captures'])
                checkpoint = torch.load(trial / 'checkpoint.pt', map_location='cpu', weights_only=False)
                history = json.loads((trial / 'history.json').read_text())
                best = max(history, key=lambda r: r['validation_ap'])
                if checkpoint['best_epoch'] != best['epoch'] or record['best_epoch'] != best['epoch']:
                    raise ValueError('checkpoint not selected by earliest best validation AP')
                pred = dict(np.load(trial / 'predictions.npz'))
                selected_ap = average_precision_score(data['validation_labels'], pred['validation'])
                if abs(selected_ap - record['validation']['ap']) > 1e-10:
                    raise ValueError('saved validation metric does not match its prediction vector')
                validation_delta = abs(selected_ap - best['validation_ap'])
                if validation_delta:
                    validation_roundoff.append({'trial': str(trial.relative_to(out)),
                                                 'absolute_ap_delta': validation_delta})
                if validation_delta > 1e-5:
                    raise ValueError(f'selected checkpoint validation vector inconsistent: {trial}: history={best["validation_ap"]} replay={selected_ap}')
                if abs(average_precision_score(data['test_labels'], pred['test']) - record['test']['ap']) > 1e-10:
                    raise ValueError('test AP inconsistent')
                actual_counts['prediction_sets'] += 2
                if record['prior'] == prior:
                    order = np.argsort(-pred['test'], kind='stable')
                    for k in cfg['evaluation']['top_k']:
                        topk.append({'partition': partition, 'seed': seed, 'method': record['method'],
                                     'k': k, 'withheld_positives_recovered': int(data['test_labels'][order[:k]].sum()),
                                     'scope': 'sampled observed/unlabeled benchmark, not biological precision'})
            sim = out / 'simulations' / str(partition) / str(seed)
            if json.loads((sim / 'summary.json').read_text())['status'] != 'completed':
                raise ValueError('simulation not completed')
            actual_counts['simulation_runs'] += 1
            ambiguity = dict(np.load(sim / 'identity_inputs.npz'))
            groups = np.unique(np.r_[data['validation_pairs'][:, 1], data['test_pairs'][:, 1]])
            if not np.array_equal(ambiguity['candidates'][groups, ambiguity['truth'][groups]], groups):
                raise ValueError('concealed identity mismatch')
            for path in sim.glob('*_cost*_budget*.json'):
                replay = json.loads(path.read_text())
                history = replay['history']
                actions = [(r['action'], r['index']) for r in history]
                if len(actions) != len(set(actions)):
                    raise ValueError('a verification action paid twice')
                if sum(r['cost'] for r in history) > replay['budget'] + 1e-9:
                    raise ValueError('oracle budget overspent')
                actual_counts['oracle_histories'] += 1
    for observations in captures_by_run.values():
        if any(not np.array_equal(observations[0], row) for row in observations[1:]):
            raise ValueError('baseline observation realizations differ')
    write_json(out / 'report/top_k_recovery.json', topk)
    result = {'status': 'passed', 'counts': dict(actual_counts), 'repository_tests': test_counts,
              'frozen_execution_files_checked': len(execution['files_sha256']),
              'input_manifest_files_checked': len(inputs), 'documented_pretraining_amendments': amendments,
              'known_pairs_checked': len(known), 'captured_baselines_share_observations': True,
              'checkpoint_selection': 'earliest best validation AP verified',
              'history_replay_ap_roundoff': {'tolerance': 1e-5, 'affected_trials': validation_roundoff,
                    'maximum': max((r['absolute_ap_delta'] for r in validation_roundoff), default=0),
                    'note': 'Tiny ranking/tie changes after checkpoint reload; saved metrics recomputed exactly from saved vectors. GPU logit replays separately require max delta <=1e-4.'},
              'limitations': ['same author verification, not an independent external review',
                              'natural identity truth unavailable; simulated oracle uses benchmark labels',
                              'negative-source exclusion was checked against mapped ledger and inherited graph; ambiguous exclusions reside in preparation code']}
    write_json(out / 'report/verification.json', result)
    LOG.info('Audit passed: %s', actual_counts)
    return result


def main() -> None:
    """Verify the completed configured study."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    print(json.dumps(verify(cfg)))


if __name__ == '__main__':
    main()
