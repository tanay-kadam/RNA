"""Source-faithful human RNA/protein integration and strict pair partitions."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import gzip
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from ..datasets.npinter import iter_npinter_rows


def unique_aliases(pairs: Iterable[tuple[str, str]]) -> dict[str, str]:
    """Retain aliases mapping to exactly one source identifier."""
    candidates: dict[str, set[str]] = defaultdict(set)
    for alias, identifier in pairs:
        if alias and identifier:
            candidates[alias.casefold()].add(identifier)
    return {alias: next(iter(ids)) for alias, ids in candidates.items() if len(ids) == 1}


def read_string_physical(path: Path, min_score: int) -> list[tuple[str, str]]:
    """Read physical association pairs, removing reversed duplicates and loops."""
    pairs = set()
    with gzip.open(path, "rt") as handle:
        header = next(handle).split()
        score_col = header.index("combined_score")
        for line in handle:
            fields = line.split()
            a, b = fields[:2]
            if a != b and int(fields[score_col]) >= min_score:
                pairs.add(tuple(sorted((a, b))))
    return sorted(pairs)


def read_string_aliases(info_path: Path, alias_path: Path, proteins: set[str]) -> dict[str, str]:
    """Use only unambiguous names and aliases of retained STRING proteins."""
    def pairs() -> Iterable[tuple[str, str]]:
        for p in proteins:
            yield p, p
            yield p.removeprefix("9606."), p
        with gzip.open(info_path, "rt") as handle:
            next(handle)
            for row in csv.reader(handle, delimiter="\t"):
                if row[0] in proteins:
                    yield row[1], row[0]
        with gzip.open(alias_path, "rt") as handle:
            next(handle)
            for row in csv.reader(handle, delimiter="\t"):
                if row[0] in proteins:
                    yield row[1], row[0]
    return unique_aliases(pairs())


def read_bridges(paths: Sequence[Path], rna_aliases: dict[str, str], protein_aliases: dict[str, str],
                 organisms: set[str], rna_types: set[str]) -> tuple[list[tuple[str, str]], dict]:
    """Read NPInter RNA–protein bridges with explicit ambiguity rejection."""
    counts: Counter = Counter()
    pairs = set()
    for path in paths:
        for edge in iter_npinter_rows(path):
            if organisms and edge.organism not in organisms:
                continue
            endpoints = [(edge.mol_a_id, edge.mol_a_name, edge.mol_a_type),
                         (edge.mol_b_id, edge.mol_b_name, edge.mol_b_type)]
            if endpoints[0][2] == "protein":
                endpoints.reverse()
            rna, protein = endpoints
            if rna[2] not in rna_types or protein[2] != "protein":
                continue
            counts["source_rna_protein_rows"] += 1
            rna_ids = {rna_aliases[k.casefold()] for k in rna[:2] if k.casefold() in rna_aliases}
            pro_ids = {protein_aliases[k.casefold()] for k in protein[:2] if k.casefold() in protein_aliases}
            if len(rna_ids) != 1:
                counts["unresolved_or_conflicting_rna"] += 1
                continue
            if len(pro_ids) != 1:
                counts["unresolved_or_conflicting_protein"] += 1
                continue
            pairs.add((next(iter(rna_ids)), next(iter(pro_ids))))
            counts["mapped_rows"] += 1
    counts["unique_bridges"] = len(pairs)
    return sorted(pairs), dict(counts)


@dataclass
class PairPartition:
    """Indices of pair-disjoint positives and node-disjoint cold groups."""
    train: np.ndarray
    val: np.ndarray
    test: np.ndarray
    dropped: np.ndarray
    val_nodes: np.ndarray
    test_nodes: np.ndarray


def partition_pairs(edges: np.ndarray, candidates: np.ndarray, split: str, seed: int,
                    train_frac: float, val_frac: float, cold_val_frac: float,
                    cold_test_frac: float) -> PairPartition:
    """Partition unique unordered pairs; separate cold validation/test entities."""
    canonical = np.sort(edges, axis=1)
    if len(np.unique(canonical, axis=0)) != len(edges):
        raise ValueError("canonicalize and deduplicate unordered pairs before splitting")
    rng = np.random.default_rng(seed)
    empty = np.array([], dtype=np.int64)
    if split == "random":
        order = rng.permutation(len(edges))
        nt, nv = int(len(edges) * train_frac), int(len(edges) * val_frac)
        return PairPartition(order[:nt], order[nt:nt + nv], order[nt + nv:], empty, empty, empty)
    if split != "cold_node":
        raise ValueError(f"unsupported split {split}")
    nodes = rng.permutation(np.sort(candidates))
    nv = max(1, int(len(nodes) * cold_val_frac))
    nt = max(1, int(len(nodes) * cold_test_frac))
    val_nodes, test_nodes = nodes[:nv], nodes[nv:nv + nt]
    val = np.isin(edges, val_nodes).any(axis=1)
    test = np.isin(edges, test_nodes).any(axis=1)
    return PairPartition(np.flatnonzero(~(val | test)), np.flatnonzero(val & ~test),
                         np.flatnonzero(test & ~val), np.flatnonzero(val & test), val_nodes, test_nodes)


def average_ranks(positive_scores: np.ndarray, negative_scores: np.ndarray) -> np.ndarray:
    """Average optimistic and pessimistic ranks, as in OGB's MRR evaluator."""
    return 1.0 + (negative_scores > positive_scores[:, None]).sum(axis=1) + 0.5 * (
        negative_scores == positive_scores[:, None]).sum(axis=1)


def sample_candidates(positives: np.ndarray, node_types: np.ndarray, degrees: np.ndarray,
                      forbidden: set[tuple[int, int]], allowed: np.ndarray,
                      cold_nodes: np.ndarray, count: int, seed: int,
                      n_bins: int, matched: bool = True) -> tuple[np.ndarray, np.ndarray, dict]:
    """Sample unique filtered candidates without silent type/degree fallback.

    Hold the same cold endpoint fixed for a cold query, preventing negatives
    from encoding an easier warm-versus-cold distinction.
    """
    rng = np.random.default_rng(seed)
    boundaries = np.unique(np.quantile(degrees[allowed], np.linspace(0, 1, n_bins + 1)))
    bins = np.searchsorted(boundaries[1:-1], degrees, side="right")
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for node in allowed:
        buckets[(int(node_types[node]), int(bins[node]) if matched else -1)].append(int(node))
    cold = set(cold_nodes.tolist())
    kept, rows = [], []
    shortfall = 0
    for a, b in positives:
        a, b = int(a), int(b)
        if b in cold and a not in cold:
            a, b = b, a
        elif not cold and rng.integers(2):
            a, b = b, a
        pool = np.array(buckets.get((int(node_types[b]), int(bins[b]) if matched else -1), []), dtype=np.int64)
        valid = [int(w) for w in pool if w != a and (not cold or ((int(w) in cold) == (b in cold)))
                 and tuple(sorted((a, int(w)))) not in forbidden]
        if len(valid) < count:
            shortfall += 1
            continue
        chosen = rng.choice(valid, size=count, replace=False)
        kept.append((a, b))
        rows.append(np.stack([np.full(count, a), chosen], axis=1))
    return (np.array(kept, dtype=np.int64).reshape(-1, 2),
            np.array(rows, dtype=np.int64).reshape(-1, count, 2),
            {"requested": len(positives), "retained": len(kept), "shortfall": shortfall,
             "negatives_per_query": count})
