"""Observable-assay parsing and compact distribution/dynamics pilot models."""
from __future__ import annotations

from collections import Counter
import hashlib
import itertools
import re
from typing import Any, Iterable

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F

BASES = 'ACGT'


def clean_sequence(sequence: str) -> str:
    """Normalize assay alphabets without accepting ambiguous or empty sequences."""
    value = str(sequence).upper().replace('U', 'T')
    if not value or set(value) - set(BASES):
        raise ValueError('expected an unambiguous nonempty nucleic-acid sequence')
    return value


def sequence_features(sequences: Iterable[str], maximum_k: int = 3, position_length: int = 0) -> np.ndarray:
    """Encode composition, local position and length using no measured outcomes."""
    words = [''.join(p) for k in range(1, maximum_k + 1) for p in itertools.product(BASES, repeat=k)]
    rows = []
    for raw in sequences:
        sequence = clean_sequence(raw)
        counts: Counter[str] = Counter()
        for k in range(1, maximum_k + 1):
            counts.update(sequence[i:i + k] for i in range(len(sequence) - k + 1))
        values = [counts[w] / max(1, len(sequence) - len(w) + 1) for w in words]
        values += [len(sequence) / 100]
        if position_length:
            positions = np.zeros((position_length, 4), np.float32)
            for j, base in enumerate(sequence[:position_length]):
                positions[j, BASES.index(base)] = 1
            values.extend(positions.ravel().tolist())
        rows.append(values)
    return np.asarray(rows, dtype=np.float32)


def parse_bin_counts(frame: pd.DataFrame, bins: int, primers: list[int]) -> pd.DataFrame:
    """Aggregate mapped variant/bin counts over explicitly chosen technical primers."""
    if frame.shape[1] != 3:
        raise ValueError('coverage table must contain primer, variant, and read count')
    rows = frame.copy()
    rows.columns = ['primer', 'variant', 'reads']
    parsed = rows.primer.str.extract(r'^Bin#(\d+)_(\d+)_Fw$')
    variant = rows.variant.str.extract(r'^[^|]+\|[^|]+\|(\d+)$')[0]
    if parsed.isna().any().any() or variant.isna().any():
        raise ValueError('malformed source bin/variant identifier')
    rows['bin'] = parsed[0].astype(int)
    rows['technical_primer'] = parsed[1].astype(int)
    rows['variant_id'] = variant.astype(int)
    rows['reads'] = pd.to_numeric(rows.reads, errors='raise')
    if not np.isfinite(rows.reads).all() or (rows.reads < 0).any() or (rows.reads % 1 != 0).any():
        raise ValueError('read counts must be finite nonnegative integers')
    if (rows['bin'] < 1).any() or (rows['bin'] > bins).any():
        raise ValueError('source bin outside declared range')
    rows = rows.loc[rows.technical_primer.isin(primers)]
    result = rows.pivot_table(index='variant_id', columns='bin', values='reads', aggfunc='sum', fill_value=0)
    return result.reindex(columns=range(1, bins + 1), fill_value=0).astype(np.int64)


def correct_bin_distributions(counts: np.ndarray, cell_percentages: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Undo bin-specific sampling using measured cell fractions and total bin reads."""
    values = np.asarray(counts, dtype=np.float64)
    percentages = np.asarray(cell_percentages, dtype=np.float64)
    if values.ndim != 2 or percentages.shape != (values.shape[1],):
        raise ValueError('count and sorting dimensions disagree')
    if not np.isfinite(values).all() or (values < 0).any() or not np.isfinite(percentages).all() or (percentages <= 0).any():
        raise ValueError('invalid counts or sorting percentages')
    depth = values.sum(axis=0)
    if (depth <= 0).any():
        raise ValueError('cannot normalize a bin with no sequencing depth')
    factors = percentages / percentages.sum() / (depth / depth.sum())
    corrected = values * factors
    totals = corrected.sum(axis=1, keepdims=True)
    distributions = np.divide(corrected, totals, out=np.zeros_like(corrected), where=totals > 0)
    return distributions.astype(np.float32), factors.astype(np.float32)


def group_partition(groups: Iterable[str], seed: int, validation_fraction: float, test_fraction: float) -> dict[str, list[str]]:
    """Create deterministic disjoint, nonempty group cohorts without outcome access."""
    if validation_fraction <= 0 or test_fraction <= 0 or validation_fraction + test_fraction >= 1:
        raise ValueError('invalid holdout fractions')
    ordered = sorted(set(groups), key=lambda g: hashlib.sha256(f'{seed}:{g}'.encode()).hexdigest())
    nval = max(1, round(len(ordered) * validation_fraction))
    ntest = max(1, round(len(ordered) * test_fraction))
    if nval + ntest >= len(ordered):
        raise ValueError('too few independent groups')
    return {'validation': ordered[:nval], 'test': ordered[nval:nval + ntest], 'train': ordered[nval + ntest:]}


def macro_error(errors: np.ndarray, groups: np.ndarray) -> float:
    """Give each independent source group equal weight in an error aggregate."""
    return float(np.mean([np.mean(errors[groups == group]) for group in np.unique(groups)]))


def distribution_scores(truth: np.ndarray, prediction: np.ndarray, groups: np.ndarray, tail_bins: int) -> dict[str, float]:
    """Measure ordered-bin distribution and low-output-tail errors by parent context."""
    distance = np.abs(np.cumsum(truth, axis=1)[:, :-1] - np.cumsum(prediction, axis=1)[:, :-1]).mean(axis=1)
    tail = np.abs(truth[:, :tail_bins].sum(axis=1) - prediction[:, :tail_bins].sum(axis=1))
    return {'wasserstein': macro_error(distance, groups), 'tail_mae': macro_error(tail, groups)}


class DistributionPredictor(nn.Module):
    """Compare direct count models with a restricted reference-to-edit bin operator."""

    def __init__(self, dimensions: int, reference_dimensions: int, hidden: int, bins: int, mode: str) -> None:
        super().__init__()
        self.mode = mode
        self.bins = bins
        self.features = nn.Sequential(nn.Linear(dimensions, hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh())
        self.direct = nn.Linear(hidden, bins)
        self.reference = nn.Sequential(nn.Linear(reference_dimensions, hidden), nn.Tanh(), nn.Linear(hidden, bins))
        self.operator = nn.Linear(hidden, 4)
        self.register_buffer('locations', torch.arange(bins, dtype=torch.float32))

    def forward(self, features: torch.Tensor, reference: torch.Tensor) -> torch.Tensor:
        """Return population-bin probabilities, without measured reference histograms."""
        hidden = self.features(features)
        if self.mode == 'direct':
            return self.direct(hidden).softmax(dim=1)
        parameters = self.operator(hidden)
        if self.mode == 'location_scale':
            center = (self.bins - 1) * parameters[:, :1].sigmoid()
            scale = F.softplus(parameters[:, 1:2]) + 0.3
            return (-0.5 * ((self.locations[None, :] - center) / scale) ** 2).softmax(dim=1)
        if self.mode != 'transport':
            raise ValueError(f'unknown distribution model {self.mode}')
        base = self.reference(reference).softmax(dim=1)
        origin = self.locations[None, :, None]
        destination = self.locations[None, None, :]
        shift = parameters[:, 0, None, None] + parameters[:, 1, None, None].tanh() * (origin - (self.bins - 1) / 2)
        scale = F.softplus(parameters[:, 2, None, None] + parameters[:, 3, None, None].tanh() * origin / self.bins) + 0.3
        kernel = (-0.5 * ((destination - origin - shift) / scale) ** 2).softmax(dim=2)
        return torch.bmm(base[:, None, :], kernel).squeeze(1)


class DecayPredictor(nn.Module):
    """Fit small sequence-conditioned observable clearance curves."""

    def __init__(self, dimensions: int, hidden: int, mode: str) -> None:
        super().__init__()
        self.mode = mode
        self.network = nn.Sequential(nn.Linear(dimensions, hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh(), nn.Linear(hidden, 5))

    def forward(self, features: torch.Tensor, times: torch.Tensor) -> torch.Tensor:
        """Predict log abundance using constrained survival or an unconstrained curve."""
        parameters = self.network(features)
        amplitude = parameters[:, :1]
        t = times[None, :]
        rate1 = F.softplus(parameters[:, 1:2] - 2)
        if self.mode == 'single':
            return amplitude - rate1 * t
        if self.mode == 'quadratic':
            return amplitude + parameters[:, 1:2] * (t / 4) + parameters[:, 2:3] * (t / 4) ** 2
        rate2 = F.softplus(parameters[:, 2:3] - 2)
        proportion = parameters[:, 3:4].sigmoid()
        if self.mode == 'mixture':
            return amplitude + torch.logaddexp(F.logsigmoid(parameters[:, 3:4]) - rate1 * t,
                                              F.logsigmoid(-parameters[:, 3:4]) - rate2 * t)
        if self.mode != 'phase':
            raise ValueError(f'unknown decay model {self.mode}')
        transfer = F.softplus(parameters[:, 4:5] - 2)
        leaving1 = rate1 + transfer
        difference = (leaving1 - rate2).abs()
        safe = difference.clamp_min(1e-5)
        integral = torch.exp(-torch.minimum(leaving1, rate2) * t) * (-torch.expm1(-safe * t)) / safe
        survival = proportion * torch.exp(-leaving1 * t) + (1 - proportion) * torch.exp(-rate2 * t) + proportion * transfer * integral
        return amplitude + survival.clamp_min(1e-30).log()


class RegisterPredictor(nn.Module):
    """Compare unrestricted sequence regression with a limited module interaction."""

    def __init__(self, dimensions: list[int], hidden: int, mode: str) -> None:
        super().__init__()
        self.mode = mode
        self.dimensions = dimensions
        self.direct = nn.Sequential(nn.Linear(sum(dimensions), hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh(), nn.Linear(hidden, 1))
        self.local = nn.ModuleList([nn.Sequential(nn.Linear(d, hidden), nn.Tanh(), nn.Linear(hidden, 1)) for d in dimensions])
        self.left = nn.Linear(dimensions[1], hidden)
        self.right = nn.Linear(dimensions[2], hidden)
        self.interaction = nn.Linear(hidden, 1)

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        """Predict reporter response from sequence modules only."""
        if self.mode == 'direct':
            return self.direct(features)[:, 0]
        modules = torch.split(features, self.dimensions, dim=1)
        result = sum(net(piece)[:, 0] for net, piece in zip(self.local, modules))
        if self.mode == 'register':
            result = result + self.interaction(torch.tanh(self.left(modules[1])) * torch.tanh(self.right(modules[2])))[:, 0]
        elif self.mode != 'additive':
            raise ValueError(f'unknown register model {self.mode}')
        return result
