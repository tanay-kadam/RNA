"""Tests for the has_sequence alignment and feature-contamination guard added
to scripts/featurize_graph.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.featurize_graph import (  # noqa: E402
    _assert_no_feature_contamination,
    _read_has_sequence,
)


def test_read_has_sequence_aligns_by_idx_position(tmp_path: Path) -> None:
    path = tmp_path / "node_index.tsv"
    path.write_text(
        "idx\tnode_id\trna_type\thas_sequence\tseq_len\tsource\n"
        "0\tr0\tmiRNA\t1\t22\tmirbase\n"
        "1\tr1\tlncRNA\t0\t0\tfallback\n"
        "2\tr2\tcircRNA\t1\t150\trnacentral\n",
        encoding="utf-8",
    )
    out = _read_has_sequence(path, num_rows=3)
    assert out.dtype == np.float32
    assert np.array_equal(out, np.array([1.0, 0.0, 1.0], dtype=np.float32))


def test_no_feature_contamination_passes_on_clean_data() -> None:
    rng = np.random.default_rng(0)
    features = np.zeros((4, 8), dtype=np.float32)
    features[0] = rng.standard_normal(8)
    features[2] = rng.standard_normal(8)
    has_sequence = np.array([1, 0, 1, 0], dtype=np.float32)
    _assert_no_feature_contamination(features, has_sequence)  # should not raise


def test_no_feature_contamination_flags_all_zero_real_row() -> None:
    features = np.zeros((2, 8), dtype=np.float32)
    features[1] = np.arange(8, dtype=np.float32)  # distinct fallback row
    has_sequence = np.array([1, 0], dtype=np.float32)
    with pytest.raises(AssertionError, match="all-zero"):
        _assert_no_feature_contamination(features, has_sequence)


def test_no_feature_contamination_flags_duplicate_real_and_fallback_row() -> None:
    features = np.zeros((2, 8), dtype=np.float32)
    features[0] = np.arange(8, dtype=np.float32)
    features[1] = np.arange(8, dtype=np.float32)  # duplicate of row 0
    has_sequence = np.array([1, 0], dtype=np.float32)
    with pytest.raises(AssertionError, match="bitwise-identical"):
        _assert_no_feature_contamination(features, has_sequence)
