"""Tests for the link predictor module."""
from __future__ import annotations

import torch

from src.models.link_predictor import LinkPredictor


def test_forward_shapes():
    n, d, rd, r, h = 20, 640, 768, 6, 128
    model = LinkPredictor(d, rd, r, hidden_dim=h, feature_only=False)
    nf = torch.randn(n, d)
    rel = torch.randn(r, rd)
    u = torch.tensor([0, 1, 2])
    v = torch.tensor([3, 4, 5])
    rel_idx = torch.tensor([0, 1, 2])
    scores = model.score_batch(nf, u, v, rel_idx, rel)
    assert scores.shape == (3,)


def test_feature_only_differs_from_relation_aware():
    d, rd, r, h = 640, 768, 6, 64
    nf = torch.randn(10, d)
    rel = torch.randn(r, rd)
    u = torch.tensor([0, 1])
    v = torch.tensor([2, 3])
    ri = torch.tensor([0, 1])
    m_rel = LinkPredictor(d, rd, r, hidden_dim=h, feature_only=False)
    m_fo = LinkPredictor(d, rd, r, hidden_dim=h, feature_only=True)
    with torch.no_grad():
        s1 = m_rel.score_batch(nf, u, v, ri, rel)
        s2 = m_fo.score_batch(nf, u, v, ri, rel)
    assert not torch.allclose(s1, s2)
