"""Tests for edge splits and negative sampling."""
from __future__ import annotations

import numpy as np

from src.graph.splits import (
    assign_family_partitions,
    build_labeled_split,
    degree_bins,
    family_disjoint_split,
    sample_matched_negatives,
    sample_negatives,
    split_edges,
)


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


def test_degree_bins_separate_hubs_from_tail():
    bins = degree_bins(np.array([0, 1, 2, 3, 500, 1000]))
    assert bins[0] < bins[4]
    assert bins[1] == bins[2]  # deg 1 and 2 share the low bin
    assert bins[4] < bins[5]


def test_degree_bins_quantile_strategy_balances_bin_counts():
    rng = np.random.default_rng(0)
    degrees = rng.integers(1, 5, size=1000)  # heavy-tailed-ish, mostly low degree
    bins = degree_bins(degrees, strategy="quantile", n_quantile_bins=10)
    assert bins.min() >= 0 and bins.max() <= 9
    counts = np.bincount(bins, minlength=10)
    # equal-count rank buckets: no bin should dominate like log-base-2 does
    # when almost every degree value is small.
    assert counts.max() - counts.min() <= 1 + len(degrees) // 10


def test_degree_bins_quantile_orders_low_before_high():
    degrees = np.array([1, 1, 1, 500, 1000])
    bins = degree_bins(degrees, strategy="quantile", n_quantile_bins=5)
    assert bins[3] > bins[0]
    assert bins[4] > bins[3]


def test_degree_bins_unknown_strategy_raises():
    import pytest

    with pytest.raises(ValueError):
        degree_bins(np.array([1, 2, 3]), strategy="bogus")


def test_matched_negatives_preserve_type_pair():
    rng = np.random.default_rng(0)
    # types: 0..3 are type A, 4..7 are type B
    node_type = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    pool = np.arange(8)
    pos = [(0, 4, 0), (1, 5, 0)]  # every positive is an A-B pair
    forbidden = {(0, 4), (1, 5)}
    negs = sample_matched_negatives(pos, forbidden, rng, pool, node_type=node_type)
    assert negs
    for u, v, _ in negs:
        assert {int(node_type[u]), int(node_type[v])} == {0, 1}
        assert (min(u, v), max(u, v)) not in forbidden


def test_matched_negatives_preserve_degree_band():
    rng = np.random.default_rng(0)
    degrees = np.array([1, 1, 1, 1, 400, 420, 450, 470])
    pool = np.arange(8)
    pos = [(0, 4, 0), (1, 5, 0)]  # low-degree paired with a hub
    negs = sample_matched_negatives(
        pos, {(0, 4), (1, 5)}, rng, pool, degrees=degrees
    )
    assert negs
    bins = degree_bins(degrees)
    for u, v, _ in negs:
        # one endpoint stays, the other is replaced within its own degree bin,
        # so the pair still spans a low bin and a hub bin
        assert {int(bins[u]), int(bins[v])} == {int(bins[0]), int(bins[4])}


def test_matched_negatives_never_return_known_positives():
    rng = np.random.default_rng(3)
    pool = np.arange(30)
    pos = [(i, i + 15, 0) for i in range(10)]
    forbidden = {(min(u, v), max(u, v)) for u, v, _ in pos}
    negs = sample_matched_negatives(pos, forbidden, rng, pool, neg_per_pos=2)
    for u, v, _ in negs:
        assert u != v
        assert (min(u, v), max(u, v)) not in forbidden


def test_build_labeled_split_matched_mode():
    rng = np.random.default_rng(2)
    node_type = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    pos = [(0, 4, 0), (1, 5, 1)]
    all_pos = {(0, 4), (1, 5)}
    u, v, rel, y = build_labeled_split(
        pos, 8, all_pos, neg_ratio=1, hard_frac=0.0, train_degrees=None, rng=rng,
        dst_nodes=np.arange(8), match_type=node_type, matched=True,
    )
    assert int(y.sum()) == 2
    assert len(y) == 4
    # negatives inherit the relation of the positive they corrupt
    assert set(rel[2:]).issubset({0, 1})


def test_assign_family_partitions_hits_targets_approximately():
    rng = np.random.default_rng(0)
    weights = {f"fam{i}": 10 for i in range(100)}  # 100 equal-size families
    parts = assign_family_partitions(weights, train_frac=0.8, val_frac=0.1, rng=rng)
    counts = {"train": 0, "val": 0, "test": 0}
    for p in parts.values():
        counts[p] += 1
    # equal-weight families -> LPT bin-packing should land close to 80/10/10
    assert 70 <= counts["train"] <= 90
    assert 5 <= counts["val"] <= 15
    assert 5 <= counts["test"] <= 15


def test_family_disjoint_split_keeps_families_out_of_multiple_partitions():
    # miRNA nodes 0-5 in two families {0,1,2} and {3,4,5}; lncRNA targets 6-15.
    node_family = {0: "famA", 1: "famA", 2: "famA", 3: "famB", 4: "famB", 5: "famB"}
    rng = np.random.default_rng(0)
    edges = []
    for mirna in range(6):
        for target in range(6, 16):
            edges.append((mirna, target, 0))
    sp = family_disjoint_split(edges, node_family, train_frac=0.7, val_frac=0.15, seed=1)
    # for every family, all its edges land in exactly one partition
    fam_partitions: dict = {}
    for name, edges_ in (("train", sp.train), ("val", sp.val), ("test", sp.test)):
        for u, v, _ in edges_:
            for n in (u, v):
                fam = node_family.get(n)
                if fam is None:
                    continue
                fam_partitions.setdefault(fam, set()).add(name)
    for fam, parts in fam_partitions.items():
        assert len(parts) == 1, f"family {fam} split across {parts}"
    assert len(sp.train) + len(sp.val) + len(sp.test) == len(edges)


def test_family_disjoint_split_handles_edges_with_no_family_info():
    node_family: dict = {}  # nothing is family-mapped
    edges = [(i, i + 100, 0) for i in range(50)]
    sp = family_disjoint_split(edges, node_family, train_frac=0.8, val_frac=0.1, seed=2)
    assert len(sp.train) + len(sp.val) + len(sp.test) == 50
    train_set = {(min(u, v), max(u, v)) for u, v, _ in sp.train}
    test_set = {(min(u, v), max(u, v)) for u, v, _ in sp.test}
    assert train_set.isdisjoint(test_set)
