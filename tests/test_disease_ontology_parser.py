"""Tests for the Disease Ontology parser and grounding index."""
from __future__ import annotations

from src.datasets.disease_ontology import load_disease_ontology

_OBO = """format-version: 1.2
ontology: doid

[Term]
id: DOID:5082
name: liver cirrhosis
def: "A liver disease scarring the liver." [url:x]
synonym: "hepatic cirrhosis" EXACT []
is_a: DOID:409 ! liver disease

[Term]
id: DOID:409
name: liver disease
def: "A disease of the liver." [url:y]

[Term]
id: DOID:3910
name: lung non-small cell carcinoma
synonym: "NSCLC" EXACT []
is_a: DOID:1324 ! lung cancer

[Term]
id: DOID:0000
name: obsolete thing
is_obsolete: true

[Typedef]
id: part_of
name: part of
"""


def _write(tmp_path):
    p = tmp_path / "do.obo"
    p.write_text(_OBO, encoding="utf-8")
    return p


def test_parses_terms_and_fields(tmp_path):
    onto = load_disease_ontology(_write(tmp_path))
    assert len(onto) == 4  # obsolete term still recorded in .terms
    term = onto.get("DOID:5082")
    assert term.name == "liver cirrhosis"
    assert "scarring" in term.definition
    assert term.parents == ["DOID:409"]


def test_match_name_and_synonym(tmp_path):
    onto = load_disease_ontology(_write(tmp_path))
    assert onto.match("Liver Cirrhosis") == "DOID:5082"
    assert onto.match("hepatic cirrhosis") == "DOID:5082"  # synonym
    assert onto.match("nonexistent disease") is None


def test_comma_reversed_match(tmp_path):
    onto = load_disease_ontology(_write(tmp_path))
    # MeSH-style inverted name should ground via comma reversal.
    assert onto.match("Carcinoma, Lung Non-Small Cell") == "DOID:3910"


def test_obsolete_excluded_from_index(tmp_path):
    onto = load_disease_ontology(_write(tmp_path))
    assert onto.match("obsolete thing") is None
