"""Quick smoke candidates preserve label alignment and immutable training inputs."""
import numpy as np
import pytest

from scripts.run_leaderboard_variant import bounded_smoke_protocol


def test_bounded_smoke_preserves_training_and_matched_uniform_labels() -> None:
    protocol = {"train_pairs": np.arange(80).reshape(-1, 2), "metadata": {"original": True},
                "val_pairs": np.arange(160).reshape(-1, 2), "val_labels": np.tile([0, 1], 40),
                "test_pairs": np.arange(200).reshape(-1, 2), "test_labels": np.tile([0, 1], 50),
                "uniform_pairs": np.arange(200, 400).reshape(-1, 2),
                "ranking_positive": np.arange(20).reshape(-1, 2),
                "ranking_negative": np.arange(1000).reshape(10, 50, 2)}
    original = {key: value.copy() for key, value in protocol.items() if isinstance(value, np.ndarray)}
    limits = dict(evaluation_per_class=3, ranking_queries=2, ranking_negatives=4)
    sampled, record = bounded_smoke_protocol(protocol, limits, 7)
    again, same_record = bounded_smoke_protocol(protocol, limits, 7)
    assert sampled["train_pairs"] is protocol["train_pairs"]
    assert sampled["metadata"] is protocol["metadata"]
    assert sampled["ranking_negative"].shape == (2, 4, 2)
    assert np.bincount(sampled["val_labels"]).tolist() == [3, 3]
    assert np.bincount(sampled["test_labels"]).tolist() == [3, 3]
    indices = record["selected_indices"]["test_indices"]
    np.testing.assert_array_equal(sampled["uniform_pairs"], protocol["uniform_pairs"][indices])
    assert record == same_record
    for key, value in original.items():
        np.testing.assert_array_equal(protocol[key], value)
        np.testing.assert_array_equal(sampled[key], again[key])


def test_smoke_rejects_empty_class_in_validation() -> None:
    with pytest.raises(ValueError, match="both label classes"):
        bounded_smoke_protocol(dict(val_labels=np.zeros(3)),
            dict(evaluation_per_class=2, ranking_queries=1, ranking_negatives=1), 0)
