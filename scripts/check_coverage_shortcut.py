"""Phase 2 gate: does RNA-FM sequence-feature *coverage* alone predict edge
existence once negatives are already matched on node degree AND RNA type?

Mirrors ``scripts/check_shortcuts.py`` (same split/negative-sampling
machinery, same train-only-statistics discipline) but scores a different,
3-valued signal: each candidate pair's coverage class -- how many of its two
endpoints are genuinely RNA-FM-encoded (``has_sequence``) vs. falling back to
the learned no-sequence embedding:

    0 = neither encoded, 1 = exactly one encoded, 2 = both encoded

If coverage predicts edge existence even after degree+type matching, it is an
independent confound entangled with evidence tier (measured separately in
``resource_report.json``: 89% both-encoded for clip_anchored_prediction edges
vs 35% for experimental_direct) and worth a dedicated Phase 3 method. If not
(AUROC <= 0.53), that confound is fully absorbed by degree/type and the
encodability-confound method idea is dead.

Usage:
    python scripts/check_coverage_shortcut.py
    python scripts/check_coverage_shortcut.py --splits random family_disjoint cold_rna --seeds 0 1 2 3 4
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from sklearn.metrics import roc_auc_score

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.train_kg import (  # noqa: E402
    Bundle,
    _degrees,
    _has_sequence_global,
    _scheme_arrays,
    build_split,
)
from src.graph.splits import build_labeled_split  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)

_COVERAGE_LABELS = ("neither_encoded", "exactly_one_encoded", "both_encoded")


def coverage_class(has_seq: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Per-pair coverage class in {0, 1, 2} = number of encoded endpoints.

    This is the ONLY signal the probe sees -- no degree, no RNA type, no
    RNA-FM embedding content, nothing correlated with them.
    """
    su = has_seq[u].astype(bool)
    sv = has_seq[v].astype(bool)
    return su.astype(np.int64) + sv.astype(np.int64)


def coverage_contingency(cls: np.ndarray, y: np.ndarray) -> Dict[str, Dict[str, float]]:
    """Fraction of positives / negatives falling in each coverage class."""
    out: Dict[str, Dict[str, float]] = {}
    for label, is_pos in (("positives", True), ("matched_negatives", False)):
        mask = y.astype(bool) if is_pos else ~y.astype(bool)
        n = int(mask.sum())
        row: Dict[str, float] = {"n": n}
        for k, name in enumerate(_COVERAGE_LABELS):
            row[name] = round(float((cls[mask] == k).sum()) / n, 4) if n else None
        out[label] = row
    return out


def matching_quality(
    y: np.ndarray, degree_sum: np.ndarray, type_indicator: np.ndarray
) -> Dict[str, object]:
    """Degree-sum and type-indicator AUROC as a matching-quality check.

    These should land near 0.50 under ``degree_and_type_matched`` (as already
    established by ``check_shortcuts.py``); if they don't here too, the
    matching used for this specific probe run is broken and the coverage
    number below is not trustworthy regardless of its value.
    """
    two_classes = len(set(y.tolist())) > 1
    return {
        "degree_sum_auroc": round(float(roc_auc_score(y, degree_sum)), 4) if two_classes else None,
        "type_indicator_auroc": round(float(roc_auc_score(y, type_indicator)), 4) if two_classes else None,
        "pos_mean_degree_sum": round(float(degree_sum[y.astype(bool)].mean()), 3) if y.any() else None,
        "neg_mean_degree_sum": round(float(degree_sum[~y.astype(bool)].mean()), 3) if (~y.astype(bool)).any() else None,
        "pos_type_match_frac": round(float(type_indicator[y.astype(bool)].mean()), 4) if y.any() else None,
        "neg_type_match_frac": round(float(type_indicator[~y.astype(bool)].mean()), 4) if (~y.astype(bool)).any() else None,
    }


def _has_sequence_provenance_vs_zero_heuristic(bundle: Bundle) -> Tuple[np.ndarray, int]:
    """Genuine ``has_sequence`` provenance flag (global index), plus a mismatch
    count against the naive "row is all-zero" heuristic -- confirms we are
    using real provenance, not a proxy that could disagree with it.
    """
    has_seq_global = _has_sequence_global(bundle)
    zero_heuristic = np.ones(bundle.n, dtype=np.float32)
    for g in bundle.rna_nodes:
        fr = bundle.feat_row[g]
        if 0 <= fr < bundle.rna_features.shape[0]:
            zero_heuristic[g] = 0.0 if not np.any(bundle.rna_features[fr]) else 1.0
    mismatch = int((has_seq_global[bundle.rna_nodes] != zero_heuristic[bundle.rna_nodes]).sum())
    return has_seq_global, mismatch


def _probe_one(
    bundle: Bundle,
    lp: dict,
    split_name: str,
    scheme: str,
    seed: int,
    has_seq_global: np.ndarray,
) -> dict:
    lp = dict(lp)
    lp["split"] = split_name
    split, _setting = build_split(bundle, "rna_rna", lp, seed)
    train_deg = _degrees(list(split.train), bundle.n)  # train-only statistics
    node_type, degrees = _scheme_arrays(scheme, bundle, train_deg)
    src_pool = bundle.rna_nodes
    dst_pool = bundle.rna_nodes
    rng = np.random.default_rng(seed + 999)
    u, v, _rel, y = build_labeled_split(
        list(split.test), bundle.n, split.all_pos, int(lp.get("neg_ratio", 1)), 0.0,
        None, rng, src_nodes=src_pool, dst_nodes=dst_pool,
        match_type=node_type, match_degrees=degrees, matched=(scheme != "uniform"),
        degree_bin_strategy=lp.get("degree_bin_strategy", "log"),
        degree_bin_quantiles=int(lp.get("degree_bin_quantiles", 20)),
    )
    cls = coverage_class(has_seq_global, u, v)
    two_classes = len(set(y.tolist())) > 1
    coverage_auroc = float(roc_auc_score(y, cls)) if two_classes else float("nan")

    degree_sum = (train_deg[u] + train_deg[v]).astype(np.float64)
    type_indicator = (bundle.subtype_id[u] == bundle.subtype_id[v]).astype(np.float64)

    return {
        "split": split_name,
        "scheme": scheme,
        "seed": seed,
        "n_pairs": int(len(y)),
        "n_pos": int(y.sum()),
        "n_neg": int((1 - y).sum()),
        "coverage_only_auroc": round(coverage_auroc, 4),
        "coverage_contingency": coverage_contingency(cls, y),
        "matching_quality": matching_quality(y, degree_sum, type_indicator),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    parser.add_argument("--splits", nargs="+", default=["random", "family_disjoint", "cold_rna"],
                        choices=["random", "family_disjoint", "cold_rna"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2, 3, 4])
    parser.add_argument("--gate-threshold", type=float, default=0.53)
    args = parser.parse_args()

    cfg = load_config(args.config)
    lp = dict(cfg["linkpred"])
    run_dir = REPO_ROOT / cfg["paths"]["results_dir"] / "runs" / cfg.get("run_name", "rna_rna_kg")
    run_dir.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run_dir / "coverage_shortcut.log")
    base_seed = int(cfg.get("seed", 0))
    set_seed(base_seed)

    integ_dir = REPO_ROOT / cfg["features"]["out_dir"] / "integrated"
    bundle = Bundle(integ_dir)
    has_seq_global, mismatch = _has_sequence_provenance_vs_zero_heuristic(bundle)
    n_rna = int(len(bundle.rna_nodes))
    n_encoded = int(has_seq_global[bundle.rna_nodes].sum())
    LOG.info(
        "coverage provenance: %d/%d RNA nodes encoded (%.1f%%); "
        "provenance-vs-zero-heuristic mismatch=%d rows (0 = using genuine "
        "provenance, confirmed distinct from a zero-vector heuristic check)",
        n_encoded, n_rna, 100.0 * n_encoded / max(n_rna, 1), mismatch,
    )

    results: List[dict] = []
    for split_name in args.splits:
        for seed in args.seeds:
            set_seed(seed)
            gate_row = _probe_one(bundle, lp, split_name, "degree_and_type_matched", seed, has_seq_global)
            contrast_row = _probe_one(bundle, lp, split_name, "uniform", seed, has_seq_global)
            results.append({"gate": gate_row, "uniform_contrast": contrast_row})
            LOG.info(
                "split=%s seed=%d gate(degree_and_type_matched) coverage_auroc=%.4f "
                "matching(degree_auroc=%.4f, type_auroc=%.4f) | "
                "uniform_contrast coverage_auroc=%.4f",
                split_name, seed,
                gate_row["coverage_only_auroc"],
                gate_row["matching_quality"]["degree_sum_auroc"],
                gate_row["matching_quality"]["type_indicator_auroc"],
                contrast_row["coverage_only_auroc"],
            )

    summary: Dict[str, dict] = {}
    for split_name in args.splits:
        gate_aurocs = [
            r["gate"]["coverage_only_auroc"] for r in results if r["gate"]["split"] == split_name
        ]
        uniform_aurocs = [
            r["uniform_contrast"]["coverage_only_auroc"]
            for r in results
            if r["uniform_contrast"]["split"] == split_name
        ]
        mean_gate = float(np.mean(gate_aurocs))
        std_gate = float(np.std(gate_aurocs)) if len(gate_aurocs) > 1 else 0.0
        low, high = mean_gate - std_gate, mean_gate + std_gate
        if high <= args.gate_threshold:
            verdict = "FAIL"
        elif low > args.gate_threshold and mean_gate - args.gate_threshold > 0.02:
            verdict = "PASS"
        else:
            verdict = "INCONCLUSIVE"
        summary[split_name] = {
            "n_seeds": len(gate_aurocs),
            "gate_scheme": "degree_and_type_matched",
            "coverage_auroc_mean": round(mean_gate, 4),
            "coverage_auroc_std": round(std_gate, 4),
            "coverage_auroc_per_seed": [round(a, 4) for a in gate_aurocs],
            "uniform_contrast_auroc_mean": round(float(np.mean(uniform_aurocs)), 4),
            "uniform_contrast_auroc_per_seed": [round(a, 4) for a in uniform_aurocs],
            "gate_threshold": args.gate_threshold,
            "verdict": verdict,
        }

    payload = {
        "n_rna_nodes": n_rna,
        "n_rna_encoded": n_encoded,
        "provenance_vs_zero_heuristic_mismatch": mismatch,
        "note_roc_auc_ties": (
            "coverage_only_auroc is computed on a 3-valued score (0/1/2 "
            "encoded endpoints), so heavy ties are expected; "
            "sklearn.metrics.roc_auc_score averages ranks across tied scores, "
            "which is the standard (and only sane) way to score a "
            "low-cardinality signal -- do not read this AUROC as if it came "
            "from a continuous classifier."
        ),
        "per_split_summary": summary,
        "raw_runs": results,
    }
    out_path = run_dir / "coverage_shortcut.json"
    out_path.write_text(json.dumps(payload, indent=2), "utf-8")

    print("\n==== Coverage shortcut gate (Phase 2) ====")
    for split_name, s in summary.items():
        print(
            f"split={split_name:16s} n_seeds={s['n_seeds']} "
            f"coverage_auroc={s['coverage_auroc_mean']:.4f} +/- {s['coverage_auroc_std']:.4f} "
            f"(per-seed: {s['coverage_auroc_per_seed']}) "
            f"uniform_contrast={s['uniform_contrast_auroc_mean']:.4f} "
            f"verdict={s['verdict']}"
        )
    print(f"\nartifact -> {out_path}")


if __name__ == "__main__":
    main()
