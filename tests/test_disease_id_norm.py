"""Tests for disease name normalization and grounding to canonical ids."""
from __future__ import annotations

from src.preprocessing.id_normalization import (
    canonicalize_disease_id,
    normalize_disease_name,
)


class _FakeOntology:
    def __init__(self, mapping):
        self._m = mapping

    def match(self, name):
        return self._m.get(normalize_disease_name(name))


def test_normalize_strips_punctuation_and_case():
    assert normalize_disease_name("Carcinoma, Non-Small-Cell Lung") == "carcinoma non small cell lung"
    assert normalize_disease_name("  Liver   Cirrhosis ") == "liver cirrhosis"
    assert normalize_disease_name("") == ""


def test_canonicalize_freetext_without_ontology():
    cid, display = canonicalize_disease_id("Zika Virus Infection")
    assert cid == "freetext:zika virus infection"
    assert display == "Zika Virus Infection"


def test_canonicalize_grounds_to_doid():
    onto = _FakeOntology({"liver cirrhosis": "DOID:5082"})
    cid, display = canonicalize_disease_id("Liver Cirrhosis", onto)
    assert cid == "doid:DOID:5082"
    assert display == "Liver Cirrhosis"


def test_canonicalize_empty():
    assert canonicalize_disease_id("") == ("", "")
