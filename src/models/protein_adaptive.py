"""Two-stage finite-population correction of frozen protein-model scores."""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import re
from typing import Callable

import numpy as np

AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"


def validate_variant(wild_type: str, sequence: str, mutation: str) -> tuple[int, ...]:
    """Require exact agreement between a substitution label and sequence edits."""
    if len(sequence) != len(wild_type) or not set(sequence + wild_type) <= set(AMINO_ACIDS):
        raise ValueError("noncanonical or unequal-length protein")
    positions = []
    reconstructed = list(wild_type)
    for token in mutation.split(":"):
        match = re.fullmatch(r"([ACDEFGHIKLMNPQRSTVWY])(\d+)([ACDEFGHIKLMNPQRSTVWY])", token)
        if match is None:
            raise ValueError("invalid mutation label")
        old, number, new = match.groups()
        position = int(number) - 1
        if position < 0 or position >= len(wild_type) or wild_type[position] != old or old == new:
            raise ValueError("mutation disagrees with wild type")
        if position in positions:
            raise ValueError("repeated mutation position")
        positions.append(position)
        reconstructed[position] = new
    if "".join(reconstructed) != sequence:
        raise ValueError("mutation disagrees with mutated sequence")
    return tuple(sorted(positions))


@dataclass
class QueryOracle:
    """Reveal requested entries only; charge each unique non-WT-alias once."""

    values: np.ndarray
    mutations: list[tuple[int, ...]]

    def __post_init__(self) -> None:
        self.seen: set[tuple[int, int]] = set()
        self.charged = 0

    def query(self, variant: int, positions: np.ndarray) -> np.ndarray:
        """Return observations and update the unique masked-input count."""
        for position in positions:
            key = (variant, int(position))
            if key not in self.seen:
                self.seen.add(key)
                alias = len(self.mutations[variant]) == 1 and position == self.mutations[variant][0]
                self.charged += int(not alias)
        return self.values[variant, positions].copy()


def make_strata(length: int, mutations: tuple[int, ...], near: int, middle: int,
                stratified: bool) -> list[np.ndarray]:
    """Partition nonmutated positions, preserving finite-population identity."""
    positions = np.array([i for i in range(length) if i not in mutations], dtype=int)
    if not stratified:
        return [positions] if len(positions) else []
    distances = np.min(abs(positions[:, None] - np.array(mutations)[None, :]), axis=1)
    return [group for group in [positions[distances <= near],
            positions[(distances > near) & (distances <= middle)],
            positions[distances > middle]] if len(group)]


def two_stage_total(pilot: np.ndarray, fresh: np.ndarray, population_size: int) -> float:
    """Conditionally unbiased total after an adaptively chosen fresh sample size."""
    remaining = population_size - len(pilot)
    if remaining < 0 or len(fresh) > remaining or (remaining and not len(fresh)):
        raise ValueError("invalid finite-population samples")
    return float(pilot.sum() + (remaining * fresh.mean() if remaining else 0.0))


def correct_scores(proxy: np.ndarray, mutations: list[tuple[int, ...]],
                   query: Callable[[int, np.ndarray], np.ndarray], budget: int,
                   rng: np.random.Generator, *, method: str, near: int = 4,
                   middle: int = 12, pilot_count: int = 2, variance_floor: float = 1e-4,
                   rank_strength: float = 1.0, top_fraction: float = 0.2) -> dict:
    """Allocate pilot/fresh samples without reading unrequested oracle values.

    ``query`` returns exact per-position variant-minus-WT log probabilities.
    Budget excludes a shared full WT profile and includes all unique mutant
    masked inputs. Single-edit mutation sites alias that shared profile.
    """
    n, length = proxy.shape
    methods = {"uniform_exact", "uniform_residual", "stratified_equal", "neyman", "rank_uniform", "proposed"}
    if method not in methods or not n or not length or len(mutations) != n or not np.isfinite(proxy).all():
        raise ValueError("invalid score population")
    stratified = method in {"stratified_equal", "neyman", "proposed"}
    exact_only = method == "uniform_exact"
    residual_proxy = np.zeros_like(proxy) if exact_only else proxy
    fixed_totals = np.zeros(n)
    groups = []
    spent = 0
    for v, edits in enumerate(mutations):
        sites = np.array(edits, dtype=int)
        observed = query(v, sites) - residual_proxy[v, sites]
        fixed_totals[v] = observed.sum()
        spent += len(sites) if len(sites) != 1 else 0
        for positions in make_strata(length, edits, near, middle, stratified):
            order = rng.permutation(positions)
            p = min(pilot_count, len(order))
            pilot = query(v, order[:p]) - residual_proxy[v, order[:p]]
            spent += p
            rest = order[p:]
            variance = float(np.var(pilot, ddof=1)) if len(pilot) > 1 else variance_floor
            groups.append({"v": v, "pilot": pilot, "rest": rest, "size": len(order),
                           "variance": max(variance, variance_floor), "fresh_n": int(bool(len(rest)))})
    spent += sum(g["fresh_n"] for g in groups)
    if spent > budget:
        raise ValueError(f"budget {budget} below mandatory two-stage cost {spent}")
    provisional = fixed_totals.copy() + residual_proxy.sum(axis=1)
    uncertainty = np.zeros(n)
    for g in groups:
        provisional[g["v"]] += g["size"] * g["pilot"].mean()
        uncertainty[g["v"]] += len(g["rest"]) ** 2 * g["variance"] / max(len(g["pilot"]), 1)
    provisional /= length
    uncertainty = np.sqrt(uncertainty) / length
    k = max(1, int(np.ceil(top_fraction * n)))
    cutoff = np.sort(provisional)[-k]
    scale = np.maximum(uncertainty, np.std(provisional) * 0.05 + 1e-8)
    rank_weights = 1 + rank_strength * np.exp(-0.5 * ((provisional - cutoff) / scale) ** 2)
    weights = np.ones(n)
    if method in {"proposed", "rank_uniform"}:
        weights = rank_weights
    allocations = np.zeros(n, dtype=int)
    for g in groups:
        allocations[g["v"]] += len(g["pilot"]) + g["fresh_n"]
    # Only pilot outcomes influence this allocation. Fresh values remain sealed.
    equal = method in {"uniform_exact", "uniform_residual", "stratified_equal"}
    by_variant = {v: [i for i, g in enumerate(groups) if g["v"] == v] for v in range(n)}
    versions = np.zeros(len(groups), dtype=int)
    heap = []

    def push(index: int) -> None:
        g = groups[index]
        size, count, v = len(g["rest"]), g["fresh_n"], g["v"]
        versions[index] += 1
        if count == size:
            return
        if equal:
            priority = 1 / (allocations[v] + 1) + 1e-6 * size / (count + 1)
        else:
            variance = g["variance"] if stratified else 1.0
            priority = weights[v] * size ** 2 * variance / (count * (count + 1))
        heapq.heappush(heap, (-priority, index, versions[index]))

    for index in range(len(groups)):
        push(index)
    while spent < budget and heap:
        _, chosen, version = heapq.heappop(heap)
        if version != versions[chosen]:
            continue
        g = groups[chosen]
        g["fresh_n"] += 1
        allocations[g["v"]] += 1
        spent += 1
        for index in by_variant[g["v"]] if equal else [chosen]:
            push(index)
    total = fixed_totals.copy()
    for g in groups:
        v = g["v"]
        positions = g["rest"][:g["fresh_n"]]
        fresh = query(v, positions) - residual_proxy[v, positions]
        total[v] += two_stage_total(g["pilot"], fresh, g["size"])
    return {"scores": (residual_proxy.sum(axis=1) + total) / length,
            "charged_queries": spent, "allocation": allocations,
            "provisional": provisional, "rank_weights": weights}
