from __future__ import annotations

import gzip
from pathlib import Path

import numpy as np
import pytest

from src.graph.joint import average_ranks, partition_pairs, read_string_physical, sample_candidates, unique_aliases


def test_aliases_reject_ambiguous_identifiers() -> None:
    assert unique_aliases([("X", "p1"), ("x", "p2"), ("Y", "p3"), ("y", "p3")]) == {"y": "p3"}


def test_physical_parser_filters_score_loops_and_reverse_duplicates(tmp_path: Path) -> None:
    source = tmp_path / "ppi.gz"
    with gzip.open(source, "wt") as handle:
        handle.write("protein1 protein2 combined_score\np1 p2 800\np2 p1 800\np2 p3 600\np1 p1 999\n")
    assert read_string_physical(source, 700) == [("p1", "p2")]


def test_partition_rejects_reversed_duplicate() -> None:
    with pytest.raises(ValueError, match="deduplicate"):
        partition_pairs(np.array([[0, 1], [1, 0]]), np.arange(4), "random", 0, .85, .05, .1, .1)


def test_cold_groups_are_disjoint_and_cross_edges_counted() -> None:
    edges = np.array([(i, j) for i in range(20) for j in range(i + 1, 20)])
    part = partition_pairs(edges, np.arange(20), "cold_node", 0, .85, .05, .2, .2)
    val, test = set(part.val_nodes), set(part.test_nodes)
    assert not val & test
    assert not set(edges[part.train].ravel()) & (val | test)
    assert not set(edges[part.val].ravel()) & test
    assert not set(edges[part.test].ravel()) & val
    assert len(part.train) + len(part.val) + len(part.test) + len(part.dropped) == len(edges)
    assert len(part.dropped) == 16


def test_ties_receive_average_rank_and_permutation_invariant() -> None:
    pos = np.array([0., 1., 2.])
    neg = np.array([[0., 0., 0.], [2., 1., 0.], [0., 0., 0.]])
    np.testing.assert_allclose(average_ranks(pos, neg), [2.5, 2.5, 1.])
    np.testing.assert_allclose(average_ranks(pos, neg[:, ::-1]), [2.5, 2.5, 1.])


def test_candidates_preserve_cold_anchor_type_and_filter_known_pairs() -> None:
    types = np.array([0, 1, 1, 1, 1, 1])
    pos, neg, counts = sample_candidates(np.array([[1, 0]]), types, np.zeros(6),
        {(0, 1), (0, 2)}, np.arange(6), np.array([0]), 2, 0, 2)
    assert pos.tolist() == [[0, 1]]
    assert set(neg[:, :, 0].ravel()) == {0}
    assert set(neg[:, :, 1].ravel()).issubset({3, 4, 5})
    assert counts["shortfall"] == 0


def test_candidates_report_shortfalls_without_relaxing_constraints() -> None:
    pos, neg, counts = sample_candidates(np.array([[0, 1]]), np.array([0, 1]),
        np.zeros(2), {(0, 1)}, np.arange(2), np.array([], dtype=int), 3, 0, 2)
    assert pos.shape == (0, 2)
    assert neg.shape == (0, 3, 2)
    assert counts["shortfall"] == 1
