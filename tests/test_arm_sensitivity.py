"""Checks of finite-region ranking, including hidden interior failures and ties."""
import numpy as np
import pytest

from src.models.arm_sensitivity import ArmCurve, certify_curve, pessimistic_ranks


def test_relu_interior_reversal_defeats_endpoint_blend() -> None:
    # First target is a V with endpoints 1 and an interior zero. Second is .4.
    curve = ArmCurve(np.array([0., .4]), np.array([[-.5, .5], [0., 0.]]),
                     np.array([[1., -1.], [0., 0.]]), np.array([[2., 2.], [0., 0.]]))
    result = certify_curve(curve, (0., 1.), 1)
    np.testing.assert_array_equal(pessimistic_ranks(curve.evaluate([0, 1]))[:, 0], [1, 1])
    np.testing.assert_array_equal(result["maximum_rank"], [2, 2])
    assert not result["guaranteed"].any()


def test_isolated_crossing_tie_counts_against_every_candidate() -> None:
    curve = ArmCurve(np.array([.5, 0., 1.]), np.ones((3, 1)),
                     np.array([[0.], [1.], [-1.]]), np.ones((3, 1)))
    result = certify_curve(curve, (0., 1.), 2)
    np.testing.assert_array_equal(result["maximum_rank"], [3, 3, 3])


def test_random_curves_cover_dense_grid_and_attain_witnesses() -> None:
    rng = np.random.default_rng(917)
    for _ in range(8):
        curve = ArmCurve(rng.normal(size=7), rng.normal(size=(7, 5)),
                         rng.normal(size=(7, 5)), rng.normal(size=(7, 5)))
        result = certify_curve(curve, (.1, .9), 3)
        grid = pessimistic_ranks(curve.evaluate(np.linspace(.1, .9, 2001)))
        assert np.all(grid.max(0) <= result["maximum_rank"])
        actual = pessimistic_ranks(curve.evaluate(result["witness"]))
        np.testing.assert_array_equal(actual.diagonal(), result["maximum_rank"])


def test_identical_scores_never_break_ties_arbitrarily() -> None:
    curve = ArmCurve(np.ones(4), np.ones((4, 2)), np.zeros((4, 2)), np.zeros((4, 2)))
    np.testing.assert_array_equal(certify_curve(curve, (0., 1.), 3)["maximum_rank"], [4] * 4)


def test_analytic_regions_equal_direct_relu() -> None:
    rng = np.random.default_rng(15)
    curve = ArmCurve(rng.normal(size=5), rng.normal(size=(5, 6)),
                     rng.normal(size=(5, 6)), rng.normal(size=(5, 6)))
    cuts, b, d = curve.regions((0., 1.))
    mid = cuts[:-1] + np.diff(cuts) / 2
    np.testing.assert_allclose(b + mid[:, None] * d, curve.evaluate(mid), atol=1e-12)


@pytest.mark.parametrize("interval,k", [((-1., 1.), 1), ((.5, .5), 1), ((0., 1.), 0)])
def test_invalid_requests(interval: tuple[float, float], k: int) -> None:
    curve = ArmCurve(np.ones(2), np.ones((2, 1)), np.zeros((2, 1)), np.ones((2, 1)))
    with pytest.raises(ValueError):
        certify_curve(curve, interval, k)
