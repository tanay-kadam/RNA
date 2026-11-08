"""Plot original and stronger-control results together for an honest final figure."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import set_seed


def rows(path: Path) -> list[dict[str, str]]:
    """Read exported metrics without recomputing or selecting any model."""
    with path.open() as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    """Plot fixed primary methods and the stronger verification controls."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    source = ROOT / cfg['source_run']
    controls = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    evidence = rows(source / 'report/evidence_metrics.csv')
    verification = rows(source / 'report/verification_metrics.csv') + rows(controls / 'metrics.csv')
    methods = [('fully_observed_bce', 'Fully observed reference'), ('naive_bce', 'Copied-record BCE'),
               ('deduplicated_bce', 'Deduplicated BCE'), ('nnpu', 'Standard nnPU'),
               ('provenance_pu', 'Provenance PU'), ('oracle_propensity_pu', 'Oracle propensity PU')]
    means = [np.mean([float(r['ap']) for r in evidence if r['method'] == method and float(r['prior']) == .5])
             for method, _ in methods]
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.5))
    plt.rcParams.update({'font.size': 10})
    axes[0].barh([label for _, label in methods], means, color=['.65'] * 4 + ['tab:blue', '.65'])
    for index, value in enumerate(means):
        axes[0].text(value + .01, index, f'{value:.4f}', va='center', fontsize=9)
    axes[0].set(xlim=(0, 1), xlabel='Mean average precision (fraction)', ylabel='Training objective',
                title='Provenance PU does not beat standard nnPU\nSimulated capture; supplied prior 0.5')
    styles = [('score_first', 'Score first', '.6', ':'),
              ('cost_aware_myopic', 'Cost-aware myopic', '.35', '--'),
              ('joint_lookahead', 'Joint lookahead + RNA scores', 'tab:blue', '-'),
              ('group_size_only', 'Grouping only; all scores = 0.5', '.1', '-.')]
    for method, label, color, line in styles:
        budgets = [20, 50, 100]
        means = [np.mean([float(r['discoveries']) for r in verification if r['method'] == method and int(r['budget']) == b]) for b in budgets]
        axes[1].plot(budgets, means, marker='o', label=label, color=color, linestyle=line)
    axes[1].set(xlabel='Verification budget (assumed cost units)', ylabel='Mean verified benchmark-positive records',
                title='Grouping alone matches the discovery advantage\nSimulated verification; averaged over all costs')
    axes[1].legend(fontsize=8, loc='upper left')
    fig.suptitle('Final reliable-discovery pilots: stronger claims remain unsupported', fontsize=14)
    fig.text(.02, .055, 'Identity prototype: 7 claims, 3 errors across 15 runs; extremely low coverage. No natural identity truth or biological validation.', fontsize=9)
    fig.text(.02, .015, 'Source: two versioned Nov 3, 2026 studies; 3 overlapping publication partitions × 5 seeds. Original and post-pilot controls preserved.', fontsize=8)
    fig.tight_layout(rect=(0, .095, 1, .91))
    fig.savefig(source / 'report/final_results.png', dpi=180)
    plt.close(fig)
    print(str(source / 'report/final_results.png'))


if __name__ == '__main__':
    main()
