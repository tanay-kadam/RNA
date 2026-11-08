"""Checks for the cost-aware stronger baseline and its paid oracle."""
import numpy as np

from src.graph.reliable_discovery import VerificationState
from src.graph.verification_controls import myopic_action, myopic_replay


def test_myopic_policy_prefers_resolved_targets_with_better_expected_yield() -> None:
    state = VerificationState(np.array([0, 1]), np.array([.9, .5]), np.array([-1, -1]), {1})
    assert myopic_action(state, 5., 1., 10.) == ('edge', 1)
    assert myopic_action(state, 5., 1., .5) is None


def test_myopic_replay_has_no_unpaid_discoveries_or_overspend() -> None:
    result = myopic_replay(np.array([0, 0]), np.array([.9, .8]), np.array([1, 1]),
                          {0: 0}, np.array([[.9, .1], [.8, .2]]), 2., 1., 5.)
    assert result['discoveries'] == 2
    assert result['spent'] == 4
    assert result['history'][0]['discoveries'] == 0
    assert len({(r['action'], r['index']) for r in result['history']}) == len(result['history'])
