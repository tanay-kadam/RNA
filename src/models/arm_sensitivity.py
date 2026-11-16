"""Finite-region rank sensitivity for a frozen single-hidden-layer ReLU head."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class ArmCurve:
    """Scores b[t] + sum_h w[t,h] relu(a[t,h] + p*d[t,h])."""

    base: np.ndarray
    offset: np.ndarray
    slope: np.ndarray
    weight: np.ndarray

    def __post_init__(self) -> None:
        arrays = [np.asarray(v, dtype=np.float64) for v in
                  (self.base, self.offset, self.slope, self.weight)]
        b, a, d, w = arrays
        if b.ndim != 1 or a.ndim != 2 or a.shape != d.shape or a.shape != w.shape or len(b) != len(a):
            raise ValueError("incompatible target and hidden-unit dimensions")
        if len(b) == 0 or not all(np.isfinite(v).all() for v in arrays):
            raise ValueError("finite nonempty curves required")
        for name, value in zip(("base", "offset", "slope", "weight"), arrays):
            object.__setattr__(self, name, value)

    def evaluate(self, points: np.ndarray) -> np.ndarray:
        """Evaluate all target scores, retaining only one point's hidden activations."""
        points = np.atleast_1d(np.asarray(points, dtype=np.float64))
        if points.ndim != 1 or not np.isfinite(points).all():
            raise ValueError("finite one-dimensional mixture values required")
        return np.stack([self.base + (np.maximum(self.offset + p * self.slope, 0) * self.weight).sum(1)
                         for p in points])

    def regions(self, interval: tuple[float, float]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return every activation boundary and each open region's affine scores."""
        lo, hi = interval
        if not 0 <= lo < hi <= 1:
            raise ValueError("mixture interval must lie inside [0,1]")
        roots = np.divide(-self.offset, self.slope, out=np.full_like(self.offset, np.inf),
                          where=self.slope != 0)
        cuts = np.unique(np.r_[lo, roots[(roots > lo) & (roots < hi)], hi])
        intercept = np.empty((len(cuts) - 1, len(self.base)))
        gradient = np.empty_like(intercept)
        for j, (left, right) in enumerate(zip(cuts[:-1], cuts[1:])):
            active = self.offset + (left + (right - left) / 2) * self.slope > 0
            intercept[j] = self.base + (self.weight * self.offset * active).sum(1)
            gradient[j] = (self.weight * self.slope * active).sum(1)
        return cuts, intercept, gradient


def pessimistic_ranks(values: np.ndarray, tolerance: float = 1e-9) -> np.ndarray:
    """Count all ties against the candidate, with a conservative numerical margin."""
    values = np.atleast_2d(np.asarray(values, dtype=np.float64))
    if values.ndim != 2 or not np.isfinite(values).all() or tolerance < 0:
        raise ValueError("invalid scores or tolerance")
    return np.stack([(row[None, :] >= row[:, None] - tolerance).sum(1) for row in values])


def certify_curve(curve: ArmCurve, interval: tuple[float, float], k: int,
                  tolerance: float = 1e-9) -> dict[str, Any]:
    """Enumerate activation regions and target-specific score-crossing events.

    Completeness is algebraic over real arithmetic. Float64 evaluation and a
    conservative tie margin are numerical checks, not interval-arithmetic proof.
    """
    n = len(curve.base)
    if not 1 <= k <= n or tolerance < 0:
        raise ValueError("invalid top-k or tolerance")
    cuts, intercept, gradient = curve.regions(interval)
    left, right = cuts[:-1, None], cuts[1:, None]
    boundary_values = curve.evaluate(cuts)
    lo_score, hi_score = boundary_values.min(0), boundary_values.max(0)
    independent = (hi_score[None, :] >= lo_score[:, None] - tolerance).sum(1)
    maximum = np.zeros(n, dtype=int)
    witness = np.zeros(n, dtype=np.float64)
    pair_bound = np.zeros(n, dtype=int)
    event_counts = np.zeros(n, dtype=int)
    for target in range(n):
        di = intercept - intercept[:, target:target + 1]
        ds = gradient - gradient[:, target:target + 1]
        roots = np.divide(-di, ds, out=np.full_like(di, np.inf), where=ds != 0)
        inside = (roots > left) & (roots < right)
        events = np.unique(np.r_[cuts, roots[inside]])
        probes = np.sort(np.r_[events, events[:-1] + np.diff(events) / 2])
        regions = np.clip(np.searchsorted(cuts, probes, side="right") - 1, 0, len(intercept) - 1)
        values = intercept[regions] + probes[:, None] * gradient[regions]
        ranks = (values >= values[:, target:target + 1] - tolerance).sum(1)
        index = int(np.argmax(ranks))
        maximum[target], witness[target], event_counts[target] = ranks[index], probes[index], len(probes)
        difference = boundary_values - boundary_values[:, target:target + 1]
        pair_bound[target] = (difference.max(0) >= -tolerance).sum()
    if np.any(maximum > pair_bound) or np.any(pair_bound > independent):
        raise ArithmeticError("rank bounds violate their nested uncertainty sets")
    return {"maximum_rank": maximum, "witness": witness, "guaranteed": maximum <= k,
            "pairwise_rank_bound": pair_bound, "independent_rank_bound": independent,
            "activation_regions": len(cuts) - 1, "probe_counts": event_counts,
            "minimum_score": lo_score, "maximum_score": hi_score}
