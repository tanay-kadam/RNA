"""Train and evaluate link prediction on the featurized ncRNA knowledge graph.

Primary target is **RNA-RNA** link prediction on the integrated bundle
(RNA-FM node features, BioBERT/BiomedBERT relation embeddings, typed edges).
Disease nodes / ``rna_disease`` targets are optional and only valid when the
graph was built with ``graph.include_disease: true``.

Trains a heterogeneous GNN (R-GCN / GraphSAGE / HGT) with a relation-aware
decoder against classical and feature baselines.  RNA-only splits: ``random``,
``cold_rna``.  Disease cold-start splits require disease nodes in the bundle.

Usage:
    python scripts/train_kg.py
    python scripts/train_kg.py --model hgt --split cold_rna
    python scripts/train_kg.py --ablation noRNAFM --run-name ablation_noRNAFM
    python scripts/train_kg.py --no-baselines   # skip slow Adamic-Adar etc.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.graph.splits import (  # noqa: E402
    build_labeled_split,
    cold_start_split,
    select_cold_nodes,
    split_edges,
)
from src.models import HeteroLinkPredictor  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)

_TYPE_ID = {"rna": 0, "disease": 1}


# ---------------------------------------------------------------------------
# bundle loading
# ---------------------------------------------------------------------------

_BUNDLE_REQUIRED = (
    "nodes.tsv",
    "edges.tsv",
    "rna_features.npy",
    "relation_embeddings.npy",
)


def _require_bundle(integ_dir: Path) -> None:
    if not integ_dir.is_dir():
        raise SystemExit(
            f"integrated bundle not found at {integ_dir}.\n"
            "Run featurization first:\n"
            "  python scripts/extract_node_features.py\n"
            "  python scripts/build_relation_embeddings.py\n"
            "  python scripts/featurize_graph.py\n"
            "Or: python scripts/run_pipeline.py --to featurize_graph"
        )
    missing = [name for name in _BUNDLE_REQUIRED if not (integ_dir / name).exists()]
    if missing:
        raise SystemExit(
            f"integrated bundle at {integ_dir} is incomplete; missing: {missing}.\n"
            "Re-run scripts/featurize_graph.py after extract_node_features.py and "
            "build_relation_embeddings.py."
        )


class Bundle:
    def __init__(self, integ_dir: Path) -> None:
        _require_bundle(integ_dir)
        node_ids: List[str] = []
        node_kind: List[str] = []
        feat_row: List[int] = []
        with open(integ_dir / "nodes.tsv", "r", encoding="utf-8") as f:
            next(f)
            for line in f:
                p = line.rstrip("\n").split("\t")
                node_ids.append(p[0])
                node_kind.append(p[2])
                feat_row.append(int(p[4]))
        self.node_ids = node_ids
        self.node_kind = node_kind
        self.feat_row = feat_row
        self.id_to_idx = {nid: i for i, nid in enumerate(node_ids)}
        self.n = len(node_ids)

        self.rna_features = np.load(integ_dir / "rna_features.npy").astype(np.float32)
        dis_path = integ_dir / "disease_features.npy"
        self.disease_features = (
            np.load(dis_path).astype(np.float32) if dis_path.exists() else None
        )
        self.rel_emb = np.load(integ_dir / "relation_embeddings.npy").astype(np.float32)

        self.edges: List[Tuple[int, int, int, str]] = []  # (u, v, rel, edge_kind)
        with open(integ_dir / "edges.tsv", "r", encoding="utf-8") as f:
            next(f)
            for line in f:
                p = line.rstrip("\n").split("\t")
                a, b = self.id_to_idx.get(p[0]), self.id_to_idx.get(p[1])
                if a is None or b is None:
                    continue
                rel = int(p[4]) if p[4] not in ("", "-1") else 0
                self.edges.append((a, b, max(rel, 0), p[2]))

        self.node_type = np.array(
            [_TYPE_ID.get("disease" if k == "disease" else "rna", 0) for k in node_kind],
            dtype=np.int64,
        )
        self.rna_nodes = np.array(
            [i for i, k in enumerate(node_kind) if k != "disease"], dtype=np.int64
        )
        self.disease_nodes = np.array(
            [i for i, k in enumerate(node_kind) if k == "disease"], dtype=np.int64
        )

    @property
    def has_disease(self) -> bool:
        return self.disease_features is not None and len(self.disease_nodes) > 0


# ---------------------------------------------------------------------------
# feature preparation (+ ablations)
# ---------------------------------------------------------------------------

def _typed_matrix(bundle: Bundle, nodes: np.ndarray, base: np.ndarray, dim: int) -> np.ndarray:
    mat = np.zeros((len(nodes), dim), dtype=np.float32)
    for i, g in enumerate(nodes):
        fr = bundle.feat_row[g]
        if 0 <= fr < base.shape[0]:
            mat[i] = base[fr]
    return mat


def prepare_features(
    bundle: Bundle, ablation: str, seed: int, device: torch.device
) -> Tuple[Dict[str, torch.Tensor], Dict[str, torch.Tensor], torch.Tensor, Dict[str, int]]:
    rng = np.random.default_rng(seed)
    rna_dim = bundle.rna_features.shape[1]
    x_rna = _typed_matrix(bundle, bundle.rna_nodes, bundle.rna_features, rna_dim)
    if ablation == "noRNAFM":  # replace RNA-FM with fixed random features
        x_rna = rng.standard_normal(x_rna.shape).astype(np.float32) * 0.1

    x_by_type = {"rna": torch.tensor(x_rna, device=device)}
    type_index = {"rna": torch.tensor(bundle.rna_nodes, device=device)}
    type_dims = {"rna": rna_dim}

    if bundle.has_disease:
        dis_dim = bundle.disease_features.shape[1]
        x_dis = _typed_matrix(bundle, bundle.disease_nodes, bundle.disease_features, dis_dim)
        if ablation == "noDiseaseFeat":
            x_dis = rng.standard_normal(x_dis.shape).astype(np.float32) * 0.1
        x_by_type["disease"] = torch.tensor(x_dis, device=device)
        type_index["disease"] = torch.tensor(bundle.disease_nodes, device=device)
        type_dims["disease"] = dis_dim

    node_type = torch.tensor(bundle.node_type, device=device)
    return x_by_type, type_index, node_type, type_dims


def build_mp_tensors(
    mp_edges: List[Tuple[int, int, int]], device: torch.device
) -> Tuple[torch.Tensor, torch.Tensor]:
    """Symmetrized edge_index + edge_type for message passing."""
    if not mp_edges:
        return (torch.zeros((2, 0), dtype=torch.long, device=device),
                torch.zeros((0,), dtype=torch.long, device=device))
    u = [e[0] for e in mp_edges]
    v = [e[1] for e in mp_edges]
    r = [e[2] for e in mp_edges]
    src = torch.tensor(u + v, dtype=torch.long, device=device)
    dst = torch.tensor(v + u, dtype=torch.long, device=device)
    edge_index = torch.stack([src, dst], dim=0)
    edge_type = torch.tensor(r + r, dtype=torch.long, device=device)
    return edge_index, edge_type


# ---------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------

def _canonical(u: int, v: int) -> Tuple[int, int]:
    return (u, v) if u <= v else (v, u)


def binary_metrics(y_true: np.ndarray, scores: np.ndarray) -> Dict[str, Optional[float]]:
    if len(np.unique(y_true)) < 2:
        return {"auroc": None, "auprc": None, "f1": None}
    probs = 1.0 / (1.0 + np.exp(-scores))
    return {
        "auroc": float(roc_auc_score(y_true, scores)),
        "auprc": float(average_precision_score(y_true, scores)),
        "f1": float(f1_score(y_true, (probs >= 0.5).astype(int))),
    }


def ranking_metrics(
    pos_pairs: List[Tuple[int, int, int]],
    score_fn,
    tail_pool: np.ndarray,
    all_pos: Set[Tuple[int, int]],
    rng: np.random.Generator,
    n_neg: int = 100,
    max_pairs: int = 500,
) -> Dict[str, float]:
    """Rank each positive's true tail against ``n_neg`` corrupted tails."""
    if len(pos_pairs) > max_pairs:
        idx = rng.choice(len(pos_pairs), size=max_pairs, replace=False)
        pos_pairs = [pos_pairs[i] for i in idx]
    if len(tail_pool) == 0:
        return {"mrr": 0.0, "hits_at_10": 0.0}
    ranks: List[int] = []
    for u, v, r in pos_pairs:
        cands = [v]
        seen = {v}
        attempts = 0
        while len(cands) < n_neg + 1 and attempts < n_neg * 20:
            attempts += 1
            w = int(rng.choice(tail_pool))
            if w in seen or _canonical(u, w) in all_pos:
                continue
            seen.add(w)
            cands.append(w)
        us = np.full(len(cands), u, dtype=np.int64)
        vs = np.array(cands, dtype=np.int64)
        rs = np.full(len(cands), r, dtype=np.int64)
        scores = score_fn(us, vs, rs)
        order = np.argsort(-scores)
        rank = int(np.where(order == 0)[0][0]) + 1
        ranks.append(rank)
    ranks_arr = np.array(ranks)
    return {
        "mrr": float(np.mean(1.0 / ranks_arr)),
        "hits_at_10": float(np.mean(ranks_arr <= 10)),
    }


# ---------------------------------------------------------------------------
# GNN training
# ---------------------------------------------------------------------------

def train_gnn(
    bundle: Bundle,
    split,
    lp: dict,
    ablation: str,
    target_kind: str,
    seed: int,
    device: torch.device,
) -> Tuple[dict, List[float]]:
    set_seed(seed)
    rng = np.random.default_rng(seed)
    torch_rng = torch.Generator(device="cpu").manual_seed(seed)

    x_by_type, type_index, node_type, type_dims = prepare_features(
        bundle, ablation, seed, device
    )
    num_relations = bundle.rel_emb.shape[0]
    num_node_types = 2 if bundle.has_disease else 1
    rel_t = torch.tensor(bundle.rel_emb, device=device)

    # Message-passing graph: non-target structure edges + target TRAIN edges.
    structure = [(u, v, r) for (u, v, r, k) in bundle.edges if k != target_kind]
    mp_edges = structure + list(split.train)
    edge_index, edge_type = build_mp_tensors(mp_edges, device)

    use_graph = int(lp.get("num_layers", 2)) > 0 and ablation != "noGraph"
    model = HeteroLinkPredictor(
        type_dims=type_dims,
        hidden_dim=int(lp.get("hidden_dim", 256)),
        num_layers=int(lp.get("num_layers", 2)) if use_graph else 0,
        num_relations=num_relations,
        num_node_types=num_node_types,
        model=str(lp.get("model", "rgcn")),
        decoder=str(lp.get("decoder", "distmult")),
        rel_dim=bundle.rel_emb.shape[1],
        heads=int(lp.get("heads", 4)),
        dropout=float(lp.get("dropout", 0.2)),
    ).to(device)

    opt = torch.optim.Adam(model.parameters(), lr=float(lp.get("lr", 1e-3)),
                           weight_decay=float(lp.get("weight_decay", 0.0)))
    loss_fn = nn.BCEWithLogitsLoss()

    neg_ratio = int(lp.get("neg_ratio", 1))
    hard_frac = float(lp.get("hard_neg_frac", 0.5))
    epochs = int(lp.get("epochs", 20))
    max_pairs = int(lp.get("max_train_pairs", 200000))

    src_pool, dst_pool = _target_pools(bundle, target_kind)
    train_deg = _degrees(split.train, bundle.n)

    history: List[float] = []
    for epoch in range(epochs):
        model.train()
        tu, tv, tr, ty = build_labeled_split(
            list(split.train), bundle.n, split.all_pos, neg_ratio, hard_frac,
            train_deg, rng, src_nodes=src_pool, dst_nodes=dst_pool,
        )
        if len(ty) > max_pairs:
            sel = rng.choice(len(ty), size=max_pairs, replace=False)
            tu, tv, tr, ty = tu[sel], tv[sel], tr[sel], ty[sel]
        opt.zero_grad()
        z = model.encode(x_by_type, type_index, edge_index, edge_type, node_type, bundle.n)
        logits = model.score(
            z, torch.tensor(tu, device=device), torch.tensor(tv, device=device),
            torch.tensor(tr, device=device), rel_t,
        )
        loss = loss_fn(logits, torch.tensor(ty, device=device))
        loss.backward()
        opt.step()
        history.append(float(loss.item()))
        if (epoch + 1) % max(1, epochs // 5) == 0:
            LOG.info("epoch %d/%d loss=%.4f", epoch + 1, epochs, loss.item())

    # Evaluation.
    model.eval()
    with torch.no_grad():
        z = model.encode(x_by_type, type_index, edge_index, edge_type, node_type, bundle.n)
    z_np_device = z

    def score_fn(us, vs, rs):
        with torch.no_grad():
            s = model.score(
                z_np_device, torch.tensor(us, device=device),
                torch.tensor(vs, device=device), torch.tensor(rs, device=device), rel_t,
            )
        return s.detach().cpu().numpy()

    results = _evaluate(split, bundle, score_fn, rng, lp)
    return results, history


def _target_pools(bundle: Bundle, target_kind: str):
    if target_kind == "rna_disease":
        return bundle.rna_nodes, bundle.disease_nodes
    return bundle.rna_nodes, bundle.rna_nodes


def _degrees(edges, n: int) -> np.ndarray:
    deg = np.zeros(n, dtype=np.int64)
    for u, v, _ in edges:
        deg[u] += 1
        deg[v] += 1
    return deg


def _evaluate(split, bundle, score_fn, rng, lp) -> dict:
    neg_ratio = int(lp.get("neg_ratio", 1))
    src_pool, tail_pool = _pools_for_eval(bundle, lp)
    out: dict = {}
    for name, pos in (("val", split.val), ("test", split.test)):
        if not pos:
            out[name] = {"auroc": None, "auprc": None, "f1": None}
            continue
        u, v, r, y = build_labeled_split(
            list(pos), bundle.n, split.all_pos, neg_ratio, 0.0, None, rng,
            src_nodes=src_pool, dst_nodes=tail_pool,
        )
        out[name] = binary_metrics(y, score_fn(u, v, r))
    out["test_ranking"] = ranking_metrics(
        list(split.test), score_fn, tail_pool, split.all_pos, rng,
        n_neg=int(lp.get("rank_negatives", 100)),
        max_pairs=int(lp.get("max_rank_pairs", 500)),
    )
    return out


def _pools_for_eval(bundle: Bundle, lp: dict):
    return _target_pools(bundle, str(lp.get("target", "rna_rna")))


# ---------------------------------------------------------------------------
# baselines
# ---------------------------------------------------------------------------

def baseline_popularity(split, bundle, rng, lp) -> dict:
    deg = _degrees(split.train, bundle.n).astype(np.float32)

    def score_fn(us, vs, rs):
        return deg[vs] + deg[us]

    return _evaluate(split, bundle, score_fn, rng, lp)


def baseline_adamic_adar(split, bundle, rng, lp) -> Optional[dict]:
    # Common-neighbor scoring is O(|E| * deg^2) and too slow on the full
    # NPInter graph (~100k+ edges, hubs with degree >1k). Skip automatically.
    max_edges = int(lp.get("adamic_adar_max_train_edges", 20_000))
    if len(split.train) > max_edges:
        LOG.warning(
            "skipping Adamic-Adar baseline (%d train edges > %d); "
            "raise linkpred.adamic_adar_max_train_edges to force",
            len(split.train), max_edges,
        )
        return None

    g = nx.Graph()
    g.add_nodes_from(range(bundle.n))
    for u, v, _ in split.train:
        g.add_edge(u, v)

    def score_fn(us, vs, rs):
        # Manual Adamic-Adar with a degree>1 guard (log(1)=0 divides by zero).
        out = np.zeros(len(us), dtype=np.float32)
        for i, (a, b) in enumerate(zip(us, vs)):
            a, b = int(a), int(b)
            if not (g.has_node(a) and g.has_node(b)):
                continue
            s = 0.0
            for w in nx.common_neighbors(g, a, b):
                d = g.degree(w)
                if d > 1:
                    s += 1.0 / np.log(d)
            out[i] = s
        return out

    return _evaluate(split, bundle, score_fn, rng, lp)


def baseline_matrix_factorization(split, bundle, lp, seed, device) -> Tuple[dict, List[float]]:
    set_seed(seed)
    rng = np.random.default_rng(seed)
    dim = int(lp.get("mf_dim", 64))
    emb = nn.Embedding(bundle.n, dim).to(device)
    nn.init.normal_(emb.weight, std=0.1)
    opt = torch.optim.Adam(emb.parameters(), lr=float(lp.get("lr", 1e-3)))
    loss_fn = nn.BCEWithLogitsLoss()
    src_pool, dst_pool = _pools_for_eval(bundle, lp)
    epochs = int(lp.get("mf_epochs", lp.get("epochs", 20)))
    history: List[float] = []
    for epoch in range(epochs):
        u, v, r, y = build_labeled_split(
            list(split.train), bundle.n, split.all_pos, int(lp.get("neg_ratio", 1)),
            0.0, None, rng, src_nodes=src_pool, dst_nodes=dst_pool,
        )
        opt.zero_grad()
        zu = emb(torch.tensor(u, device=device))
        zv = emb(torch.tensor(v, device=device))
        logits = (zu * zv).sum(-1)
        loss = loss_fn(logits, torch.tensor(y, device=device))
        loss.backward()
        opt.step()
        history.append(float(loss.item()))

    def score_fn(us, vs, rs):
        with torch.no_grad():
            zu = emb(torch.tensor(us, device=device))
            zv = emb(torch.tensor(vs, device=device))
            return (zu * zv).sum(-1).cpu().numpy()

    return _evaluate(split, bundle, score_fn, rng, lp), history


def baseline_cosine(split, bundle, rng, lp) -> Optional[dict]:
    # Only valid when both endpoints share a feature space (RNA-RNA target).
    if str(lp.get("target", "rna_rna")) != "rna_rna":
        return None
    feat = np.zeros((bundle.n, bundle.rna_features.shape[1]), dtype=np.float32)
    for g in bundle.rna_nodes:
        fr = bundle.feat_row[g]
        if 0 <= fr < bundle.rna_features.shape[0]:
            feat[g] = bundle.rna_features[fr]
    norm = feat / (np.linalg.norm(feat, axis=1, keepdims=True) + 1e-9)

    def score_fn(us, vs, rs):
        return np.sum(norm[us] * norm[vs], axis=1)

    return _evaluate(split, bundle, score_fn, rng, lp)


# ---------------------------------------------------------------------------
# split building
# ---------------------------------------------------------------------------

def build_split(bundle: Bundle, target_kind: str, lp: dict, seed: int):
    pos = [(u, v, r) for (u, v, r, k) in bundle.edges if k == target_kind]
    if not pos:
        raise SystemExit(
            f"no '{target_kind}' edges in the bundle. "
            "Default target is rna_rna. For rna_disease, rebuild with "
            "graph.include_disease: true and re-featurize."
        )
    setting = str(lp.get("split", "random"))
    train_frac = float(lp.get("train_frac", 0.85))
    val_frac = float(lp.get("val_frac", 0.05))
    if setting == "random":
        return split_edges(pos, train_frac=train_frac, val_frac=val_frac, seed=seed), setting

    needs_disease = setting in ("cold_disease", "cold_both")
    if needs_disease and not bundle.has_disease:
        raise SystemExit(
            f"split {setting!r} requires disease nodes in the integrated bundle. "
            "Use split=random or split=cold_rna for the default RNA-RNA graph, "
            "or rebuild with graph.include_disease: true."
        )

    rng = np.random.default_rng(seed)
    hold_frac = 1.0 - train_frac
    if setting == "cold_rna":
        held = select_cold_nodes(bundle.rna_nodes, hold_frac, rng)
    elif setting == "cold_disease":
        held = select_cold_nodes(bundle.disease_nodes, hold_frac, rng)
    elif setting == "cold_both":
        held = select_cold_nodes(bundle.rna_nodes, hold_frac, rng) | select_cold_nodes(
            bundle.disease_nodes, hold_frac, rng
        )
    else:
        raise SystemExit(f"unknown split setting {setting!r}")
    if not held:
        raise SystemExit(f"split {setting!r} selected no held-out nodes; check the bundle.")
    return cold_start_split(pos, held, val_frac=0.5, seed=seed), setting


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def _apply_overrides(lp: dict, args) -> dict:
    lp = dict(lp)
    for key in ("model", "decoder", "split", "target"):
        val = getattr(args, key.replace("-", "_"))
        if val is not None:
            lp[key] = val
    if args.epochs is not None:
        lp["epochs"] = args.epochs
    return lp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    parser.add_argument("--model", default=None, choices=["rgcn", "sage", "hgt"])
    parser.add_argument("--decoder", default=None, choices=["distmult", "dot", "bilinear", "mlp"])
    parser.add_argument("--split", default=None,
                        choices=["random", "cold_rna", "cold_disease", "cold_both"])
    parser.add_argument("--target", default=None, choices=["rna_rna", "rna_disease"])
    parser.add_argument("--ablation", default="none",
                        choices=["none", "noRNAFM", "noDiseaseFeat", "noGraph"])
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--no-baselines", action="store_true")
    args = parser.parse_args()

    cfg = load_config(args.config)
    lp = _apply_overrides(cfg.get("linkpred", {}), args)
    target_kind = str(lp.get("target", "rna_rna"))
    run_name = args.run_name or cfg.get("run_name", "rna_rna_kg")
    run_dir = REPO_ROOT / cfg["paths"]["results_dir"] / "runs" / run_name
    fig_dir = run_dir / "linkpred_figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run_dir / "train_kg.log")
    seed = int(cfg.get("seed", 0))
    set_seed(seed)
    rng = np.random.default_rng(seed)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    integ_dir = REPO_ROOT / cfg["features"]["out_dir"] / "integrated"
    bundle = Bundle(integ_dir)
    LOG.info("device=%s bundle: %d nodes (%d disease), %d edges, %d relations",
             device, bundle.n, len(bundle.disease_nodes), len(bundle.edges),
             bundle.rel_emb.shape[0])

    coverage_path = REPO_ROOT / cfg["features"]["out_dir"] / "feature_coverage.json"
    if coverage_path.exists():
        cov = json.loads(coverage_path.read_text("utf-8"))
        if not cov.get("rna_fm_used", True):
            LOG.warning(
                "feature_coverage.json reports rna_fm_used=false -- training will use "
                "fallback/hash vectors, not real RNA-FM embeddings"
            )
        LOG.info(
            "RNA feature coverage: %.1f%% real sequences (rna_fm_used=%s)",
            100.0 * float(cov.get("coverage_fraction", 0.0)),
            cov.get("rna_fm_used"),
        )

    if args.ablation == "noDiseaseFeat" and not bundle.has_disease:
        LOG.warning("ablation noDiseaseFeat is a no-op on an RNA-only graph")

    if target_kind == "rna_disease" and not bundle.has_disease:
        raise SystemExit(
            "target=rna_disease requires disease nodes. Rebuild with "
            "graph.include_disease: true, then re-featurize."
        )

    split, setting = build_split(bundle, target_kind, lp, seed)
    LOG.info("target=%s split=%s train=%d val=%d test=%d",
             target_kind, setting, len(split.train), len(split.val), len(split.test))

    results: Dict[str, dict] = {}
    histories: Dict[str, List[float]] = {}

    main_name = f"{lp.get('model', 'rgcn')}_{lp.get('decoder', 'distmult')}"
    if args.ablation != "none":
        main_name += f"_{args.ablation}"
    res, hist = train_gnn(bundle, split, lp, args.ablation, target_kind, seed, device)
    results[main_name] = res
    histories[main_name] = hist

    if not args.no_baselines:
        results["matrix_factorization"], histories["matrix_factorization"] = (
            baseline_matrix_factorization(split, bundle, lp, seed, device)
        )
        results["popularity"] = baseline_popularity(split, bundle, rng, lp)
        aa = baseline_adamic_adar(split, bundle, rng, lp)
        if aa is not None:
            results["adamic_adar"] = aa
        cos = baseline_cosine(split, bundle, rng, lp)
        if cos is not None:
            results["cosine"] = cos

    _plot(results, fig_dir, setting)

    summary = {
        "run_name": run_name,
        "target": target_kind,
        "split": setting,
        "ablation": args.ablation,
        "model": lp.get("model"),
        "decoder": lp.get("decoder"),
        "num_nodes": bundle.n,
        "num_disease_nodes": int(len(bundle.disease_nodes)),
        "train_edges": len(split.train),
        "val_edges": len(split.val),
        "test_edges": len(split.test),
        "results": results,
    }
    (run_dir / "train_kg_summary.json").write_text(json.dumps(summary, indent=2), "utf-8")
    (run_dir / "train_kg_history.json").write_text(json.dumps(histories, indent=2), "utf-8")

    print(f"\n==== Link prediction ({target_kind}, {setting} split) ====")
    print(f"nodes: {bundle.n}  test edges: {len(split.test)}")
    for name, res in results.items():
        t = res.get("test", {})
        r = res.get("test_ranking", {})
        print(f"  {name:>28}: AUROC={_fmt(t.get('auroc'))} AUPRC={_fmt(t.get('auprc'))} "
              f"F1={_fmt(t.get('f1'))} MRR={_fmt(r.get('mrr'))} Hits@10={_fmt(r.get('hits_at_10'))}")
    print(f"summary -> {run_dir / 'train_kg_summary.json'}")


def _fmt(x) -> str:
    return f"{x:.3f}" if isinstance(x, (int, float)) else "n/a"


def _plot(results: Dict[str, dict], fig_dir: Path, setting: str) -> None:
    names = list(results.keys())
    aurocs = [results[n].get("test", {}).get("auroc") or 0 for n in names]
    plt.figure(figsize=(9, 5))
    plt.bar(names, aurocs)
    plt.ylabel("Test AUROC")
    plt.title(f"Link prediction ({setting} split)")
    plt.xticks(rotation=25, ha="right")
    plt.tight_layout()
    plt.savefig(fig_dir / f"auroc_{setting}.png", dpi=150)
    plt.close()


if __name__ == "__main__":
    main()
