"""Tests for miRNA seed-family clustering (src/graph/mirna_families.py)."""
from __future__ import annotations

from pathlib import Path

from src.graph.mirna_families import (
    build_mirna_families,
    cluster_by_seed,
    resolve_mirna_sequence,
    seed_region,
)
from src.preprocessing.sequence_retrieval import LocalFastaIndex


def test_seed_region_is_nt2_to_8():
    assert seed_region("ACGUACGUACGU") == "CGUACGU"


def test_seed_region_shorter_than_length_is_truncated():
    assert seed_region("ACG") == "CG"


def test_cluster_by_seed_groups_identical_seeds():
    seeds = {"a": "CGUACGU", "b": "CGUACGU", "c": "UUUUUUU"}
    fam = cluster_by_seed(["a", "b", "c"], seeds, mismatch_tolerance=0)
    assert fam["a"] == fam["b"]
    assert fam["a"] != fam["c"]


def test_cluster_by_seed_merges_single_mismatch_when_tolerated():
    seeds = {"a": "CGUACGU", "b": "CGUACGA"}  # differ in last nt only
    fam0 = cluster_by_seed(["a", "b"], seeds, mismatch_tolerance=0)
    fam1 = cluster_by_seed(["a", "b"], seeds, mismatch_tolerance=1)
    assert fam0["a"] != fam0["b"]
    assert fam1["a"] == fam1["b"]


def test_cluster_by_seed_never_merges_across_prefix_buckets():
    seeds = {"a": "AAAAAAA", "b": "CCCCCCC"}
    fam = cluster_by_seed(["a", "b"], seeds, mismatch_tolerance=1)
    assert fam["a"] != fam["b"]


def test_cluster_by_seed_unresolved_nodes_are_singletons():
    seeds: dict = {}
    fam = cluster_by_seed(["a", "b"], seeds, mismatch_tolerance=1)
    assert fam["a"] == "a"
    assert fam["b"] == "b"
    assert fam["a"] != fam["b"]


def test_resolve_mirna_sequence_prefers_mature_over_precursor():
    mature = LocalFastaIndex()
    mature.by_name["hsa-mir-1-3p"] = "ACGUACGUACGU"
    hairpin = LocalFastaIndex()
    hairpin.by_acc["MI0000001"] = "GGGGACGUACGUACGUGGGG"
    seq, src = resolve_mirna_sequence("MI0000001", "hsa-miR-1-3p", mature, hairpin)
    assert src == "mature"
    assert seq == "ACGUACGUACGU"


def test_resolve_mirna_sequence_falls_back_to_precursor():
    mature = LocalFastaIndex()
    hairpin = LocalFastaIndex()
    hairpin.by_acc["MI0000002"] = "GGGGACGUACGUACGUGGGG"
    seq, src = resolve_mirna_sequence("MI0000002", "unknown-name", mature, hairpin)
    assert src == "precursor"
    assert seq == "GGGGACGUACGUACGUGGGG"


def test_resolve_mirna_sequence_unresolved():
    mature = LocalFastaIndex()
    hairpin = LocalFastaIndex()
    seq, src = resolve_mirna_sequence("MI9999999", "nope", mature, hairpin)
    assert seq is None
    assert src == ""


def test_build_mirna_families_end_to_end(tmp_path: Path):
    mature_fa = tmp_path / "mature.fa"
    mature_fa.write_text(
        ">hsa-miR-1-3p MIMAT0000001 Homo sapiens miR-1-3p\n"
        "AAACGUACGUACGU\n"
        ">hsa-miR-2-3p MIMAT0000002 Homo sapiens miR-2-3p\n"
        "AAACGUACGUACGA\n"  # same nt2-8 seed as miR-1-3p ("AACGUAC")
        ">hsa-miR-9-3p MIMAT0000009 Homo sapiens miR-9-3p\n"
        "UUUUUUUUUUUUUU\n",
        encoding="utf-8",
    )
    hairpin_fa = tmp_path / "hairpin.fa"
    hairpin_fa.write_text(
        ">hsa-mir-1 MI0000001 Homo sapiens mir-1 stem-loop\nGGGGACGUACGUACGUGGGG\n",
        encoding="utf-8",
    )
    nodes = [
        ("MI0000001", "hsa-miR-1-3p"),
        ("MI0000002", "hsa-miR-2-3p"),
        ("MI0000009", "hsa-miR-9-3p"),
        ("MI9999999", "unresolved-node"),
    ]
    result = build_mirna_families(
        nodes, str(mature_fa), str(hairpin_fa), mismatch_tolerance=0, species_prefix="hsa"
    )
    assert result.n_mature == 3
    assert result.n_unresolved == 1
    assert result.node_family["MI0000001"] == result.node_family["MI0000002"]
    assert result.node_family["MI0000009"] != result.node_family["MI0000001"]
    assert result.node_family["MI9999999"] == "MI9999999"
    assert result.seq_source["MI0000001"] == "mature"
