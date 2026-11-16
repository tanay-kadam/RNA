"""Restricted RNA specificity, region routing and adaptation pilot primitives."""
from __future__ import annotations

from collections import defaultdict
import hashlib
import re
from typing import Any

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from src.models.rna_pairing import reverse_complement


def binding_intervals(sequence: str, arms: list[str], start: int, end: int) -> list[tuple[int, int]]:
    """Return unique exact seed-match intervals, retaining overlapping matches."""
    if start < 0 or end <= start: raise ValueError('invalid seed interval')
    intervals = set()
    for arm in arms:
        if len(arm) < end or set(arm[start:end]) - set('ACGU'):
            continue
        motif = reverse_complement(arm[start:end])
        offset = sequence.find(motif)
        while offset >= 0:
            intervals.add((offset, offset + len(motif)))
            offset = sequence.find(motif, offset + 1)
    return sorted(intervals)


def interval_overlap(left: list[tuple[int, int]], right: list[tuple[int, int]]) -> float:
    """Maximum intersection over union of two candidate binding interval sets."""
    return max((max(0, min(b, d) - max(a, c)) / (max(b, d) - min(a, c))
                for a, b in left for c, d in right), default=0.0)


def region_neighborhoods(pairs: np.ndarray, edges: np.ndarray, sequences: list[str],
                         arms: list[list[str]], limit: int, start: int, end: int,
                         seed: int) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Construct label-free query-specific location weights on training topology."""
    if limit < 1 or np.any(pairs < 0) or np.any(edges < 0):
        raise ValueError('invalid neighbor limit or node index')
    neighbors: dict[int, list[int]] = defaultdict(list)
    for a, b in edges:
        neighbors[int(a)].append(int(b)); neighbors[int(b)].append(int(a))
    selected = {}
    for node, values in neighbors.items():
        selected[node] = sorted(set(values), key=lambda v: hashlib.sha256(f'{seed}:{node}:{v}'.encode()).digest())[:limit]
    indexes = np.zeros((len(pairs), 2, limit), dtype=np.int64)
    mask = np.zeros(indexes.shape, dtype=bool)
    overlap = np.zeros(indexes.shape, dtype=np.float32)
    shuffled = np.zeros_like(overlap)
    cache: dict[tuple[int, int], list[tuple[int, int]]] = {}
    rng = np.random.default_rng(seed)

    def sites(target: int, guide: int) -> list[tuple[int, int]]:
        key = target, guide
        if key not in cache:
            cache[key] = binding_intervals(sequences[target], arms[guide], start, end)
        return cache[key]

    for row, (a, b) in enumerate(pairs):
        for direction, (query, target) in enumerate([(int(a), int(b)), (int(b), int(a))]):
            qsites = sites(target, query)
            for k, neighbor in enumerate(selected.get(target, [])):
                indexes[row, direction, k] = neighbor; mask[row, direction, k] = True
                nsites = sites(target, neighbor)
                overlap[row, direction, k] = interval_overlap(qsites, nsites)
                shifted = []
                for x, y in nsites:
                    x = int(rng.integers(max(1, len(sequences[target]) - (y - x) + 1)))
                    shifted.append((x, x + end - start))
                shuffled[row, direction, k] = interval_overlap(qsites, shifted)
    active = (overlap > 0).any(axis=(1, 2))
    return {'neighbors': indexes, 'neighbor_mask': mask, 'overlap': overlap, 'shuffled': shuffled}, {
        'pairs': len(pairs), 'with_neighbor': int(mask.any(axis=(1, 2)).sum()),
        'with_region_overlap': int(active.sum()), 'region_overlap_fraction': float(active.mean()) if len(active) else 0,
        'neighbor_limit': limit, 'location_source': 'exact canonical six-base seed matches, not verified contacts'}


def specificity_blocks(positives: np.ndarray, types: np.ndarray, forbidden: set[tuple[int, int]],
                       limit: int, attempts: int, seed: int) -> np.ndarray:
    """Sample four-distinct-node swaps with matching endpoint subtype roles."""
    rng = np.random.default_rng(seed)
    buckets: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    for a, b in positives:
        a, b = int(a), int(b)
        if (int(types[a]), a) > (int(types[b]), b): a, b = b, a
        buckets[int(types[a]), int(types[b])].append((a, b))
    eligible = [v for v in buckets.values() if len(v) >= 2]
    result, seen = [], set()
    if not eligible: return np.empty((0, 4, 2), dtype=np.int64)
    probs = np.array([len(v) for v in eligible], dtype=float); probs /= probs.sum()
    for _ in range(limit * attempts):
        pool = eligible[int(rng.choice(len(eligible), p=probs))]
        i, j = rng.choice(len(pool), 2, replace=False)
        (a, b), (c, d) = pool[i], pool[j]
        if len({a, b, c, d}) != 4: continue
        if tuple(sorted((a, d))) in forbidden or tuple(sorted((c, b))) in forbidden: continue
        key = tuple(sorted((tuple(sorted((a, b))), tuple(sorted((c, d))))))
        if key in seen: continue
        seen.add(key); result.append([[a, b], [c, d], [a, d], [c, b]])
        if len(result) == limit: break
    return np.asarray(result, dtype=np.int64).reshape(-1, 4, 2)


def block_difference(scores: np.ndarray) -> np.ndarray:
    """Cancel additive endpoint effects in a four-pair score block."""
    if scores.ndim != 2 or scores.shape[1] != 4: raise ValueError('four pair scores required')
    return scores[:, 0] + scores[:, 1] - scores[:, 2] - scores[:, 3]


def relation_components(n: int, relations: list[tuple[int, int]]) -> np.ndarray:
    """Take transitive closure of explicit sequence/processing split constraints."""
    parent = np.arange(n)
    def root(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = int(parent[a])
        return a
    for a, b in relations:
        if not 0 <= a < n or not 0 <= b < n: raise ValueError('relation index out of range')
        a, b = root(a), root(b)
        parent[max(a, b)] = min(a, b)
    return np.array([root(i) for i in range(n)])


def parse_structure(row: dict[str, str]) -> list[float]:
    """Validate the source's exon-count and length annotations."""
    count = int(row['n_exons'])
    lengths = [int(v) for v in row['exon_length'].split(',') if v]
    begin, end = int(row['start']), int(row['end'])
    if count != len(lengths) or not lengths or min(lengths) <= 0 or begin < 0 or end <= begin:
        raise ValueError('inconsistent gene structure')
    return [np.log1p(end - begin), np.log1p(sum(lengths)), np.log1p(count), float(row['strand'] == '+')]


def transcript_accessions(text: str) -> set[str]:
    """Extract stable Ensembl/RNAcentral identifiers without substring matching."""
    return set(re.findall(r'ENSG\d+|ENST\d+|URS[0-9A-F]+', text.upper()))


class RegionPredictor(nn.Module):
    """Equal-width whole-RNA versus query-location-routed neighborhood model."""
    def __init__(self, dim: int, hidden: int, channels: int, dropout: float,
                 mode: str, floor: float) -> None:
        super().__init__()
        self.mode, self.floor = mode, floor
        self.projection = nn.Linear(dim, hidden)
        self.graph = nn.Linear(hidden * 2, hidden)
        self.attention = nn.Linear(hidden, hidden, bias=False)
        self.decoder = nn.Sequential(nn.Linear(hidden * 6 + channels, hidden), nn.ReLU(),
                                     nn.Dropout(dropout), nn.Linear(hidden, 1))

    def forward(self, x: torch.Tensor, adjacency: torch.Tensor, pairs: torch.Tensor,
                channels: torch.Tensor, neighbors: torch.Tensor, mask: torch.Tensor,
                overlap: torch.Tensor, shuffled: torch.Tensor) -> torch.Tensor:
        z = F.relu(self.projection(x))
        global_context = torch.sparse.mm(adjacency, z) if self.mode != 'no_graph' else torch.zeros_like(z)
        h = F.relu(self.graph(torch.cat([z, global_context], 1)))
        a, b = h[pairs[:, 0]], h[pairs[:, 1]]
        ns = z[neighbors]
        q = z[pairs].unsqueeze(2)
        logits = (self.attention(q) * ns).sum(-1) / z.shape[1] ** .5
        if self.mode in {'region', 'shuffled'}:
            locations = overlap if self.mode == 'region' else shuffled
            active = locations.max(-1, keepdim=True).values > 0
            logits = logits + torch.where(active, torch.log(locations + self.floor), torch.zeros_like(locations))
        if self.mode in {'pooled', 'no_graph'}: logits = logits * 0
        logits = logits.masked_fill(~mask, -1e4)
        weights = logits.softmax(-1) * mask
        weights = weights / weights.sum(-1, keepdim=True).clamp_min(1e-8)
        context = (weights.unsqueeze(-1) * ns).sum(2)
        if self.mode == 'no_graph': context = context * 0
        c, d = context[:, 0], context[:, 1]
        features = torch.cat([a * b, (a - b).abs(), a * c + b * d,
                              (a - c).abs() + (b - d).abs(), c * d, (c - d).abs(), channels], 1)
        return self.decoder(features).squeeze(1)


class PairScorer(nn.Module):
    """Shared small pair scorer for ordinary and conditional objectives."""
    def __init__(self, dim: int, hidden: int, dropout: float, linear: bool = False) -> None:
        super().__init__()
        self.network = nn.Linear(dim, 1, bias=False) if linear else nn.Sequential(
            nn.Linear(dim, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.network(x).squeeze(-1)


class SupportPredictor(nn.Module):
    """Bounded residual support adaptation with an exact zero-support fallback."""
    def __init__(self, dim: int, hidden: int, mode: str) -> None:
        super().__init__(); self.mode = mode
        self.attention = nn.Sequential(nn.Linear(dim, hidden), nn.ReLU(), nn.Linear(hidden, 1))
        self.gate = nn.Sequential(nn.Linear(dim, hidden), nn.ReLU(), nn.Linear(hidden, 1))
        self.output = nn.Linear(dim, 1, bias=False)

    def forward(self, prior: torch.Tensor, support: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        if self.mode == 'nearest':
            logits = support[:, :, 0] * 20
        elif self.mode in {'attention', 'reliable'}:
            logits = self.attention(support).squeeze(-1)
        else:
            logits = support[:, :, 0] * 0
        logits = logits.masked_fill(~mask, -1e4)
        weights = logits.softmax(-1) * mask
        weights = weights / weights.sum(-1, keepdim=True).clamp_min(1e-8)
        if self.mode == 'reliable': weights = weights * torch.sigmoid(self.gate(support).squeeze(-1))
        pooled = (weights.unsqueeze(-1) * support).sum(1)
        if self.mode == 'shrinkage':
            count = mask.sum(1, keepdim=True)
            pooled = pooled * count / (count + 2)
        return prior + torch.tanh(self.output(pooled).squeeze(-1)) * mask.any(1)
