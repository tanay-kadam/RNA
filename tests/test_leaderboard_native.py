"""Native embedding files must preserve IDs, dimensions, and cold fallback."""
from pathlib import Path

import numpy as np
import pytest

from scripts.run_leaderboard_native import read_native_embeddings


def test_native_embedding_order_and_unseen_fallback(tmp_path: Path) -> None:
    path = tmp_path / "embedding.txt"
    path.write_text("2 3\n4 1 2 3\n1 4 5 6\n")
    fallback = np.full((6, 3), -2, dtype=np.float32)
    actual = read_native_embeddings(path, 6, 3, fallback)
    assert actual[4].tolist() == [1, 2, 3]
    assert actual[1].tolist() == [4, 5, 6]
    assert np.array_equal(actual[[0, 2, 3, 5]], fallback[[0, 2, 3, 5]])
    assert (fallback == -2).all()


@pytest.mark.parametrize("text", ["1 2\n0 1 2\n", "2 3\n0 1 2 3\n0 3 4 5\n", "1 3\n8 1 2 3\n", "2 3\n0 1 2 3\n", "1 3\n0 nan 2 3\n"])
def test_native_embedding_rejects_invalid_artifacts(tmp_path: Path, text: str) -> None:
    path = tmp_path / "bad.txt"
    path.write_text(text)
    with pytest.raises(ValueError):
        read_native_embeddings(path, 6, 3, np.zeros((6, 3), dtype=np.float32))
