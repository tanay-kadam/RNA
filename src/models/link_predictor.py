"""MLP node encoder + relation-aware DistMult link predictor."""
from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn
import torch.nn.functional as F


class NodeEncoder(nn.Module):
    def __init__(self, in_dim: int, hidden_dim: int, dropout: float = 0.2) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class DistMultDecoder(nn.Module):
    """score(u,r,v) = sum(z_u * diag_r * z_v); relation ignored when feature_only."""

    def __init__(
        self,
        hidden_dim: int,
        num_relations: int,
        rel_dim: int,
        feature_only: bool = False,
    ) -> None:
        super().__init__()
        self.feature_only = feature_only
        self.rel_proj = nn.Linear(rel_dim, hidden_dim)
        self.num_relations = num_relations
        self.hidden_dim = hidden_dim

    def forward(
        self,
        zu: torch.Tensor,
        zv: torch.Tensor,
        rel_idx: torch.Tensor,
        rel_emb: torch.Tensor,
    ) -> torch.Tensor:
        if self.feature_only:
            return (zu * zv).sum(dim=-1)
        diags = self.rel_proj(rel_emb)  # (R, H)
        r = diags[rel_idx]
        return (zu * r * zv).sum(dim=-1)


class LinkPredictor(nn.Module):
    def __init__(
        self,
        node_dim: int,
        rel_dim: int,
        num_relations: int,
        hidden_dim: int = 256,
        dropout: float = 0.2,
        feature_only: bool = False,
    ) -> None:
        super().__init__()
        self.encoder = NodeEncoder(node_dim, hidden_dim, dropout)
        self.decoder = DistMultDecoder(hidden_dim, num_relations, rel_dim, feature_only)
        self.rel_emb = nn.Parameter(torch.randn(num_relations, rel_dim) * 0.01)

    def score_batch(
        self,
        node_features: torch.Tensor,
        u: torch.Tensor,
        v: torch.Tensor,
        rel: torch.Tensor,
        pretrained_rel: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        z = self.encoder(node_features)
        zu, zv = z[u], z[v]
        rel_mat = pretrained_rel if pretrained_rel is not None else self.rel_emb
        return self.decoder(zu, zv, rel, rel_mat)
