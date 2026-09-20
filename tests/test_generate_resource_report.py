"""Tests for the Phase-E resource report's coverage-by-tier joins."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.generate_resource_report import (
    coverage_by_tier,
    tier_node_overlap,
    _node_has_sequence_map,
)


def _write_node_index(path: Path, rows: list[tuple[str, str, str, str, str]]) -> None:
    lines = ["idx\tnode_id\trna_type\thas_sequence\tseq_len\tsource\n"]
    for i, (node_id, rna_type, has_seq, seq_len, source) in enumerate(rows):
        lines.append(f"{i}\t{node_id}\t{rna_type}\t{has_seq}\t{seq_len}\t{source}\n")
    path.write_text("".join(lines), encoding="utf-8")


def _write_edges(path: Path, rows: list[tuple[str, str, str, str]]) -> None:
    lines = [
        "node_a\tnode_b\tedge_kind\tpair_category\tinteraction_class\tlevel\t"
        "organism\tpubmed\tmethods\ttissue_or_cell\tdata_source\tn_sources\t"
        "evidence_tier\n"
    ]
    for a, b, edge_kind, tier in rows:
        lines.append(f"{a}\t{b}\t{edge_kind}\t\t\t\t\t\t\t\t\t1\t{tier}\n")
    path.write_text("".join(lines), encoding="utf-8")


def test_node_has_sequence_map_reads_boolean_flag(tmp_path: Path):
    path = tmp_path / "node_index.tsv"
    _write_node_index(path, [("a", "miRNA", "1", "22", "mirbase"), ("b", "lncRNA", "0", "0", "fallback")])
    out = _node_has_sequence_map(path)
    assert out == {"a": True, "b": False}


def test_coverage_by_tier_buckets_edges_by_endpoint_coverage(tmp_path: Path):
    edges_path = tmp_path / "edges.tsv"
    _write_edges(edges_path, [
        ("a", "b", "rna_rna", "tierX"),  # both encoded
        ("a", "c", "rna_rna", "tierX"),  # exactly one (a encoded, c not)
        ("c", "d", "rna_rna", "tierX"),  # neither
        ("a", "b", "rna_disease", "tierX"),  # excluded: not rna_rna
    ])
    node_has_seq = {"a": True, "b": True, "c": False, "d": False}
    out = coverage_by_tier(edges_path, node_has_seq)
    assert out["tierX"]["n_edges"] == 3
    assert out["tierX"]["both_encoded"] == 1
    assert out["tierX"]["exactly_one_encoded"] == 1
    assert out["tierX"]["neither_encoded"] == 1
    assert out["tierX"]["both_encoded_fraction"] == round(1 / 3, 4)


def test_coverage_by_tier_missing_node_treated_as_not_encoded(tmp_path: Path):
    edges_path = tmp_path / "edges.tsv"
    _write_edges(edges_path, [("a", "z", "rna_rna", "tierY")])
    out = coverage_by_tier(edges_path, {"a": True})  # "z" absent from the map
    assert out["tierY"]["exactly_one_encoded"] == 1
    assert out["tierY"]["both_encoded"] == 0


def test_tier_node_overlap_counts_shared_nodes(tmp_path: Path):
    edges_path = tmp_path / "edges.tsv"
    _write_edges(edges_path, [
        ("a", "b", "rna_rna", "tierA"),
        ("b", "c", "rna_rna", "tierB"),  # b shared between tierA and tierB
        ("d", "e", "rna_rna", "tierB"),
        ("x", "y", "rna_rna", "tierOther"),
    ])
    out = tier_node_overlap(edges_path, "tierA", "tierB")
    assert out["n_nodes_tier_a"] == 2  # a, b
    assert out["n_nodes_tier_b"] == 4  # b, c, d, e
    assert out["n_overlap"] == 1  # b
    assert out["overlap_fraction_of_tier_a"] == 0.5


def test_tier_node_overlap_empty_tier_a_returns_zero_fraction(tmp_path: Path):
    edges_path = tmp_path / "edges.tsv"
    _write_edges(edges_path, [("a", "b", "rna_rna", "tierB")])
    out = tier_node_overlap(edges_path, "missingTier", "tierB")
    assert out["n_nodes_tier_a"] == 0
    assert out["overlap_fraction_of_tier_a"] == 0.0
