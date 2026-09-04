"""Tests for HMDD / LncRNADisease parsers and the processed-dataset builder."""
from __future__ import annotations

import json

import numpy as np

from src.datasets import (
    build_processed_dataset,
    iter_hmdd_associations,
    iter_lncrna_disease_associations,
)

_HMDD = (
    "code\tPMID\tmiRNA\tdisease\tdescription\n"
    "other\t1\thsa-mir-21\tLiver Cirrhosis\tdesc a\n"
    "target\t2\thsa-mir-21\tLiver Cirrhosis\tdesc dup (same pair)\n"
    "target\t3\thsa-mir-155\tBreast Neoplasms\tdesc b\n"
    "bad-row-too-short\n"
)

_LNCD = (
    "ncRNA Symbol\tncRNA Category\tSpecies\tDisease Name\tSample\tPattern\t"
    "Method\tDescription\tClinical\tCausality\tCausal\tPubMed ID\n"
    "HOTAIR\tLncRNA\tHomo sapiens\tGlioma\ts\tp\tm\td\tc\tYes\tcd\t111\n"
    "MALAT1\tLncRNA\tMus musculus\tGlioma\ts\tp\tm\td\tc\tYes\tcd\t222\n"
    "circHIPK3\tCircRNA\tHomo sapiens\tGlioma\ts\tp\tm\td\tc\tYes\tcd\t333\n"
)


def test_hmdd_parser_fields_and_skips(tmp_path):
    p = tmp_path / "hmdd.txt"
    p.write_text(_HMDD, encoding="utf-8")
    rows = list(iter_hmdd_associations(p))
    assert len(rows) == 3  # short row skipped
    assert rows[0].rna_name == "hsa-mir-21"
    assert rows[0].rna_type == "miRNA"
    assert rows[0].disease_name == "Liver Cirrhosis"


def test_lncrna_disease_category_and_species_filter(tmp_path):
    p = tmp_path / "lncd.tsv"
    p.write_text(_LNCD, encoding="utf-8")
    lnc = list(iter_lncrna_disease_associations(p, category="LncRNA"))
    assert [r.rna_name for r in lnc] == ["HOTAIR"]  # human LncRNA only
    circ = list(iter_lncrna_disease_associations(p, category="CircRNA"))
    assert [r.rna_name for r in circ] == ["circHIPK3"]
    allsp = list(iter_lncrna_disease_associations(p, category="LncRNA", species=None))
    assert {r.rna_name for r in allsp} == {"HOTAIR", "MALAT1"}


def test_build_processed_dataset_dedup_and_files(tmp_path):
    p = tmp_path / "hmdd.txt"
    p.write_text(_HMDD, encoding="utf-8")
    out = tmp_path / "proc"
    manifest = build_processed_dataset(iter_hmdd_associations(p), out, "hmdd_test")
    # 2 unique RNAs, 2 unique diseases, 2 unique edges (dup pair collapsed).
    assert manifest["num_rnas"] == 2
    assert manifest["num_diseases"] == 2
    assert manifest["num_edges"] == 2
    edges = np.load(out / "edges.npy")
    assert edges.shape == (2, 2)
    rna_lines = (out / "rna_ids.tsv").read_text(encoding="utf-8").splitlines()
    assert rna_lines[1].split("\t")[1] == "mirbase:hsa-mir-21"
    assert json.loads((out / "manifest.json").read_text("utf-8"))["name"] == "hmdd_test"
