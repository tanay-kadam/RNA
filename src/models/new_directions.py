"""Small, falsifiable primitives for measured RNA function pilots."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import itertools
import re
from typing import Any

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

BASES = 'ACGT'


def normalized_sequence(sequence: str) -> str:
    """Normalize assay DNA/RNA alphabets while rejecting ambiguous inputs."""
    result = sequence.upper().replace('U', 'T')
    if not result or set(result) - set(BASES):
        raise ValueError('sequence must contain only A/C/G/T/U')
    return result


def sequence_bucket(value: str, modulus: int = 10) -> int:
    """Partition sequences or layouts without outcome-dependent selection."""
    return int(hashlib.sha256(value.encode()).hexdigest()[:16], 16) % modulus


def aug_events(sequence: str) -> list[tuple[int, int, int]]:
    """Return start, first in-frame stop end, and frame relative to main CDS."""
    sequence = normalized_sequence(sequence)
    events = []
    for start in range(len(sequence) - 2):
        if sequence[start:start + 3] != 'ATG':
            continue
        end = len(sequence) + 3
        for stop in range(start + 3, len(sequence) - 2, 3):
            if sequence[stop:stop + 3] in {'TAA', 'TAG', 'TGA'}:
                end = stop + 3
                break
        events.append((start, end, (len(sequence) - start) % 3))
    return events


def layout_signature(sequence: str) -> str:
    """Describe uORF arrangement without encoding measured activity or exact sequence."""
    events = aug_events(sequence)
    return ';'.join(f'{frame}:{int(end <= len(sequence))}' for _, end, frame in events) or 'none'


def sequence_features(sequences: list[str], maximum_k: int = 3) -> np.ndarray:
    """Build transparent composition and reading-frame controls from sequence only."""
    words = [''.join(p) for k in range(1, maximum_k + 1) for p in itertools.product(BASES, repeat=k)]
    rows = []
    for raw in sequences:
        seq = normalized_sequence(raw)
        events = aug_events(seq)
        counts = [sum(seq[i:i + len(w)] == w for i in range(len(seq) - len(w) + 1)) / max(1, len(seq) - len(w) + 1) for w in words]
        extras = [len(seq) / 100, len(events), sum(end <= len(seq) for _, end, _ in events)]
        extras += [sum(frame == k for _, _, frame in events) for k in range(3)]
        extras += [sum(frame == k and end <= len(seq) for _, end, frame in events) for k in range(3)]
        rows.append(counts + extras)
    return np.asarray(rows, dtype=np.float32)


def translation_tensors(sequences: list[str], maximum_length: int, maximum_events: int) -> dict[str, np.ndarray]:
    """Encode right-aligned sequences and a forward-only uAUG/stop transition graph."""
    count = len(sequences)
    onehot = np.zeros((count, 4, maximum_length), np.float32)
    mask = np.zeros((count, maximum_length), np.float32)
    context = np.zeros((count, maximum_events, 36), np.float32)
    present = np.zeros((count, maximum_events), np.float32)
    destination = np.full((count, maximum_events), maximum_events, np.int64)
    restart = np.zeros((count, maximum_events, 3), np.float32)
    productive = np.zeros((count, maximum_events), np.float32)
    for row, raw in enumerate(sequences):
        seq = normalized_sequence(raw)
        if len(seq) > maximum_length:
            raise ValueError('sequence exceeds configured length')
        for j, base in enumerate(seq):
            onehot[row, BASES.index(base), maximum_length - len(seq) + j] = 1
        mask[row, -len(seq):] = 1
        events = aug_events(seq)
        if len(events) > maximum_events:
            raise ValueError('sequence exceeds configured event count')
        for event, (start, end, frame) in enumerate(events):
            present[row, event] = 1
            for offset in range(-6, 3):
                pos = start + offset
                if 0 <= pos < len(seq):
                    context[row, event, (offset + 6) * 4 + BASES.index(seq[pos])] = 1
            following = [k for k, (s, _, _) in enumerate(events) if s >= end]
            destination[row, event] = following[0] if following else maximum_events
            restart[row, event] = [(end - start) / 100, max(0, len(seq) - end) / 100, float(end <= len(seq))]
            productive[row, event] = float(end > len(seq) and frame == 0)
    return dict(sequence=onehot, mask=mask, context=context, present=present,
                destination=destination, restart=restart, productive=productive,
                features=sequence_features(sequences))


class TranslationPredictor(nn.Module):
    """Compare feature, CNN/frame-pooling and probabilistic scanning predictors."""

    def __init__(self, feature_size: int, hidden: int, mode: str) -> None:
        super().__init__()
        self.mode = mode
        self.base = nn.Sequential(nn.Linear(feature_size, hidden), nn.ReLU(), nn.Linear(hidden, 1))
        self.conv = nn.Sequential(nn.Conv1d(4, hidden, 7, padding=3), nn.ReLU(), nn.Conv1d(hidden, hidden, 5, padding=2), nn.ReLU())
        self.readout = nn.Sequential(nn.Linear(hidden * (6 if mode == 'framepool' else 2), hidden), nn.ReLU(), nn.Linear(hidden, 1))
        self.initiation = nn.Sequential(nn.Linear(36, hidden), nn.Tanh(), nn.Linear(hidden, 1))
        self.reinitiation = nn.Linear(3, 1)
        self.extension = nn.Parameter(torch.tensor(0.0))
        self.scan_scale = nn.Parameter(torch.tensor(0.0))

    def scanning_mass(self, batch: dict[str, torch.Tensor]) -> torch.Tensor:
        """Propagate scanning and post-termination mass on an acyclic event graph."""
        present = batch['present']
        n, events = present.shape
        flow = F.one_hot(torch.zeros(n, dtype=torch.long, device=present.device), events + 1).float()
        initiation = torch.sigmoid(self.initiation(batch['context']).squeeze(-1)) * present
        restart = torch.sigmoid(self.reinitiation(batch['restart']).squeeze(-1)) * batch['restart'][:, :, 2]
        if self.mode == 'no_reinit':
            restart = restart * 0
        for event in range(events):
            incoming = flow[:, event]
            selected = incoming * initiation[:, event]
            retained = incoming - selected
            keep_mask = 1 - F.one_hot(torch.full((n,), event, device=present.device), events + 1).float()
            flow = flow * keep_mask
            flow = flow.scatter_add(1, torch.full((n, 1), event + 1, device=present.device), retained[:, None])
            flow = flow.scatter_add(1, batch['destination'][:, event, None], (selected * restart[:, event])[:, None])
            productive = selected * batch['productive'][:, event] * torch.sigmoid(self.extension)
            flow = flow + F.one_hot(torch.full((n,), events, device=present.device), events + 1).float() * productive[:, None]
        return flow[:, -1]

    def forward(self, batch: dict[str, torch.Tensor]) -> torch.Tensor:
        """Predict normalized mean ribosome load with the selected mechanism."""
        base = self.base(batch['features']).squeeze(-1)
        if self.mode == 'features':
            return base
        if self.mode in {'scan', 'no_reinit'}:
            return base + F.softplus(self.scan_scale) * self.scanning_mass(batch).clamp_min(1e-6).log()
        hidden = self.conv(batch['sequence'])
        groups = range(3) if self.mode == 'framepool' else [None]
        pooled = []
        for frame in groups:
            h = hidden if frame is None else hidden[:, :, frame::3]
            mask = batch['mask'] if frame is None else batch['mask'][:, frame::3]
            pooled += [(h * mask[:, None]).sum(-1) / mask.sum(-1, keepdim=True).clamp_min(1),
                       h.masked_fill(mask[:, None] == 0, -1e6).max(-1).values]
        return self.readout(torch.cat(pooled, -1)).squeeze(-1)


@dataclass
class MappingAssay:
    """One RDAT construct with explicitly indexed experimental profiles."""

    name: str
    sequence: str
    structure: str
    offset: int
    positions: list[int]
    annotations: dict[int, str]
    profiles: dict[int, np.ndarray]
    metadata: str


def parse_rdat(text: str) -> list[MappingAssay]:
    """Parse scalar construct headers and indexed RDAT profiles without inferred rows."""
    assays = []
    current: dict[str, Any] | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        parts = stripped.split(None, 1)
        key, value = parts[0], parts[1] if len(parts) == 2 else ''
        if key == 'NAME':
            if current is not None:
                assays.append(MappingAssay(**current))
            current = dict(name=value, sequence='', structure='', offset=0, positions=[], annotations={}, profiles={}, metadata='')
        if current is None:
            continue
        if key in {'SEQUENCE', 'STRUCTURE'}:
            current[key.lower()] = value.split()[0]
        elif key == 'OFFSET':
            current['offset'] = int(value)
        elif key == 'SEQPOS':
            current['positions'] = [int(re.sub(r'[^0-9+-]', '', p)) for p in value.split()]
        elif key.startswith('ANNOTATION_DATA:'):
            index = int(key.split(':')[1])
            current['annotations'][index] = current['annotations'].get(index, '') + ' ' + value
        elif key.startswith('REACTIVITY:'):
            current['profiles'][int(key.split(':')[1])] = np.asarray([float(v) for v in value.split()], dtype=np.float32)
        elif key in {'ANNOTATION', 'COMMENT'}:
            current['metadata'] += value + '\n'
    if current is not None:
        assays.append(MappingAssay(**current))
    return assays


def structure_pairs(structure: str) -> set[tuple[int, int]]:
    """Recover nested and bracket-encoded pseudoknotted reference pairs."""
    stacks: dict[str, list[int]] = {key: [] for key in '([{<'}
    close = dict(zip(')]}>', '([{<'))
    pairs = set()
    for pos, character in enumerate(structure):
        if character in stacks:
            stacks[character].append(pos)
        elif character in close:
            stack = stacks[close[character]]
            if not stack:
                raise ValueError('unbalanced reference structure')
            pairs.add((stack.pop(), pos))
    if any(stacks.values()):
        raise ValueError('unbalanced reference structure')
    return pairs


def measured_adjacency(sequences: list[str]) -> list[list[int]]:
    """Connect unique measured sequences separated by exactly one substitution."""
    if len(set(sequences)) != len(sequences):
        raise ValueError('duplicate sequence nodes must be aggregated before graph construction')
    lookup = {sequence: index for index, sequence in enumerate(sequences)}
    neighbors = [[] for _ in sequences]
    for row, sequence in enumerate(sequences):
        for pos, base in enumerate(sequence):
            for alternative in BASES:
                if alternative != base:
                    partner = lookup.get(sequence[:pos] + alternative + sequence[pos + 1:])
                    if partner is not None:
                        neighbors[row].append(partner)
    return neighbors


def connected_components(neighbors: list[list[int]]) -> list[list[int]]:
    """Find components without using activity labels or thresholds."""
    unseen = set(range(len(neighbors)))
    components = []
    while unseen:
        start = min(unseen)
        unseen.remove(start)
        component, pending = [], [start]
        while pending:
            node = pending.pop()
            component.append(node)
            for partner in neighbors[node]:
                if partner in unseen:
                    unseen.remove(partner)
                    pending.append(partner)
        components.append(sorted(component))
    return sorted(components, key=lambda c: (-len(c), c[0]))
