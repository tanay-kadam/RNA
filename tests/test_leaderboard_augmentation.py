"""Check walk augmentation cannot introduce held-out identities or label conflicts."""
from pathlib import Path
import sys

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.run_leaderboard_variant import walk_augmented_pairs
from src.utils import set_seed


def test_walk_pairs_use_training_nodes_and_exclude_fixed_negatives() -> None:
    pytest.importorskip("torch_cluster")
    set_seed(10)
    positive = np.array([[0, 1], [1, 2], [2, 3], [3, 4]])
    negative = np.array([[0, 4], [0, 3], [1, 4]])
    edges = torch.as_tensor(np.concatenate([positive.T, positive[:, ::-1].T], axis=1))
    pairs, labels, provenance = walk_augmented_pairs(edges, positive, negative, 9, 5, np.random.default_rng(10))
    actual_positive = pairs[labels == 1]
    assert not np.isin(pairs, [5, 6, 7, 8]).any()
    assert np.all(actual_positive[:, 0] < actual_positive[:, 1])
    assert not set(map(tuple, actual_positive)) & set(map(tuple, negative))
    assert labels.sum() * 2 == len(labels)
    assert provenance["paired_examples"] == len(pairs)
