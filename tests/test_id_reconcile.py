"""Tests for the RNA id crosswalk (disease canonical ids -> graph node keys)."""
from __future__ import annotations

import networkx as nx

from src.preprocessing.id_reconcile import (
    build_crosswalk,
    build_mirbase_name_to_acc,
)


def _graph():
    g = nx.Graph()
    # miRNA node keyed by miRBase accession, precursor name.
    g.add_node("MI0000099", name="hsa-mir-40", node_kind="rna", rna_type="miRNA")
    # lncRNA node keyed by a lowercased id, HGNC symbol in name.
    g.add_node("hotair", name="HOTAIR", node_kind="rna", rna_type="lncRNA")
    # a disease node should be ignored by the crosswalk builder.
    g.add_node("disease::doid:DOID:1", name="x", node_kind="disease")
    return g


def test_crosswalk_matches_symbol_and_accession(tmp_path):
    fasta = tmp_path / "hairpin.fa"
    fasta.write_text(">hsa-mir-40 MI0000099 Homo sapiens\nACGU\n", encoding="utf-8")
    xw = build_crosswalk(_graph(), mirbase_fastas=[fasta])
    # lncRNA by HGNC symbol via canonicalized name.
    assert xw.resolve("hgnc:HOTAIR") == "hotair"
    # miRNA precursor name -> accession bridge -> node id.
    assert xw.resolve("mirbase:hsa-mir-40") == "MI0000099"
    # direct accession also resolves.
    assert xw.resolve("mirbase_acc:MI0000099") == "MI0000099"


def test_crosswalk_unmatched_returns_none():
    xw = build_crosswalk(_graph())
    assert xw.resolve("hgnc:NOT_IN_GRAPH") is None


def test_mirbase_name_to_acc(tmp_path):
    fasta = tmp_path / "mature.fa"
    fasta.write_text(
        ">hsa-miR-40-5p MIMAT0000001 Homo sapiens\nACGU\n"
        ">hsa-mir-40 MI0000099 Homo sapiens\nACGUACGU\n",
        encoding="utf-8",
    )
    m = build_mirbase_name_to_acc(fasta)
    assert m["hsa-mir-40"] == "MI0000099"
    assert m["hsa-mir-40-5p"] == "MIMAT0000001"
