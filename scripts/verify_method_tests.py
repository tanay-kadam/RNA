"""Independently recompute saved scores and replay selected method checkpoints."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
from scipy.special import expit
from sklearn.metrics import average_precision_score, roc_auc_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_method_tests import TASKS, digest, make_model, predict, tensor_inputs, write_json
from src.models.rna_pairing import count_sites, reverse_complement
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def verify(cfg: dict[str, Any], root: Path) -> dict[str, Any]:
    """Check source locks, input hashes, metrics, grouping and model replays."""
    for name, expected in json.loads((root / 'source_manifest.json').read_text())['sha256'].items():
        if digest(ROOT / name) != expected: raise ValueError('source drift: ' + name)
    prepared = json.loads((root / 'prepared.json').read_text())
    for key, expected in prepared['input_sha256'].items():
        if digest(ROOT / cfg['inputs'][key]) != expected: raise ValueError('input drift: ' + key)
    locked = json.loads((root / 'selection_lock.json').read_text())
    checkpoint_count, prediction_count, maximum_replay = 0, 0, 0.
    results = {}
    device = torch.device('cpu')
    for task in TASKS:
        folder = root / task
        if digest(folder / 'inputs.npz') != prepared['prepared_sha256'][task]: raise ValueError('prepared input drift')
        if digest(folder / 'selection.json') != locked[task]: raise ValueError('selection lock drift')
        a = dict(np.load(folder / 'inputs.npz')); pred = dict(np.load(folder / 'predictions.npz'))
        tensors = tensor_inputs(a, device); summary = json.loads((folder / 'summary.json').read_text())
        selection = summary['selection']; local_count = 0
        for row in summary['results']:
            mode, seed, setting = row['mode'], row['seed'], row['setting']
            checkpoint = folder / f'{mode}_{setting}_{seed}.pt'
            if digest(checkpoint) != selection['selected_checkpoint_sha256'][f'{mode}_{seed}']: raise ValueError('checkpoint drift')
            set_seed(seed); model = make_model(task, mode, a, cfg)
            model.load_state_dict(torch.load(checkpoint, map_location='cpu', weights_only=True)); model.eval()
            checkpoint_count += 1
            for phase in ['val', 'test']:
                key = f'{mode}_{seed}_{phase}'
                labels, values = a[phase + '_labels'], pred[key]
                np.testing.assert_array_equal(labels, pred[phase + '_labels'])
                wanted = row[phase]
                np.testing.assert_allclose(average_precision_score(labels, values), wanted['ap'], rtol=0, atol=1e-12)
                np.testing.assert_allclose(roc_auc_score(labels, values), wanted['auroc'], rtol=0, atol=1e-12)
                with torch.no_grad(): replayed = predict(model, task, mode, tensors, phase).numpy()
                error = float(np.max(np.abs(replayed - values))); maximum_replay = max(maximum_replay, error)
                np.testing.assert_allclose(replayed, values, rtol=3e-5, atol=3e-5)
                prediction_count += 1; local_count += 1
                if task == 'sampling':
                    other = pred[key + '_alternate']; yl = a[phase + '_alternate_labels']
                    np.testing.assert_allclose(average_precision_score(yl, other), row[phase + '_alternate']['ap'], rtol=0, atol=1e-12)
                    np.testing.assert_allclose(roc_auc_score(yl, other), row[phase + '_alternate']['auroc'], rtol=0, atol=1e-12)
                    prediction_count += 1
        candidate, control = selection['candidate'], selection['control']
        effects = {}
        for phase in ['val', 'test']:
            diffs = [next(r[phase]['ap'] for r in summary['results'] if r['mode'] == candidate and r['seed'] == seed) -
                     next(r[phase]['ap'] for r in summary['results'] if r['mode'] == control and r['seed'] == seed) for seed in cfg['training']['seeds']]
            effects[phase] = {'mean_candidate_ap': float(np.mean([r[phase]['ap'] for r in summary['results'] if r['mode'] == candidate])),
                              'mean_control_ap': float(np.mean([r[phase]['ap'] for r in summary['results'] if r['mode'] == control])),
                              'paired_seed_differences': diffs, 'mean_difference': float(np.mean(diffs))}
        np.testing.assert_allclose(effects['val']['mean_difference'], selection['validation_ap_gain'], atol=1e-12, rtol=0)
        results[task] = {'control': control, 'candidate': candidate, 'effects': effects, 'score_arrays_replayed': local_count}
    bank = json.loads((ROOT / cfg['inputs']['sequence_bank']).read_text())
    edit_folder = root / 'edit'; count = 0
    for phase, records in json.loads((edit_folder / 'quartet_metadata.json').read_text()).items():
        for record in records:
            guide, target = record['guide'], bank['sequences'][record['target_node']]
            gp, tp, sp = record['guide_position'], record['target_position'], record['sham_position']
            newguide = guide[:gp] + record['guide_to'] + guide[gp + 1:]
            edited = target[:tp] + record['target_to'] + target[tp + 1:]
            sham = target[:sp] + record['target_to'] + target[sp + 1:]
            old = reverse_complement(guide[cfg['features']['seed_start']:cfg['features']['seed_end']])
            new = reverse_complement(newguide[cfg['features']['seed_start']:cfg['features']['seed_end']])
            if [count_sites(target, old), count_sites(target, new), count_sites(edited, old), count_sites(edited, new), count_sites(sham, old), count_sites(sham, new)] != [1, 0, 0, 1, 1, 0]:
                raise ValueError('edit motif invariant failed')
            if Counter(edited) != Counter(sham): raise ValueError('sham composition mismatch')
            count += 1
    protocol = dict(np.load(ROOT / cfg['inputs']['protocol'])); groups = np.load(ROOT / cfg['inputs']['groups'])['combined_groups']
    partitions = [set(map(int, groups[protocol[p + '_nodes']])) for p in ['warm', 'val', 'test']]
    if any(partitions[i] & partitions[j] for i in range(3) for j in range(i)): raise ValueError('group boundary invalid')
    answer = {'status': 'verified', 'selected_checkpoints_replayed': checkpoint_count, 'prediction_arrays_recomputed': prediction_count,
              'maximum_cpu_replay_error': maximum_replay, 'quartet_motif_and_sham_checks': count, 'tasks': results,
              'limitations': ['Internal reused cohort; same-author verification.', 'Synthetic edit and graph perturbation checks are not biological intervention measurements.']}
    write_json(root / 'verification.json', answer)
    return answer


def main() -> None:
    """Verify an explicitly configured completed method run."""
    parser = argparse.ArgumentParser(); parser.add_argument('--config', required=True); args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text()); set_seed(cfg['seed']); torch.set_num_threads(cfg['training']['threads'])
    root = ROOT / cfg['results_dir'] / cfg['run_name']; setup_logging('INFO', log_file=root / 'verify.log')
    answer = verify(cfg, root); LOG.info('Verified %d checkpoints and %d score arrays', answer['selected_checkpoints_replayed'], answer['prediction_arrays_recomputed'])


if __name__ == '__main__': main()
