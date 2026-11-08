"""Execution-level checks independent of favorable model outcomes."""
from __future__ import annotations

import numpy as np
import pytest

from scripts.report_reliable_discovery import duplicate_stress, group_bootstrap
from scripts.run_reliable_discovery import capture_data, identity_candidates
from src.graph.reliable_discovery import VerificationState, acquisition, verification_replay


def test_identity_candidates_share_mapping_and_use_same_type_only() -> None:
    raw = {'types': np.array(['miRNA'] * 6 + ['lncRNA'] * 6),
           'fm': np.random.default_rng(5).normal(size=(12, 4)).astype(np.float32)}
    cfg = {'identity': {'alternatives': 3, 'distractor_pool': 4, 'prior_concentration': 1.}}
    output = identity_candidates(raw, np.array([0, 2, 7, 9]), cfg, 11)
    repeat = identity_candidates(raw, np.array([0, 2, 7, 9]), cfg, 11)
    for key in output:
        assert np.array_equal(output[key], repeat[key])
    for node in [0, 2, 7, 9]:
        alternatives = output['candidates'][node]
        assert len(set(alternatives)) == 3
        assert alternatives[output['truth'][node]] == node
        assert np.all(raw['types'][alternatives] == raw['types'][node])
        assert output['priors'][node].sum() == pytest.approx(1)


def test_capture_realization_is_shared_and_never_labels_benchmark_nonedge_positive() -> None:
    data = {'train_pairs': np.array([[0, 1], [1, 2], [2, 3], [0, 3]]),
            'train_labels': np.array([1, 1, 0, 0])}
    raw = {'log_length': np.arange(4.)}
    cfg = {'evidence': {'capture_intercepts': [-.3, .3], 'capture_slope': 1.,
           'capture_bins': 2, 'min_capture_overlap': 5, 'propensity_floor': .1,
           'duplicate_counts': [1, 5, 20]}}
    first = capture_data(data, raw, cfg, 7)
    second = capture_data(data, raw, cfg, 7)
    assert np.array_equal(first['captures'], second['captures'])
    assert not first['captured'][2:].any()
    assert np.all(first['estimated'] >= .1)


def test_paid_identity_updates_only_unqueried_record_probabilities() -> None:
    groups = np.array([0, 0, 1])
    probabilities = np.array([.9, .8, .7])
    candidates = np.array([[.1, .9], [.2, .8], [.3, .7]])
    result = verification_replay(groups, probabilities, np.array([1, 0, 1]), {0: 0, 1: 1},
                                 'resolve_first', .5, 1., 3., 3, 7, candidates)
    assert result['history'][0]['action'] == 'identity'
    assert result['history'][0]['index'] == 0
    # After identities are resolved, group 1's .7 exceeds group 0's .1/.2.
    first_edge = next(r for r in result['history'] if r['action'] == 'edge')
    assert first_edge['index'] == 2
    assert np.array_equal(probabilities, np.array([.9, .8, .7]))


def test_verification_changes_only_after_paid_outcomes() -> None:
    state = VerificationState(np.array([0, 0, 1]), np.array([.9, .8, .7]), np.full(3, -1), set())
    before = (state.probabilities.copy(), state.edge_outcomes.copy(), state.resolved.copy())
    acquisition(state, 'joint_lookahead', 2., 1., 10., 3, np.random.default_rng(5))
    assert np.array_equal(before[0], state.probabilities)
    assert np.array_equal(before[1], state.edge_outcomes)
    assert before[2] == state.resolved


def test_duplicate_gradient_stress_and_pairwise_group_bootstrap() -> None:
    stress = duplicate_stress({'evidence': {'duplicate_counts': [1, 5, 20]}})
    assert stress['deduplicated_gradient_exactly_invariant']
    assert stress['rows'][0]['naive_gradient'] != stress['rows'][-1]['naive_gradient']
    labels = np.array([1, 1, 0, 0])
    scores = np.array([.9, .8, .2, .1])
    result = group_bootstrap(labels, scores, scores, np.array(['A', 'B', 'A', 'B']), 5, 20)
    assert result['lower'] == result['upper'] == 0
    assert result['replicates'] == 20
