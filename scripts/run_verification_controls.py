"""Post-pilot stronger-baseline audit without retraining or changing frozen results."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.report_reliable_discovery import interval, write_csv
from src.graph.reliable_discovery import verification_replay
from src.graph.verification_controls import myopic_replay
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def run(cfg: dict[str, Any], path: Path) -> dict[str, Any]:
    """Compare locked policies on the exact saved simulation pools."""
    out = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'summary.json').exists():
        raise RuntimeError('preserve existing stress-test results')
    setup_logging('INFO', log_file=out / 'controls.log')
    source = ROOT / cfg['source_run']
    spec = yaml.safe_load((ROOT / cfg['source_config']).read_text())
    files = [path, Path(__file__), ROOT / 'src/graph/verification_controls.py',
             ROOT / 'docs/rna_verification_controls_plan.md', source / 'report/claims.json']
    write_json(out / 'plan.json', {'config': cfg, 'post_pilot': True,
               'files_sha256': {str(p.relative_to(ROOT)): digest(p) for p in files}})
    rows = []
    changes: dict[str, list[float]] = {m: [] for m in cfg['methods']}
    for partition in spec['data']['partition_seeds']:
        for seed in spec['training']['seeds']:
            sim = source / 'simulations' / str(partition) / str(seed)
            inputs = dict(np.load(sim / 'verification_inputs.npz'))
            identities = dict(np.load(sim / 'identity_inputs.npz'))
            truth = {int(g): int(identities['truth'][g]) for g in inputs['groups']}
            original = json.loads((sim / 'summary.json').read_text())['verification']
            paired = {m: [] for m in cfg['methods']}
            for cost in spec['verification']['identity_costs']:
                for budget in spec['verification']['budgets']:
                    joint = next(r for r in original if r['method'] == 'joint_lookahead' and
                                 r['identity_cost'] == cost and r['budget'] == budget)
                    for method in cfg['methods']:
                        if method == 'cost_aware_myopic':
                            result = myopic_replay(inputs['groups'], inputs['probabilities'], inputs['labels'],
                                     truth, inputs['candidate_probabilities'], cost, spec['verification']['edge_cost'], budget)
                        elif method == 'group_size_only':
                            result = verification_replay(inputs['groups'], np.full(len(inputs['labels']), .5),
                                     inputs['labels'], truth, 'joint_lookahead', cost,
                                     spec['verification']['edge_cost'], budget, spec['verification']['horizon_edges'],
                                     seed + partition, np.full_like(inputs['candidate_probabilities'], .5))
                        else:
                            raise ValueError(method)
                        file = out / 'histories' / f'p{partition}_s{seed}_{method}_c{cost}_b{budget}.json'
                        write_json(file, result)
                        rows.append({'partition': partition, 'seed': seed, 'method': method,
                                     'identity_cost': cost, 'budget': budget, 'discoveries': result['discoveries'],
                                     'normalized_area': result['normalized_area'],
                                     'joint_area': joint['normalized_area'],
                                     'joint_discoveries': joint['discoveries']})
                        paired[method].append(joint['normalized_area'] - result['normalized_area'])
            for method in paired:
                changes[method].append(float(np.mean(paired[method])))
    contrasts = {method: interval(values, cfg['seed'], cfg['bootstrap_replicates']) for method, values in changes.items()}
    passed = all(c['mean'] >= cfg['practical_gain'] and c['positive_fraction'] >= cfg['minimum_positive_fraction']
                 and c['lower'] > 0 for c in contrasts.values())
    write_csv(out / 'metrics.csv', rows)
    result = {'status': 'completed', 'classification': 'SUPPORTED WITH CAVEAT' if passed else 'UNSUPPORTED',
              'stronger_control_gate_passed': passed, 'comparisons': contrasts,
              'evaluations': len(rows), 'post_pilot_stress_test': True,
              'interpretation': 'simulation only; strengthens baseline audit without changing original results'}
    write_json(out / 'summary.json', result)
    (out / 'links_report.txt').write_text('Original: ' + cfg['source_run'] + '\nDesign: docs/rna_verification_controls_plan.md\nPost-pilot stronger-baseline simulation controls.\n')
    LOG.info('Controls completed: %s', result)
    return result


def main() -> None:
    """Run additional locked policy controls."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    path = ROOT / args.config
    cfg = yaml.safe_load(path.read_text())
    set_seed(cfg['seed'])
    print(json.dumps(run(cfg, path)))


if __name__ == '__main__':
    main()
