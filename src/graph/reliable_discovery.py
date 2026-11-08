"""Evidence grouping, identity stress tests and budgeted verification primitives."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

def pair_key(a: int, b: int) -> tuple[int, int]:
    """Canonicalize an undirected RNA pair."""
    return (min(int(a), int(b)), max(int(a), int(b)))


def source_partitions(rows: list[dict[str, Any]], fractions: list[float], seed: int
                      ) -> tuple[dict[tuple[int, int], str], dict[str, Any]]:
    """Keep duplicate assertions and all their publications in indivisible groups."""
    assertions: dict[tuple[str, str], tuple[str, ...]] = {}
    for row in rows:
        key = tuple(map(str, pair_key(row['a'], row['b'])))
        assertions[key] = tuple(sorted(set(assertions.get(key, ())) | set(row['publications'])))
    if len(fractions) != 3 or min(fractions) <= 0 or not np.isclose(sum(fractions), 1):
        raise ValueError('three positive fractions must sum to one')
    parent: dict[str, str] = {}

    def find(value: str) -> str:
        parent.setdefault(value, value)
        if parent[value] != value:
            parent[value] = find(parent[value])
        return parent[value]

    for pubs in assertions.values():
        for pub in pubs:
            left, right = find(pubs[0]), find(pub)
            parent[max(left, right)] = min(left, right)
    groups = sorted({find(pub) for pub in parent})
    rng = np.random.default_rng(seed)
    assignment = {g: str(rng.choice(['train', 'validation', 'test'], p=fractions)) for g in groups}
    mapping = {pub: assignment[find(pub)] for pub in parent}
    weights: dict[str, int] = defaultdict(int)
    for pubs in assertions.values():
        if pubs:
            weights[find(pubs[0])] += 1
    counts = {'publication_components': len(groups),
              'largest_component_assertions': max(weights.values(), default=0),
              'publication_component_ids': {pub: find(pub) for pub in parent}}
    result = {}
    for (a, b), pubs in assertions.items():
        if not pubs:
            continue
        phases = {mapping[p] for p in pubs}
        if len(phases) != 1:
            raise AssertionError('a publication component crossed phases')
        result[pair_key(int(a), int(b))] = phases.pop()
    return result, {'publication_phase': mapping, **counts}


def sample_unlabeled(positives: np.ndarray, types: np.ndarray, degree: np.ndarray,
                     forbidden: set[tuple[int, int]], rng: np.random.Generator,
                     bins: int, used: set[tuple[int, int]] | None = None) -> np.ndarray:
    """Match one endpoint, other-endpoint type and quantile degree stratum."""
    excluded = set(forbidden) | (used or set())
    cuts = np.unique(np.quantile(np.log1p(degree), np.linspace(0, 1, bins + 1)[1:-1]))
    strata = np.digitize(np.log1p(degree), cuts)
    pools = {(str(t), int(s)): np.flatnonzero((types == t) & (strata == s))
             for t in np.unique(types) for s in np.unique(strata)}
    output = []
    for a, b in positives:
        found = None
        orientations = [(int(a), int(b)), (int(b), int(a))]
        rng.shuffle(orientations)
        for head, tail in orientations:
            pool = pools[(str(types[tail]), int(strata[tail]))]
            for candidate in rng.permutation(pool):
                key = pair_key(head, int(candidate))
                if head != candidate and key not in excluded:
                    found = key
                    break
            if found is not None:
                break
        if found is None:
            raise ValueError('no type/degree-matched nonedge; do not silently relax matching')
        output.append(found)
        excluded.add(found)
    return np.asarray(output, dtype=np.int64).reshape(-1, 2)


def binary_metrics(labels: np.ndarray, scores: np.ndarray) -> dict[str, float]:
    """Report metrics against supplied benchmark labels, not binding truth."""
    if not np.isfinite(scores).all() or len(labels) != len(scores):
        raise ValueError('invalid prediction vector')
    return {'ap': float(average_precision_score(labels, scores)),
            'auroc': float(roc_auc_score(labels, scores)),
            'prevalence': float(np.mean(labels)), 'examples': int(len(labels))}


def capture_propensities(covariate: np.ndarray, intercepts: list[float], slope: float
                        ) -> np.ndarray:
    """Configured simulated observation probabilities; never inferred biological truth."""
    values = np.asarray(covariate)[:, None] * slope + np.asarray(intercepts)[None, :]
    return 1 / (1 + np.exp(-np.clip(values, -30, 30)))


def estimate_capture_union(captures: np.ndarray, covariate: np.ndarray, bins: int,
                           min_overlap: int, floor: float) -> tuple[np.ndarray, dict[str, Any]]:
    """Estimate union propensity from observed overlaps without latent positive labels."""
    captures = np.asarray(captures, dtype=bool)
    if captures.ndim != 2 or captures.shape[1] != 2:
        raise ValueError('two capture channels required')
    cuts = np.unique(np.quantile(covariate, np.linspace(0, 1, bins + 1)[1:-1]))
    strata = np.digitize(covariate, cuts)

    def estimate(mask: np.ndarray) -> tuple[float, int]:
        c = captures[mask]
        n1, n2 = int(c[:, 0].sum()), int(c[:, 1].sum())
        both = int(np.all(c, axis=1).sum())
        population = (n1 + 1) * (n2 + 1) / (both + 1) - 1
        observed = int(np.any(c, axis=1).sum())
        return float(np.clip(observed / max(population, observed, 1), floor, 1)), both

    pooled, _ = estimate(np.ones(len(captures), dtype=bool))
    probabilities = np.full(len(captures), pooled)
    details = []
    for stratum in np.unique(strata):
        mask = strata == stratum
        value, overlap = estimate(mask)
        fallback = overlap < min_overlap
        probabilities[mask] = pooled if fallback else value
        details.append({'stratum': int(stratum), 'n': int(mask.sum()),
                        'overlap': overlap, 'fallback': fallback,
                        'union_propensity': pooled if fallback else value})
    return probabilities, {'pooled': pooled, 'strata': details}


def event_weights(records: list[dict[str, Any]], deduplicate: bool) -> dict[str, float]:
    """Copies of the same event never create independent support when deduplicating."""
    events: dict[str, set[str]] = defaultdict(set)
    counts: dict[str, int] = defaultdict(int)
    for row in records:
        key = str(row['pair'])
        events[key].add(str(row['event']))
        counts[key] += 1
    return {key: float(len(events[key]) if deduplicate else counts[key]) for key in counts}


def identity_actions(scores: np.ndarray, prior: np.ndarray, method: str,
                     thresholds: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
    """Return no/broad/fine claim levels and identity choices using visible beliefs only."""
    if scores.shape != prior.shape or np.any(prior < 0) or not np.allclose(prior.sum(1), 1):
        raise ValueError('invalid candidate identity distributions')
    broad_threshold, fine_threshold = thresholds
    mean = (scores * prior).sum(1)
    choice = np.argmax(prior, axis=1)
    confidence = prior[np.arange(len(prior)), choice]
    chosen = scores[np.arange(len(scores)), choice]
    if method == 'canonical':
        choice = np.zeros(len(scores), dtype=int)
        level = 2 * (scores[:, 0] >= fine_threshold).astype(int)
    elif method == 'mean_abstain':
        level = 2 * ((mean >= broad_threshold) & (confidence >= fine_threshold)).astype(int)
    elif method == 'max_abstain':
        choice = np.argmax(scores, axis=1)
        level = 2 * ((scores.max(1) >= broad_threshold) &
                     (prior[np.arange(len(prior)), choice] >= fine_threshold)).astype(int)
    elif method in {'hierarchical_mean', 'hierarchical_robust'}:
        broad = mean if method == 'hierarchical_mean' else scores.min(1)
        fine = chosen * confidence
        level = (broad >= broad_threshold).astype(int)
        level[fine >= fine_threshold] = 2
    else:
        raise ValueError(method)
    return level, choice


def claim_metrics(levels: np.ndarray, choices: np.ndarray, truth_identity: np.ndarray,
                  labels: np.ndarray) -> dict[str, float]:
    """Score simulated identity truth and benchmark association correctness separately."""
    claimed = levels > 0
    correct = (labels == 1) & ((levels != 2) | (choices == truth_identity))
    return {'risk': float(np.mean(~correct[claimed])) if claimed.any() else 0.,
            'coverage': float(claimed.mean()), 'utility': float(levels.mean()),
            'fine_fraction': float(np.mean(levels == 2)), 'claims': int(claimed.sum()),
            'errors': int(np.sum(claimed & ~correct))}


def calibrate_claims(scores: np.ndarray, prior: np.ndarray, truth: np.ndarray,
                     labels: np.ndarray, method: str, grid: list[float],
                     risk_target: float) -> dict[str, Any]:
    """Select empirical risk/utility operating points on validation only."""
    best = {'thresholds': [1.01, 1.01], 'utility': 0., 'risk': 0., 'claims': 0}
    for broad in grid + [1.01]:
        for fine in grid + [1.01]:
            levels, choices = identity_actions(scores, prior, method, (broad, fine))
            metrics = claim_metrics(levels, choices, truth, labels)
            if metrics['risk'] <= risk_target and metrics['utility'] > best['utility']:
                best = {'thresholds': [broad, fine], **metrics}
    return best


@dataclass
class VerificationState:
    """Visible acquisition state; unrevealed labels/identities are deliberately absent."""
    groups: np.ndarray
    probabilities: np.ndarray
    edge_outcomes: np.ndarray
    resolved: set[int]


def acquisition(state: VerificationState, method: str, identity_cost: float,
                edge_cost: float, remaining: float, horizon: int,
                rng: np.random.Generator) -> tuple[str, int] | None:
    """Select a paid action without access to oracle truth."""
    unseen = np.flatnonzero(state.edge_outcomes < 0)
    actions: list[tuple[str, int, float]] = []
    if remaining + 1e-9 >= identity_cost:
        for group in np.unique(state.groups):
            group = int(group)
            if group in state.resolved:
                continue
            mask = state.groups == group
            confirmed = float(np.sum(state.edge_outcomes[mask] == 1))
            if method == 'resolve_first':
                value = float(state.probabilities[mask].sum()) / identity_cost
            elif method == 'joint_lookahead':
                future = np.sort(state.probabilities[mask & (state.edge_outcomes < 0)])[::-1][:horizon]
                value = confirmed / identity_cost
                for number in range(1, len(future) + 1):
                    cost = identity_cost + number * edge_cost
                    if cost <= remaining + 1e-9:
                        value = max(value, (confirmed + float(future[:number].sum())) / cost)
            else:
                value = confirmed / identity_cost
            if confirmed > 0 or method in {'resolve_first', 'joint_lookahead', 'random'}:
                actions.append(('identity', group, value))
    if remaining + 1e-9 >= edge_cost:
        for index in unseen:
            p = float(state.probabilities[index])
            resolved = int(state.groups[index]) in state.resolved
            if method == 'uncertainty':
                value = (1 - abs(2 * p - 1)) / edge_cost
            elif method == 'joint_lookahead':
                cost = edge_cost + (0 if resolved else identity_cost)
                value = p / cost if cost <= remaining + 1e-9 else 0.
            else:
                value = p / edge_cost
            actions.append(('edge', int(index), value))
    if not actions:
        return None
    if method == 'random':
        action = actions[int(rng.integers(len(actions)))]
    elif method == 'resolve_first':
        preferred = [a for a in actions if a[0] == 'identity'] or actions
        action = max(preferred, key=lambda a: a[2])
    elif method in {'score_first', 'uncertainty'}:
        preferred = [a for a in actions if a[0] == 'identity' and a[2] > 0] or actions
        action = max(preferred, key=lambda a: a[2])
    elif method == 'joint_lookahead':
        action = max(actions, key=lambda a: a[2])
    else:
        raise ValueError(method)
    return action[0], action[1]


def verification_replay(groups: np.ndarray, probabilities: np.ndarray, labels: np.ndarray,
                        truth_identity: dict[int, int], method: str, identity_cost: float,
                        edge_cost: float, budget: float, horizon: int, seed: int,
                        candidate_probabilities: np.ndarray | None = None
                        ) -> dict[str, Any]:
    """Run an explicitly simulated oracle, revealing truth only after each paid action."""
    state = VerificationState(groups.copy(), probabilities.copy(), np.full(len(groups), -1), set())
    rng = np.random.default_rng(seed)
    spent, area, discoveries = 0., 0., 0
    history = []
    while True:
        action = acquisition(state, method, identity_cost, edge_cost, budget - spent, horizon, rng)
        if action is None:
            break
        kind, index = action
        cost = identity_cost if kind == 'identity' else edge_cost
        area += discoveries * cost
        spent += cost
        if kind == 'identity':
            state.resolved.add(index)
            outcome = int(truth_identity[index])
            if candidate_probabilities is not None:
                unseen_group = (groups == index) & (state.edge_outcomes < 0)
                state.probabilities[unseen_group] = candidate_probabilities[unseen_group, outcome]
        else:
            outcome = int(labels[index])
            state.edge_outcomes[index] = outcome
            state.probabilities[index] = outcome
        discoveries = int(np.sum((state.edge_outcomes == 1) & np.isin(groups, list(state.resolved))))
        history.append({'action': kind, 'index': index, 'cost': cost, 'spent': spent,
                        'outcome': outcome, 'discoveries': discoveries})
    area += discoveries * (budget - spent)
    return {'discoveries': discoveries, 'spent': spent, 'budget': budget,
            'mean_discoveries_over_budget': area / max(budget, 1),
            'normalized_area': area / (max(budget, 1) * max(int(np.sum(labels == 1)), 1)), 'history': history,
            'oracle': 'simulated benchmark labels and concealed original identity'}
