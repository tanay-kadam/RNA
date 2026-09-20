"""node2vec / DeepWalk graph embeddings via biased random walks + skip-gram.

DeepWalk (Perozzi et al., 2014) is the special case of node2vec (Grover &
Leskovec, 2016) with return parameter ``p=1`` and in-out parameter ``q=1``
(unbiased second-order walks reduce to first-order random walks), so one
implementation covers both baselines. Skip-gram with negative sampling is
implemented directly in PyTorch rather than via gensim (not a repository
dependency, and the vocabulary here -- one token per RNA node -- is small
enough that a torch training loop is simpler than adding a new dependency).

These are pure structure embeddings: no node features are used, so they serve
as a sequence-free, learned-topology baseline alongside popularity and
Adamic-Adar.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Tuple

import numpy as np
import torch
import torch.nn as nn

from ..utils.logging_utils import get_logger
from ..utils.seed import set_seed

LOG = get_logger(__name__)


def build_adjacency(edges: Sequence[Tuple[int, int]], num_nodes: int) -> List[np.ndarray]:
    """Undirected adjacency list: one sorted, deduplicated int64 array per node."""
    buckets: List[List[int]] = [[] for _ in range(num_nodes)]
    for u, v in edges:
        buckets[u].append(v)
        buckets[v].append(u)
    return [np.array(sorted(set(b)), dtype=np.int64) for b in buckets]


def _contains_sorted(arr: np.ndarray, val: int) -> bool:
    if arr.size == 0:
        return False
    idx = np.searchsorted(arr, val)
    return idx < arr.size and arr[idx] == val


def _biased_next(
    adjacency: List[np.ndarray],
    prev: int,
    cur: int,
    p: float,
    q: float,
    rng: np.random.Generator,
    max_tries: int = 20,
) -> int:
    """node2vec 2nd-order biased step via rejection sampling (no alias tables).

    Unnormalized transition weight from (prev, cur) to a candidate ``nxt``:
    ``1/p`` if ``nxt == prev`` (return), ``1`` if ``nxt`` is also a neighbor of
    ``prev`` (stay local), ``1/q`` otherwise (explore outward). Rejection
    sampling against the max weight avoids precomputing per-edge alias tables,
    trading a few extra draws per step for a much simpler implementation.
    """
    neighbors = adjacency[cur]
    if neighbors.size == 0:
        return cur
    prev_neighbors = adjacency[prev]
    max_w = max(1.0 / p, 1.0, 1.0 / q)
    for _ in range(max_tries):
        cand = int(neighbors[rng.integers(neighbors.size)])
        if cand == prev:
            w = 1.0 / p
        elif _contains_sorted(prev_neighbors, cand):
            w = 1.0
        else:
            w = 1.0 / q
        if rng.random() * max_w <= w:
            return cand
    return int(neighbors[rng.integers(neighbors.size)])


def generate_walks(
    adjacency: List[np.ndarray],
    num_walks: int,
    walk_length: int,
    p: float,
    q: float,
    seed: int,
) -> List[np.ndarray]:
    """Generate ``num_walks`` biased random walks of length ``walk_length`` per node.

    ``p == q == 1.0`` reduces every step to a uniform draw over ``cur``'s
    neighbors (DeepWalk); other values give node2vec's biased walk.
    """
    rng = np.random.default_rng(seed)
    n = len(adjacency)
    unbiased = p == 1.0 and q == 1.0
    walks: List[np.ndarray] = []
    order = np.arange(n)
    for _ in range(num_walks):
        rng.shuffle(order)
        for start in order:
            if adjacency[start].size == 0:
                continue
            walk = np.empty(walk_length, dtype=np.int64)
            walk[0] = start
            cur = start
            prev = start
            for step in range(1, walk_length):
                neighbors = adjacency[cur]
                if neighbors.size == 0:
                    walk = walk[: step]
                    break
                if unbiased:
                    nxt = int(neighbors[rng.integers(neighbors.size)])
                else:
                    nxt = _biased_next(adjacency, prev, cur, p, q, rng)
                walk[step] = nxt
                prev, cur = cur, nxt
            walks.append(walk)
    return walks


def walks_to_skipgram_pairs(
    walks: List[np.ndarray], window_size: int
) -> Tuple[np.ndarray, np.ndarray]:
    """Flatten walks into (center, context) index pairs within ``window_size``."""
    centers: List[int] = []
    contexts: List[int] = []
    for walk in walks:
        L = len(walk)
        for i in range(L):
            lo = max(0, i - window_size)
            hi = min(L, i + window_size + 1)
            for j in range(lo, hi):
                if j == i:
                    continue
                centers.append(int(walk[i]))
                contexts.append(int(walk[j]))
    return np.array(centers, dtype=np.int64), np.array(contexts, dtype=np.int64)


class SkipGramNegativeSampling(nn.Module):
    """Word2vec-style skip-gram with negative sampling over node ids."""

    def __init__(self, num_nodes: int, dim: int) -> None:
        super().__init__()
        self.in_embed = nn.Embedding(num_nodes, dim)
        self.out_embed = nn.Embedding(num_nodes, dim)
        nn.init.uniform_(self.in_embed.weight, -0.5 / dim, 0.5 / dim)
        nn.init.zeros_(self.out_embed.weight)

    def forward(
        self, centers: torch.Tensor, contexts: torch.Tensor, negatives: torch.Tensor
    ) -> torch.Tensor:
        v_c = self.in_embed(centers)  # (B, D)
        v_o = self.out_embed(contexts)  # (B, D)
        v_n = self.out_embed(negatives)  # (B, K, D)
        pos_score = torch.sigmoid((v_c * v_o).sum(-1)).clamp(min=1e-8)
        neg_score = torch.sigmoid(-(v_n * v_c.unsqueeze(1)).sum(-1)).clamp(min=1e-8)
        loss = -(pos_score.log() + neg_score.log().sum(-1))
        return loss.mean()


@dataclass
class Node2VecConfig:
    dim: int = 128
    walk_length: int = 40
    num_walks: int = 10
    window_size: int = 5
    num_negative: int = 5
    p: float = 1.0
    q: float = 1.0
    epochs: int = 5
    batch_size: int = 4096
    lr: float = 0.025
    seed: int = 0


def train_node_embeddings(
    edges: Sequence[Tuple[int, int]],
    num_nodes: int,
    cfg: Node2VecConfig,
    device: torch.device,
) -> np.ndarray:
    """Train node2vec/DeepWalk embeddings; returns an (num_nodes, dim) array.

    ``cfg.p == cfg.q == 1.0`` is DeepWalk; any other values give node2vec's
    biased walk.
    """
    set_seed(cfg.seed)
    adjacency = build_adjacency(edges, num_nodes)
    walks = generate_walks(adjacency, cfg.num_walks, cfg.walk_length, cfg.p, cfg.q, cfg.seed)
    centers, contexts = walks_to_skipgram_pairs(walks, cfg.window_size)
    LOG.info(
        "node2vec: %d walks, %d skip-gram pairs (p=%.2f q=%.2f)",
        len(walks), len(centers), cfg.p, cfg.q,
    )
    if len(centers) == 0:
        LOG.warning("node2vec: no skip-gram pairs generated (empty/disconnected graph)")
        return np.zeros((num_nodes, cfg.dim), dtype=np.float32)

    model = SkipGramNegativeSampling(num_nodes, cfg.dim).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=cfg.lr)
    rng = np.random.default_rng(cfg.seed)
    centers_t = torch.tensor(centers, device=device)
    contexts_t = torch.tensor(contexts, device=device)
    n_pairs = len(centers)

    for epoch in range(cfg.epochs):
        order = rng.permutation(n_pairs)
        total_loss = 0.0
        n_batches = 0
        for start in range(0, n_pairs, cfg.batch_size):
            idx = order[start : start + cfg.batch_size]
            idx_t = torch.tensor(idx, device=device)
            batch_centers = centers_t[idx_t]
            batch_contexts = contexts_t[idx_t]
            negatives = torch.randint(
                0, num_nodes, (idx.shape[0], cfg.num_negative), device=device
            )
            opt.zero_grad()
            loss = model(batch_centers, batch_contexts, negatives)
            loss.backward()
            opt.step()
            total_loss += float(loss.item())
            n_batches += 1
        LOG.info("node2vec epoch %d/%d loss=%.4f", epoch + 1, cfg.epochs,
                  total_loss / max(n_batches, 1))

    return model.in_embed.weight.detach().cpu().numpy().astype(np.float32)
