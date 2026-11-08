"""Checkpoint probes must preserve the batches used for recorded predictions."""
import numpy as np

from scripts.replay_leaderboard_checkpoints import score_probe_batches


def test_probes_keep_full_original_batch_context() -> None:
    pairs = np.arange(600).reshape(300, 2)
    calls = []

    def score(batch: np.ndarray) -> np.ndarray:
        calls.append(batch.copy())
        return batch[:, 0] + batch[:, 0].mean()

    actual, evaluated = score_probe_batches(score, pairs, 256, 64)
    assert evaluated == 256 and len(calls) == 1
    expected = pairs[:256, 0] + pairs[:256, 0].mean()
    np.testing.assert_array_equal(actual, expected[:64])


def test_probes_span_multiple_original_batches_and_handle_empty() -> None:
    pairs = np.arange(140).reshape(70, 2)
    actual, evaluated = score_probe_batches(lambda q: q[:, 1], pairs, 32, 64)
    assert evaluated == 64
    np.testing.assert_array_equal(actual, pairs[:64, 1])
    actual, evaluated = score_probe_batches(lambda q: q[:, 1], pairs[:0], 32, 64)
    assert evaluated == 0 and len(actual) == 0
