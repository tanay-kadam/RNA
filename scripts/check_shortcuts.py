"""Shortcut sanity check for the matched negative-sampling schemes.

Verifies that under the ``degree_and_type_matched`` regime, two cheap
non-relational signals -- summed endpoint degree, and a same/cross RNA-type
indicator -- carry no residual discriminative power between positive edges
and sampled negatives. A high AUROC here means the negative sampler leaks a
shortcut that any model (including a trivial one) could exploit instead of
learning the interaction itself; re-run after any change to
``src/graph/splits.py`` or ``linkpred.degree_bin_*`` in the config.

Usage:
    python scripts/check_shortcuts.py
    python scripts/check_shortcuts.py --scheme uniform
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Tuple

import numpy as np
from sklearn.metrics import roc_auc_score

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.train_kg import Bundle, _degrees, _scheme_arrays, build_split  # noqa: E402
from src.graph.splits import build_labeled_split  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _shortcut_pairs(
    bundle: Bundle, lp: dict, scheme: str, seed: int
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    target_kind = str(lp.get("target", "rna_rna"))
    split, _setting = build_split(bundle, target_kind, lp, seed)
    train_deg = _degrees(list(split.train), bundle.n)
    node_type, degrees = _scheme_arrays(scheme, bundle, train_deg)
    src_pool = bundle.rna_nodes
    dst_pool = bundle.rna_nodes if target_kind == "rna_rna" else bundle.disease_nodes
    rng = np.random.default_rng(seed + 999)
    u, v, _rel, y = build_labeled_split(
        list(split.test), bundle.n, split.all_pos, int(lp.get("neg_ratio", 1)), 0.0,
        None, rng, src_nodes=src_pool, dst_nodes=dst_pool,
        match_type=node_type, match_degrees=degrees, matched=(scheme != "uniform"),
        degree_bin_strategy=lp.get("degree_bin_strategy", "log"),
        degree_bin_quantiles=int(lp.get("degree_bin_quantiles", 20)),
    )
    return u, v, y, train_deg, bundle.subtype_id


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    parser.add_argument("--scheme", default="degree_and_type_matched",
                        choices=["uniform", "degree_matched", "type_matched", "degree_and_type_matched"])
    parser.add_argument("--split", default=None, choices=["random", "cold_rna"])
    args = parser.parse_args()

    cfg = load_config(args.config)
    lp = dict(cfg["linkpred"])
    if args.split:
        lp["split"] = args.split
    run_dir = REPO_ROOT / cfg["paths"]["results_dir"] / "runs" / cfg.get("run_name", "rna_rna_kg")
    run_dir.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run_dir / "check_shortcuts.log")
    seed = int(cfg.get("seed", 0))
    set_seed(seed)

    integ_dir = REPO_ROOT / cfg["features"]["out_dir"] / "integrated"
    bundle = Bundle(integ_dir)

    u, v, y, train_deg, subtype_id = _shortcut_pairs(bundle, lp, args.scheme, seed)

    degree_sum = (train_deg[u] + train_deg[v]).astype(np.float64)
    type_indicator = (subtype_id[u] == subtype_id[v]).astype(np.float64)

    degree_auroc = roc_auc_score(y, degree_sum) if len(set(y.tolist())) > 1 else float("nan")
    type_auroc = roc_auc_score(y, type_indicator) if len(set(y.tolist())) > 1 else float("nan")

    LOG.info(
        "shortcut check split=%s scheme=%s n_pairs=%d degree_sum_auroc=%.4f "
        "type_indicator_auroc=%.4f (0.5 = no shortcut)",
        lp["split"], args.scheme, len(y), degree_auroc, type_auroc,
    )
    print("\n==== Shortcut check ====")
    print(f"split={lp['split']} scheme={args.scheme} n_pairs={len(y)}")
    print(f"degree-sum AUROC:      {degree_auroc:.4f}  (0.5 = no shortcut)")
    print(f"type-indicator AUROC:  {type_auroc:.4f}  (0.5 = no shortcut)")


if __name__ == "__main__":
    main()
