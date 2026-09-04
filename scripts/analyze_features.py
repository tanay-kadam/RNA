"""Real downstream analysis of the featurized RNA-RNA graph.

All analyses use ONLY nodes with a real sequence-derived RNA-FM embedding
(``source != fallback``) so no synthetic/fallback vectors contaminate results:

  1. RNA-type structure in embedding space (PCA scatter + silhouette).
  2. Do interacting RNAs have more similar embeddings than random pairs?
     (cosine-similarity distributions + ROC-AUC of similarity ranking edges).
  3. kNN RNA-type purity vs the random baseline.

Writes results/runs/<run>/analysis_summary.json and figures/*.png.

Usage:
    python scripts/analyze_features.py
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import roc_auc_score, silhouette_score  # noqa: E402
from sklearn.neighbors import NearestNeighbors  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _load_node_index(path: Path) -> Tuple[List[str], List[str], np.ndarray]:
    node_ids: List[str] = []
    rna_types: List[str] = []
    real: List[bool] = []
    with open(path, "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            p = line.rstrip("\n").split("\t")
            node_ids.append(p[1])
            rna_types.append(p[2])
            real.append(p[3] == "1")
    return node_ids, rna_types, np.array(real, dtype=bool)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml")
    )
    parser.add_argument("--knn", type=int, default=10)
    parser.add_argument("--max-pairs", type=int, default=60000)
    args = parser.parse_args()

    cfg = load_config(args.config)
    run_name = cfg.get("run_name", "rna_rna_kg")
    run_dir = REPO_ROOT / cfg["paths"]["results_dir"] / "runs" / run_name
    fig_dir = run_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run_dir / "analyze_features.log")
    seed = int(cfg.get("seed", 0))
    set_seed(seed)
    rng = np.random.default_rng(seed)

    feat_dir = REPO_ROOT / cfg["features"]["out_dir"]
    features = np.load(feat_dir / "node_features.npy").astype(np.float32)
    node_ids, rna_types, real_mask = _load_node_index(feat_dir / "node_index.tsv")
    id_to_idx = {nid: i for i, nid in enumerate(node_ids)}

    real_idx = np.where(real_mask)[0]
    LOG.info("real-embedding nodes: %d / %d", len(real_idx), len(node_ids))

    X = features[real_idx]
    Xn = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
    types_real = np.array([rna_types[i] for i in real_idx])
    pos_in_real = {orig: k for k, orig in enumerate(real_idx)}

    # ---- 1. RNA-type structure (PCA + silhouette) ----
    # PCA in L2-normalized (cosine) space so raw sequence-length magnitude does
    # not dominate PC1; this better reflects the metric used downstream.
    pca = PCA(n_components=2, random_state=seed)
    coords = pca.fit_transform(Xn)
    type_counts = Counter(types_real.tolist())
    keep_types = [t for t, c in type_counts.items() if c >= 20]
    sil = None
    if len(keep_types) >= 2:
        mask = np.isin(types_real, keep_types)
        if mask.sum() > len(keep_types):
            sil = float(silhouette_score(Xn[mask], types_real[mask], metric="cosine",
                                         sample_size=min(5000, int(mask.sum())),
                                         random_state=seed))

    plt.figure(figsize=(8, 6))
    palette = plt.cm.tab10(np.linspace(0, 1, max(len(keep_types), 1)))
    for color, t in zip(palette, sorted(keep_types, key=lambda x: -type_counts[x])):
        m = types_real == t
        plt.scatter(coords[m, 0], coords[m, 1], s=6, alpha=0.5, color=color,
                    label=f"{t} (n={type_counts[t]})")
    plt.title("RNA-FM node embeddings (PCA) by RNA type — real sequences only")
    plt.xlabel("PC1")
    plt.ylabel("PC2")
    plt.legend(markerscale=2, fontsize=8, loc="best")
    plt.tight_layout()
    plt.savefig(fig_dir / "embedding_pca_by_type.png", dpi=150)
    plt.close()

    # ---- 2. Interacting vs random pair similarity ----
    pos_sims: List[float] = []
    edges_path = feat_dir / "edges_relation.tsv"
    per_relation: Dict[str, List[float]] = {}
    with open(edges_path, "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            a, b, rel = line.rstrip("\n").split("\t")
            ia, ib = id_to_idx.get(a, -1), id_to_idx.get(b, -1)
            if ia < 0 or ib < 0 or not real_mask[ia] or not real_mask[ib]:
                continue
            s = float(np.dot(Xn[pos_in_real[ia]], Xn[pos_in_real[ib]]))
            pos_sims.append(s)
            per_relation.setdefault(rel, []).append(s)

    pos_sims_arr = np.array(pos_sims, dtype=np.float32)
    n_pairs = min(len(pos_sims_arr), args.max_pairs)
    # random pairs of distinct real nodes
    ri = rng.integers(0, len(real_idx), size=n_pairs * 2)
    a_idx, b_idx = ri[:n_pairs], ri[n_pairs:]
    neq = a_idx != b_idx
    a_idx, b_idx = a_idx[neq], b_idx[neq]
    rand_sims = np.sum(Xn[a_idx] * Xn[b_idx], axis=1).astype(np.float32)

    pos_sample = pos_sims_arr if len(pos_sims_arr) <= n_pairs else rng.choice(
        pos_sims_arr, size=n_pairs, replace=False)
    y = np.concatenate([np.ones(len(pos_sample)), np.zeros(len(rand_sims))])
    scores = np.concatenate([pos_sample, rand_sims])
    auroc = float(roc_auc_score(y, scores)) if len(pos_sample) and len(rand_sims) else None

    plt.figure(figsize=(8, 6))
    bins = np.linspace(-1, 1, 60)
    plt.hist(rand_sims, bins=bins, alpha=0.6, density=True, label="random real pairs")
    plt.hist(pos_sample, bins=bins, alpha=0.6, density=True, label="interacting pairs")
    plt.axvline(float(rand_sims.mean()), color="C0", linestyle="--")
    plt.axvline(float(pos_sample.mean()), color="C1", linestyle="--")
    plt.title(f"Embedding cosine similarity: interacting vs random (AUROC={auroc:.3f})")
    plt.xlabel("cosine similarity")
    plt.ylabel("density")
    plt.legend()
    plt.tight_layout()
    plt.savefig(fig_dir / "interacting_vs_random_similarity.png", dpi=150)
    plt.close()

    # ---- 3. kNN RNA-type purity ----
    k = min(args.knn, len(real_idx) - 1)
    nn = NearestNeighbors(n_neighbors=k + 1, metric="cosine").fit(Xn)
    _, nbrs = nn.kneighbors(Xn)
    nbrs = nbrs[:, 1:]  # drop self
    same = np.mean([
        np.mean(types_real[nbrs[i]] == types_real[i]) for i in range(len(real_idx))
    ])
    probs = np.array([c / len(types_real) for c in type_counts.values()])
    random_baseline = float(np.sum(probs ** 2))

    # relation-level mean similarity
    rel_means = {
        rel: {"n": len(v), "mean_cosine": round(float(np.mean(v)), 4)}
        for rel, v in sorted(per_relation.items(), key=lambda kv: -len(kv[1]))
    }

    coverage = {}
    cov_path = feat_dir / "feature_coverage.json"
    if cov_path.exists():
        coverage = json.loads(cov_path.read_text("utf-8"))

    summary = {
        "run_name": run_name,
        "real_nodes": int(len(real_idx)),
        "total_nodes": int(len(node_ids)),
        "real_fraction": round(len(real_idx) / max(len(node_ids), 1), 4),
        "coverage": coverage,
        "embedding_structure": {
            "pca_explained_variance_ratio": [round(float(v), 4)
                                             for v in pca.explained_variance_ratio_],
            "silhouette_cosine_by_type": (round(sil, 4) if sil is not None else None),
            "types_used": keep_types,
        },
        "interaction_signal": {
            "n_interacting_pairs_real": int(len(pos_sims_arr)),
            "mean_cosine_interacting": round(float(pos_sims_arr.mean()), 4)
            if len(pos_sims_arr) else None,
            "mean_cosine_random": round(float(rand_sims.mean()), 4),
            "auroc_similarity_ranks_edges": round(auroc, 4) if auroc else None,
            "per_relation_mean_cosine": rel_means,
        },
        "knn_type_purity": {
            "k": k,
            "observed_same_type_fraction": round(float(same), 4),
            "random_baseline": round(random_baseline, 4),
        },
        "figures": [
            "figures/embedding_pca_by_type.png",
            "figures/interacting_vs_random_similarity.png",
        ],
    }
    (run_dir / "analysis_summary.json").write_text(json.dumps(summary, indent=2), "utf-8")

    print("\n==== Real feature analysis ====")
    print(f"real-embedding nodes: {len(real_idx)}/{len(node_ids)} "
          f"({summary['real_fraction']*100:.1f}%)")
    print(f"RNA-type silhouette (cosine): {summary['embedding_structure']['silhouette_cosine_by_type']}")
    print(f"interacting pairs (both real): {len(pos_sims_arr)}")
    print(f"mean cosine  interacting={summary['interaction_signal']['mean_cosine_interacting']}  "
          f"random={summary['interaction_signal']['mean_cosine_random']}")
    print(f"AUROC (similarity ranks true edges): "
          f"{summary['interaction_signal']['auroc_similarity_ranks_edges']}")
    print(f"kNN(k={k}) same-type purity={summary['knn_type_purity']['observed_same_type_fraction']} "
          f"(random baseline {summary['knn_type_purity']['random_baseline']})")
    print(f"figures -> {fig_dir}")
    print(f"summary -> {run_dir / 'analysis_summary.json'}")


if __name__ == "__main__":
    main()
