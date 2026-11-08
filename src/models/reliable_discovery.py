"""Shared inductive predictor and observed/unlabeled risk objectives."""
from __future__ import annotations

import torch
from torch import nn
import torch.nn.functional as F

from src.models.protein_context import MeanSAGE


class ReliablePredictor(nn.Module):
    """Symmetric pair predictor with no identifier or source-count parameters."""

    def __init__(self, input_dim: int, hidden: int, layers: int, dropout: float) -> None:
        super().__init__()
        self.projection = nn.Linear(input_dim, hidden)
        self.encoder = MeanSAGE(hidden, layers, dropout)
        self.decoder = nn.Sequential(nn.Linear(hidden * 2, hidden), nn.ReLU(),
                                     nn.Dropout(dropout), nn.Linear(hidden, 1))

    def encode(self, x: torch.Tensor, adjacency: torch.Tensor) -> torch.Tensor:
        """Represent every RNA from its verified features and training topology."""
        return self.encoder(F.relu(self.projection(x)), adjacency)

    def score(self, embeddings: torch.Tensor, pairs: torch.Tensor) -> torch.Tensor:
        """Score pairs without orientation dependence."""
        left, right = embeddings[pairs[:, 0]], embeddings[pairs[:, 1]]
        return self.decoder(torch.cat([left * right, (left - right).abs()], 1)).squeeze(1)


def observed_risk(logits: torch.Tensor, captured: torch.Tensor, weights: torch.Tensor,
                  method: str, prior: float) -> torch.Tensor:
    """Evaluate BCE or nonnegative PU risk on the same full candidate population."""
    positives = captured.bool()
    if not positives.any():
        raise ValueError('observation process captured no positive examples')
    positive_loss = F.softplus(-logits)
    negative_loss = F.softplus(logits)
    if method in {'fully_observed_bce', 'naive_bce', 'deduplicated_bce'}:
        losses = torch.where(positives, positive_loss, negative_loss)
        return (losses * weights).sum() / weights.sum()
    if not 0 < prior < 1:
        raise ValueError('PU class prior must be between zero and one')
    importance = weights[positives]
    pos = (positive_loss[positives] * importance).sum() / importance.sum()
    neg_positive = (negative_loss[positives] * importance).sum() / importance.sum()
    # The U expectation uses the entire sampled population, including captured rows.
    # Using only uncaptured rows here would require a different selection correction.
    negative_risk = negative_loss.mean() - prior * neg_positive
    return prior * pos + torch.clamp(negative_risk, min=0)
