"""Tests for NPInter parsing and RNA id/type normalization."""
from __future__ import annotations

from pathlib import Path

from src.datasets.npinter import InteractionEdge, iter_npinter_rows
from src.preprocessing.id_normalization import (
    canonicalize_rna_id,
    is_noncoding_rna_type,
    normalize_rna_type,
)

# Two NPInter-format rows: one RNA-RNA, one RNA-protein.
_RNA_RNA_ROW = "\t".join(
    [
        "ncRI-1", "MALAT1", "ENSG00000251562", "lncRNA",
        "hsa-miR-9", "MIMAT0000441", "miRNA",
        "MALAT1 sponges miR-9", "RIP", "12345",
        "Homo sapiens", "HeLa", "regulatory;RNA-RNA interaction",
        "regulatory", "RNA-RNA", "Literature Mining",
    ]
)
_RNA_PROTEIN_ROW = "\t".join(
    [
        "ncRI-2", "SNORD27", "-", "snoRNA",
        "FIP1", "Q6UN15", "protein",
        "binds Fip1", "pull-down", "999",
        "Homo sapiens", "HEK293", "ncRNA-protein binding",
        "binding", "RNA-Protein", "Literature Mining",
    ]
)


def _write(tmp_path: Path, *rows: str) -> Path:
    f = tmp_path / "lncRNA_interaction.txt"
    f.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return f


def test_normalize_rna_type_aliases():
    assert normalize_rna_type("lncRNA") == "lncRNA"
    assert normalize_rna_type("long non-coding RNA") == "lncRNA"
    assert normalize_rna_type("microRNA") == "miRNA"
    assert normalize_rna_type("circular RNA") == "circRNA"
    assert normalize_rna_type("protein") == "protein"
    assert normalize_rna_type("") == "unknown"


def test_is_noncoding_rna_type():
    assert is_noncoding_rna_type("lncRNA")
    assert is_noncoding_rna_type("miRNA")
    assert not is_noncoding_rna_type("protein")
    assert not is_noncoding_rna_type("mRNA")


def test_canonicalize_rna_id_variants():
    assert canonicalize_rna_id("hsa-miR-21-5p") == ("mirbase", "hsa-miR-21-5p")
    assert canonicalize_rna_id("MIMAT0000076.1") == ("mimat", "MIMAT0000076")
    assert canonicalize_rna_id("ENSG00000245694.4") == ("ensembl_gene", "ENSG00000245694")
    assert canonicalize_rna_id("URS0000A15E5E_9606") == ("rnacentral", "URS0000A15E5E_9606")
    assert canonicalize_rna_id("") == ("unknown", "")


def test_iter_npinter_rows_parses_and_normalizes(tmp_path):
    path = _write(tmp_path, _RNA_RNA_ROW, _RNA_PROTEIN_ROW)
    edges = list(iter_npinter_rows(path))
    assert len(edges) == 2

    rna_rna = edges[0]
    assert isinstance(rna_rna, InteractionEdge)
    assert rna_rna.mol_a_type == "lncRNA"
    assert rna_rna.mol_b_type == "miRNA"
    assert rna_rna.pair_category == "RNA-RNA"
    assert rna_rna.organism == "Homo sapiens"

    rna_protein = edges[1]
    assert rna_protein.mol_b_type == "protein"
    assert rna_protein.pair_category == "RNA-Protein"


def test_node_key_prefers_id_then_name(tmp_path):
    path = _write(tmp_path, _RNA_RNA_ROW, _RNA_PROTEIN_ROW)
    edges = list(iter_npinter_rows(path))
    # Endpoint A of row 1 has a real id.
    assert edges[0].node_key("a") == "ENSG00000251562"
    # Endpoint A of row 2 has id '-', so it falls back to the lowercased name.
    assert edges[1].node_key("a") == "snord27"


def test_malformed_rows_are_skipped(tmp_path):
    path = _write(tmp_path, _RNA_RNA_ROW, "too\tfew\tcolumns")
    edges = list(iter_npinter_rows(path))
    assert len(edges) == 1
