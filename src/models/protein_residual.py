"""Protein-path features and a null-regularized correction to a frozen RNA model."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import torch
from torch import nn


def read_cdhit_clusters(path: Path, n: int, exact_groups: np.ndarray) -> np.ndarray:
    """Parse complete CD-HIT membership; union clusters sharing exact encoder inputs."""
    membership = np.full(n, -1, dtype=np.int64)
    current = -1
    for line in path.read_text().splitlines():
        if line.startswith(">Cluster "):
            current += 1
            continue
        match = re.search(r">rna_(\d+)\.\.\.", line)
        if not match or current < 0:
            raise ValueError(f"invalid CD-HIT cluster line: {line}")
        node = int(match.group(1))
        if not 0 <= node < n or membership[node] >= 0:
            raise ValueError("duplicate or out-of-range cluster member")
        membership[node] = current
    if len(exact_groups) != n or np.any(membership < 0):
        raise ValueError("missing sequence cluster membership")
    parents = list(range(current + 1))

    def find(i: int) -> int:
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    first: dict[str, int] = {}
    for node, group in enumerate(exact_groups):
        cluster = int(membership[node])
        if str(group) in first:
            parents[find(cluster)] = find(first[str(group)])
        else:
            first[str(group)] = cluster
    merged = np.array([find(int(c)) for c in membership])
    return np.unique(merged, return_inverse=True)[1]


def degree_preserving_shuffle(edges: np.ndarray, seed: int, multiplier: int) -> np.ndarray:
    """Fast pre-sampled bipartite swaps; preserves both endpoint degree sequences."""
    if multiplier < 0:
        raise ValueError("negative swap multiplier")
    out = np.asarray(edges, dtype=np.int64).copy()
    pool = {tuple(map(int, row)) for row in out}
    if len(pool) != len(out):
        raise ValueError("duplicate bridge")
    target = len(out) * multiplier
    if target == 0:
        return out
    if len(out) < 2:
        raise ValueError("too few bridges to shuffle")
    rng = np.random.default_rng(seed)
    done, attempts = 0, 0
    while done < target and attempts < target * 50:
        indexes = rng.integers(0, len(out), size=(min(2 * (target - done), 100000), 2))
        for i, j in indexes:
            attempts += 1
            a, b = map(int, out[i])
            c, d = map(int, out[j])
            if a == c or b == d or (a, d) in pool or (c, b) in pool:
                continue
            pool.remove((a, b))
            pool.remove((c, d))
            pool.update(((a, d), (c, b)))
            out[i], out[j] = (a, d), (c, b)
            done += 1
            if done == target:
                return out
    raise ValueError(f"only {done}/{target} successful bridge swaps")


class ProteinPaths:
    """Symmetric three-channel path features without a dense RNA-pair matrix."""

    def __init__(self, bridges: np.ndarray, ppi: np.ndarray, nrna: int, nprotein: int) -> None:
        if bridges.size and (np.any(bridges[:, 0] >= nrna) or np.any(bridges[:, 1] < nrna)):
            raise ValueError("RNA-first bipartite bridge order required")
        b = sp.csr_matrix((np.ones(len(bridges)), (bridges[:, 0], bridges[:, 1] - nrna)), shape=(nrna, nprotein))
        self.bridges = b
        degree = np.asarray(b.sum(0)).ravel()
        self.weighted = b @ sp.diags(1 / np.sqrt(np.maximum(degree, 1)))
        e = ppi - nrna
        a = sp.csr_matrix((np.ones(2 * len(e)), (np.concatenate([e[:, 0], e[:, 1]]),
                         np.concatenate([e[:, 1], e[:, 0]]))), shape=(nprotein, nprotein))
        pdegree = np.asarray(a.sum(0)).ravel()
        norm = sp.diags(1 / np.sqrt(np.maximum(pdegree, 1)))
        self.extended = (self.weighted @ norm @ a @ norm).tocsr()
        self.weighted = self.weighted.tocsr()
        self.available = np.asarray(b.sum(1)).ravel() > 0

    def features(self, pairs: np.ndarray, batch_size: int) -> tuple[np.ndarray, np.ndarray]:
        """Return log1p path counts/masses and both-endpoint availability."""
        values = np.empty((len(pairs), 3), dtype=np.float32)
        for start in range(0, len(pairs), batch_size):
            a, b = pairs[start:start + batch_size].T
            shared = np.asarray(self.bridges[a].multiply(self.bridges[b]).sum(1)).ravel()
            weighted = np.asarray(self.weighted[a].multiply(self.weighted[b]).sum(1)).ravel()
            long = .5 * (np.asarray(self.extended[a].multiply(self.weighted[b]).sum(1)).ravel()
                         + np.asarray(self.extended[b].multiply(self.weighted[a]).sum(1)).ravel())
            values[start:start + len(a)] = np.log1p(np.stack([shared, weighted, long], axis=1))
        available = self.available[pairs].all(axis=1)
        return values, available.astype(np.float32)


def context_inputs(observed: np.ndarray, nulls: np.ndarray, sd_floor: float,
                    clip: float, raw: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Normalize observed/null contexts using the same unlabeled null moments."""
    if nulls.ndim != 3 or nulls.shape[1:] != observed.shape or len(nulls) < 2:
        raise ValueError("at least two aligned null contexts required")
    if sd_floor <= 0 or clip <= 0:
        raise ValueError("positive standardization floor and clipping required")
    if raw:
        return observed, nulls
    mean, sd = nulls.mean(0), nulls.std(0, ddof=1)
    excess = np.clip((observed - mean) / np.maximum(sd, sd_floor), -clip, clip)
    null_excess = np.clip((nulls - mean[None]) / np.maximum(sd[None], sd_floor), -clip, clip)
    actual = np.concatenate([observed, mean, sd, excess], axis=1)
    controls = np.concatenate([nulls, np.broadcast_to(mean, nulls.shape), np.broadcast_to(sd, nulls.shape), null_excess], axis=2)
    return actual.astype(np.float32), controls.astype(np.float32)


class ProteinResidual(nn.Module):
    """Pair-conditioned correction with exact baseline recovery when context is absent."""

    def __init__(self, pair_dim: int, context_dim: int, hidden: int, dropout: float,
                 linear: bool = False) -> None:
        super().__init__()
        self.linear = linear
        if linear:
            self.network = nn.Linear(context_dim, 1)
        else:
            self.network = nn.Sequential(nn.Linear(pair_dim + context_dim, hidden), nn.ReLU(),
                                         nn.Dropout(dropout), nn.Linear(hidden, 1))
        last = self.network if linear else self.network[-1]
        nn.init.zeros_(last.weight)
        nn.init.zeros_(last.bias)

    def correction(self, pairs: torch.Tensor, context: torch.Tensor,
                   available: torch.Tensor) -> torch.Tensor:
        """Availability multiplies the output, including all biases."""
        x = context if self.linear else torch.cat([pairs, context], dim=-1)
        return self.network(x).squeeze(-1) * available

    def forward(self, baseline: torch.Tensor, pairs: torch.Tensor, context: torch.Tensor,
                available: torch.Tensor) -> torch.Tensor:
        """The baseline tensor is treated as fixed privileged stage output."""
        return baseline.detach() + self.correction(pairs.detach(), context, available)
