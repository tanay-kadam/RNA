"""Small exact-normalization and forecast controls for RNA pilot diagnostics."""
from __future__ import annotations

from itertools import combinations
import numpy as np
import torch


def binary_state_features(n: int, order: int) -> tuple[np.ndarray, np.ndarray]:
    """Enumerate all binary states with unique monomials through a fixed order."""
    states = ((np.arange(2**n)[:, None] >> np.arange(n)[None, :]) & 1).astype(np.float64)
    terms = [states[:, combo].prod(axis=1) for k in range(1, order+1) for combo in combinations(range(n),k)]
    return states, np.stack(terms,axis=1)


def conditional_log_prob(energy: torch.Tensor, cardinalities: torch.Tensor) -> torch.Tensor:
    """Normalize each bin independently over states of the same selected size."""
    normalizers = torch.stack([torch.logsumexp(energy.masked_fill(cardinalities[None,:] != k, -torch.inf),dim=1) for k in range(int(cardinalities.max().item())+1)],dim=1)
    return energy - normalizers[:,cardinalities]


class ForecastRegressor(torch.nn.Module):
    """Equal-input linear or single-hidden-layer measurement predictor."""
    def __init__(self, features: int, hidden: int | None = None) -> None:
        super().__init__()
        self.net = torch.nn.Linear(features,1) if hidden is None else torch.nn.Sequential(torch.nn.Linear(features,hidden),torch.nn.Tanh(),torch.nn.Linear(hidden,1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)
