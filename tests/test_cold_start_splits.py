"""Tests for cold-start splits and type-constrained (bipartite) negatives."""
from __future__ import annotations

import numpy as np

from src.graph.splits import (
    build_labeled_split,
    cold_start_split,
    sample_negatives,
    select_cold_nodes,
)


def test_cold_start_holds_out_nodes():
    # RNA nodes 0..4, disease nodes 5..7; edges connect them.
    edges = [(0, 5, 6), (1, 5, 6), (2, 6, 6), (3, 6, 6), (4, 7, 6)]
    held = {6}  # hold out one disease node
    sp = cold_start_split(edges, held, val_frac=0.5, seed=0)
    # No training edge may touch a held node.
    for u, v, _ in sp.train:
        assert u not in held and v not in held
    # Every eval edge touches a held node.
    for u, v, _ in sp.val + sp.test:
        assert u in held or v in held
    assert len(sp.train) + len(sp.val) + len(sp.test) == len(edges)


def test_select_cold_nodes_fraction():
    rng = np.random.default_rng(0)
    held = select_cold_nodes(list(range(10)), 0.3, rng)
    assert len(held) == 3
    assert held.issubset(set(range(10)))


def test_typed_negatives_stay_bipartite():
    rng = np.random.default_rng(0)
    rna = np.array([0, 1, 2, 3, 4])
    disease = np.array([5, 6, 7])
    forbidden = {(0, 5), (1, 6)}
    negs = sample_negatives(
        8, 20, forbidden, rng, src_nodes=rna, dst_nodes=disease
    )
    for u, v in negs:
        assert u in set(rna.tolist())
        assert v in set(disease.tolist())
        assert (min(u, v), max(u, v)) not in forbidden


def test_labeled_split_typed_negatives_balanced():
    rng = np.random.default_rng(1)
    pos = [(0, 5, 6), (1, 6, 6)]
    all_pos = {(0, 5), (1, 6)}
    u, v, rel, y = build_labeled_split(
        pos, 8, all_pos, neg_ratio=2, hard_frac=0.0, train_degrees=None, rng=rng,
        src_nodes=np.array([0, 1, 2, 3, 4]), dst_nodes=np.array([5, 6, 7]),
    )
    assert int(y.sum()) == 2
    assert len(y) == 6
    # negatives keep relation ids drawn from the positive relation set
    assert set(rel.tolist()) == {6}
