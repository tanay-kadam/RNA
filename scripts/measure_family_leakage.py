"""Measure miRNA seed-family leakage under the existing ``random`` edge split.

For each seed, rebuilds exactly the same random split used by
``scripts/train_kg.py`` (same ``split_edges`` call) and reports:

  1. how many test edges have >=1 endpoint whose seed-family (see
     ``src.graph.mirna_families``) also has a *different* member touched by a
     train edge (the operational definition of "this test edge could be
     solved by recognizing a near-duplicate seen in train");
  2. the RNA-FM embedding cosine-similarity distribution for within-family vs
     across-family miRNA node pairs (real-sequence nodes only);
  3. the target-set Jaccard overlap distribution for within-family vs
     across-family miRNA node pairs (neighbors in the full graph).

Writes ``results/runs/rna_rna_kg/family_leakage_measurement.json``.

Usage:
    python scripts/measure_family_leakage.py --seeds 0 1 2 3 4
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

# Bundle/train_kg live in scripts/, not a package -- import via path insertion.
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from train_kg import Bundle  # noqa: E402

from src.graph.splits import split_edges  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _load_family_map(bundle: Bundle, path: Path) -> Dict[int, str]:
    raw: Dict[str, str] = json.loads(path.read_text("utf-8"))["node_family"]
    by_family: Dict[str, List[str]] = {}
    for node_id, fam in raw.items():
        by_family.setdefault(fam, []).append(node_id)
    out: Dict[int, str] = {}
    for fam, members in by_family.items():
        if len(members) < 2:
            continue
        for node_id in members:
            idx = bundle.id_to_idx.get(node_id)
            if idx is not None:
                out[idx] = fam
    return out


def _rna_feature_matrix(bundle: Bundle) -> np.ndarray:
    """Full (n_nodes, dim) RNA-FM matrix aligned to global node indices."""
    dim = bundle.rna_features.shape[1]
    mat = np.zeros((bundle.n, dim), dtype=np.float32)
    for g in bundle.rna_nodes:
        fr = bundle.feat_row[g]
        if 0 <= fr < bundle.rna_features.shape[0]:
            mat[g] = bundle.rna_features[fr]
    return mat


def _has_real_sequence_global(bundle: Bundle) -> np.ndarray:
    out = np.zeros(bundle.n, dtype=bool)
    for g in bundle.rna_nodes:
        fr = bundle.feat_row[g]
        if 0 <= fr < bundle.rna_has_sequence.shape[0]:
            out[g] = bool(bundle.rna_has_sequence[fr])
    return out


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9:
        return float("nan")
    return float(np.dot(a, b) / (na * nb))


def _percentiles(vals: List[float]) -> Dict[str, float]:
    arr = np.array([v for v in vals if not np.isnan(v)], dtype=np.float64)
    if arr.size == 0:
        return {"n": 0, "mean": None, "std": None, "p10": None, "p50": None, "p90": None}
    return {
        "n": int(arr.size),
        "mean": float(arr.mean()),
        "std": float(arr.std()),
        "p10": float(np.percentile(arr, 10)),
        "p50": float(np.percentile(arr, 50)),
        "p90": float(np.percentile(arr, 90)),
    }


def measure_split_leakage(pos, node_family: Dict[int, str], train_frac: float, val_frac: float, seed: int) -> dict:
    split = split_edges(pos, train_frac=train_frac, val_frac=val_frac, seed=seed)
    train_nodes: Set[int] = set()
    for u, v, _ in split.train:
        train_nodes.add(u)
        train_nodes.add(v)

    family_members_in_train: Dict[str, Set[int]] = {}
    for n in train_nodes:
        fam = node_family.get(n)
        if fam is not None:
            family_members_in_train.setdefault(fam, set()).add(n)

    n_leak = 0
    n_test_touches_family = 0
    for u, v, _ in split.test:
        touches_family = False
        leaked = False
        for n in (u, v):
            fam = node_family.get(n)
            if fam is None:
                continue
            touches_family = True
            train_members = family_members_in_train.get(fam, set())
            if train_members - {n}:
                leaked = True
        if touches_family:
            n_test_touches_family += 1
        if leaked:
            n_leak += 1

    return {
        "seed": seed,
        "n_train": len(split.train),
        "n_val": len(split.val),
        "n_test": len(split.test),
        "n_test_touching_family_mapped_node": n_test_touches_family,
        "n_test_edges_family_leaked": n_leak,
        "frac_test_edges_family_leaked": n_leak / len(split.test) if split.test else None,
        "frac_of_family_touching_test_edges_leaked": (
            n_leak / n_test_touches_family if n_test_touches_family else None
        ),
    }


def measure_embedding_and_jaccard(
    bundle: Bundle, node_family: Dict[int, str], rng: np.random.Generator, max_pairs: int = 20000
) -> dict:
    feat = _rna_feature_matrix(bundle)
    has_seq = _has_real_sequence_global(bundle)

    neighbors: Dict[int, Set[int]] = {}
    for u, v, _, kind in bundle.edges:
        if kind != "rna_rna":
            continue
        neighbors.setdefault(u, set()).add(v)
        neighbors.setdefault(v, set()).add(u)

    fam_members: Dict[str, List[int]] = {}
    for n, fam in node_family.items():
        if has_seq[n]:
            fam_members.setdefault(fam, []).append(n)
    multi_fam = {f: m for f, m in fam_members.items() if len(m) > 1}
    all_mapped = [n for n in node_family if has_seq[n]]

    within_cos: List[float] = []
    within_jac: List[float] = []
    for members in multi_fam.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                within_cos.append(_cosine(feat[a], feat[b]))
                na, nb = neighbors.get(a, set()), neighbors.get(b, set())
                union = na | nb
                within_jac.append(len(na & nb) / len(union) if union else float("nan"))

    n_pairs = min(max_pairs, len(within_cos) * 5) if within_cos else max_pairs
    across_cos: List[float] = []
    across_jac: List[float] = []
    if len(all_mapped) > 1:
        attempts = 0
        while len(across_cos) < n_pairs and attempts < n_pairs * 20:
            attempts += 1
            a, b = rng.choice(all_mapped, size=2, replace=False)
            if node_family.get(int(a)) == node_family.get(int(b)):
                continue
            across_cos.append(_cosine(feat[a], feat[b]))
            na, nb = neighbors.get(int(a), set()), neighbors.get(int(b), set())
            union = na | nb
            across_jac.append(len(na & nb) / len(union) if union else float("nan"))

    return {
        "n_multi_member_families_with_sequence": len(multi_fam),
        "n_within_family_pairs": len(within_cos),
        "n_across_family_pairs_sampled": len(across_cos),
        "cosine_within_family": _percentiles(within_cos),
        "cosine_across_family": _percentiles(across_cos),
        "target_jaccard_within_family": _percentiles(within_jac),
        "target_jaccard_across_family": _percentiles(across_jac),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    parser.add_argument("--family-map", default=None)
    args = parser.parse_args()

    cfg = load_config(args.config)
    setup_logging("INFO")
    set_seed(0)

    run_name = cfg.get("run_name", "rna_rna_kg")
    integ_dir = REPO_ROOT / cfg["features"]["out_dir"] / "integrated"
    bundle = Bundle(integ_dir)

    family_map_path = Path(args.family_map) if args.family_map else (
        REPO_ROOT / "results" / "runs" / run_name / "mirna_families.json"
    )
    node_family = _load_family_map(bundle, family_map_path)
    LOG.info("family-mapped nodes (multi-member families only): %d", len(node_family))

    lp = cfg.get("linkpred", {})
    train_frac = float(lp.get("train_frac", 0.85))
    val_frac = float(lp.get("val_frac", 0.05))
    pos = [(u, v, r) for (u, v, r, k) in bundle.edges if k == "rna_rna"]

    per_seed = [
        measure_split_leakage(pos, node_family, train_frac, val_frac, seed) for seed in args.seeds
    ]

    rng = np.random.default_rng(0)
    embedding_stats = measure_embedding_and_jaccard(bundle, node_family, rng)

    out = {
        "n_mirna_family_mapped_nodes": len(node_family),
        "n_multi_member_families": len(set(node_family.values())),
        "per_seed_split_leakage": per_seed,
        "mean_frac_test_edges_family_leaked": float(np.mean(
            [s["frac_test_edges_family_leaked"] for s in per_seed if s["frac_test_edges_family_leaked"] is not None]
        )),
        "embedding_and_target_overlap": embedding_stats,
    }

    out_dir = REPO_ROOT / "results" / "runs" / run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "family_leakage_measurement.json"
    out_path.write_text(json.dumps(out, indent=2), "utf-8")

    print("\n==== miRNA family leakage measurement (random split) ====")
    for s in per_seed:
        print(f"  seed {s['seed']}: test={s['n_test']} "
              f"family-leaked={s['n_test_edges_family_leaked']} "
              f"({s['frac_test_edges_family_leaked']*100:.2f}%)")
    print(f"mean leaked fraction across seeds: {out['mean_frac_test_edges_family_leaked']*100:.2f}%")
    cw, ca = embedding_stats["cosine_within_family"], embedding_stats["cosine_across_family"]
    print(f"cosine within-family: mean={cw['mean']:.3f} (n={cw['n']})  "
          f"across-family: mean={ca['mean']:.3f} (n={ca['n']})")
    jw, ja = embedding_stats["target_jaccard_within_family"], embedding_stats["target_jaccard_across_family"]
    print(f"target Jaccard within-family: mean={jw['mean']} (n={jw['n']})  "
          f"across-family: mean={ja['mean']} (n={ja['n']})")
    print(f"saved -> {out_path}")


if __name__ == "__main__":
    main()
