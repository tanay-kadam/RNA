"""Recompute saved replay outcomes independently of the experiment runner."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import spearmanr
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def verify(directory: Path) -> dict:
    """Check receipts, metered budgets, metrics and protein-level uncertainty."""
    summary = json.loads((directory / "summary.json").read_text())
    rows = json.loads((directory / "metrics.json").read_text())
    cohort = json.loads((directory / "cohort.json").read_text())
    freeze = json.loads((directory / "protocol_freeze.json").read_text())
    config_name = next(n for n in freeze["sha256"] if n.endswith(".yaml"))
    cfg = yaml.safe_load((ROOT / config_name).read_text())
    lock = json.loads((directory / "selection_lock.json").read_text())
    for name, expected in freeze["sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected
    assert hashlib.sha256((directory / "protocol_freeze.json").read_bytes()).hexdigest() == lock["protocol_sha256"]
    saved = np.load(directory / "predictions.npz")
    recomputed = []
    full_errors = []
    for row in rows:
        assay = row["assay"]
        key = f"{assay}|{row['method']}|{row['rank_strength']}|{row['fraction']}|{row['seed']}"
        scores = saved[key]
        if row["split"] == "validation":
            continue
        exact_key = next(k for k in saved.files if k.startswith(assay + "|full|"))
        truth = saved[exact_key]
        fitness = np.array([r["fitness"] for r in cohort[assay]["rows"]])
        k = int(np.ceil(cfg["sampling"]["top_fraction"] * len(scores)))
        computed = {"rmse": np.sqrt(np.mean((scores - truth) ** 2)),
                    "topk_recall": len(set(np.argsort(scores)[-k:]) & set(np.argsort(truth)[-k:])) / k,
                    "score_spearman": spearmanr(scores, truth).statistic,
                    "fitness_spearman": spearmanr(scores, fitness).statistic}
        for metric, value in computed.items():
            assert np.isclose(value, row[metric], atol=1e-10), (key, metric)
        if row["method"] not in {"proxy", "full"}:
            assert row["queries"] == int(np.floor(row["fraction"] * row["full_mutant_queries"]))
        if row["fraction"] == 1.0:
            full_errors.append(float(abs(scores - truth).max()))
        recomputed.append(row)
    # Oracle profiles and proxy residuals are float32; grouping changes rounding.
    assert max(full_errors) < 1e-6
    val = [r for r in rows if r["split"] == "validation"]
    settings = sorted({(r["method"], r["rank_strength"]) for r in val})
    def objective(setting: tuple) -> tuple:
        chosen = [r for r in val if (r["method"], r["rank_strength"]) == setting]
        return np.mean([r["topk_recall"] for r in chosen]), -np.mean([r["rmse"] for r in chosen])
    assert list(max([s for s in settings if s[0] == "proposed"], key=objective)) == lock["proposed"]
    assert list(max([s for s in settings if s[0] != "proposed"], key=objective)) == lock["control"]
    for metric in ["rmse", "topk_recall", "score_spearman", "fitness_spearman"]:
        for method, values in summary["aggregate"].items():
            selected = [r[metric] for r in recomputed if r["method"] == method
                        and r["fraction"] == summary["primary_fraction"]]
            assert np.isclose(np.mean(selected), values[metric], atol=1e-12)
    proteins = list(summary["per_protein"])
    differences = np.array([summary["per_protein"][p]["proposed"]["topk_recall"]
                            - summary["per_protein"][p][lock["control"][0]]["topk_recall"] for p in proteins])
    rng = np.random.default_rng(cfg["seed"])
    boot = differences[rng.integers(0, len(proteins), size=(10000, len(proteins)))].mean(axis=1)
    table = {}
    for fraction in cfg["sampling"]["fractions"]:
        table[str(fraction)] = {}
        for method in summary["aggregate"]:
            chosen = [r for r in recomputed if r["method"] == method and r["fraction"] == fraction]
            table[str(fraction)][method] = {m: float(np.mean([r[m] for r in chosen]))
                                          for m in ["rmse", "topk_recall", "fitness_spearman", "replay_seconds"]}
    zero_budget = {m: {metric: float(np.mean([r[metric] for r in recomputed if r["method"] == m]))
                      for metric in ["rmse", "topk_recall", "fitness_spearman"]} for m in ["proxy", "full"]}
    return {"source_hashes_match": True, "validation_selection_reproduced": True,
            "test_records_recomputed": len(recomputed), "test_metric_values_checked": len(recomputed) * 4,
            "maximum_full_budget_error": max(full_errors), "all_budgets_match": True,
            "protein_level_recall_difference": differences.tolist(),
            "exploratory_protein_bootstrap_recall_difference_95_percent": np.quantile(boot, [0.025, 0.975]).tolist(),
            "uncertainty_warning": "Only three proteins; sampling seeds are not protein replicates.",
            "budget_table": table, "proxy_and_full": zero_budget}


def main() -> None:
    """Verify the collected feasibility artifacts and write an audit receipt."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=ROOT / "docs/completed_experiments/protein_adaptive_20261114")
    args = parser.parse_args()
    set_seed(11)
    setup_logging(log_file=args.directory / "verify_protein_adaptive.log")
    result = verify(args.directory)
    (args.directory / "independent_verification.json").write_text(json.dumps(result, indent=2) + "\n")
    LOG.info("checked %d test metrics; full-budget error %.3g", result["test_metric_values_checked"], result["maximum_full_budget_error"])


if __name__ == "__main__":
    main()
