"""Additional paid-action controls; no training or access to unrevealed truth."""
from __future__ import annotations

from typing import Any

import numpy as np

from src.graph.reliable_discovery import VerificationState


def myopic_action(state: VerificationState, identity_cost: float, edge_cost: float,
                  remaining: float) -> tuple[str, int] | None:
    """Use expected immediate yield/cost, including identity cost after positive queries."""
    actions = []
    for group in np.unique(state.groups):
        if int(group) in state.resolved or identity_cost > remaining + 1e-9:
            continue
        known = int(np.sum((state.groups == group) & (state.edge_outcomes == 1)))
        if known:
            actions.append(('identity', int(group), known / identity_cost))
    if edge_cost <= remaining + 1e-9:
        for index in np.flatnonzero(state.edge_outcomes < 0):
            p = float(state.probabilities[index])
            if int(state.groups[index]) in state.resolved:
                value = p / edge_cost
            else:
                if edge_cost + identity_cost > remaining + 1e-9:
                    continue
                value = p / (edge_cost + p * identity_cost)
            actions.append(('edge', int(index), value))
    if not actions:
        return None
    chosen = max(actions, key=lambda row: row[2])
    return chosen[0], chosen[1]


def myopic_replay(groups: np.ndarray, probabilities: np.ndarray, labels: np.ndarray,
                   truth_identity: dict[int, int], candidate_probabilities: np.ndarray,
                   identity_cost: float, edge_cost: float, budget: float) -> dict[str, Any]:
    """Replay paid queries with the same oracle contract as the original policy."""
    state = VerificationState(groups.copy(), probabilities.copy(), np.full(len(groups), -1), set())
    spent, area, discoveries = 0., 0., 0
    history = []
    while True:
        action = myopic_action(state, identity_cost, edge_cost, budget - spent)
        if action is None:
            break
        kind, index = action
        cost = identity_cost if kind == 'identity' else edge_cost
        area += cost * discoveries
        spent += cost
        if kind == 'identity':
            state.resolved.add(index)
            outcome = truth_identity[index]
            mask = (groups == index) & (state.edge_outcomes < 0)
            state.probabilities[mask] = candidate_probabilities[mask, outcome]
        else:
            outcome = int(labels[index])
            state.edge_outcomes[index] = outcome
            state.probabilities[index] = outcome
        discoveries = int(np.sum((state.edge_outcomes == 1) & np.isin(groups, list(state.resolved))))
        history.append({'action': kind, 'index': index, 'cost': cost, 'spent': spent,
                        'outcome': int(outcome), 'discoveries': discoveries})
    area += (budget - spent) * discoveries
    return {'discoveries': discoveries, 'spent': spent, 'budget': budget, 'history': history,
            'normalized_area': area / (max(budget, 1) * max(int(np.sum(labels == 1)), 1))}
