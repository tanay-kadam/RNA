"""Finite-population, query-accounting and substitution parsing checks."""
from itertools import combinations

import numpy as np
import pytest

from src.models.protein_adaptive import (QueryOracle, correct_scores, make_strata,
                                         two_stage_total, validate_variant)


def test_validate_variant() -> None:
    assert validate_variant("ACDE", "CCDF", "A1C:E4F") == (0, 3)


@pytest.mark.parametrize("sequence,label", [
    ("ACDE", "A1C"), ("CCDE", "C1C"), ("CCDE", "A0C"),
    ("CCDE", "A1C:A1C"), ("CCDE", "A1A"), ("CCDX", "A1C:E4X"),
    ("CDE", "A1C"), ("CCDE", "A1insC"), ("CCDE", "A9C")])
def test_reject_inconsistent_variant(sequence: str, label: str) -> None:
    with pytest.raises(ValueError):
        validate_variant("ACDE", sequence, label)


def test_strata_partition() -> None:
    groups = make_strata(40, (4, 19), 4, 12, True)
    assert sorted(np.concatenate(groups)) == [i for i in range(40) if i not in (4, 19)]
    assert len(np.concatenate(groups)) == len(set(np.concatenate(groups)))


def test_two_stage_conditional_unbiasedness() -> None:
    population = np.array([-9., -2., 1., 5., 30.])
    estimates = []
    # Follow-up size deliberately depends on the pilot value.
    for pilot_index in range(len(population)):
        pilot = population[[pilot_index]]
        remaining = np.delete(population, pilot_index)
        follow_n = 1 if pilot[0] > 0 else 3
        conditional = [two_stage_total(pilot, remaining[list(indices)], len(population))
                       for indices in combinations(range(len(remaining)), follow_n)]
        assert np.mean(conditional) == pytest.approx(population.sum())
        estimates.extend([np.mean(conditional)])
    assert np.mean(estimates) == pytest.approx(population.sum())


@pytest.mark.parametrize("method", ["uniform_exact", "uniform_residual", "stratified_equal",
                                   "neyman", "rank_uniform", "proposed"])
def test_exact_at_full_budget_and_charges(method: str) -> None:
    rng = np.random.default_rng(17)
    values = rng.normal(size=(4, 30))
    proxy = rng.normal(size=values.shape)
    mutations = [(0,), (8, 15), (29,), (3, 19, 21)]
    oracle = QueryOracle(values, mutations)
    result = correct_scores(proxy, mutations, oracle.query, 118, rng, method=method)
    np.testing.assert_allclose(result["scores"], values.mean(axis=1), atol=1e-14)
    assert result["charged_queries"] == oracle.charged == 118


@pytest.mark.parametrize("method", ["uniform_exact", "uniform_residual", "stratified_equal",
                                   "neyman", "rank_uniform", "proposed"])
def test_equal_budget_and_reproducibility(method: str) -> None:
    values = np.random.default_rng(13).normal(size=(4, 60))
    mutations = [(0,), (20, 40), (59,), (3, 30, 51)]
    results = []
    for _ in range(2):
        oracle = QueryOracle(values, mutations)
        result = correct_scores(values * 0.1, mutations, oracle.query, 96,
                                np.random.default_rng(7), method=method)
        assert result["charged_queries"] == oracle.charged == 96
        results.append(result["scores"])
    np.testing.assert_array_equal(*results)


def test_insufficient_budget_rejected() -> None:
    oracle = QueryOracle(np.zeros((2, 30)), [(3,), (8,)])
    with pytest.raises(ValueError, match="below mandatory"):
        correct_scores(np.zeros((2, 30)), oracle.mutations, oracle.query, 1,
                       np.random.default_rng(7), method="proposed")


def test_identical_proxy_is_exact() -> None:
    values = np.random.default_rng(5).normal(size=(3, 40))
    oracle = QueryOracle(values, [(3,), (9,), (35,)])
    result = correct_scores(values, oracle.mutations, oracle.query, 50,
                            np.random.default_rng(7), method="proposed")
    np.testing.assert_allclose(result["scores"], values.mean(axis=1), atol=1e-14)
