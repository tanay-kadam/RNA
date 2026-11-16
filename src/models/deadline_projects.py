"""Exact sequence utilities and small retrospective measurement-design algorithms."""
from __future__ import annotations

from collections import deque
from itertools import combinations, product
from typing import Any, Iterable

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.special import xlogy
from scipy.stats import rankdata

BASES = 'ACGU'


def normalize_rna(sequence: str) -> str:
    """Normalize an unambiguous RNA sequence without silently dropping bases."""
    value = sequence.upper().replace('T', 'U')
    if not value or set(value) - set(BASES):
        raise ValueError('expected nonempty unambiguous RNA')
    return value


def canonical_motifs(arms: Iterable[str]) -> list[str]:
    """Deduplicate canonical 6mer/7mer-m8/7mer-A1/8mer motif strings."""
    complement = str.maketrans('ACGU', 'UGCA')
    motifs: set[str] = set()
    for raw in arms:
        arm = normalize_rna(raw)
        if len(arm) < 8:
            continue
        six = arm[1:7].translate(complement)[::-1]
        seven = arm[1:8].translate(complement)[::-1]
        motifs.update([six, seven, six + 'A', seven + 'A'])
    return sorted(motifs)


class MotifIndex:
    """Complete four-letter Aho–Corasick scanner with explicit motif identities."""

    def __init__(self, motifs: Iterable[str]) -> None:
        self.motifs = sorted({normalize_rna(m) for m in motifs})
        if not self.motifs:
            raise ValueError('empty motif dictionary')
        self.lookup = {m: j for j, m in enumerate(self.motifs)}
        self.lengths = np.array([len(m) for m in self.motifs], dtype=np.int32)
        self.distinct_lengths = sorted(set(self.lengths.tolist()))
        trie: list[dict[int, int]] = [{}]
        output: list[list[int]] = [[]]
        for j, motif in enumerate(self.motifs):
            state = 0
            for base in motif:
                letter = BASES.index(base)
                if letter not in trie[state]:
                    trie[state][letter] = len(trie)
                    trie.append({}); output.append([])
                state = trie[state][letter]
            output[state].append(j)
        transition = np.zeros((len(trie), 4), dtype=np.int32)
        failure = np.zeros(len(trie), dtype=np.int32)
        queue: deque[int] = deque()
        for letter, child in trie[0].items():
            transition[0, letter] = child
            queue.append(child)
        while queue:
            state = queue.popleft()
            for letter in range(4):
                if letter in trie[state]:
                    child = trie[state][letter]
                    failure[child] = transition[failure[state], letter]
                    transition[state, letter] = child
                    output[child].extend(output[failure[child]])
                    queue.append(child)
                else:
                    transition[state, letter] = transition[failure[state], letter]
        self.transition = transition
        self.output = [tuple(values) for values in output]
        self.character_code = {b: j for j, b in enumerate(BASES)}

    def scan(self, sequence: str) -> set[tuple[int, int]]:
        """Return every overlapping `(start, motif_id)` occurrence."""
        state, result = 0, set()
        for pos, base in enumerate(sequence):
            state = int(self.transition[state, self.character_code[base]])
            for motif in self.output[state]:
                result.add((pos - int(self.lengths[motif]) + 1, motif))
        return result

    def windows(self, sequence: str) -> set[tuple[int, int]]:
        """Independently scan fixed-length dictionary windows, without automaton state."""
        result = set()
        for length in self.distinct_lengths:
            for pos in range(len(sequence) - length + 1):
                motif = self.lookup.get(sequence[pos:pos + length])
                if motif is not None:
                    result.add((pos, motif))
        return result


def valid_edit(original: str, edited: str, editable: Iterable[int], banned: str,
               index: MotifIndex) -> bool:
    """Independently check protected bases, selected removal and no new dictionary sites."""
    positions = set(editable)
    if len(original) != len(edited) or set(edited) - set(BASES):
        return False
    if any(a != b and j not in positions for j, (a, b) in enumerate(zip(original, edited))):
        return False
    return banned not in edited and index.windows(edited) <= index.windows(original)


def minimum_motif_edit(original: str, editable: Iterable[int], banned: str,
                       index: MotifIndex) -> dict[str, Any]:
    """Minimize substitutions exactly over a position-by-automaton shortest path."""
    original = normalize_rna(original); banned = normalize_rna(banned)
    positions = set(editable)
    if not positions <= set(range(len(original))) or banned not in index.lookup:
        raise ValueError('invalid edit positions or missing forbidden motif')
    before = index.scan(original)
    banned_id = index.lookup[banned]
    costs = {0: 0}
    history: list[dict[int, tuple[int, str]]] = []
    expanded = 0
    for pos, base in enumerate(original):
        allowed = BASES if pos in positions else base
        new_costs: dict[int, int] = {}
        parents: dict[int, tuple[int, str]] = {}
        valid_states: dict[int, bool] = {}
        for state, cost in costs.items():
            for letter in allowed:
                nxt = int(index.transition[state, index.character_code[letter]])
                if nxt not in valid_states:
                    valid_states[nxt] = all(m != banned_id and
                        (pos - int(index.lengths[m]) + 1, m) in before for m in index.output[nxt])
                expanded += 1
                if not valid_states[nxt]:
                    continue
                value = cost + (letter != base)
                if value < new_costs.get(nxt, len(original) + 1):
                    new_costs[nxt] = value
                    parents[nxt] = (state, letter)
        history.append(parents); costs = new_costs
        if not costs:
            return {'feasible': False, 'sequence': None, 'cost': None, 'expanded': expanded}
    state = min(costs, key=lambda s: (costs[s], s))
    cost = int(costs[state]); output = []
    for parents in reversed(history):
        state, base = parents[state]
        output.append(base)
    return {'feasible': True, 'sequence': ''.join(reversed(output)), 'cost': cost, 'expanded': expanded}


def exhaustive_motif_edit(original: str, editable: Iterable[int], banned: str,
                         index: MotifIndex) -> dict[str, Any]:
    """Enumerate mutations in increasing Hamming cost as an independent exact control."""
    editable = sorted(set(editable)); examined = 0
    original_matches = index.windows(original)
    for size in range(len(editable) + 1):
        for positions in combinations(editable, size):
            alternatives = [[b for b in BASES if b != original[p]] for p in positions]
            for changes in product(*alternatives):
                sequence = list(original)
                for pos, base in zip(positions, changes):
                    sequence[pos] = base
                edited = ''.join(sequence); examined += 1
                if banned not in edited and index.windows(edited) <= original_matches:
                    return {'feasible': True, 'sequence': edited, 'cost': size, 'examined': examined}
    return {'feasible': False, 'sequence': None, 'cost': None, 'examined': examined}


def greedy_motif_edit(original: str, editable: Iterable[int], banned: str,
                     index: MotifIndex, rule: str = 'coverage') -> dict[str, Any]:
    """Break motifs greedily with immediate full constraints and optional adjacent pairs."""
    if rule not in {'coverage', 'preserve', 'adjacent'}:
        raise ValueError('unknown greedy rule')
    original_matches = index.windows(original)
    positions = sorted(set(editable)); current = original
    while banned in current:
        old_count = sum(current[j:j + len(banned)] == banned for j in range(len(current) - len(banned) + 1))
        best = None
        moves = ([(p,) for p in positions] if rule != 'adjacent' else
                 [(p, p + 1) for p in positions if p + 1 in positions])
        for move in moves:
            if any(current[p] != original[p] for p in move):
                continue
            choices = [[b for b in BASES if b != current[p]] for p in move]
            for letters in product(*choices):
                value = list(current)
                for p, base in zip(move, letters):
                    value[p] = base
                edited = ''.join(value)
                count = sum(edited[j:j + len(banned)] == banned for j in range(len(edited) - len(banned) + 1))
                if count >= old_count:
                    continue
                matches = index.windows(edited)
                if not matches <= original_matches:
                    continue
                lost = len(original_matches - matches)
                criterion = (count, lost if rule == 'preserve' else 0, move, letters)
                if best is None or criterion < best[0]:
                    best = (criterion, edited)
        if best is None:
            return {'feasible': False, 'sequence': None, 'cost': None}
        current = best[1]
    return {'feasible': True, 'sequence': current,
            'cost': sum(a != b for a, b in zip(original, current))}


def motif_seed_score(guide: str, target: str, weights: list[float]) -> float:
    """Score strongest canonical class at each 6mer anchor, with no learned labels."""
    guide, target = normalize_rna(guide), normalize_rna(target)
    if len(guide) < 8 or len(weights) != 4:
        raise ValueError('need eight guide bases and four class weights')
    complement = str.maketrans('ACGU', 'UGCA')
    six = guide[1:7].translate(complement)[::-1]
    seven = guide[1:8].translate(complement)[::-1]
    total, start = 0., 0
    while True:
        start = target.find(six, start)
        if start < 0:
            break
        m8 = start > 0 and target[start - 1:start + 6] == seven
        a1 = start + 6 < len(target) and target[start + 6] == 'A'
        total += weights[3 if m8 and a1 else 1 if m8 else 2 if a1 else 0]
        start += 1
    return float(total)


def mixture_certificates(scores: np.ndarray, mixture: tuple[float, float], k: int) -> dict[str, Any]:
    """Find pessimistic maximum ranks at all affine crossing cells and their boundaries."""
    scores = np.asarray(scores, np.float64)
    if scores.ndim != 2 or scores.shape[1] != 2 or not np.isfinite(scores).all():
        raise ValueError('expected finite target-by-two-arm scores')
    lo, hi = mixture
    if not 0 <= lo < hi <= 1 or not 1 <= k <= len(scores):
        raise ValueError('invalid mixture or top-k')
    intercept, slope = scores[:, 1], scores[:, 0] - scores[:, 1]
    points = {float(lo), float(hi)}
    for i, j in combinations(range(len(scores)), 2):
        denominator = slope[i] - slope[j]
        if denominator != 0:
            cross = (intercept[j] - intercept[i]) / denominator
            if lo < cross < hi:
                points.add(float(cross))
    boundaries = np.array(sorted(points))
    probes = np.sort(np.r_[boundaries, (boundaries[:-1] + boundaries[1:]) / 2])
    values = intercept[None] + probes[:, None] * slope[None]
    # Rounding makes algebraically identical crossing scores share a pessimistic tie.
    ranks = rankdata(-np.round(values, 10), method='max', axis=1).astype(np.int32)
    maximum = ranks.max(axis=0)
    endpoints = intercept[None] + np.array([lo, hi])[:, None] * slope[None]
    lower, upper = endpoints.min(0), endpoints.max(0)
    independent = 1 + (upper[None, :] >= lower[:, None] - 1e-10).sum(axis=1) - 1
    return {'probes': probes, 'maximum_rank': maximum, 'guaranteed': maximum <= k,
            'independent_rank_bound': independent, 'independent_guaranteed': independent <= k,
            'crossings': len(boundaries) - 2}


def group_weights(groups: np.ndarray) -> np.ndarray:
    """Give each independent group equal total fitting weight."""
    _, inverse, counts = np.unique(groups, return_inverse=True, return_counts=True)
    values = 1. / counts[inverse]
    return values / values.mean()


def group_metrics(errors: np.ndarray, groups: np.ndarray) -> dict[str, Any]:
    """Report equal-group mean and maximum, retaining all group means."""
    values = {str(g): float(np.mean(errors[groups == g])) for g in np.unique(groups)}
    return {'mean': float(np.mean(list(values.values()))), 'worst': float(max(values.values())), 'groups': values}


def segment_costs(probability: np.ndarray, groups: np.ndarray, smoothing: float) -> tuple[np.ndarray, list[tuple[int, int]], np.ndarray]:
    """Fit a group-balanced raw histogram template and additive per-parent KL costs."""
    probability = np.asarray(probability, dtype=np.float64)
    if probability.ndim != 2 or np.any(probability < 0) or smoothing <= 0:
        raise ValueError('invalid histogram or smoothing')
    if not np.allclose(probability.sum(1), 1):
        raise ValueError('histograms must sum to one')
    unique = np.unique(groups)
    template = np.stack([probability[groups == g].mean(0) for g in unique]).mean(0) + smoothing
    template /= template.sum()
    edges = [(a, b) for a in range(probability.shape[1]) for b in range(a + 1, probability.shape[1] + 1)]
    costs = []
    for a, b in edges:
        part = probability[:, a:b]; mass = part.sum(1)
        q = template[a:b] / template[a:b].sum()
        error = (xlogy(part, part).sum(1) - xlogy(mass, mass) - part @ np.log(q)).clip(0)
        costs.append([float(error[groups == g].mean()) for g in unique])
    return template, edges, np.array(costs)


def optimal_partition(edges: list[tuple[int, int]], costs: np.ndarray, bins: int,
                      budget: int, objective: str, seconds: float = 90.) -> dict[str, Any]:
    """Solve mean-cost segmentation by DP or maximum-parent segmentation by a path MILP."""
    if not 1 <= budget <= bins or costs.shape[0] != len(edges):
        raise ValueError('invalid partition problem')
    mean = costs.mean(1)
    lookup = {edge: j for j, edge in enumerate(edges)}
    if objective == 'mean':
        dp = np.full((budget + 1, bins + 1), np.inf); dp[0, 0] = 0
        parent = np.full(dp.shape, -1, dtype=int)
        for k in range(1, budget + 1):
            for end in range(k, bins + 1):
                options = [(dp[k - 1, start] + mean[lookup[start, end]], start) for start in range(k - 1, end)]
                dp[k, end], parent[k, end] = min(options)
        cuts, end = [bins], bins
        for k in range(budget, 0, -1):
            end = int(parent[k, end]); cuts.append(end)
        return {'cuts': sorted(cuts), 'objective': float(dp[budget, bins]), 'optimal': True, 'solver': 'dynamic_program'}
    if objective != 'minimax':
        raise ValueError('unknown partition objective')
    n = len(edges)
    flow = np.zeros((bins + 1, n + 1))
    for j, (a, b) in enumerate(edges):
        flow[a, j] += 1; flow[b, j] -= 1
    rhs = np.zeros(bins + 1); rhs[0], rhs[-1] = 1, -1
    count = np.r_[np.ones(n), 0.][None]
    worst = np.c_[costs.T, -np.ones(costs.shape[1])]
    c = np.r_[np.zeros(n), 1.]
    result = milp(c, integrality=np.r_[np.ones(n), 0], bounds=Bounds(np.zeros(n + 1), np.r_[np.ones(n), np.inf]),
                  constraints=[LinearConstraint(flow, rhs, rhs), LinearConstraint(count, budget, budget),
                               LinearConstraint(worst, -np.inf, 0)],
                  options={'time_limit': seconds, 'mip_rel_gap': 0.})
    if result.x is None:
        raise RuntimeError(f'partition solver has no feasible result: {result.message}')
    chosen = [edges[j] for j in range(n) if result.x[j] > .5]
    cuts = sorted({p for edge in chosen for p in edge})
    if len(chosen) != budget or chosen != list(zip(cuts[:-1], cuts[1:])):
        raise ValueError('solver returned a disconnected partition')
    return {'cuts': cuts, 'objective': float(result.fun), 'optimal': bool(result.success),
            'solver': 'scipy_milp', 'gap': float(result.mip_gap), 'message': result.message}


def enumerate_partition(edges: list[tuple[int, int]], costs: np.ndarray, bins: int,
                        budget: int, objective: str) -> dict[str, Any]:
    """Check a small partition optimum by independent complete cut enumeration."""
    lookup = {edge: j for j, edge in enumerate(edges)}
    best = None; count = 0
    for interior in combinations(range(1, bins), budget - 1):
        cuts = [0, *interior, bins]
        total = costs[[lookup[a, b] for a, b in zip(cuts[:-1], cuts[1:])]].sum(0)
        value = float(total.max() if objective == 'minimax' else total.mean())
        count += 1
        if best is None or value < best[0]:
            best = (value, cuts)
    if best is None:
        raise ValueError('no valid partition')
    return {'objective': best[0], 'cuts': best[1], 'enumerated': count}


def merge_histograms(probability: np.ndarray, cuts: list[int]) -> np.ndarray:
    """Reveal only contiguous merged histogram masses."""
    if cuts[0] != 0 or cuts[-1] != probability.shape[1] or any(a >= b for a, b in zip(cuts[:-1], cuts[1:])):
        raise ValueError('invalid histogram partition')
    return np.stack([probability[:, a:b].sum(1) for a, b in zip(cuts[:-1], cuts[1:])], axis=1)


def reconstruct_merged(merged: np.ndarray, template: np.ndarray, cuts: list[int]) -> np.ndarray:
    """Reconstruct with only the observed merged masses and training-fitted template."""
    if merged.shape[1] != len(cuts) - 1 or cuts[-1] != len(template) or np.any(template <= 0):
        raise ValueError('invalid merged histogram or template')
    result = np.zeros((len(merged), len(template)))
    for j, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        result[:, a:b] = merged[:, j, None] * (template[a:b] / template[a:b].sum())
    return result


def histogram_kl(probability: np.ndarray, prediction: np.ndarray) -> np.ndarray:
    """Compute zero-safe per-record KL against a strictly supported reconstruction."""
    return (xlogy(probability, probability) - xlogy(probability, prediction.clip(1e-300))).sum(1).clip(0)


def mutate_sequence(sequence: str, changes: dict[int, str]) -> str:
    """Apply substitution batches after checking positions and alphabet."""
    if any(p < 0 or p >= len(sequence) or b not in BASES for p, b in changes.items()):
        raise ValueError('invalid substitution')
    result = list(sequence)
    for pos, base in changes.items():
        result[pos] = base
    return ''.join(result)


def affected_windows(sequence_length: int, changes: Iterable[int], lengths: list[int]) -> list[tuple[int, int]]:
    """Union all motif windows that intersect any substituted coordinate."""
    positions = list(changes)
    if any(p < 0 or p >= sequence_length for p in positions):
        raise ValueError('invalid changed position')
    return sorted({(start, length) for p in positions for length in lengths
                   for start in range(max(0, p - length + 1), min(p, sequence_length - length) + 1)})


def local_mutation_delta(original: str, edited: str, changes: Iterable[int],
                         index: MotifIndex) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
    """Elementary strong baseline: scan old and new affected dictionary windows."""
    old, new = set(), set()
    for start, length in affected_windows(len(original), changes, index.distinct_lengths):
        before = index.lookup.get(original[start:start + length])
        after = index.lookup.get(edited[start:start + length])
        if before is not None:
            old.add((start, before))
        if after is not None:
            new.add((start, after))
    return old - new, new - old


class MutationIndex:
    """Index original motif occurrences by covered coordinates for variant batches."""

    def __init__(self, original: str, motifs: MotifIndex) -> None:
        self.original, self.motifs = original, motifs
        self.matches = motifs.scan(original)
        self.covered: list[set[tuple[int, int]]] = [set() for _ in original]
        for start, motif in self.matches:
            for pos in range(start, start + int(motifs.lengths[motif])):
                self.covered[pos].add((start, motif))

    def delta(self, edited: str, changes: Iterable[int]) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
        """Remove indexed affected originals and scan only changed new windows."""
        positions = list(changes)
        old = set().union(*(self.covered[p] for p in positions))
        new = set()
        for start, length in affected_windows(len(edited), positions, self.motifs.distinct_lengths):
            motif = self.motifs.lookup.get(edited[start:start + length])
            if motif is not None:
                new.add((start, motif))
        return old - new, new - old
