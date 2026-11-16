"""Assay-specific module parsing and constrained energetic corrections."""
from __future__ import annotations

import re
from typing import Any

import numpy as np
import torch
from torch import nn


def canonical_module(name: str) -> str:
    """Map the publisher's C/I identifiers to the S/M table identifiers."""
    if re.fullmatch(r'C\d+', name):
        return 'S' + name[1:]
    if re.fullmatch(r'I\d+', name):
        return 'M' + name[1:]
    return name


def parse_valve_modules(fasta: str, gff: str) -> dict[str, str]:
    """Read one-based inclusive module intervals and the source's empty-part sentinel."""
    sequence = ''.join(line.strip() for line in fasta.splitlines() if not line.startswith('>')).upper()
    result = {}
    for line in gff.splitlines():
        if not line or line.startswith('#'):
            continue
        fields = line.split('\t')
        if len(fields) != 9:
            raise ValueError('GFF row does not have nine columns')
        names = re.findall(r'(?:^|;)Name=([^;]+)', fields[8])
        if not names:
            continue
        name = canonical_module(names[0])
        if not re.fullmatch(r'[SMT]\d+', name):
            continue
        start, end = int(fields[3]), int(fields[4])
        if end == start - 1 and name in {'S00', 'M00'}:
            result[name] = ''
            continue
        if start < 1 or end < start or end > len(sequence):
            raise ValueError('module interval outside plasmid')
        result[name] = sequence[start - 1:end]
    return result


class FunctionalRegressor(nn.Module):
    """Match direct neural controls to restricted boundary/energetic operators."""

    def __init__(self, dimensions: list[int], hidden: int, mode: str) -> None:
        super().__init__()
        self.mode = mode
        total = sum(dimensions)
        self.net = nn.Sequential(nn.Linear(total, hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh(), nn.Linear(hidden, 2 if mode.startswith('switch') else 1))
        self.upstream = nn.Linear(dimensions[0], hidden)
        self.core = nn.Linear(dimensions[-1], hidden)
        self.interaction = nn.Linear(hidden, 1)

    def forward(self, batch: dict[str, torch.Tensor]) -> torch.Tensor:
        """Predict using only sequence/physics inputs and shared energy arithmetic."""
        features = batch['features']
        output = self.net(features)
        if self.mode == 'boundary':
            interaction = torch.tanh(self.upstream(batch['upstream'])) * torch.tanh(self.core(batch['core']))
            return output[:, 0] + self.interaction(interaction)[:, 0]
        if self.mode == 'switch_direct':
            return output
        if self.mode == 'switch_residual':
            return batch['baseline'] + output
        if self.mode in {'switch_coupled', 'switch_shared_only'}:
            z, bonus = batch['states'], batch['bonus']
            correction = output[:, 1] if self.mode == 'switch_coupled' else output[:, 1] * 0
            no_ligand = z[:, 0] - z[:, 1] - batch['reference'] + output[:, 0]
            ligand = torch.logaddexp(z[:, 0], bonus + z[:, 2]) - torch.logaddexp(z[:, 1], bonus + z[:, 3] + correction) - batch['reference'] + output[:, 0]
            return torch.stack([no_ligand, ligand], dim=1)
        return output[:, 0]


def widest_path(neighbors: list[list[int]], weights: np.ndarray, source: int, target: int) -> tuple[list[int], float]:
    """Find a bottleneck-optimal path without accessing any separate label oracle."""
    import heapq
    best = np.full(len(neighbors), -np.inf)
    parent = np.full(len(neighbors), -1, dtype=int)
    best[source] = weights[source]
    queue = [(-best[source], source)]
    while queue:
        negative, node = heapq.heappop(queue)
        if -negative < best[node]:
            continue
        if node == target:
            route = [target]
            while route[-1] != source:
                route.append(int(parent[route[-1]]))
            return list(reversed(route)), float(best[target])
        for partner in neighbors[node]:
            score = min(best[node], weights[partner])
            if score > best[partner]:
                best[partner], parent[partner] = score, node
                heapq.heappush(queue, (-score, partner))
    return [], float('-inf')


def choose_path_query(features: np.ndarray, covariance: np.ndarray, mean_weights: np.ndarray,
                      observations: dict[int, float], neighbors: list[list[int]], source: int,
                      target: int, mode: str, rng: np.random.Generator, confidence: float) -> int:
    """Choose a query using sequence features and purchased labels only."""
    unseen = np.asarray([i for i in range(len(features)) if i not in observations], dtype=int)
    if not len(unseen):
        raise ValueError('no remaining queries')
    if mode == 'random':
        return int(rng.choice(unseen))
    variance = np.maximum(np.sum((features @ covariance) * features, axis=1), 1e-9)
    std = np.sqrt(variance)
    if mode == 'uncertainty':
        return int(unseen[np.argmax(std[unseen])])
    mean = features @ mean_weights
    if mode == 'thompson':
        eigenvalues, eigenvectors = np.linalg.eigh((covariance + covariance.T) / 2)
        sample = mean_weights + eigenvectors @ (np.sqrt(np.maximum(eigenvalues, 0)) * rng.normal(size=len(mean_weights)))
        optimistic = features @ sample
    else:
        optimistic = mean + confidence * std
    for node, value in observations.items():
        optimistic[node] = value
    path, _ = widest_path(neighbors, optimistic, source, target)
    unmeasured = [node for node in path if node not in observations]
    if not unmeasured:
        return int(unseen[np.argmax(std[unseen])])
    if mode == 'frontier':
        unmeasured = list(dict.fromkeys([unmeasured[0], unmeasured[-1]]))
    return int(max(unmeasured, key=lambda node: std[node]))
