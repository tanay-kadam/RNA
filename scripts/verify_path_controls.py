"""Independently recompute path-check summaries and measurement lower-bound diagnostics."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check_path_controls import aggregate, task_root
from scripts.run_new_directions import sha256, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    """Verify measured certificates and describe the post-run theoretical cost ceiling."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_path_controls_20261111.yaml')
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    run = task_root(cfg)
    setup_logging('INFO', run / 'verification.log')
    summary = json.loads((run / 'summary.json').read_text())
    manifest = json.loads((run / 'source_manifest.json').read_text())
    assert all(sha256(ROOT / path) == digest for path, digest in manifest.items())
    receipts = json.loads((run / 'source_receipts.json').read_text())
    for receipt in receipts:
        assert receipt['downloaded'] and sha256(ROOT / receipt['path']) == receipt['sha256']
    prepared = json.loads((run / 'prepared.json').read_text())
    combined, success_count = [], 0
    costs = {}
    for assay in prepared:
        if assay['status'] != 'eligible':
            continue
        frame = pd.read_csv(ROOT / assay['csv'])
        assert sha256(ROOT / assay['csv']) == assay['csv_sha256']
        assert sha256(ROOT / assay['graph']) == assay['graph_sha256']
        rows = json.loads((run / 'assays' / assay['name'] / 'trajectories.json').read_text())
        for row in rows:
            sequence_a, sequence_b = frame.iloc[row['source']]['normalized'], frame.iloc[row['target']]['normalized']
            distance = sum(a != b for a, b in zip(sequence_a, sequence_b))
            assert distance == row['endpoint_distance'] >= cfg['endpoints']['minimum_distance']
            observed = {point['node']: point['activity'] for point in row['trajectory']}
            assert len(observed) == len(row['trajectory']) == row['queries']
            for node, value in observed.items():
                np.testing.assert_allclose(value, frame.iloc[node]['activity'], rtol=1e-12, atol=0)
            if row['success']:
                success_count += 1
                assert row['queries'] >= distance + 1
                assert len(row['path']) >= distance + 1
                assert set(row['path']) <= set(observed)
                assert all(observed[node] >= row['floor'] for node in row['path'])
                for left, right in zip(row['path'][:-1], row['path'][1:]):
                    assert sum(a != b for a, b in zip(frame.iloc[left]['normalized'], frame.iloc[right]['normalized'])) == 1
        chosen = [row for row in rows if row['mode'] == summary['selected_control']]
        costs[assay['name']] = {'phase': assay['phase'], 'cases': len(chosen),
            'minimum_endpoint_distance': min(row['endpoint_distance'] for row in chosen),
            'maximum_endpoint_distance': max(row['endpoint_distance'] for row in chosen),
            'minimum_queries': min(row['queries'] for row in chosen), 'maximum_queries': max(row['queries'] for row in chosen),
            'cases_at_hamming_lower_bound': sum(row['success'] and row['queries'] == row['endpoint_distance'] + 1 for row in chosen)}
        combined.extend(rows)
    for phase, methods in summary['metrics'].items():
        for mode, expected in methods.items():
            rows = [row for row in combined if row['phase'] == phase and row['mode'] == mode]
            actual = aggregate(rows, cfg)
            for field in ['success', 'restricted_mean_queries']:
                np.testing.assert_allclose(actual[field], expected[field], rtol=1e-12)
            for name, family in expected['assays'].items():
                for field in ['success', 'restricted_mean_queries', 'pair_costs', 'success_by_budget']:
                    if field == 'success_by_budget':
                        for budget, value in family[field].items():
                            np.testing.assert_allclose(actual['assays'][name][field][budget], value, rtol=1e-12)
                    else:
                        np.testing.assert_allclose(actual['assays'][name][field], family[field], rtol=1e-12)
    assert len(combined) == summary['trajectories_verified']
    assert summary['historical_replays_matched'] == 540
    test_log = (run / 'pytest_full.log').read_text()
    match = re.search(r'(\d+) passed,', test_log)
    assert match and int(match.group(1)) == 508
    result = {'status': 'passed', 'trajectories_checked': len(combined), 'successful_certificates_checked': success_count,
        'historical_trajectories_reproduced': 540, 'frozen_source_hashes_match': True,
        'source_download_hashes_match': True, 'software_tests_passed': 508, 'pytest_sha256': sha256(run / 'pytest_full.log'),
        'cost_diagnostic': costs,
        'diagnostic_note': 'Post-run descriptive check: Hamming distance d requires at least d+1 distinct measured vertices. This changes no policy, selection rule or preregistered gate.',
        'verification_code_sha256': sha256(Path(__file__)),
        'limitation': 'Same-author artifact verification; shared endpoints mean pair bootstrap intervals are descriptive, not independent biological evidence.'}
    write_json(run / 'verification.json', result)
    LOG.info('verified trajectories=%s certificates=%s tests=508', len(combined), success_count)


if __name__ == '__main__':
    main()
