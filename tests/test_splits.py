"""Tests for edge splits and negative sampling."""
from __future__ import annotations

import numpy as np

from src.graph.splits import build_labeled_split, sample_negatives, split_edges


def test_split_no_overlap():
    edges = [(i, i + 1, 0) for i in range(100)]
    sp = split_edges(edges, train_frac=0.8, val_frac=0.1, seed=0)
    train_set = {(min(u, v), max(u, v)) for u, v, _ in sp.train}
    val_set = {(min(u, v), max(u, v)) for u, v, _ in sp.val}
    test_set = {(min(u, v), max(u, v)) for u, v, _ in sp.test}
    assert train_set.isdisjoint(val_set)
    assert train_set.isdisjoint(test_set)
    assert val_set.isdisjoint(test_set)
    assert len(train_set) + len(val_set) + len(test_set) == 100


def test_negatives_are_non_edges():
    rng = np.random.default_rng(0)
    pos = [(0, 1, 0), (1, 2, 0), (2, 3, 0)]
    all_pos = {(min(u, v), max(u, v)) for u, v, _ in pos}
    negs = sample_negatives(10, 20, all_pos, rng)
    for u, v in negs:
        pair = (min(u, v), max(u, v))
        assert pair not in all_pos
        assert u != v


def test_labeled_split_balanced():
    rng = np.random.default_rng(1)
    pos = [(0, 1, 0), (2, 3, 1)]
    all_pos = {(min(u, v), max(u, v)) for u, v, _ in pos}
    u, v, rel, y = build_labeled_split(pos, 6, all_pos, neg_ratio=2, hard_frac=0.0, train_degrees=None, rng=rng)
    assert len(y) == 2 + 4  # 2 pos + 4 neg
    assert int(y.sum()) == 2
