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
import copy
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy.sparse as sp
import torch
import torch.nn as nn
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.graph.splits import (  # noqa: E402
    build_labeled_split,
    cold_start_split,
    degree_bins,
    family_disjoint_split,
    select_cold_nodes,
    split_edges,
)
from src.models import HeteroLinkPredictor, Node2VecConfig, train_node_embeddings  # noqa: E402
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

# Not in _BUNDLE_REQUIRED: older bundles built before the has_sequence /
# learned no-sequence embedding were added won't have this file. We warn and
# fall back to "assume every row has a sequence" rather than hard-failing, so
# existing bundles keep working (with the new mechanism becoming a no-op).
_RNA_HAS_SEQUENCE_FILE = "rna_has_sequence.npy"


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
        node_subtype: List[str] = []
        feat_row: List[int] = []
        with open(integ_dir / "nodes.tsv", "r", encoding="utf-8") as f:
            next(f)
            for line in f:
                p = line.rstrip("\n").split("\t")
                node_ids.append(p[0])
                node_kind.append(p[2])
                node_subtype.append(p[3])
                feat_row.append(int(p[4]))
        self.node_ids = node_ids
        self.node_kind = node_kind
        self.node_subtype = node_subtype
        self.feat_row = feat_row
        self.id_to_idx = {nid: i for i, nid in enumerate(node_ids)}
        self.n = len(node_ids)

        self.rna_features = np.load(integ_dir / "rna_features.npy").astype(np.float32)
        self.rna_has_sequence = self._load_rna_has_sequence(integ_dir, self.rna_features.shape[0])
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
        # Fine-grained RNA class (miRNA / lncRNA / ...), used to match negatives
        # to a positive's type-pair; node_type above is only rna-vs-disease.
        subtype_vocab = {t: i for i, t in enumerate(sorted(set(node_subtype)))}
        self.subtype_id = np.array(
            [subtype_vocab[t] for t in node_subtype], dtype=np.int64
        )
        self.subtype_vocab = subtype_vocab

    @property
    def has_disease(self) -> bool:
        return self.disease_features is not None and len(self.disease_nodes) > 0

    @staticmethod
    def _load_rna_has_sequence(integ_dir: Path, num_rows: int) -> np.ndarray:
        path = integ_dir / _RNA_HAS_SEQUENCE_FILE
        if not path.exists():
            LOG.warning(
                "%s missing; assuming has_sequence=1 for every RNA feature row "
                "(no no-sequence/learned-fallback distinction available -- "
                "re-run scripts/featurize_graph.py to enable it)",
                path,
            )
            return np.ones(num_rows, dtype=np.float32)
        arr = np.load(path).astype(np.float32)
        if arr.shape[0] != num_rows:
            raise SystemExit(
                f"{path} has {arr.shape[0]} rows but rna_features.npy has "
                f"{num_rows}; re-run scripts/featurize_graph.py."
            )
        return arr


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


def _standardize_columns(x: np.ndarray, mask: Optional[np.ndarray] = None) -> np.ndarray:
    """Z-score each column, fit only on ``mask``-selected rows (all rows if None).

    The fitted mean/std is applied to every row, including masked-out ones --
    for the RNA case those are about to be overwritten by the learned
    no-sequence embedding, so their standardized value doesn't matter.
    """
    ref = x[mask] if mask is not None else x
    if ref.shape[0] == 0:
        return x.copy()
    mean = ref.mean(axis=0, keepdims=True)
    std = ref.std(axis=0, keepdims=True)
    std = np.where(std < 1e-8, 1.0, std)
    return ((x - mean) / std).astype(np.float32)


def _permute_real_rows(x: np.ndarray, real_mask: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """``noRNAFM`` ablation: shuffle real (has_sequence=1) rows across nodes.

    A permutation of the real, already-standardized rows exactly preserves
    their marginal (and joint) statistics -- including the per-row L2 norm
    distribution -- while destroying the correspondence between a node's
    identity and its RNA-FM content. This avoids the old fixed-scale
    ``N(0, 0.1)`` replacement, which was ~50x smaller in norm than real
    standardized features and confounded "no content" with "wrong scale".
    Rows with no sequence are left untouched (still zero; about to be
    replaced by the learned fallback embedding regardless of ablation).
    """
    out = x.copy()
    real_idx = np.flatnonzero(real_mask)
    if real_idx.size > 1:
        perm = rng.permutation(real_idx)
        out[real_idx] = x[perm]
    return out


def prepare_features(
    bundle: Bundle, ablation: str, seed: int, device: torch.device
) -> Tuple[
    Dict[str, torch.Tensor],
    Dict[str, torch.Tensor],
    torch.Tensor,
    Dict[str, int],
    torch.Tensor,
    torch.Tensor,
]:
    """Returns (x_by_type, type_index, node_type, type_dims,
    rna_has_sequence, rna_subtype_id).

    ``x_by_type["rna"]`` is the raw (standardized) per-node sequence feature,
    ``rna_dim`` wide; the model's ``SequenceFeatureBlock`` concatenates the
    has_sequence indicator, so ``type_dims["rna"] == rna_dim + 1``.
    ``rna_has_sequence``/``rna_subtype_id`` are aligned row-for-row with
    ``x_by_type["rna"]`` (i.e. with ``bundle.rna_nodes`` order).
    """
    rng = np.random.default_rng(seed)
    rna_dim = bundle.rna_features.shape[1]
    x_rna = _typed_matrix(bundle, bundle.rna_nodes, bundle.rna_features, rna_dim)
    has_seq_rna = _typed_matrix(
        bundle, bundle.rna_nodes, bundle.rna_has_sequence.reshape(-1, 1), 1
    ).reshape(-1)
    if ablation == "structureOnly":
        # Every RNA node loses its real content and gets only the learned
        # per-subtype fallback embedding -- pure graph structure + subtype.
        has_seq_rna = np.zeros_like(has_seq_rna)
    has_seq_mask = has_seq_rna.astype(bool)

    x_rna = _standardize_columns(x_rna, has_seq_mask if has_seq_mask.any() else None)
    x_rna[~has_seq_mask] = 0.0  # about to be replaced by the learned fallback

    if ablation == "noRNAFM":
        x_rna = _permute_real_rows(x_rna, has_seq_mask, rng)

    rna_subtype = bundle.subtype_id[bundle.rna_nodes]

    x_by_type = {"rna": torch.tensor(x_rna, device=device)}
    type_index = {"rna": torch.tensor(bundle.rna_nodes, device=device)}
    type_dims = {"rna": rna_dim + 1}  # +1 for the has_sequence indicator column
    rna_has_sequence_t = torch.tensor(has_seq_rna, dtype=torch.float32, device=device)
    rna_subtype_id_t = torch.tensor(rna_subtype, dtype=torch.long, device=device)

    if bundle.has_disease:
        dis_dim = bundle.disease_features.shape[1]
        x_dis = _typed_matrix(bundle, bundle.disease_nodes, bundle.disease_features, dis_dim)
        x_dis = _standardize_columns(x_dis)
        if ablation == "noDiseaseFeat":
            x_dis = rng.standard_normal(x_dis.shape).astype(np.float32) * 0.1
        x_by_type["disease"] = torch.tensor(x_dis, device=device)
        type_index["disease"] = torch.tensor(bundle.disease_nodes, device=device)
        type_dims["disease"] = dis_dim

    node_type = torch.tensor(bundle.node_type, device=device)
    return x_by_type, type_index, node_type, type_dims, rna_has_sequence_t, rna_subtype_id_t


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
    # sigmoid(x) >= 0.5 iff x >= 0; thresholding the raw score directly
    # avoids the RuntimeWarning np.exp(-scores) emits on large negative scores.
    preds = (scores >= 0.0).astype(int)
    return {
        "auroc": float(roc_auc_score(y_true, scores)),
        "auprc": float(average_precision_score(y_true, scores)),
        "f1": float(f1_score(y_true, preds)),
    }


def ranking_metrics(
    pos_pairs: List[Tuple[int, int, int]],
    score_fn,
    tail_pool: np.ndarray,
    all_pos: Set[Tuple[int, int]],
    rng: np.random.Generator,
    n_neg: int = 100,
    max_pairs: int = 500,
    node_type: Optional[np.ndarray] = None,
    degrees: Optional[np.ndarray] = None,
    degree_bin_strategy: str = "log",
    degree_bin_quantiles: int = 20,
) -> Dict[str, float]:
    """Rank each positive's true tail against ``n_neg`` corrupted tails.

    When ``node_type``/``degrees`` are given the candidate tails are restricted
    to the true tail's type and/or degree bin, so the ranking cannot be won by
    preferring hubs or by preferring the majority type-pair.
    """
    if len(pos_pairs) > max_pairs:
        idx = rng.choice(len(pos_pairs), size=max_pairs, replace=False)
        pos_pairs = [pos_pairs[i] for i in idx]
    if len(tail_pool) == 0:
        return {"mrr": 0.0, "hits_at_1": 0.0, "hits_at_3": 0.0, "hits_at_10": 0.0}

    bins = (
        degree_bins(degrees, strategy=degree_bin_strategy, n_quantile_bins=degree_bin_quantiles)
        if degrees is not None
        else None
    )
    buckets: Dict[Tuple[int, int], np.ndarray] = {}
    if node_type is not None or bins is not None:
        grouped: Dict[Tuple[int, int], List[int]] = {}
        for node in tail_pool:
            key = (
                int(node_type[node]) if node_type is not None else -1,
                int(bins[node]) if bins is not None else -1,
            )
            grouped.setdefault(key, []).append(int(node))
        buckets = {k: np.array(v, dtype=np.int64) for k, v in grouped.items()}

    ranks: List[int] = []
    for u, v, r in pos_pairs:
        pool = tail_pool
        if buckets:
            key = (
                int(node_type[v]) if node_type is not None else -1,
                int(bins[v]) if bins is not None else -1,
            )
            pool = buckets.get(key, tail_pool)
            if pool.size < 2:
                pool = tail_pool
        cands = [v]
        seen = {v}
        attempts = 0
        while len(cands) < n_neg + 1 and attempts < n_neg * 20:
            attempts += 1
            w = int(pool[rng.integers(pool.size)])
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
        "hits_at_1": float(np.mean(ranks_arr <= 1)),
        "hits_at_3": float(np.mean(ranks_arr <= 3)),
        "hits_at_10": float(np.mean(ranks_arr <= 10)),
        "n_ranked": int(len(ranks_arr)),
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

    x_by_type, type_index, node_type, type_dims, rna_has_seq, rna_subtype_id = prepare_features(
        bundle, ablation, seed, device
    )
    num_node_types = 2 if bundle.has_disease else 1

    rel_emb = bundle.rel_emb
    if ablation == "noRelText":
        # Random relation vectors with each relation's original norm preserved,
        # so the ablation isolates "does the BioBERT description content matter"
        # from "does relation embedding scale/dimensionality matter".
        norms = np.linalg.norm(rel_emb, axis=1, keepdims=True)
        rand_dirs = rng.standard_normal(rel_emb.shape).astype(np.float32)
        rand_dirs /= np.linalg.norm(rand_dirs, axis=1, keepdims=True) + 1e-9
        rel_emb = (rand_dirs * norms).astype(np.float32)
    rel_t = torch.tensor(rel_emb, device=device)
    num_relations = 1 if ablation == "singleRelation" else rel_emb.shape[0]

    # Message-passing graph: non-target structure edges + target TRAIN edges.
    structure = [(u, v, r) for (u, v, r, k) in bundle.edges if k != target_kind]
    mp_edges = structure + list(split.train)
    if ablation == "singleRelation":
        # Collapse the relation vocabulary to one shared type: message passing
        # uses a single R-GCN relation matrix and the decoder scores every edge
        # against rel_t[0], isolating relation-awareness's contribution.
        mp_edges = [(u, v, 0) for (u, v, _) in mp_edges]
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
        rna_num_subtypes=len(bundle.subtype_vocab),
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

    def _encode():
        return model.encode(
            x_by_type, type_index, edge_index, edge_type, node_type, bundle.n,
            rna_has_seq, rna_subtype_id,
        )

    def _score_with(z):
        def score_fn(us, vs, rs):
            rs_use = np.zeros_like(rs) if ablation == "singleRelation" else rs
            with torch.no_grad():
                s = model.score(
                    z, torch.tensor(us, device=device),
                    torch.tensor(vs, device=device), torch.tensor(rs_use, device=device), rel_t,
                )
            return s.detach().cpu().numpy()

        return score_fn

    patience = int(lp.get("early_stop_patience", 10))
    min_delta = float(lp.get("early_stop_min_delta", 0.0))
    min_epochs = int(lp.get("early_stop_min_epochs", 10))
    select_scheme = str(lp.get("model_selection_scheme", "degree_and_type_matched"))
    use_early_stop = bool(lp.get("early_stopping", True)) and len(split.val) > 0
    best_val = -1.0
    best_state = None
    best_epoch = -1
    epochs_no_improve = 0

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
        if ablation == "singleRelation":
            tr = np.zeros_like(tr)
        opt.zero_grad()
        z = _encode()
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

        if use_early_stop:
            model.eval()
            with torch.no_grad():
                z_val = _encode()
            node_type_arr, degrees_arr = _scheme_arrays(select_scheme, bundle, train_deg)
            vu, vv, vr, vy = build_labeled_split(
                list(split.val), bundle.n, split.all_pos, neg_ratio, 0.0, None, rng,
                src_nodes=src_pool, dst_nodes=dst_pool,
                match_type=node_type_arr, match_degrees=degrees_arr,
                matched=(select_scheme != "uniform"),
            )
            val_auroc = binary_metrics(vy, _score_with(z_val)(vu, vv, vr)).get("auroc")
            val_auroc = val_auroc if val_auroc is not None else -1.0
            if val_auroc > best_val + min_delta:
                best_val, best_epoch = val_auroc, epoch
                best_state = copy.deepcopy(model.state_dict())
                epochs_no_improve = 0
            else:
                epochs_no_improve += 1
            if epochs_no_improve >= patience and epoch + 1 >= min_epochs:
                LOG.info(
                    "early stopping at epoch %d/%d (best val AUROC=%.4f @ epoch %d, scheme=%s)",
                    epoch + 1, epochs, best_val, best_epoch + 1, select_scheme,
                )
                break

    if use_early_stop and best_state is not None:
        model.load_state_dict(best_state)
        LOG.info("restored best checkpoint from epoch %d (val AUROC=%.4f)",
                  best_epoch + 1, best_val)

    # Evaluation.
    model.eval()
    with torch.no_grad():
        z = _encode()

    results = _evaluate(split, bundle, _score_with(z), rng, lp)
    if use_early_stop:
        results["_model_selection"] = {
            "scheme": select_scheme,
            "best_epoch": best_epoch + 1,
            "best_val_auroc": best_val,
            "stopped_epoch": len(history),
            "requested_epochs": epochs,
        }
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


_NEG_SCHEMES = ("uniform", "degree_matched", "type_matched", "degree_and_type_matched")


def _has_sequence_global(bundle: Bundle) -> np.ndarray:
    """Per-node (global index) has_sequence flag, 1.0 for non-RNA nodes.

    Cached on the bundle since it is rebuilt identically on every call
    otherwise; used only for the coverage-stratified test breakdown (D8).
    """
    cached = getattr(bundle, "_has_sequence_global_cache", None)
    if cached is not None:
        return cached
    out = np.ones(bundle.n, dtype=np.float32)
    for i, g in enumerate(bundle.rna_nodes):
        fr = bundle.feat_row[g]
        if 0 <= fr < bundle.rna_has_sequence.shape[0]:
            out[g] = bundle.rna_has_sequence[fr]
    setattr(bundle, "_has_sequence_global_cache", out)
    return out


def _coverage_strata(
    has_seq: np.ndarray, u: np.ndarray, v: np.ndarray
) -> Dict[str, np.ndarray]:
    """Partition edge pairs by RNA-FM sequence coverage of their endpoints.

    D8: any aggregate gain from the GNN over feature-free baselines must be
    shown to come from the both-endpoints-encoded stratum, not from encoded
    nodes happening to be easier under some unrelated confound.
    """
    su = has_seq[u].astype(bool)
    sv = has_seq[v].astype(bool)
    both = su & sv
    neither = (~su) & (~sv)
    exactly_one = ~(both | neither)
    return {"both_encoded": both, "exactly_one_encoded": exactly_one, "neither_encoded": neither}


def _stratified_binary_metrics(
    y: np.ndarray, scores: np.ndarray, strata: Dict[str, np.ndarray]
) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for name, mask in strata.items():
        n = int(mask.sum())
        if n == 0:
            out[name] = {"auroc": None, "auprc": None, "f1": None, "n": 0}
            continue
        metrics = binary_metrics(y[mask], scores[mask])
        metrics["n"] = n
        out[name] = metrics
    return out


def _scheme_arrays(scheme: str, bundle, train_degrees):
    """Which axes a negative-sampling scheme conditions on."""
    if scheme not in _NEG_SCHEMES:
        raise SystemExit(f"unknown eval_neg_scheme {scheme!r}; pick one of {_NEG_SCHEMES}")
    node_type = bundle.subtype_id if "type" in scheme else None
    degrees = train_degrees if "degree" in scheme else None
    return node_type, degrees


def _evaluate(split, bundle, score_fn, rng, lp, train_degrees=None, max_rank_pairs=None) -> dict:
    neg_ratio = int(lp.get("neg_ratio", 1))
    src_pool, tail_pool = _pools_for_eval(bundle, lp)
    schemes = lp.get("eval_neg_schemes") or [lp.get("eval_neg_scheme", "uniform")]
    bin_strategy = str(lp.get("degree_bin_strategy", "log"))
    bin_quantiles = int(lp.get("degree_bin_quantiles", 20))
    if train_degrees is None:
        train_degrees = _degrees(split.train, bundle.n)
    if max_rank_pairs is None:
        max_rank_pairs = int(lp.get("max_rank_pairs", 500))
    out: dict = {}

    has_seq_global = _has_sequence_global(bundle) if str(lp.get("target", "rna_rna")) == "rna_rna" else None

    for scheme in schemes:
        node_type, degrees = _scheme_arrays(scheme, bundle, train_degrees)
        matched = scheme != "uniform"
        for name, pos in (("val", split.val), ("test", split.test)):
            if not pos:
                out[_metric_key(name, scheme)] = {"auroc": None, "auprc": None, "f1": None}
                continue
            u, v, r, y = build_labeled_split(
                list(pos), bundle.n, split.all_pos, neg_ratio, 0.0, None, rng,
                src_nodes=src_pool, dst_nodes=tail_pool,
                match_type=node_type, match_degrees=degrees, matched=matched,
                degree_bin_strategy=bin_strategy, degree_bin_quantiles=bin_quantiles,
            )
            scores = score_fn(u, v, r)
            out[_metric_key(name, scheme)] = binary_metrics(y, scores)
            if name == "test" and has_seq_global is not None:
                strata = _coverage_strata(has_seq_global, u, v)
                out[_metric_key("test_by_coverage", scheme)] = _stratified_binary_metrics(
                    y, scores, strata
                )
        out[_metric_key("test_ranking", scheme)] = ranking_metrics(
            list(split.test), score_fn, tail_pool, split.all_pos, rng,
            n_neg=int(lp.get("rank_negatives", 100)),
            max_pairs=max_rank_pairs,
            node_type=node_type, degrees=degrees,
            degree_bin_strategy=bin_strategy, degree_bin_quantiles=bin_quantiles,
        )

    # Keep the legacy flat keys pointing at the primary scheme so existing
    # readers of train_kg_summary.json keep working.
    primary = schemes[0]
    for name in ("val", "test", "test_ranking"):
        out[name] = out[_metric_key(name, primary)]
    out["primary_neg_scheme"] = primary
    return out


def _metric_key(name: str, scheme: str) -> str:
    return f"{name}@{scheme}"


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


def baseline_adamic_adar(split, bundle, rng, lp) -> dict:
    # Common-neighbor scoring is O(|E| * deg^2) and too slow on the full
    # NPInter graph (~100k+ edges, hubs with degree >1k) at full train-edge
    # count. Rather than silently skipping the baseline (as before, which
    # meant it never ran on this graph: 108,160 train edges vs a 20,000
    # threshold), subsample the message-passing graph's edges down to
    # ``adamic_adar_max_train_edges`` and disclose the subsampling in the
    # returned dict so a reader knows Adamic-Adar saw fewer edges than the
    # learned models did.
    max_edges = int(lp.get("adamic_adar_max_train_edges", 20_000))
    train_edges = list(split.train)
    subsampled = len(train_edges) > max_edges
    if subsampled:
        idx = rng.choice(len(train_edges), size=max_edges, replace=False)
        train_edges = [train_edges[i] for i in idx]
        LOG.warning(
            "Adamic-Adar: subsampling train edges %d -> %d (adamic_adar_max_train_edges); "
            "common-neighbor counts are computed on this subsample, not the full "
            "training graph -- disclosed via 'subsampled'/'n_edges_used' in the result",
            len(split.train), max_edges,
        )

    # This graph's degree distribution is extremely heavy-tailed (single
    # miRNA hubs with thousands of TargetScan/miRanda targets), so even after
    # edge subsampling a hub's row in A@A can have on the order of deg(hub)^2
    # nonzero entries -- enough that the sparse matmul itself does not finish
    # in practical time. Cap each node's degree within the AA subsample (a
    # second, disclosed approximation on top of edge subsampling) to bound
    # the per-hub combinatorial blowup.
    max_node_degree = int(lp.get("adamic_adar_max_node_degree", 200))
    degree_capped = False
    node_edge_count: Dict[int, int] = {}
    capped_edges: List[Tuple[int, int]] = []
    for order_i in rng.permutation(len(train_edges)):
        u, v, _ = train_edges[order_i]
        if node_edge_count.get(u, 0) >= max_node_degree or node_edge_count.get(v, 0) >= max_node_degree:
            degree_capped = True
            continue
        node_edge_count[u] = node_edge_count.get(u, 0) + 1
        node_edge_count[v] = node_edge_count.get(v, 0) + 1
        capped_edges.append((u, v))
    if degree_capped:
        LOG.warning(
            "Adamic-Adar: capping per-node degree at %d within the subsample "
            "(%d -> %d edges); a hub's true common-neighbor count is "
            "undercounted -- disclosed via 'degree_capped'/'max_node_degree' "
            "in the result",
            max_node_degree, len(train_edges), len(capped_edges),
        )
    train_edges = capped_edges

    # Vectorized Adamic-Adar via sparse matrix algebra rather than a per-pair
    # networkx common_neighbors() loop: on this graph's hub nodes (a top
    # mirna_target hub has ~1k+ subsampled neighbors), a python-level loop
    # over common neighbors per scored pair does not finish in practical time.
    # score(u, v) = sum over common neighbors w of 1/log(deg(w))
    #             = (A @ diag(weight) @ A)[u, v]     -- an O(nnz) sparse matmul.
    n = bundle.n
    us_e = np.array([u for u, v in train_edges], dtype=np.int64)
    vs_e = np.array([v for u, v in train_edges], dtype=np.int64)
    rows = np.concatenate([us_e, vs_e])
    cols = np.concatenate([vs_e, us_e])
    adj = sp.csr_matrix(
        (np.ones(rows.shape[0], dtype=np.float32), (rows, cols)), shape=(n, n)
    )
    adj.data[:] = 1.0  # collapse any duplicate (u, v) entries to a simple graph
    adj.sum_duplicates()
    deg = np.asarray(adj.sum(axis=1)).reshape(-1)
    weight = np.zeros(n, dtype=np.float32)
    has_weight = deg > 1
    weight[has_weight] = (1.0 / np.log(deg[has_weight])).astype(np.float32)
    scored = (adj.multiply(weight[np.newaxis, :]).tocsr()) @ adj
    # scipy's paired fancy indexing (M[rows, cols]) on a sparse matrix has no
    # fast path and is effectively a Python-level loop; densifying once
    # (n x n float32, ~950 MB for n=15,427) and using numpy fancy indexing
    # afterward is both simpler and far faster for the ~10^5 score_fn calls
    # binary/ranking evaluation makes across the negative-sampling schemes.
    scored_dense = np.asarray(scored.todense(), dtype=np.float32)

    def score_fn(us, vs, rs):
        us = np.asarray(us, dtype=np.int64)
        vs = np.asarray(vs, dtype=np.int64)
        return scored_dense[us, vs]

    # The sparse matmul above is O(nnz) rather than per-pair, so ranking can
    # use the same pair budget as every other baseline; kept overridable in
    # case a future graph makes even the matmul itself the bottleneck.
    aa_max_rank_pairs = int(lp.get("adamic_adar_max_rank_pairs", int(lp.get("max_rank_pairs", 500))))
    result = _evaluate(split, bundle, score_fn, rng, lp, max_rank_pairs=aa_max_rank_pairs)
    result["_meta"] = {
        "subsampled": subsampled,
        "n_edges_used": len(train_edges),
        "n_edges_total": len(split.train),
        "degree_capped": degree_capped,
        "max_node_degree": max_node_degree,
        "ranking_max_pairs": aa_max_rank_pairs,
    }
    return result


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


class _KGEScorer(nn.Module):
    """Standalone (no-GNN) knowledge-graph-embedding scorer: DistMult, ComplEx,
    or RotatE, trained directly on entity/relation embeddings with no message
    passing and no RNA-FM features -- a KGE-family baseline under the same
    train/eval protocol as the GNN, at an equal embedding-dimension budget."""

    def __init__(self, num_nodes: int, num_relations: int, dim: int, kge_type: str) -> None:
        super().__init__()
        self.kge_type = kge_type
        if kge_type == "complex":
            self.ent_re = nn.Embedding(num_nodes, dim)
            self.ent_im = nn.Embedding(num_nodes, dim)
            self.rel_re = nn.Embedding(num_relations, dim)
            self.rel_im = nn.Embedding(num_relations, dim)
            for emb in (self.ent_re, self.ent_im, self.rel_re, self.rel_im):
                nn.init.xavier_uniform_(emb.weight)
        elif kge_type == "rotate":
            self.ent_re = nn.Embedding(num_nodes, dim)
            self.ent_im = nn.Embedding(num_nodes, dim)
            self.rel_phase = nn.Embedding(num_relations, dim)
            nn.init.xavier_uniform_(self.ent_re.weight)
            nn.init.xavier_uniform_(self.ent_im.weight)
            nn.init.uniform_(self.rel_phase.weight, -np.pi, np.pi)
        elif kge_type == "distmult":
            self.ent = nn.Embedding(num_nodes, dim)
            self.rel = nn.Embedding(num_relations, dim)
            nn.init.xavier_uniform_(self.ent.weight)
            nn.init.xavier_uniform_(self.rel.weight)
        else:
            raise ValueError(f"unknown kge_type {kge_type!r}")

    def score(self, u: torch.Tensor, v: torch.Tensor, r: torch.Tensor) -> torch.Tensor:
        if self.kge_type == "distmult":
            return (self.ent(u) * self.rel(r) * self.ent(v)).sum(-1)
        if self.kge_type == "complex":
            eu_re, eu_im = self.ent_re(u), self.ent_im(u)
            ev_re, ev_im = self.ent_re(v), self.ent_im(v)
            rr, ri = self.rel_re(r), self.rel_im(r)
            return (
                (eu_re * rr - eu_im * ri) * ev_re + (eu_re * ri + eu_im * rr) * ev_im
            ).sum(-1)
        # rotate: rotate u's complex embedding by the relation's unit-modulus
        # phase and compare to v via negative Euclidean distance.
        phase = self.rel_phase(r)
        rr, ri = torch.cos(phase), torch.sin(phase)
        eu_re, eu_im = self.ent_re(u), self.ent_im(u)
        ev_re, ev_im = self.ent_re(v), self.ent_im(v)
        rot_re = eu_re * rr - eu_im * ri
        rot_im = eu_re * ri + eu_im * rr
        dist = torch.sqrt(((rot_re - ev_re) ** 2 + (rot_im - ev_im) ** 2).sum(-1) + 1e-9)
        return -dist


def baseline_kge(
    split, bundle, lp, seed: int, device: torch.device, kge_type: str
) -> Tuple[dict, List[float]]:
    set_seed(seed)
    rng = np.random.default_rng(seed)
    dim = int(lp.get("kge_dim", lp.get("mf_dim", 64)))
    num_relations = bundle.rel_emb.shape[0]
    model = _KGEScorer(bundle.n, num_relations, dim, kge_type).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=float(lp.get("kge_lr", lp.get("lr", 1e-3))))
    loss_fn = nn.BCEWithLogitsLoss()
    src_pool, dst_pool = _pools_for_eval(bundle, lp)
    epochs = int(lp.get("kge_epochs", lp.get("mf_epochs", lp.get("epochs", 20))))
    history: List[float] = []
    for _ in range(epochs):
        u, v, r, y = build_labeled_split(
            list(split.train), bundle.n, split.all_pos, int(lp.get("neg_ratio", 1)),
            0.0, None, rng, src_nodes=src_pool, dst_nodes=dst_pool,
        )
        opt.zero_grad()
        logits = model.score(
            torch.tensor(u, device=device), torch.tensor(v, device=device),
            torch.tensor(r, device=device),
        )
        loss = loss_fn(logits, torch.tensor(y, device=device))
        loss.backward()
        opt.step()
        history.append(float(loss.item()))

    def score_fn(us, vs, rs):
        with torch.no_grad():
            s = model.score(
                torch.tensor(us, device=device), torch.tensor(vs, device=device),
                torch.tensor(rs, device=device),
            )
        return s.detach().cpu().numpy()

    return _evaluate(split, bundle, score_fn, rng, lp), history


def baseline_node_embeddings(
    split, bundle, lp, seed: int, device: torch.device, cfg: Node2VecConfig
) -> dict:
    """Sequence-free node2vec/DeepWalk baseline: biased-random-walk + skip-gram
    embeddings trained only on TRAIN-split structure edges (no RNA-FM features,
    no relation info), scored by cosine similarity."""
    edges = [(u, v) for (u, v, _) in split.train]
    emb = train_node_embeddings(edges, bundle.n, cfg, device)
    norm = emb / (np.linalg.norm(emb, axis=1, keepdims=True) + 1e-9)

    def score_fn(us, vs, rs):
        return np.sum(norm[us] * norm[vs], axis=1)

    rng = np.random.default_rng(seed)
    return _evaluate(split, bundle, score_fn, rng, lp)


# ---------------------------------------------------------------------------
# split building
# ---------------------------------------------------------------------------

def _load_family_map(bundle: Bundle, path: Path) -> Dict[int, str]:
    """Load the miRNA node_id -> family_id map and re-key it by node index.

    Singleton families (a node mapped to its own id, i.e. unresolved sequence)
    are dropped -- they carry no disjointness constraint and keeping them in
    the dict only adds no-op bucket-of-one families.
    """
    if not path.exists():
        raise SystemExit(
            f"family map not found at {path}; run scripts/build_mirna_families.py first"
        )
    raw: Dict[str, str] = json.loads(path.read_text("utf-8")).get("node_family", {})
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

    if setting == "family_disjoint":
        family_path = REPO_ROOT / str(
            lp.get("family_map_path", "results/runs/rna_rna_kg/mirna_families.json")
        )
        node_family = _load_family_map(bundle, family_path)
        return (
            family_disjoint_split(pos, node_family, train_frac=train_frac, val_frac=val_frac, seed=seed),
            setting,
        )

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
    if args.eval_neg_scheme is not None:
        lp["eval_neg_schemes"] = [args.eval_neg_scheme]
    return lp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    parser.add_argument("--model", default=None, choices=["rgcn", "sage", "hgt"])
    parser.add_argument("--decoder", default=None, choices=["distmult", "dot", "bilinear", "mlp"])
    parser.add_argument("--split", default=None,
                        choices=["random", "cold_rna", "family_disjoint", "cold_disease", "cold_both"])
    parser.add_argument("--target", default=None, choices=["rna_rna", "rna_disease"])
    parser.add_argument("--ablation", default="none",
                        choices=["none", "noRNAFM", "noDiseaseFeat", "noGraph", "structureOnly",
                                 "noRelText", "singleRelation"])
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--eval-neg-scheme", default=None, choices=list(_NEG_SCHEMES),
                        help="evaluate under a single negative-sampling regime")
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--seed", type=int, default=None,
                        help="override cfg['seed']; controls model init, negative "
                             "sampling, and the split so multi-seed runs can share a "
                             "run-name pattern (e.g. --run-name rna_rna_seed0 --seed 0)")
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
    seed = args.seed if args.seed is not None else int(cfg.get("seed", 0))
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

        for kge_type in ("distmult", "complex", "rotate"):
            name = f"kge_{kge_type}"
            results[name], histories[name] = baseline_kge(split, bundle, lp, seed, device, kge_type)

        n2v_dim = int(lp.get("node2vec_dim", 128))
        n2v_epochs = int(lp.get("node2vec_epochs", 5))
        deepwalk_cfg = Node2VecConfig(dim=n2v_dim, p=1.0, q=1.0, epochs=n2v_epochs, seed=seed)
        results["deepwalk"] = baseline_node_embeddings(split, bundle, lp, seed, device, deepwalk_cfg)
        node2vec_cfg = Node2VecConfig(dim=n2v_dim, p=0.25, q=4.0, epochs=n2v_epochs, seed=seed)
        results["node2vec"] = baseline_node_embeddings(split, bundle, lp, seed, device, node2vec_cfg)

    _plot(results, fig_dir, setting)

    summary = {
        "run_name": run_name,
        "seed": seed,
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
    schemes = lp.get("eval_neg_schemes") or [lp.get("eval_neg_scheme", "uniform")]
    for scheme in schemes:
        print(f"\n-- negatives: {scheme} --")
        for name, res in results.items():
            t = res.get(_metric_key("test", scheme), {}) or {}
            r = res.get(_metric_key("test_ranking", scheme), {}) or {}
            print(f"  {name:>28}: AUROC={_fmt(t.get('auroc'))} AUPRC={_fmt(t.get('auprc'))} "
                  f"F1={_fmt(t.get('f1'))} MRR={_fmt(r.get('mrr'))} "
                  f"H@1={_fmt(r.get('hits_at_1'))} H@10={_fmt(r.get('hits_at_10'))}")
    print(f"\nsummary -> {run_dir / 'train_kg_summary.json'}")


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
