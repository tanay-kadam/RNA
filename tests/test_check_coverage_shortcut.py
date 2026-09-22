"""Unit tests for the Phase 2 coverage-only shortcut probe."""
from __future__ import annotations

import numpy as np

from scripts.check_coverage_shortcut import (
    coverage_class,
    coverage_contingency,
    matching_quality,
)


def test_coverage_class_counts_encoded_endpoints() -> None:
    has_seq = np.array([1.0, 0.0, 1.0, 0.0])
    u = np.array([0, 0, 1, 1])
    v = np.array([1, 2, 1, 3])
    # (0,1)->1+0=1, (0,2)->1+1=2, (1,1)->0+0=0, (1,3)->0+0=0
    cls = coverage_class(has_seq, u, v)
    assert cls.tolist() == [1, 2, 0, 0]


def test_coverage_class_ignores_non_coverage_signal() -> None:
    """The class must depend only on has_seq, not on node index magnitude
    (a stand-in for "no degree/id leakage into the score")."""
    has_seq = np.ones(1000, dtype=np.float32)
    has_seq[500:] = 0.0
    u = np.array([0, 999])
    v = np.array([1, 998])
    cls = coverage_class(has_seq, u, v)
    assert cls.tolist() == [2, 0]


def test_coverage_contingency_fractions_sum_to_one() -> None:
    cls = np.array([0, 1, 2, 2, 1, 0, 2, 2])
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    table = coverage_contingency(cls, y)
    assert table["positives"]["n"] == 4
    assert table["matched_negatives"]["n"] == 4
    pos_total = sum(table["positives"][k] for k in ("neither_encoded", "exactly_one_encoded", "both_encoded"))
    neg_total = sum(table["matched_negatives"][k] for k in ("neither_encoded", "exactly_one_encoded", "both_encoded"))
    assert abs(pos_total - 1.0) < 1e-9
    assert abs(neg_total - 1.0) < 1e-9
    # first 4 entries (y=1) have class [0, 1, 2, 2] -> 0.25/0.25/0.5
    assert table["positives"]["neither_encoded"] == 0.25
    assert table["positives"]["exactly_one_encoded"] == 0.25
    assert table["positives"]["both_encoded"] == 0.5


def test_coverage_contingency_handles_empty_class() -> None:
    cls = np.array([2, 2])
    y = np.array([1, 1])
    table = coverage_contingency(cls, y)
    assert table["matched_negatives"]["n"] == 0
    assert table["matched_negatives"]["both_encoded"] is None


def test_matching_quality_near_half_when_balanced() -> None:
    rng = np.random.default_rng(0)
    n = 2000
    y = np.array([1] * (n // 2) + [0] * (n // 2), dtype=np.float64)
    degree_sum = rng.normal(size=n)  # uncorrelated with y -> AUROC ~ 0.5
    type_indicator = rng.integers(0, 2, size=n).astype(np.float64)
    q = matching_quality(y, degree_sum, type_indicator)
    assert 0.4 < q["degree_sum_auroc"] < 0.6
    assert 0.4 < q["type_indicator_auroc"] < 0.6


def test_matching_quality_detects_real_degree_shortcut() -> None:
    n = 1000
    y = np.array([1] * (n // 2) + [0] * (n // 2), dtype=np.float64)
    degree_sum = np.array([10.0] * (n // 2) + [1.0] * (n // 2))
    type_indicator = np.zeros(n)
    q = matching_quality(y, degree_sum, type_indicator)
    assert q["degree_sum_auroc"] == 1.0
