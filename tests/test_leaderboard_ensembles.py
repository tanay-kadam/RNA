"""Ensemble fitting uses validation inputs and preserves author aggregation."""
from pathlib import Path

import numpy as np
import pytest
import yaml

pytest.importorskip("hyperopt")
from scripts.run_leaderboard_ensembles import empirical_ranks, fit_weights, native_objective

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())


def test_rank_reference_is_label_free_and_query_order_independent() -> None:
    reference = np.array([0., 1., 1., 2.])
    values = np.array([3., 1., -1., .5])
    ranks = empirical_ranks(reference, values)
    assert np.array_equal(ranks, np.array([0., .5, 1., .75]))
    assert np.array_equal(empirical_ranks(reference, values[::-1]), ranks[::-1])


@pytest.mark.parametrize("name", ["ELGNN", "RelEns"])
def test_native_ensemble_objective_and_seeded_validation_selection(name: str) -> None:
    from sklearn.metrics import roc_auc_score
    spec = CONFIG["ensembles"][name]
    source = ROOT / "third_party/leaderboard" / spec["source"]
    if not source.exists():
        pytest.skip("native notebooks are on seeklab")
    values = np.array([[.1, .2, .8, .9], [.9, .8, .2, .1], [.3, .4, .6, .7]])
    labels = np.array([0, 0, 1, 1])
    if name == "ELGNN":
        objective = native_objective(source, "elgnn", values, labels)
        assert objective([1., 0., 0.]) == -1.
    else:
        ranks = np.stack([empirical_ranks(row, row) for row in values])
        objective = native_objective(source, "relens", ranks, labels)
        weights = {"w_0": .4, "w_1": .1, "w_2": .5}
        expected = roc_auc_score(labels, -np.average(ranks, weights=list(weights.values()), axis=0))
        assert objective(weights, ranks)["mrr"] == expected
    weights, trials = fit_weights({**spec, "trials": 6}, source, values, labels, 7)
    repeated, repeated_trials = fit_weights({**spec, "trials": 6}, source, values, labels, 7)
    assert np.array_equal(weights, repeated)
    assert trials == repeated_trials
    best = int(np.argmax([r["validation_auroc"] for r in trials]))
    assert np.array_equal(weights, trials[best]["weights"])


@pytest.mark.parametrize("name", ["HyperFusion", "HyperFusion [collab experts]"])
def test_hyperfusion_uses_only_validation_modalities(name: str) -> None:
    from sklearn.metrics.pairwise import cosine_distances
    spec = CONFIG["ensembles"][name]
    source = ROOT / "third_party/leaderboard" / spec["source"]
    if not source.exists():
        pytest.skip("native source is on seeklab")
    values = np.array([[.1,.2,.8,.9],[.11,.21,.81,.91],[.9,.8,.2,.1]])
    labels = np.array([0,0,1,1])
    weights, trials = fit_weights(spec, source, values, labels, 0)
    incidence = np.zeros((3,2))
    for column, mask in enumerate([labels==1, labels==0]):
        distance = cosine_distances(values[:,mask])
        for pair in np.argwhere((distance > 0) & (distance < .1)):
            incidence[pair,column] = 1
    assert np.array_equal(incidence, trials[0]["validation_incidence"])
    assert np.array_equal(weights, (incidence @ incidence.T).sum(0))
