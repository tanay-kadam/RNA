"""Leakage, evidence invariance, PU risk and sequential-oracle regression tests."""
from __future__ import annotations

import numpy as np
import pytest
import torch

from scripts.prepare_reliable_discovery import resolve_endpoint
from src.graph.reliable_discovery import (VerificationState, acquisition, calibrate_claims,
    capture_propensities, claim_metrics, estimate_capture_union, event_weights,
    identity_actions, sample_unlabeled, source_partitions, verification_replay)
from src.models.protein_context import mean_adjacency
from src.models.reliable_discovery import ReliablePredictor, observed_risk


def test_accessions_do_not_fall_back_to_conflicting_names() -> None:
    aliases = {'nonhsag1': {0}, 'nonhsag1.2': {0}, 'other': {1}}
    types = np.array(['lncRNA', 'lncRNA'])
    assert resolve_endpoint('NONHSAG1', 'other', 'lncRNA', aliases, types, ['NONHSAG']) == 0
    assert resolve_endpoint('UNMAPPED', 'other', 'lncRNA', aliases, types, ['NONHSAG']) is None
    assert resolve_endpoint('', 'other', 'lncRNA', aliases, types, ['NONHSAG']) == 1


def test_ambiguous_accessions_and_wrong_types_rejected() -> None:
    aliases = {'x': {0, 1}, 'y': {0}}
    types = np.array(['lncRNA', 'lncRNA'])
    assert resolve_endpoint('x', '', 'lncRNA', aliases, types, []) is None
    assert resolve_endpoint('y', '', 'miRNA', aliases, types, []) is None


def test_source_components_are_transitively_disjoint() -> None:
    rows = [{'a': 0, 'b': 1, 'publications': ['1000', '2000']},
            {'a': 1, 'b': 2, 'publications': ['2000', '3000']},
            {'a': 4, 'b': 5, 'publications': ['4000']}]
    phases, receipt = source_partitions(rows, [.7, .15, .15], 5)
    assert phases[(0, 1)] == phases[(1, 2)]
    assert receipt['publication_components'] == 2
    assert receipt['largest_component_assertions'] == 2
    assert len({receipt['publication_phase'][p] for p in ['1000', '2000', '3000']}) == 1


def test_source_splits_change_with_seed_and_reproduce() -> None:
    rows = [{'a': i, 'b': i + 100, 'publications': [str(1000 + i)]} for i in range(100)]
    first = source_partitions(rows, [.7, .15, .15], 11)[0]
    assert first == source_partitions(rows, [.7, .15, .15], 11)[0]
    assert first != source_partitions(rows, [.7, .15, .15], 23)[0]
    with pytest.raises(ValueError):
        source_partitions(rows, [.8, .3, .1], 11)


def test_unlabeled_sampling_excludes_known_and_previously_used_pairs() -> None:
    positives = np.array([[0, 3], [1, 4]])
    types = np.array(['miRNA'] * 3 + ['lncRNA'] * 5)
    forbidden = {(0, 3), (1, 4), (0, 4), (1, 3)}
    used = {(0, 5), (1, 5)}
    sample = sample_unlabeled(positives, types, np.ones(8), forbidden,
                             np.random.default_rng(1), 3, used)
    assert len(set(map(tuple, sample))) == 2
    assert not (set(map(tuple, sample)) & (forbidden | used))
    assert all(types[a] == 'miRNA' and types[b] == 'lncRNA' for a, b in sample)


def test_deduplicating_witnesses_is_exactly_copy_invariant() -> None:
    rows = [{'pair': 'A-B', 'event': 'paper1'}, {'pair': 'A-B', 'event': 'paper2'},
            {'pair': 'C-D', 'event': 'paper3'}]
    assert event_weights(rows, True) == event_weights(rows * 20, True)
    assert event_weights(rows * 20, False)['A-B'] == 40
    assert event_weights(rows, True)['A-B'] == 2


def test_capture_estimator_uses_overlap_not_hidden_class_labels() -> None:
    rng = np.random.default_rng(4)
    positives = np.r_[np.ones(20000, bool), np.zeros(20000, bool)]
    captures = (rng.random((40000, 2)) < .5) & positives[:, None]
    estimated, receipt = estimate_capture_union(captures, np.zeros(40000), 4, 5, .1)
    assert abs(estimated.mean() - .75) < .02
    assert receipt['strata'][0]['overlap'] > 1000
    sparse, receipt = estimate_capture_union(np.array([[1, 0], [0, 0]], bool), np.array([0, 1]), 2, 5, .1)
    assert np.isfinite(sparse).all()
    assert all(r['fallback'] for r in receipt['strata'])


def test_capture_probabilities_increase_with_observation_covariate() -> None:
    values = capture_propensities(np.array([-1., 0., 1.]), [-.3, .3], 1.)
    assert np.all(np.diff(values, axis=0) > 0)
    assert np.all((values > 0) & (values < 1))


def test_bce_and_pu_match_hand_calculation_and_have_finite_gradients() -> None:
    logits = torch.tensor([1., -1., .2], requires_grad=True)
    observed = torch.tensor([True, False, False])
    weights = torch.ones(3)
    bce = observed_risk(logits, observed, weights, 'deduplicated_bce', .5)
    expected = torch.nn.functional.binary_cross_entropy_with_logits(logits, observed.float())
    assert torch.allclose(bce, expected)
    pos = torch.nn.functional.softplus(-logits[0])
    neg = torch.nn.functional.softplus(logits).mean() - .5 * torch.nn.functional.softplus(logits[0])
    risk = observed_risk(logits, observed, weights, 'nnpu', .5)
    assert torch.allclose(risk, .5 * pos + neg.clamp_min(0))
    risk.backward()
    assert torch.isfinite(logits.grad).all()


def test_pu_class_prior_and_empty_capture_rejected() -> None:
    with pytest.raises(ValueError):
        observed_risk(torch.zeros(2), torch.zeros(2, dtype=torch.bool), torch.ones(2), 'nnpu', .5)
    with pytest.raises(ValueError):
        observed_risk(torch.zeros(2), torch.tensor([1, 0], dtype=torch.bool), torch.ones(2), 'nnpu', 1.2)


def test_predictor_is_symmetric_and_independent_of_scoring_batch() -> None:
    model = ReliablePredictor(4, 8, 2, 0.)
    model.eval()
    x = torch.arange(20, dtype=torch.float32).reshape(5, 4) / 20
    adjacency = mean_adjacency(np.array([[0, 1], [2, 3]]), 5, torch.device('cpu'))
    z = model.encode(x, adjacency)
    pairs = torch.tensor([[0, 2], [1, 4]])
    assert torch.allclose(model.score(z, pairs), model.score(z, pairs.flip(1)))
    assert torch.allclose(model.score(z, pairs), torch.cat([model.score(z, p[None]) for p in pairs]))


def test_claim_specificity_penalizes_wrong_identity_only_for_fine_claims() -> None:
    metrics = claim_metrics(np.array([1, 2, 2]), np.array([0, 0, 1]),
                            np.array([1, 1, 1]), np.array([1, 1, 0]))
    assert metrics['errors'] == 2
    assert metrics['utility'] == pytest.approx(5 / 3)
    assert metrics['risk'] == pytest.approx(2 / 3)


def test_robust_policy_respects_low_scoring_alternative_and_prior_normalization() -> None:
    scores, prior = np.array([[.95, .1]]), np.array([[.5, .5]])
    assert identity_actions(scores, prior, 'hierarchical_mean', (.5, .99))[0][0] == 1
    assert identity_actions(scores, prior, 'hierarchical_robust', (.5, .99))[0][0] == 0
    with pytest.raises(ValueError):
        identity_actions(scores, np.array([[1., 1.]]), 'canonical', (.5, .5))


def test_validation_can_select_abstention_without_fabricating_utility() -> None:
    scores, prior = np.array([[.9, .8]]), np.array([[.6, .4]])
    selected = calibrate_claims(scores, prior, np.array([0]), np.array([0]),
                                'hierarchical_mean', [.5, .9], .1)
    assert selected['utility'] == 0
    assert selected['thresholds'] == [1.01, 1.01]


def test_acquisition_signature_has_no_hidden_truth_and_obeys_budget() -> None:
    state = VerificationState(np.array([0, 0, 1]), np.array([.8, .7, .5]), np.full(3, -1), set())
    assert acquisition(state, 'joint_lookahead', 2., 1., .5, 3, np.random.default_rng(1)) is None
    first = acquisition(state, 'joint_lookahead', 2., 1., 10., 3, np.random.default_rng(1))
    assert first == acquisition(state, 'joint_lookahead', 2., 1., 10., 3, np.random.default_rng(1))


@pytest.mark.parametrize('method', ['score_first', 'random', 'uncertainty', 'resolve_first', 'joint_lookahead'])
def test_oracle_replay_requires_both_paid_labels_and_identity(method: str) -> None:
    replay = verification_replay(np.array([0, 0, 1]), np.array([.9, .7, .2]),
                                np.array([1, 1, 0]), {0: 1, 1: 0}, method, 2., 1., 10., 3, 7)
    assert replay['spent'] <= 10
    assert replay['discoveries'] == 2
    assert all(row['discoveries'] == 0 for row in replay['history'] if row['spent'] < 3)
    assert replay['normalized_area'] >= 0
    actions = [(r['action'], r['index']) for r in replay['history']]
    assert len(actions) == len(set(actions))
