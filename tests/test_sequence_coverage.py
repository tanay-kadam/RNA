"""Unit tests for RNAcentral xref helpers and circBase id variants."""
from __future__ import annotations

from pathlib import Path

from src.preprocessing.sequence_retrieval import (
    _xref_tokens,
    load_circbase,
    load_rnacentral_xrefs,
)


def test_xref_tokens_strip_version() -> None:
    toks = _xref_tokens("NONHSAG048195.2", "NONHSAT000001.1")
    assert "NONHSAG048195" in toks
    assert "NONHSAT000001" in toks


def test_load_rnacentral_xrefs(tmp_path: Path) -> None:
    tsv = tmp_path / "mirbase.tsv"
    tsv.write_text(
        "URS0000000001\tMIRBASE\tMI0000095\t9606\tpre_miRNA\thsa-mir-93\n"
        "URS0000000002\tMIRBASE\tMI0000001\t6239\tpre_miRNA\tcel-mir-1\n",
        encoding="utf-8",
    )
    mapping = load_rnacentral_xrefs(tsv, taxids=(9606,))
    assert mapping["MI0000095"] == "URS0000000001"
    assert "MI0000001" not in mapping  # worm filtered out


def test_circbase_zero_pad_lookup(tmp_path: Path) -> None:
    fa = tmp_path / "circ.fa"
    fa.write_text(
        ">hsa_circ_0004099|chr1\nACGUACGUACGU\n",
        encoding="utf-8",
    )
    idx = load_circbase(fa)
    assert idx.lookup("hsa_circ_0004099")
    assert idx.lookup("hsa_circ-4099")
    assert idx.lookup("hsa_circ_4099")
