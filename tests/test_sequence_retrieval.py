"""Tests for miRBase FASTA indexing and sequence retrieval."""
from __future__ import annotations

from src.preprocessing.sequence_retrieval import (
    SequenceFetcher,
    iter_fasta,
    load_circbase,
    load_mirbase,
    load_noncode,
)

_FASTA = (
    ">hsa-miR-93-3p MIMAT0004509 Homo sapiens miR-93-3p\n"
    "ACUGCUGAGCUAGCACUUCCCG\n"
    ">hsa-mir-93 MI0000095 Homo sapiens mir-93 stem-loop\n"
    "CUGGGGGCUCCAAAGUGCUGUUCGUGCAGGUAG\n"
    ">cel-let-7-5p MIMAT0000001 Caenorhabditis elegans let-7-5p\n"
    "UGAGGUAGUAGGUUGUAUAGUU\n"
)


def _write_fasta(tmp_path):
    p = tmp_path / "mature.fa"
    p.write_text(_FASTA, encoding="utf-8")
    return p


def test_iter_fasta(tmp_path):
    p = _write_fasta(tmp_path)
    records = list(iter_fasta(p))
    assert len(records) == 3
    assert records[0][0].startswith("hsa-miR-93-3p")
    assert records[0][1] == "ACUGCUGAGCUAGCACUUCCCG"


def test_load_mirbase_species_filter(tmp_path):
    p = _write_fasta(tmp_path)
    idx = load_mirbase(p, species_prefix="hsa")
    # cel- entry filtered out
    assert idx.lookup("cel-let-7-5p") is None
    # by accession (mature + hairpin)
    assert idx.lookup("MIMAT0004509") == "ACUGCUGAGCUAGCACUUCCCG"
    assert idx.lookup("MI0000095").startswith("CUGGGG")
    # by name, case-insensitive (NPInter lowercases miR -> mir)
    assert idx.lookup("hsa-mir-93-3p") == "ACUGCUGAGCUAGCACUUCCCG"


def test_fetch_uses_mirbase_and_caches(tmp_path):
    p = _write_fasta(tmp_path)
    idx = load_mirbase(p, species_prefix="hsa")
    fetcher = SequenceFetcher(
        cache_dir=tmp_path / "cache", mirbase=idx, use_rnacentral=False
    )
    seq = fetcher.fetch("MI0000095", "hsa-mir-93")
    assert seq.startswith("CUGGGG")
    # cached now
    assert fetcher.cache.has("seq::MI0000095::hsa-mir-93")
    # unknown id returns None and caches an empty string
    assert fetcher.fetch("NOTAREALID", "") is None
    assert fetcher.cache.get("seq::NOTAREALID::") == ""


def test_load_noncode_gene_mapping(tmp_path):
    fasta = tmp_path / "nc.fa"
    fasta.write_text(
        ">NONHSAT000001 gene=NONHSAG000001\n"
        "ACGUACGUACGU\n"
        ">NONHSAT000002 gene=NONHSAG000001\n"
        "ACGUACGUACGUACGUACGU\n",
        encoding="utf-8",
    )
    idx = load_noncode(fasta)
    assert idx.lookup("NONHSAG000001") == "ACGUACGUACGUACGUACGU"
    assert idx.lookup("NONHSAT000001") == "ACGUACGUACGU"


def test_load_circbase_and_fetch(tmp_path):
    fasta = tmp_path / "circ.fa"
    fasta.write_text(
        ">hsa_circ_0001234|chr1:100-200\n"
        "AUGCAUGCAUGC\n",
        encoding="utf-8",
    )
    idx = load_circbase(fasta)
    fetcher = SequenceFetcher(
        cache_dir=tmp_path / "cache", circbase=idx, use_rnacentral=False
    )
    seq, src = fetcher.fetch_with_source("hsa_circ_0001234", "circ_test")
    assert seq == "AUGCAUGCAUGC"
    assert src == "circbase"
