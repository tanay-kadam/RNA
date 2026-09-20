"""Tests for evidence-field normalization and tier classification."""
from __future__ import annotations

from src.graph.evidence import (
    best_tier,
    canonicalize_data_source_token,
    classify_evidence,
    normalize_case_fold_set,
    normalize_data_source_set,
    normalize_display_set,
    normalize_token_set,
)


def test_canonicalize_data_source_token_strips_gse_suffix():
    assert canonicalize_data_source_token(
        "miRanda with Ago CLIP data GSE52084, GSE102319"
    ) == "miRanda with Ago CLIP data"
    assert canonicalize_data_source_token("TargetScan with Ago CLIP data") == (
        "TargetScan with Ago CLIP data"
    )


def test_canonicalize_data_source_token_case_only_duplicates():
    assert canonicalize_data_source_token("literature mining") == "Literature Mining"
    assert canonicalize_data_source_token("Literature Mining") == "Literature Mining"
    assert canonicalize_data_source_token("LITERATURE MINING") == "Literature Mining"


def test_normalize_token_set_strips_dedupes_sorts():
    raw = "binding;binding;regulatory;regulatory"
    assert normalize_token_set(raw, str.strip) == "binding;regulatory"


def test_normalize_case_fold_set_collapses_case_variants():
    raw = " regulatory;binding;binding; Regulatory"
    assert normalize_case_fold_set(raw) == "binding;regulatory"


def test_normalize_data_source_set_merges_gse_variants():
    raw = "miRanda with Ago CLIP data GSE52084;miRanda with Ago CLIP data GSE102319"
    assert normalize_data_source_set(raw) == "miRanda with Ago CLIP data"


def test_normalize_display_set_preserves_casing_dedupes_by_fold():
    raw = "HeLa S3;hela s3;HEK293"
    result = normalize_display_set(raw)
    tokens = result.split(";")
    assert len(tokens) == 2
    assert any(t.casefold() == "hela s3" for t in tokens)
    assert "HEK293" in tokens


def test_classify_evidence_rise_is_experimental_direct():
    assert classify_evidence("RISE database", "PARIS", "binding") == "experimental_direct"
    assert classify_evidence("", "CLASH", "binding") == "experimental_direct"


def test_classify_evidence_clip_anchored_prediction():
    assert (
        classify_evidence("TargetScan with Ago CLIP data", "AGO CLIP", "binding")
        == "clip_anchored_prediction"
    )


def test_classify_evidence_literature_curated():
    assert (
        classify_evidence("Literature Mining", "dual-luciferase reporter assay", "binding")
        == "literature_curated"
    )


def test_classify_evidence_coexpression():
    assert classify_evidence("", "", "coexpression") == "coexpression"
    assert classify_evidence("", "", "expression correlation") == "coexpression"


def test_classify_evidence_unspecified_when_nothing_matches():
    assert classify_evidence("", "", "") == "unspecified"


def test_best_tier_prefers_most_direct():
    assert best_tier(["sequence_prediction", "experimental_direct"]) == "experimental_direct"
    assert best_tier(["literature_curated", "clip_anchored_prediction"]) == (
        "clip_anchored_prediction"
    )
    assert best_tier([]) == "unspecified"
