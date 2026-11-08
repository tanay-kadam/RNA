"""Sequence-covered graph construction and locked protein-transfer protocols."""
from __future__ import annotations

import hashlib
from typing import Any

import numpy as np

from src.graph.joint import PairPartition, partition_pairs, sample_candidates


def induce_covered_graph(data: dict[str, np.ndarray], rna_mask: np.ndarray,
                        protein_mask: np.ndarray) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Retain covered nodes and induced unique edges, preserving RNA-first order."""
    if rna_mask.ndim != 1 or protein_mask.ndim != 1:
        raise ValueError("coverage masks must be one dimensional")
    if rna_mask.dtype != bool or protein_mask.dtype != bool:
        raise ValueError("coverage masks must have boolean dtype")
    mask = np.concatenate([rna_mask, protein_mask])
    types = data["types"]
    if len(types) != len(mask) or len(data["subtypes"]) != len(mask):
        raise ValueError("coverage rows do not match node rows")
    if not (np.all(types[:len(rna_mask)] == 0) and np.all(types[len(rna_mask):] == 1)):
        raise ValueError("expected RNA rows followed by protein rows")
    retained = np.flatnonzero(mask)
    remap = np.full(len(mask), -1, dtype=np.int64)
    remap[retained] = np.arange(len(retained))
    result = {"types": types[retained], "subtypes": data["subtypes"][retained]}
    for key in ("rri", "rpi", "ppi"):
        edges = data[key]
        if edges.ndim != 2 or edges.shape[1] != 2 or edges.dtype.kind not in "iu":
            raise ValueError(f"invalid {key} edge array")
        if edges.size and (edges.min() < 0 or edges.max() >= len(mask)):
            raise ValueError(f"out-of-range {key} node")
        canonical = np.sort(edges, axis=1)
        if np.any(canonical[:, 0] == canonical[:, 1]) or len(np.unique(canonical, axis=0)) != len(edges):
            raise ValueError(f"self or duplicate {key} pair")
        endpoint_types = types[canonical]
        expected = {"rri": (0, 0), "rpi": (0, 1), "ppi": (1, 1)}[key]
        if len(edges) and not np.all(endpoint_types == expected):
            raise ValueError(f"incorrect endpoint domains for {key}")
        result[key] = remap[canonical[mask[canonical].all(axis=1)]]
    return result, retained


def exact_sequence_groups(resolved: dict[str, dict[str, Any]], old_rna_ids: np.ndarray,
                          max_length: int | None = None) -> np.ndarray:
    """Group exact normalized encoder inputs, without claiming homology clustering."""
    if max_length is not None and max_length <= 0:
        raise ValueError("encoder input length must be positive")
    groups = []
    for node in old_rna_ids:
        sequence = "".join(resolved.get(str(int(node)), {}).get("sequence", "").upper().split()).replace("T", "U")
        if not sequence:
            raise ValueError(f"covered RNA {node} has no resolved sequence")
        groups.append(hashlib.sha256(sequence[:max_length].encode("ascii")).hexdigest())
    return np.asarray(groups, dtype="U64")


def partition_sequence_groups(edges: np.ndarray, groups: np.ndarray, seed: int,
                              val_fraction: float, test_fraction: float) -> PairPartition:
    """Hold entire exact-sequence groups out of labels and auxiliary topology."""
    if not (0 < val_fraction < 1 and 0 < test_fraction < 1 and val_fraction + test_fraction < 1):
        raise ValueError("invalid cold group fractions")
    unique = np.unique(groups)
    if len(unique) < 3:
        raise ValueError("at least three distinct sequence groups are required")
    unique = np.random.default_rng(seed).permutation(unique)
    nv, nt = max(1, int(len(unique) * val_fraction)), max(1, int(len(unique) * test_fraction))
    if nv + nt >= len(unique):
        raise ValueError("no training sequence groups remain")
    val_nodes = np.flatnonzero(np.isin(groups, unique[:nv]))
    test_nodes = np.flatnonzero(np.isin(groups, unique[nv:nv + nt]))
    val, test = np.isin(edges, val_nodes).any(axis=1), np.isin(edges, test_nodes).any(axis=1)
    return PairPartition(np.flatnonzero(~(val | test)), np.flatnonzero(val & ~test),
                         np.flatnonzero(test & ~val), np.flatnonzero(val & test), val_nodes, test_nodes)


def shuffle_bridges(edges: np.ndarray, seed: int, multiplier: int) -> np.ndarray:
    """Bipartite double-edge swaps preserve both endpoint degree sequences."""
    if multiplier < 0:
        raise ValueError("swap multiplier must be nonnegative")
    out = edges.copy()
    if multiplier == 0 or len(edges) == 0:
        return out
    if len(edges) < 2:
        raise ValueError("cannot swap fewer than two bridges")
    pool = {tuple(map(int, row)) for row in out}
    if len(pool) != len(out):
        raise ValueError("bridge pairs must be unique")
    rng = np.random.default_rng(seed)
    wanted, successful = len(out) * multiplier, 0
    for _ in range(wanted * 50):
        i, j = rng.choice(len(out), 2, replace=False)
        a, b = map(int, out[i])
        c, d = map(int, out[j])
        if a == c or b == d or (a, d) in pool or (c, b) in pool:
            continue
        pool.remove((a, b))
        pool.remove((c, d))
        pool.update(((a, d), (c, b)))
        out[i], out[j] = (a, d), (c, b)
        successful += 1
        if successful == wanted:
            return out
    raise ValueError(f"only {successful}/{wanted} degree-preserving bridge swaps possible")


def build_transfer_protocol(data: dict[str, np.ndarray], groups: np.ndarray, ex: dict[str, Any],
                            split: str, seed: int) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Construct disjoint structure/supervision and matched saved candidates."""
    edges = data["rri"]
    nrna = int((data["types"] == 0).sum())
    if len(groups) != nrna:
        raise ValueError("sequence group rows do not match RNA nodes")
    if split == "cold_sequence":
        part = partition_sequence_groups(edges, groups, seed, ex["cold_val_frac"], ex["cold_test_frac"])
    elif split == "random":
        part = partition_pairs(edges, np.arange(nrna), split, seed, ex["train_frac"], ex["val_frac"],
                               ex["cold_val_frac"], ex["cold_test_frac"])
    else:
        raise ValueError(f"unsupported transfer split: {split}")
    if not 0 < ex["message_passing_fraction"] < 1:
        raise ValueError("message-passing fraction must be between zero and one")
    shuffled = np.random.default_rng(seed + 701).permutation(part.train)
    cut = int(len(shuffled) * ex["message_passing_fraction"])
    if cut == 0 or cut == len(shuffled):
        raise ValueError("empty training structure or supervision")
    structure, supervised = edges[shuffled[:cut]], edges[shuffled[cut:]]
    held = np.concatenate([part.val_nodes, part.test_nodes])
    warm = np.setdiff1d(np.arange(nrna), held)
    _, subtypes = np.unique(data["subtypes"], return_inverse=True)
    degree = np.bincount(structure.ravel(), minlength=len(data["types"])).astype(float)
    arrays = {"message_rri": structure, "supervised_positive": supervised,
              "val_nodes": part.val_nodes, "test_nodes": part.test_nodes,
              "dropped_positive": edges[part.dropped], "warm_nodes": warm,
              "degree": degree, "subtype_ids": subtypes}
    for key in ("rpi", "ppi"):
        arrays["message_" + key] = data[key][~np.isin(data[key], held).any(axis=1)]
    arrays["shuffled_rpi"] = shuffle_bridges(arrays["message_rpi"], seed + 900, ex["bridge_swap_multiplier"])
    forbidden = {tuple(map(int, row)) for row in np.sort(edges, axis=1)}
    blocked = set(forbidden)
    metadata: dict[str, Any] = {"split": split, "seed": seed, "candidates": {},
        "positive_counts": {"training_total": len(part.train), "message_passing": len(structure),
                            "supervision": len(supervised), "validation": len(part.val), "test": len(part.test),
                            "dropped_cross_cold": len(part.dropped)},
        "cold_nodes": {"validation": len(part.val_nodes), "test": len(part.test_nodes)},
        "exact_sequence_groups": len(np.unique(groups)), "grouping": "exact normalized encoder-input sequence, not homology"}
    for key, positives, cold in [("train", supervised, np.array([], dtype=np.int64)),
                                  ("val", edges[part.val], part.val_nodes),
                                  ("test", edges[part.test], part.test_nodes)]:
        allowed = warm if key == "train" else np.concatenate([warm, cold])
        pos, neg, counts = sample_candidates(positives, subtypes, degree, blocked, allowed, cold, 1,
                                            seed + {"train": 100, "val": 200, "test": 300}[key], ex["degree_bins"])
        if len(pos) == 0:
            raise ValueError(f"no retained {key} classification pairs")
        arrays[key + "_pairs"] = np.concatenate([pos, neg[:, 0]])
        arrays[key + "_labels"] = np.concatenate([np.ones(len(pos)), np.zeros(len(pos))]).astype(np.float32)
        metadata["candidates"][key] = counts
        blocked.update(tuple(sorted(map(int, row))) for row in neg[:, 0])
    rng = np.random.default_rng(seed + 500)
    queries = edges[part.test]
    if len(queries) > ex["ranking_queries"]:
        queries = queries[rng.choice(len(queries), ex["ranking_queries"], replace=False)]
    pos, neg, counts = sample_candidates(queries, subtypes, degree, blocked, np.concatenate([warm, part.test_nodes]),
        part.test_nodes, ex["ranking_negatives"], seed + 600, ex["ranking_degree_bins"])
    arrays["ranking_positive"], arrays["ranking_negative"] = pos, neg
    metadata["candidates"]["ranking"] = counts
    return arrays, metadata
