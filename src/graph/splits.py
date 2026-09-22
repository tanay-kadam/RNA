"""Train/val/test edge splits and negative sampling for link prediction.

Supports both random edge splits and *cold-start* splits (hold out RNA and/or
disease nodes so evaluation edges involve entities unseen at train time), plus
random, degree-matched-hard, and type-constrained (bipartite) negatives.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np

Edge = Tuple[int, int, int]  # (u, v, relation_index)


@dataclass
class LinkSplit:
    train: List[Edge]
    val: List[Edge]
    test: List[Edge]
    train_pos: Set[Tuple[int, int]]
    all_pos: Set[Tuple[int, int]]


def _canonical(u: int, v: int) -> Tuple[int, int]:
    return (u, v) if u <= v else (v, u)


def split_edges(
    edges: Iterable[Edge],
    train_frac: float = 0.85,
    val_frac: float = 0.05,
    seed: int = 0,
) -> LinkSplit:
    """Shuffle and split positive edges; no node is held out (random split)."""
    rng = np.random.default_rng(seed)
    items = list(edges)
    rng.shuffle(items)
    n = len(items)
    n_train = int(n * train_frac)
    n_val = int(n * val_frac)
    train = items[:n_train]
    val = items[n_train : n_train + n_val]
    test = items[n_train + n_val :]
    all_pos = {_canonical(u, v) for u, v, _ in items}
    train_pos = {_canonical(u, v) for u, v, _ in train}
    return LinkSplit(train=train, val=val, test=test, train_pos=train_pos, all_pos=all_pos)


def select_cold_nodes(
    candidates: Sequence[int], frac: float, rng: np.random.Generator
) -> Set[int]:
    """Randomly hold out ``frac`` of ``candidates`` as cold (unseen) nodes."""
    cand = np.array(sorted(set(int(c) for c in candidates)), dtype=np.int64)
    if cand.size == 0 or frac <= 0:
        return set()
    n_hold = max(1, int(round(cand.size * frac)))
    held = rng.choice(cand, size=min(n_hold, cand.size), replace=False)
    return set(int(x) for x in held)


def cold_start_split(
    edges: Iterable[Edge],
    held_nodes: Set[int],
    val_frac: float = 0.5,
    seed: int = 0,
) -> LinkSplit:
    """Cold-start split: eval edges touch a held-out node; train edges do not.

    Edges with neither endpoint held out form the training pool; edges touching a
    held-out node are the evaluation pool, split into val/test by ``val_frac``.
    This mirrors the realistic setting of predicting links for entities unseen
    during training (cold RNA / cold disease / cold both).
    """
    rng = np.random.default_rng(seed)
    items = list(edges)
    train: List[Edge] = []
    evalp: List[Edge] = []
    for u, v, r in items:
        if u in held_nodes or v in held_nodes:
            evalp.append((u, v, r))
        else:
            train.append((u, v, r))
    rng.shuffle(evalp)
    n_val = int(len(evalp) * val_frac)
    val = evalp[:n_val]
    test = evalp[n_val:]
    all_pos = {_canonical(u, v) for u, v, _ in items}
    train_pos = {_canonical(u, v) for u, v, _ in train}
    return LinkSplit(train=train, val=val, test=test, train_pos=train_pos, all_pos=all_pos)


def assign_family_partitions(
    family_edge_weight: Dict[str, int],
    train_frac: float,
    val_frac: float,
    rng: np.random.Generator,
) -> Dict[str, str]:
    """Greedily bin-pack families into train/val/test by their edge weight.

    Families are shuffled then assigned largest-first (LPT heuristic) to
    whichever partition is currently furthest below its target share of the
    total edge weight -- this keeps the realized train/val/test sizes close
    to ``train_frac``/``val_frac``/``1-train_frac-val_frac`` even though whole
    families (of very different sizes) are indivisible units, unlike a plain
    per-edge random split.
    """
    total = sum(family_edge_weight.values())
    targets = {
        "train": train_frac * total,
        "val": val_frac * total,
        "test": (1.0 - train_frac - val_frac) * total,
    }
    assigned = {"train": 0.0, "val": 0.0, "test": 0.0}
    families = list(family_edge_weight.keys())
    order = rng.permutation(len(families))
    families_shuffled = [families[i] for i in order]
    families_shuffled.sort(key=lambda f: family_edge_weight[f], reverse=True)

    out: Dict[str, str] = {}
    for fam in families_shuffled:
        # Furthest-below-target partition (ties broken by dict iteration order,
        # already randomized by the shuffle above).
        best = min(assigned, key=lambda p: assigned[p] - targets[p])
        out[fam] = best
        assigned[best] += family_edge_weight[fam]
    return out


_PARTITION_PRIORITY = {"test": 0, "val": 1, "train": 2}  # lower = wins conflicts


def family_disjoint_split(
    edges: Iterable[Edge],
    node_family: Dict[int, str],
    train_frac: float = 0.85,
    val_frac: float = 0.05,
    seed: int = 0,
) -> LinkSplit:
    """Split edges so every miRNA *family* (see ``src.graph.mirna_families``)
    lies entirely within one of train/val/test -- unlike :func:`split_edges`,
    which places family members on both sides and lets a model "solve" test
    edges via a near-duplicate seen in train.

    ``node_family`` maps a (miRNA) node index to its family id; nodes absent
    from the mapping (non-miRNA endpoints) are not family-constrained. When
    an edge's two endpoints belong to families assigned to different
    partitions, the more eval-strict partition wins (test > val > train) so
    the disjointness guarantee holds for every edge landing in val/test, at
    the cost of dropping a small number of conflicting edges from train
    rather than ever leaking a family across the train/eval boundary.
    Edges touching no family-mapped node fall back to a plain random
    assignment at the same target fractions.
    """
    rng = np.random.default_rng(seed)
    items = list(edges)

    family_weight: Dict[str, int] = {}
    for u, v, _ in items:
        for n in (u, v):
            fam = node_family.get(n)
            if fam is not None:
                family_weight[fam] = family_weight.get(fam, 0) + 1

    family_partition = (
        assign_family_partitions(family_weight, train_frac, val_frac, rng)
        if family_weight
        else {}
    )

    free_edges: List[Edge] = []
    buckets: Dict[str, List[Edge]] = {"train": [], "val": [], "test": []}
    for u, v, r in items:
        fams = {node_family[n] for n in (u, v) if n in node_family}
        if not fams:
            free_edges.append((u, v, r))
            continue
        parts = {family_partition[f] for f in fams}
        winner = min(parts, key=lambda p: _PARTITION_PRIORITY[p])
        buckets[winner].append((u, v, r))

    if free_edges:
        free_split = split_edges(free_edges, train_frac=train_frac, val_frac=val_frac, seed=seed)
        buckets["train"].extend(free_split.train)
        buckets["val"].extend(free_split.val)
        buckets["test"].extend(free_split.test)

    all_pos = {_canonical(u, v) for u, v, _ in items}
    train_pos = {_canonical(u, v) for u, v, _ in buckets["train"]}
    return LinkSplit(
        train=buckets["train"], val=buckets["val"], test=buckets["test"],
        train_pos=train_pos, all_pos=all_pos,
    )


def _node_degrees(edges: Iterable[Edge], num_nodes: int) -> np.ndarray:
    deg = np.zeros(num_nodes, dtype=np.int64)
    for u, v, _ in edges:
        deg[u] += 1
        deg[v] += 1
    return deg


def sample_negatives(
    num_nodes: int,
    n_samples: int,
    forbidden: Set[Tuple[int, int]],
    rng: np.random.Generator,
    degrees: np.ndarray | None = None,
    hard_frac: float = 0.0,
    src_nodes: Optional[np.ndarray] = None,
    dst_nodes: Optional[np.ndarray] = None,
) -> List[Tuple[int, int]]:
    """Sample non-edges; optionally degree-matched hard and/or type-constrained.

    When ``src_nodes``/``dst_nodes`` are given the negatives are drawn from that
    bipartite pool (e.g. RNA x disease for RNA-disease link prediction); each
    returned pair is ``(src, dst)`` with ``src`` from ``src_nodes``.  Otherwise
    both endpoints are drawn from ``range(num_nodes)``.
    """
    typed = src_nodes is not None and dst_nodes is not None
    src_pool = src_nodes if typed else np.arange(num_nodes)
    dst_pool = dst_nodes if typed else np.arange(num_nodes)
    if len(src_pool) == 0 or len(dst_pool) == 0:
        return []

    out: List[Tuple[int, int]] = []
    seen: Set[Tuple[int, int]] = set()
    n_hard = int(n_samples * hard_frac) if degrees is not None else 0

    def _accept(u: int, v: int) -> None:
        pair = _canonical(u, v)
        if u == v or pair in forbidden or pair in seen:
            return
        seen.add(pair)
        out.append((u, v))

    if n_hard > 0 and degrees is not None:
        sp = degrees[src_pool].astype(np.float64)
        dp = degrees[dst_pool].astype(np.float64)
        sp = sp / sp.sum() if sp.sum() > 0 else None
        dp = dp / dp.sum() if dp.sum() > 0 else None
        attempts = 0
        while len(out) < n_hard and attempts < n_hard * 50:
            attempts += 1
            u = int(rng.choice(src_pool, p=sp))
            v = int(rng.choice(dst_pool, p=dp))
            _accept(u, v)

    attempts = 0
    while len(out) < n_samples and attempts < n_samples * 50:
        attempts += 1
        u = int(rng.choice(src_pool))
        v = int(rng.choice(dst_pool))
        _accept(u, v)
    return out[:n_samples]


def degree_bins(
    degrees: np.ndarray,
    base: float = 2.0,
    strategy: str = "log",
    n_quantile_bins: int = 20,
) -> np.ndarray:
    """Assign each node a degree bin under ``strategy`` ("log" or "quantile").

    Log-base-``base`` spacing keeps hubs (degree in the hundreds) from sharing
    a bin with the long tail of degree-1 nodes. On this graph (median degree 1,
    a heavy hub tail), log-base-2 spacing still leaves the bulk of nodes in
    bins 0-2, coarse enough that a matched-negative popularity baseline can
    still separate degree within a bin (measured: H@1 0.134 vs ~0.0099 chance
    under degree_and_type_matched ranking). "quantile" instead assigns nodes
    to ``n_quantile_bins`` equal-count rank buckets, giving every bin the same
    number of candidate nodes regardless of how skewed the raw distribution is
    -- a strictly finer-grained match for popularity than any fixed log base
    can give on a heavy-tailed distribution.
    """
    deg = np.asarray(degrees, dtype=np.float64)
    if strategy == "quantile":
        n = deg.shape[0]
        if n == 0:
            return np.zeros(0, dtype=np.int64)
        order = np.argsort(deg, kind="stable")
        ranks = np.empty(n, dtype=np.int64)
        ranks[order] = np.arange(n, dtype=np.int64)
        bins = (ranks * n_quantile_bins) // max(n, 1)
        return np.clip(bins, 0, n_quantile_bins - 1)
    if strategy != "log":
        raise ValueError(f"unknown degree_bins strategy {strategy!r}; use 'log' or 'quantile'")
    return np.floor(np.log(deg + 1.0) / np.log(base)).astype(np.int64)


def _candidate_buckets(
    pool: np.ndarray,
    node_type: Optional[np.ndarray],
    bins: Optional[np.ndarray],
) -> Dict[Tuple[int, int], np.ndarray]:
    """Group pool nodes by (type, degree-bin); -1 means that axis is unused."""
    keys: Dict[Tuple[int, int], List[int]] = {}
    for node in pool:
        t = int(node_type[node]) if node_type is not None else -1
        b = int(bins[node]) if bins is not None else -1
        keys.setdefault((t, b), []).append(int(node))
    return {k: np.array(v, dtype=np.int64) for k, v in keys.items()}


def sample_matched_negatives(
    pos_edges: Sequence[Edge],
    forbidden: Set[Tuple[int, int]],
    rng: np.random.Generator,
    pool: np.ndarray,
    node_type: Optional[np.ndarray] = None,
    degrees: Optional[np.ndarray] = None,
    neg_per_pos: int = 1,
    max_tries: int = 40,
    degree_bin_strategy: str = "log",
    degree_bin_quantiles: int = 20,
) -> List[Tuple[int, int, int]]:
    """Corrupt one endpoint per positive, matching type and/or degree.

    Uniformly sampled negatives make link prediction trivially solvable by node
    degree and node type: a random RNA pair is almost always two low-degree
    nodes of the same type, while positives are hub-attached and cross-type.
    Matching the replacement endpoint's type and degree bin to the endpoint it
    replaces removes that shortcut, so the score has to come from the pair.

    Returns ``(u, v, relation)`` triples.  ``node_type``/``degrees`` may each be
    None, giving type-only, degree-only, or uniform (both None) corruption.
    """
    if len(pool) == 0:
        return []
    bins = (
        degree_bins(degrees, strategy=degree_bin_strategy, n_quantile_bins=degree_bin_quantiles)
        if degrees is not None
        else None
    )
    buckets = _candidate_buckets(pool, node_type, bins)

    out: List[Tuple[int, int, int]] = []
    seen: Set[Tuple[int, int]] = set()
    for u, v, rel in pos_edges:
        for _ in range(neg_per_pos):
            for _try in range(max_tries):
                corrupt_tail = bool(rng.integers(2))
                keep, replace = (u, v) if corrupt_tail else (v, u)
                t = int(node_type[replace]) if node_type is not None else -1
                b = int(bins[replace]) if bins is not None else -1
                cand = buckets.get((t, b))
                if cand is None or cand.size == 0:
                    cand = pool
                new = int(cand[rng.integers(cand.size)])
                pair = _canonical(keep, new)
                if new == keep or pair in forbidden or pair in seen:
                    continue
                seen.add(pair)
                out.append((keep, new, rel) if corrupt_tail else (new, keep, rel))
                break
    return out


def build_labeled_split(
    pos_edges: List[Edge],
    num_nodes: int,
    all_pos: Set[Tuple[int, int]],
    neg_ratio: int,
    hard_frac: float,
    train_degrees: np.ndarray | None,
    rng: np.random.Generator,
    default_relation: int = 0,
    src_nodes: Optional[np.ndarray] = None,
    dst_nodes: Optional[np.ndarray] = None,
    match_type: Optional[np.ndarray] = None,
    match_degrees: Optional[np.ndarray] = None,
    matched: bool = False,
    degree_bin_strategy: str = "log",
    degree_bin_quantiles: int = 20,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return u, v, rel, label arrays for one split (pos + sampled neg).

    Negatives inherit each positive's relation index so relation-aware decoders
    score them under the correct relation.  Pass ``src_nodes``/``dst_nodes`` to
    constrain negatives to a bipartite pool (RNA-disease link prediction).  Set
    ``matched`` to corrupt one endpoint per positive under ``match_type`` and/or
    ``match_degrees`` instead of drawing unconditioned pairs.
    """
    if matched:
        pool = dst_nodes if dst_nodes is not None else np.arange(num_nodes)
        triples = sample_matched_negatives(
            pos_edges, all_pos, rng, pool,
            node_type=match_type, degrees=match_degrees, neg_per_pos=max(neg_ratio, 1),
            degree_bin_strategy=degree_bin_strategy, degree_bin_quantiles=degree_bin_quantiles,
        )
        negs = [(a, b) for a, b, _ in triples]
        neg_rels = np.array([r for _, _, r in triples], dtype=np.int64)
        u = np.array([e[0] for e in pos_edges] + [a for a, _ in negs], dtype=np.int64)
        v = np.array([e[1] for e in pos_edges] + [b for _, b in negs], dtype=np.int64)
        rel = np.concatenate(
            [np.array([e[2] for e in pos_edges], dtype=np.int64), neg_rels]
        ).astype(np.int64)
        y = np.array([1] * len(pos_edges) + [0] * len(negs), dtype=np.float32)
        return u, v, rel, y

    n_neg = max(len(pos_edges) * neg_ratio, len(pos_edges))
    negs = sample_negatives(
        num_nodes, n_neg, all_pos, rng, degrees=train_degrees, hard_frac=hard_frac,
        src_nodes=src_nodes, dst_nodes=dst_nodes,
    )
    # Assign negatives a relation drawn from the positive relation distribution.
    if pos_edges:
        pos_rels = np.array([e[2] for e in pos_edges], dtype=np.int64)
        neg_rels = rng.choice(pos_rels, size=len(negs)) if len(negs) else np.array([], dtype=np.int64)
    else:
        neg_rels = np.full(len(negs), default_relation, dtype=np.int64)
    u = np.array([e[0] for e in pos_edges] + [a for a, _ in negs], dtype=np.int64)
    v = np.array([e[1] for e in pos_edges] + [b for _, b in negs], dtype=np.int64)
    rel = np.concatenate(
        [np.array([e[2] for e in pos_edges], dtype=np.int64), neg_rels]
    ).astype(np.int64) if (pos_edges or len(negs)) else np.array([], dtype=np.int64)
    y = np.array([1] * len(pos_edges) + [0] * len(negs), dtype=np.float32)
    return u, v, rel, y
