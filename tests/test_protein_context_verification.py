from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from scripts.verify_protein_context_transfer_v3 import validate_validation_ap


def test_validation_ap_check_accepts_exact_metric() -> None:
    labels = np.array([1, 0, 1, 0])
    scores = np.array([.9, .8, .7, .6])
    result = validate_validation_ap(float(average_precision_score(labels, scores)), labels, scores)
    assert result["absolute_difference"] == 0


def test_validation_ap_check_rejects_material_metric_difference() -> None:
    labels = np.array([1, 0, 1, 0])
    scores = np.array([.9, .8, .7, .6])
    with pytest.raises(AssertionError, match="not reproduced"):
        validate_validation_ap(.9, labels, scores)


def test_validation_ap_check_rejects_unexplained_even_tiny_difference() -> None:
    labels = np.array([1, 0, 1, 0])
    scores = np.array([.9, .8, .7, .6])
    expected = float(average_precision_score(labels, scores)) + 1e-8
    with pytest.raises(AssertionError, match="not reproduced"):
        validate_validation_ap(expected, labels, scores)


def test_validation_ap_check_accepts_bounded_near_tie_rank_drift() -> None:
    labels = np.concatenate([np.ones(1000), np.zeros(1000)])
    scores = np.arange(2000, dtype=float) / 10000
    scores[999] = scores[1000] + 1e-9
    perturbed = scores.copy()
    perturbed[999] = scores[1000] - 1e-9
    expected = float(average_precision_score(labels, perturbed))
    result = validate_validation_ap(expected, labels, scores)
    assert 0 < result["absolute_difference"] <= 1e-6


def test_versioned_verifier_replays_preserved_prediction_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util
    import scripts.run_protein_context_transfer as runner
    import scripts.verify_protein_context_transfer_v3 as verifier
    path = Path(__file__).with_name("test_protein_context_transfer.py")
    spec = importlib.util.spec_from_file_location("transfer_test_fixture", path)
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    monkeypatch.setattr(verifier, "ROOT", tmp_path)
    original = verifier.verify_all

    def replay_twice(cfg, plan, suite):
        first = original(cfg, plan, suite)
        paths = [runner.ROOT / job["run"] / "predictions.npz" for job in plan["jobs"]]
        before = {str(p): runner.digest(p) for p in paths}
        second = original(cfg, plan, suite)
        assert first["per_seed"] == second["per_seed"]
        assert before == {str(p): runner.digest(p) for p in paths}
        return second

    monkeypatch.setattr(runner, "verify_all", replay_twice)
    fixtures.test_final_verification_recomputes_all_metrics_and_predeclared_contrasts(tmp_path, monkeypatch)
