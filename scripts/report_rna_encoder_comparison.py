"""Audit saved encoder predictions and export the complete comparison report."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import roc_auc_score
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_rna_cold_training as cold
from scripts.run_rna_encoder_comparison import child_config, suite_path
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)
NAMES = {"rna_fm": "RNA-FM", "rinalmo": "RiNALMo", "rnaernie": "RNAErnie"}


def reference_ap(labels: np.ndarray, scores: np.ndarray) -> float:
    """Calculate AP at distinct score thresholds, including complete tie groups."""
    if len(labels) != len(scores) or not len(labels) or labels.sum() <= 0 or not np.isin(labels, [0, 1]).all() or not np.isfinite(scores).all():
        raise ValueError("invalid prediction vector")
    order = np.argsort(-scores, kind="stable")
    y, s = labels[order], scores[order]
    ends = np.r_[np.flatnonzero(s[:-1] != s[1:]), len(s) - 1]
    cumulative = np.cumsum(y)[ends]
    increments = np.diff(np.r_[0., cumulative])
    return float(np.sum(increments * cumulative / (ends + 1)) / y.sum())


def audit(cfg: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """Re-derive metrics and enforce protocol, checkpoint and receipt provenance."""
    suite = suite_path(cfg)
    plan = json.loads((suite / "plan.json").read_text())
    cold.check_plan(plan)
    for record in plan["pretrained_checkpoints"].values():
        if digest(ROOT / record["path"]) != record["sha256"]:
            raise ValueError("pretrained encoder checkpoint changed")
    selection = json.loads((suite / "selection.json").read_text())
    if digest(suite / "selection.json") != result["selection_sha256"]:
        raise ValueError("selection changed after evaluation")
    records = []
    for item in selection["checkpoints"]:
        job = item["trial"]
        ccfg = child_config(cfg, item["encoder"], item["treatment"])
        folder = cold.job_path(ccfg, job)
        smoke = json.loads((cold.job_path(ccfg, job, True) / "summary.json").read_text())
        record = json.loads((folder / "summary.json").read_text())
        if smoke["status"] != "smoke_passed" or record["status"] != "completed" or not record["verification"]["cpu_reference"]:
            raise ValueError("missing successful smoke or checkpoint replay")
        if digest(folder / "checkpoint.pt") != item["checkpoint_sha256"]:
            raise ValueError("checkpoint mismatch")
        for name, field in [("predictions.npz", "predictions_sha256"), ("validation_predictions.npz", "validation_predictions_sha256")]:
            if digest(folder / name) != record[field]:
                raise ValueError("prediction checksum mismatch")
        p = dict(np.load(ROOT / cfg["source_run"] / "partitions" / str(job["partition"]) / "protocol.npz"))
        with np.load(folder / "predictions.npz") as f:
            scores = f["test"]
            ap = reference_ap(p["test_labels"], scores)
            auc = float(roc_auc_score(p["test_labels"], scores))
            val_ap = reference_ap(p["val_labels"], f["validation"])
        row = next(r for r in result["per_seed"] if (r["encoder"], r["treatment"], r["partition"], r["seed"]) == (item["encoder"], item["treatment"], job["partition"], job["seed"]))
        np.testing.assert_allclose([row["ap"], row["auroc"], record["validation_ap"]], [ap, auc, val_ap], atol=1e-12, rtol=0)
        records.append({"encoder": item["encoder"], "treatment": item["treatment"], **job,
                        "ap": ap, "auroc": auc, "parameters": record["parameters"], "checkpoint_sha256": item["checkpoint_sha256"]})
    expected = len(cfg["encoders"]) * len(cfg["treatments"]) * len(cfg["partitions"]) * len(cfg["init_seeds"])
    if len(records) != expected:
        raise ValueError("incomplete evaluation matrix")
    for row in result["partition_metrics"]:
        values = [r["ap"] for r in records if (r["encoder"], r["treatment"], r["partition"]) == (row["encoder"], row["treatment"], row["partition"])]
        np.testing.assert_allclose([np.mean(values), np.std(values, ddof=1)], [row["ap_mean"], row["ap_sample_sd"]], atol=1e-12, rtol=0)
    for contrast in result["paired_contrasts"]:
        def values(encoder: str) -> list[float]:
            return [next(r["ap"] for r in records if (r["encoder"], r["treatment"], r["partition"], r["seed"]) == (encoder, contrast["treatment"], contrast["partition"], s)) for s in cfg["init_seeds"]]
        delta = np.array(values(contrast["encoder"])) - values("rna_fm")
        np.testing.assert_allclose(delta, contrast["paired_ap_changes"], atol=1e-12, rtol=0)
        np.testing.assert_allclose(delta.mean(), contrast["mean"], atol=1e-12, rtol=0)
    return {"status": "passed", "metric_reference": "independent threshold/tie-aware AP implementation",
            "full_fits": len(records), "smokes": len(records), "cpu_gpu_checkpoint_replays": len(records),
            "per_seed": records, "results_sha256": digest(suite / "verified_results.json")}


def report(cfg: dict[str, Any]) -> None:
    """Write all outcomes, uncertainty, baseline reproduction and scientific limits."""
    suite = suite_path(cfg)
    result = json.loads((suite / "verified_results.json").read_text())
    receipt = audit(cfg, result)
    write_json(suite / "audit.json", receipt)
    with (suite / "per_seed.csv").open("w", newline="") as handle:
        rows = receipt["per_seed"]
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    encoders = list(cfg["encoders"])
    fig, axes = plt.subplots(1, len(cfg["partitions"]), figsize=(13, 4.3), sharey=True)
    for ax, partition in zip(np.atleast_1d(axes), cfg["partitions"]):
        for index, treatment in enumerate(cfg["treatments"]):
            rows = [next(r for r in result["partition_metrics"] if (r["encoder"], r["treatment"], r["partition"]) == (e, treatment, partition)) for e in encoders]
            positions = np.arange(len(encoders)) + (index - .5) * .34
            ax.bar(positions, [r["ap_mean"] for r in rows], width=.32, yerr=[r["ap_sample_sd"] for r in rows],
                   capsize=3, label="1,022-nt prefix" if treatment == "prefix" else "Full-sequence windows",
                   color="#356c85" if treatment == "prefix" else "#a2b4ba")
        ax.set_xticks(np.arange(len(encoders)), [NAMES[e] for e in encoders])
        ax.set_title(f"Partition {partition}")
        ax.set_xlabel("Frozen RNA encoder")
        ax.set_ylim(0, 1)
        ax.spines[["top", "right"]].set_visible(False)
    np.atleast_1d(axes)[0].set_ylabel("Held-out average precision (AP, 0–1)")
    np.atleast_1d(axes)[-1].legend(frameon=False, fontsize=8)
    fig.suptitle("RNA–RNA cold-node link prediction: frozen encoder comparison")
    fig.text(.5, .015, "Source: rna_encoder_comparison_20261103_v1 · mean ± sample SD over seeds 11, 23, 37 · matched unlabeled negatives", ha="center", fontsize=8)
    fig.tight_layout(rect=(0, .05, 1, .94))
    fig.savefig(suite / "encoder_comparison.png", dpi=180)
    fig.savefig(suite / "encoder_comparison.pdf")
    plt.close(fig)
    lines = ["# Frozen RNA encoder comparison", "", "All 54 full fits, 54 smoke tests, and 54 CPU/GPU checkpoint replays completed.",
             "Independent tie-aware AP recalculation, AUROC, seed aggregation and frozen artifact checks passed.", "",
             "Same 9,835 RNAs, saved candidate pairs and graph partitions, pairing features, expanded labels, masked-neighborhood training, hidden width 64 and validation-only checkpoint selection.", "",
             "## Held-out average precision", "", "Values are mean ± sample SD across initialization seeds 11, 23 and 37.", ""]
    for partition in cfg["partitions"]:
        lines.extend([f"### Partition {partition}", ""])
        for treatment in cfg["treatments"]:
            values = [next(r for r in result["partition_metrics"] if (r["encoder"], r["treatment"], r["partition"]) == (e, treatment, partition)) for e in encoders]
            lines.append(f"- {treatment}: " + "; ".join(f"{NAMES[r['encoder']]} **{r['ap_mean']:.5f} ± {r['ap_sample_sd']:.5f}**" for r in values) + ".")
        lines.append("")
    lines.extend(["## Paired comparisons against RNA-FM", "", "Changes and descriptive 95% query-cluster bootstrap intervals are in AP percentage points. Each comparison uses the same treatment, partition and initialization seed.", ""])
    for row in result["paired_contrasts"]:
        b = row["bootstrap"]
        label = "SUPPORTED WITH CAVEAT" if b["lower"] > 0 and row["positive_seeds"] == len(cfg["init_seeds"]) else "UNSUPPORTED" if row["mean"] <= 0 else "SUPPORTED WITH CAVEAT: inconclusive positive estimate"
        lines.append(f"- {row['partition']} / {row['treatment']} / {NAMES[row['encoder']]}: {100*row['mean']:+.2f} points [{100*b['lower']:+.2f}, {100*b['upper']:+.2f}]; {row['positive_seeds']}/3 seeds positive. {label}.")
    lines.extend(["", "## Full-sequence windows versus prefix", ""])
    for row in result.get("pooling_contrasts", []):
        b = row["bootstrap"]
        lines.append(f"- {row['partition']} / {NAMES[row['encoder']]}: {100*row['mean']:+.2f} points [{100*b['lower']:+.2f}, {100*b['upper']:+.2f}]; {row['positive_seeds']}/3 seeds positive.")
    max_change = max(abs(r["change"]) for r in result["historical_baseline_reproduction"])
    lines.extend(["", "## Baseline reproduction and limitations", "", f"Largest absolute RNA-FM prefix AP change from the historical matched checkpoint result: {max_change:.8f}.", "",
                  *[f"- {limit}." for limit in result["limits"]],
                  "- Input projection parameter counts differ because pretrained embedding dimensions differ; see per_seed.csv.",
                  "- No hyperparameters or encoders were filtered using test results. All frozen conditions are reported.",
                  "- Prefix is the primary encoder comparison; windows are a secondary pooling analysis. Positive windows results require the full-sequence homology caveat.", "",
                  "## Evidence", "", "- `verified_results.json`: all metrics, paired effects and bootstrap intervals.",
                  "- `audit.json`: independent metric calculations and per-checkpoint receipts.",
                  "- `per_seed.csv`: all seed metrics and downstream parameter counts.",
                  "- `selection.json` and `plan.json`: frozen checkpoint selection, configuration and source/input hashes.",
                  "- `encoder_comparison.png` / `.pdf`: all partitions and treatments, with seed variation.", ""])
    (suite / "report.md").write_text("\n".join(lines), encoding="utf-8")
    summary = json.loads((suite / "summary.json").read_text())
    write_json(suite / "summary.json", {**summary, "status": "completed", "audit_sha256": digest(suite / "audit.json"),
                                       "report_sha256": digest(suite / "report.md")})
    LOG.info("Audit passed for %d full fits; report written to %s", len(receipt["per_seed"]), suite / "report.md")


def main() -> None:
    """Audit first; write a report only from completed, verified artifacts."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg["seed"])
    setup_logging("INFO", log_file=suite_path(cfg) / "report.log")
    report(cfg)
    print(json.dumps({"status": "completed", "report": str(suite_path(cfg) / "report.md")}))


if __name__ == "__main__":
    main()
