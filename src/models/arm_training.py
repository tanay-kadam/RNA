"""Query-shared mature-arm stress objectives for the existing pairing GNN."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from src.models.rna_pairing import PairingPredictor


@dataclass
class TorchArmCurve:
    """Differentiable scores base[t] + sum_h weight[t,h] ReLU(offset+p*slope)."""

    base: torch.Tensor
    offset: torch.Tensor
    slope: torch.Tensor
    weight: torch.Tensor

    def evaluate(self, points: torch.Tensor) -> torch.Tensor:
        """Evaluate one or more shared mixtures against all supplied targets."""
        p = points.reshape(-1, 1, 1)
        return self.base + (self.weight * F.relu(self.offset + p * self.slope)).sum(-1)

    def boundary_points(self) -> tuple[np.ndarray, np.ndarray]:
        """Return detached finite-region boundaries and their flattened root owners."""
        a = self.offset.detach().double().cpu().numpy().ravel()
        d = self.slope.detach().double().cpu().numpy().ravel()
        roots = np.divide(-a, d, out=np.full_like(a, np.inf), where=d != 0)
        owners = np.flatnonzero((roots > 0) & (roots < 1))
        points = np.r_[0., roots[owners], 1.]
        owner = np.r_[-1, owners, -2].astype(int)
        order = np.argsort(points, kind='stable')
        return points[order], owner[order]

    def live_point(self, point: float, owner: int) -> torch.Tensor:
        """Differentiate through an interior boundary after discrete event selection.

        Holding the selected root constant would omit its motion as head weights
        change. The argmax event is discrete; its root formula remains live.
        """
        if owner < 0:
            return self.base.new_tensor(point)
        return -self.offset.reshape(-1)[owner] / self.slope.reshape(-1)[owner]


def pairing_curve(model: PairingPredictor, z: torch.Tensor, pairs: torch.Tensor,
                  arm_a: torch.Tensor, arm_b: torch.Tensor,
                  mature_flags: torch.Tensor) -> TorchArmCurve:
    """Extract the actual deterministic single-ReLU evidence branch without copying weights."""
    if model.encoder.dropout != 0 or any(isinstance(m, nn.Dropout) and m.p != 0 for m in model.modules()):
        raise ValueError('exact training curves require dropout zero')
    if arm_a.shape != arm_b.shape or arm_a.shape != (len(pairs), 48):
        raise ValueError('arm channels must have shape (targets,48)')
    a, b = z[pairs[:, 0]], z[pairs[:, 1]]
    rep = torch.cat([a * b, (a - b).abs()], -1)
    flags = mature_flags[pairs]
    gate = flags.max(-1).values * torch.sigmoid(model.gate(torch.cat([
        rep, flags.sum(-1, keepdim=True), (flags[:, :1] - flags[:, 1:]).abs()], -1))).squeeze(-1)
    first, final = model.evidence[0], model.evidence[3]
    offset = first(arm_a)
    slope = F.linear(arm_b - arm_a, first.weight)
    return TorchArmCurve(model.decoder(rep).squeeze(-1) + gate * final.bias[0],
                         offset, slope, gate[:, None] * final.weight[0])


def hinge_ranking(scores: torch.Tensor, positives: torch.Tensor,
                  margin: float = 1.) -> torch.Tensor:
    """Mean all recorded-versus-unreported hinge comparisons at each mixture."""
    if positives.ndim != 1 or positives.dtype != torch.bool or not positives.any() or positives.all():
        raise ValueError('both recorded and unreported candidates are required')
    return F.relu(margin + scores[..., ~positives, None] - scores[..., positives].unsqueeze(-2)).mean((-1, -2))


def worst_mixture(curve: TorchArmCurve, positives: torch.Tensor, mode: str = 'exact',
                  grid_points: int = 17, margin: float = 1.,
                  random_point: float | None = None) -> tuple[torch.Tensor, dict[str, Any]]:
    """Find a shared worst loss, or an independent per-comparison upper objective.

    A sum of hinges of affine scores is convex inside each ReLU region. Its
    maximum over that region therefore occurs at a region endpoint. NumPy
    selects events in float64; the selected expressions are rebuilt in PyTorch.
    """
    if mode not in {'exact', 'grid', 'random', 'independent'} or grid_points < 2 or margin < 0:
        raise ValueError('invalid stress objective')
    mask = positives.detach().cpu().numpy().astype(bool)
    if not mask.any() or mask.all() or len(mask) != len(curve.base):
        raise ValueError('both classes and matching target dimensions required')
    if mode in {'exact', 'independent'}:
        points, owners = curve.boundary_points()
    elif mode == 'grid':
        points, owners = np.linspace(0, 1, grid_points), np.full(grid_points, -1)
    else:
        if random_point is None or not 0 <= random_point <= 1:
            raise ValueError('a sampled shared mixture in [0,1] is required')
        points, owners = np.array([random_point]), np.array([-1])
    b, a, d, w = [v.detach().double().cpu().numpy() for v in
                   (curve.base, curve.offset, curve.slope, curve.weight)]
    scores = b + (w * np.maximum(a + points[:, None, None] * d, 0)).sum(-1)
    differences = np.maximum(margin + scores[:, ~mask, None] - scores[:, mask][:, None, :], 0)
    if mode == 'independent':
        selected = differences.argmax(0)
        unique, inverse = np.unique(selected, return_inverse=True)
        live = torch.stack([curve.live_point(float(points[i]), int(owners[i])) for i in unique])
        values = curve.evaluate(live)
        pair_losses = F.relu(margin + values[:, ~positives, None] - values[:, positives].unsqueeze(-2))
        index = torch.as_tensor(inverse.reshape(selected.shape), device=values.device)
        result = pair_losses.gather(0, index.unsqueeze(0)).mean()
        witness = points[selected].tolist()
    else:
        event = int(differences.mean((1, 2)).argmax())
        live = curve.live_point(float(points[event]), int(owners[event]))
        result = hinge_ranking(curve.evaluate(live), positives, margin)[0]
        witness = float(points[event])
    return result, {'mixture': witness, 'events': len(points), 'mode': mode,
                    'detached_loss': float(differences.max(0).mean() if mode == 'independent'
                                           else differences.mean((1, 2)).max())}
