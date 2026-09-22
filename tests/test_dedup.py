"""Tests for src/graph/dedup.py (evidence-tier and identity dedup utilities)."""
from __future__ import annotations

from src.graph.dedup import (
    canonical_pair,
    collect_pair_tiers,
    count_reverse_duplicate_rows,
    find_transcript_gene_redundant_edges,
    surviving_after_removing_clip_overlap,
    tier_overlap_summary,
)


def test_canonical_pair_is_order_independent():
    assert canonical_pair("a", "b") == canonical_pair("b", "a")


def test_collect_pair_tiers_groups_by_canonical_pair():
    rows = [
        ("x", "y", "literature_curated"),
        ("y", "x", "clip_anchored_prediction"),
        ("p", "q", "coexpression"),
    ]
    pair_tiers = collect_pair_tiers(rows)
    assert pair_tiers[("x", "y")] == {"literature_curated", "clip_anchored_prediction"}
    assert pair_tiers[("p", "q")] == {"coexpression"}


def test_tier_overlap_summary_counts_multi_tier_pairs():
    pair_tiers = {
        ("a", "b"): {"literature_curated", "clip_anchored_prediction"},
        ("c", "d"): {"clip_anchored_prediction"},
        ("e", "f"): {"experimental_direct", "clip_anchored_prediction"},
    }
    summary = tier_overlap_summary(pair_tiers)
    assert summary["n_pairs"] == 3
    assert summary["n_pairs_multi_tier"] == 2
    assert summary["frac_pairs_multi_tier"] == 2 / 3
    assert "clip_anchored_prediction + literature_curated" in summary["tier_combination_counts"]


def test_surviving_after_removing_clip_overlap():
    pair_tiers = {
        ("a", "b"): {"literature_curated"},                       # survives
        ("c", "d"): {"literature_curated", "clip_anchored_prediction"},  # dropped
        ("e", "f"): {"experimental_direct"},                       # survives
        ("g", "h"): {"coexpression"},                              # not a target tier
    }
    stats = surviving_after_removing_clip_overlap(pair_tiers)
    assert stats["n_pairs_with_target_tier"] == 3
    assert stats["n_surviving_after_removing_clip_overlap"] == 2
    assert stats["n_dropped"] == 1


def test_count_reverse_duplicate_rows():
    rows = [("a", "b"), ("b", "a"), ("c", "d")]
    stats = count_reverse_duplicate_rows(rows)
    assert stats["n_rows"] == 3
    assert stats["n_distinct_pairs"] == 2
    assert stats["n_pairs_with_both_orders_present"] == 1


def test_find_transcript_gene_redundant_edges_detects_shared_partner():
    edges = [
        ("NONHSAG001", "MI0000001"),
        ("NONHSAT001", "MI0000001"),  # same partner via a transcript of NONHSAG001
        ("NONHSAG002", "MI0000002"),
    ]
    gene_to_tx = {"NONHSAG001": ["NONHSAT001"], "NONHSAG002": ["NONHSAT999"]}
    redundant = find_transcript_gene_redundant_edges(edges, gene_to_tx)
    assert redundant == [("NONHSAG001", "NONHSAT001", "MI0000001")]


def test_find_transcript_gene_redundant_edges_no_false_positive_without_shared_partner():
    edges = [("NONHSAG001", "MI0000001"), ("NONHSAT001", "MI0000002")]
    gene_to_tx = {"NONHSAG001": ["NONHSAT001"]}
    assert find_transcript_gene_redundant_edges(edges, gene_to_tx) == []
