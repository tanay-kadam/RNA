"""Tests for the torch node2vec/DeepWalk baseline embeddings."""
from __future__ import annotations

import numpy as np
import torch

from src.models.node_embeddings import (
    Node2VecConfig,
    build_adjacency,
    generate_walks,
    train_node_embeddings,
    walks_to_skipgram_pairs,
)


def _ring_edges(n: int):
    return [(i, (i + 1) % n) for i in range(n)]


def test_build_adjacency_is_undirected_and_deduped():
    adj = build_adjacency([(0, 1), (1, 0), (1, 2)], num_nodes=3)
    assert list(adj[0]) == [1]
    assert list(adj[1]) == [0, 2]
    assert list(adj[2]) == [1]


def test_generate_walks_deepwalk_stays_on_graph():
    edges = _ring_edges(10)
    adj = build_adjacency(edges, num_nodes=10)
    walks = generate_walks(adj, num_walks=2, walk_length=8, p=1.0, q=1.0, seed=0)
    assert len(walks) == 20
    for w in walks:
        assert len(w) == 8
        for i in range(len(w) - 1):
            assert w[i + 1] in adj[w[i]]


def test_generate_walks_deterministic_given_seed():
    edges = _ring_edges(12)
    adj = build_adjacency(edges, num_nodes=12)
    w1 = generate_walks(adj, num_walks=1, walk_length=5, p=1.0, q=1.0, seed=42)
    w2 = generate_walks(adj, num_walks=1, walk_length=5, p=1.0, q=1.0, seed=42)
    for a, b in zip(w1, w2):
        assert np.array_equal(a, b)


def test_generate_walks_node2vec_biased_stays_on_graph():
    edges = _ring_edges(10) + [(0, 5)]
    adj = build_adjacency(edges, num_nodes=10)
    walks = generate_walks(adj, num_walks=2, walk_length=10, p=0.5, q=2.0, seed=1)
    for w in walks:
        for i in range(len(w) - 1):
            assert w[i + 1] in adj[w[i]]


def test_walks_to_skipgram_pairs_respects_window():
    walks = [np.array([0, 1, 2, 3, 4])]
    centers, contexts = walks_to_skipgram_pairs(walks, window_size=1)
    pairs = set(zip(centers.tolist(), contexts.tolist()))
    assert (0, 1) in pairs
    assert (2, 1) in pairs
    assert (2, 3) in pairs
    assert (0, 2) not in pairs  # outside window=1


def test_train_node_embeddings_shapes_and_finite():
    edges = _ring_edges(20)
    cfg = Node2VecConfig(
        dim=8, walk_length=10, num_walks=3, window_size=2, num_negative=3,
        epochs=2, batch_size=64, lr=0.05, seed=0,
    )
    emb = train_node_embeddings(edges, num_nodes=20, cfg=cfg, device=torch.device("cpu"))
    assert emb.shape == (20, 8)
    assert np.isfinite(emb).all()


def test_train_node_embeddings_connected_nodes_more_similar_than_distant():
    # A ring: adjacent nodes should end up with higher cosine similarity than
    # antipodal nodes on average, after enough training.
    n = 30
    edges = _ring_edges(n)
    cfg = Node2VecConfig(
        dim=16, walk_length=20, num_walks=20, window_size=3, num_negative=5,
        epochs=10, batch_size=256, lr=0.05, seed=0,
    )
    emb = train_node_embeddings(edges, num_nodes=n, cfg=cfg, device=torch.device("cpu"))
    norm = emb / (np.linalg.norm(emb, axis=1, keepdims=True) + 1e-9)

    def cos(i, j):
        return float(np.dot(norm[i], norm[j]))

    near_sims = [cos(i, (i + 1) % n) for i in range(n)]
    far_sims = [cos(i, (i + n // 2) % n) for i in range(n)]
    assert np.mean(near_sims) > np.mean(far_sims)
