"""Tests for the pure-PyTorch heterogeneous GNN encoders and decoders."""
from __future__ import annotations

import torch

from src.models.hetero_gnn import (
    HeteroLinkPredictor,
    KGDecoder,
    scatter_mean,
    scatter_softmax,
)


def _toy():
    Nr, Nd = 5, 3
    n = Nr + Nd
    x = {"rna": torch.randn(Nr, 640), "disease": torch.randn(Nd, 768)}
    tidx = {"rna": torch.arange(0, Nr), "disease": torch.arange(Nr, n)}
    node_type = torch.tensor([0] * Nr + [1] * Nd)
    ei = torch.tensor([[0, 1, 2, 0, 3], [1, 2, 3, 5, 6]])
    ei = torch.cat([ei, ei.flip(0)], dim=1)
    et = torch.tensor([1, 1, 0, 6, 6])
    et = torch.cat([et, et])
    return x, tidx, node_type, ei, et, n


def test_scatter_mean():
    src = torch.tensor([[1.0], [3.0], [5.0]])
    idx = torch.tensor([0, 0, 1])
    out = scatter_mean(src, idx, 2)
    assert torch.allclose(out, torch.tensor([[2.0], [5.0]]))


def test_scatter_softmax_normalizes_per_dst():
    scores = torch.tensor([[1.0], [1.0], [2.0]])
    idx = torch.tensor([0, 0, 1])
    a = scatter_softmax(scores, idx, 2)
    assert torch.allclose(a[:2].sum(), torch.tensor(1.0), atol=1e-5)
    assert torch.allclose(a[2].sum(), torch.tensor(1.0), atol=1e-5)


def test_all_models_forward_backward():
    x, tidx, ntype, ei, et, n = _toy()
    rel_emb = torch.randn(8, 768)
    for model in ["rgcn", "sage", "hgt"]:
        m = HeteroLinkPredictor(
            {"rna": 640, "disease": 768}, hidden_dim=16, num_layers=2,
            num_relations=8, num_node_types=2, model=model, decoder="distmult",
            rel_dim=768, heads=4,
        )
        z = m.encode(x, tidx, ei, et, ntype, n)
        assert z.shape == (n, 16)
        u = torch.tensor([0, 1]); v = torch.tensor([1, 5]); r = torch.tensor([1, 6])
        s = m.score(z, u, v, r, rel_emb)
        assert s.shape == (2,)
        s.sum().backward()  # gradients flow


def test_decoder_modes():
    zu = torch.randn(4, 16); zv = torch.randn(4, 16)
    rel = torch.tensor([0, 1, 2, 3]); rel_emb = torch.randn(8, 768)
    for mode in ["dot", "distmult", "bilinear", "mlp"]:
        dec = KGDecoder(16, 8, rel_dim=768, mode=mode)
        out = dec(zu, zv, rel, rel_emb)
        assert out.shape == (4,)


def test_num_layers_zero_is_feature_only():
    x, tidx, ntype, ei, et, n = _toy()
    m = HeteroLinkPredictor(
        {"rna": 640, "disease": 768}, hidden_dim=16, num_layers=0,
        num_relations=8, num_node_types=2, model="rgcn", decoder="dot",
    )
    z = m.encode(x, tidx, ei, et, ntype, n)
    assert z.shape == (n, 16)
