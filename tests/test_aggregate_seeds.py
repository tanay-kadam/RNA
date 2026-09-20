"""Tests for multi-seed result aggregation."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from scripts.aggregate_seeds import collect_metric_values, mean_std


def _summary(seed: int, auroc: float, mrr: float) -> dict:
    return {
        "seed": seed,
        "results": {
            "rgcn_distmult": {
                "test@uniform": {"auroc": auroc, "auprc": 0.5, "f1": 0.5},
                "test_ranking@uniform": {"mrr": mrr, "hits_at_1": 0.1},
                "primary_neg_scheme": "uniform",
            },
            "popularity": {
                "test@uniform": {"auroc": auroc - 0.05, "auprc": 0.4, "f1": 0.4},
            },
        },
    }


def test_collect_metric_values_groups_across_seeds():
    summaries = [_summary(0, 0.60, 0.10), _summary(1, 0.62, 0.12), _summary(2, 0.58, 0.11)]
    agg = collect_metric_values(summaries)
    assert agg["rgcn_distmult"]["test@uniform"]["auroc"] == pytest.approx([0.60, 0.62, 0.58])
    assert agg["popularity"]["test@uniform"]["auroc"] == pytest.approx([0.55, 0.57, 0.53])
    # non-metric string field must be skipped, not crash.
    assert "primary_neg_scheme" not in agg["rgcn_distmult"]


def test_mean_std_basic():
    stats = mean_std([1.0, 2.0, 3.0])
    assert stats["mean"] == 2.0
    assert stats["n"] == 3
    assert stats["std"] > 0


def test_mean_std_single_value_has_zero_std():
    stats = mean_std([0.7])
    assert stats["mean"] == 0.7
    assert stats["std"] == 0.0


def test_mean_std_empty_returns_none():
    assert mean_std([]) is None


def test_collect_metric_values_handles_missing_ranking_key():
    summaries = [
        {"results": {"cosine": {"test@uniform": {"auroc": 0.5}}}},
    ]
    agg = collect_metric_values(summaries)
    assert agg["cosine"]["test@uniform"]["auroc"] == [0.5]
