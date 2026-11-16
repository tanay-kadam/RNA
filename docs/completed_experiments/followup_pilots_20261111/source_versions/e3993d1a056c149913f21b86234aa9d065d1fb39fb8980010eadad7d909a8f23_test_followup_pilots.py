"""Check source count joins, sampling correction and constrained observable models."""
import numpy as np
import pandas as pd
import pytest
import torch

from src.models.followup_pilots import (DecayPredictor, DistributionPredictor, clean_sequence,
    correct_bin_distributions, distribution_scores, group_partition, parse_bin_counts, sequence_features)


def test_counts_use_declared_technical_primers_and_merge_duplicates() -> None:
    frame = pd.DataFrame([['Bin#1_1_Fw', 'ir|irnuc|7', 3], ['Bin#1_2_Fw', 'ir|irnuc|7', 4],
                          ['Bin#1_3_Fw', 'ir|irnuc|7', 100], ['Bin#2_1_Fw', 'ir|irnuc|7', 9]])
    counts = parse_bin_counts(frame, 2, [1, 2])
    assert counts.index.tolist() == [7]
    assert counts.loc[7].tolist() == [7, 9]


@pytest.mark.parametrize('primer,variant,reads', [('Bin#0_1_Fw', 'ir|irnuc|7', 2),
    ('bad', 'ir|irnuc|7', 2), ('Bin#1_1_Fw', 'bad', 2), ('Bin#1_1_Fw', 'ir|irnuc|7', -1),
    ('Bin#1_1_Fw', 'ir|irnuc|7', 0.5)])
def test_counts_reject_invalid_source_records(primer: str, variant: str, reads: float) -> None:
    with pytest.raises(ValueError):
        parse_bin_counts(pd.DataFrame([[primer, variant, reads]]), 2, [1])


def test_sorting_correction_removes_unequal_sequencing_depth() -> None:
    probability, correction = correct_bin_distributions(np.array([[90, 10], [90, 10]]), np.array([50, 50]))
    np.testing.assert_allclose(probability, [[0.5, 0.5], [0.5, 0.5]])
    np.testing.assert_allclose(correction, [5 / 9, 5])


def test_sorting_correction_rejects_unobserved_bins() -> None:
    with pytest.raises(ValueError, match='no sequencing depth'):
        correct_bin_distributions(np.array([[3, 0]]), np.array([50, 50]))


def test_group_cohorts_are_disjoint_and_input_order_invariant() -> None:
    groups = list('ABCDEFGHIJ')
    first = group_partition(groups, 11, 0.2, 0.2)
    assert first == group_partition(groups[::-1], 11, 0.2, 0.2)
    assert set(first['train']).isdisjoint(first['test'])
    assert set(first['train']).isdisjoint(first['validation'])
    assert set(first['test']).isdisjoint(first['validation'])
    assert sorted(sum(first.values(), [])) == groups


def test_sequence_features_do_not_confuse_rna_alphabet_or_padding() -> None:
    result = sequence_features(['ACGU', 'ACGT'], 2, 6)
    np.testing.assert_array_equal(result[0], result[1])
    assert result.shape == (2, 4 + 16 + 1 + 6 * 4)
    assert clean_sequence('acgu') == 'ACGT'
    with pytest.raises(ValueError):
        clean_sequence('ACN')


@pytest.mark.parametrize('mode', ['direct', 'location_scale', 'transport'])
def test_distribution_model_predicts_valid_probabilities_and_gradients(mode: str) -> None:
    model = DistributionPredictor(9, 3, 8, 16, mode)
    probability = model(torch.arange(18, dtype=torch.float32).reshape(2, 9), torch.ones(2, 3))
    assert torch.isfinite(probability).all()
    assert (probability >= 0).all()
    torch.testing.assert_close(probability.sum(dim=1), torch.ones(2))
    (-probability[:, 0].clamp_min(1e-20).log().mean()).backward()
    assert all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)


@pytest.mark.parametrize('mode', ['single', 'mixture', 'phase'])
def test_survival_curves_are_positive_monotone_and_initially_one(mode: str) -> None:
    model = DecayPredictor(2, 8, mode)
    for parameter in model.parameters():
        torch.nn.init.zeros_(parameter)
    value = model(torch.zeros(3, 2), torch.tensor([0., 1., 4., 16.]))
    torch.testing.assert_close(value[:, 0], torch.zeros(3), atol=1e-6, rtol=0)
    assert torch.isfinite(value).all()
    assert ((value[:, 1:] - value[:, :-1]) <= 1e-6).all()
    value.sum().backward()
    assert all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)


def test_distribution_error_weights_parent_contexts_equally() -> None:
    truth = np.array([[1., 0.], [1., 0.], [1., 0.]])
    prediction = np.array([[0., 1.], [0., 1.], [1., 0.]])
    metrics = distribution_scores(truth, prediction, np.array(['A', 'A', 'B']), 1)
    assert metrics['wasserstein'] == pytest.approx(0.5)
    assert metrics['tail_mae'] == pytest.approx(0.5)
