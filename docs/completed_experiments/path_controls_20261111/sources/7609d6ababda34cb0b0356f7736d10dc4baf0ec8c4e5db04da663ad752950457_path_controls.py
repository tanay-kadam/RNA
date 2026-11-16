"""Known lazy and bidirectional node-query controls for RNA path discovery."""
from __future__ import annotations

from collections import deque
import heapq

import numpy as np
from scipy.special import ndtr


def topology_distances(neighbors: list[list[int]], source: int) -> np.ndarray:
    """Compute label-free unweighted distances, retaining unreachable nodes as infinity."""
    distance = np.full(len(neighbors), np.inf)
    distance[source] = 0
    queue = deque([source])
    while queue:
        node = queue.popleft()
        for partner in neighbors[node]:
            if not np.isfinite(distance[partner]):
                distance[partner] = distance[node] + 1
                queue.append(partner)
    return distance


def optimistic_shortest_path(neighbors: list[list[int]], observations: dict[int, float],
                             source: int, target: int, costs: np.ndarray | None = None) -> list[int]:
    """Search known topology while excluding only purchased inactive nodes."""
    blocked = {node for node, value in observations.items() if value < 0}
    if source in blocked or target in blocked:
        return []
    parents = {source: source}
    if costs is None:
        queue = deque([source])
        while queue:
            node = queue.popleft()
            if node == target:
                break
            for partner in neighbors[node]:
                if partner not in blocked and partner not in parents:
                    parents[partner] = node
                    queue.append(partner)
    else:
        distances = np.full(len(neighbors), np.inf)
        distances[source] = 0
        queue = [(0., source)]
        while queue:
            distance, node = heapq.heappop(queue)
            if distance > distances[node]:
                continue
            if node == target:
                break
            for partner in neighbors[node]:
                if partner in blocked:
                    continue
                candidate = distance + costs[partner]
                if candidate < distances[partner]:
                    distances[partner] = candidate
                    parents[partner] = node
                    heapq.heappush(queue, (candidate, partner))
    if target not in parents:
        return []
    path = [target]
    while path[-1] != source:
        path.append(parents[path[-1]])
    return list(reversed(path))


def observed_safe_path(neighbors: list[list[int]], observations: dict[int, float],
                       source: int, target: int) -> list[int]:
    """Return a certificate whose vertices have all been purchased and found active."""
    if observations.get(source, -1) < 0 or observations.get(target, -1) < 0:
        return []
    parents = {source: source}
    pending = deque([source])
    while pending:
        node = pending.popleft()
        if node == target:
            path = [target]
            while path[-1] != source:
                path.append(parents[path[-1]])
            return list(reversed(path))
        for partner in neighbors[node]:
            if partner not in parents and observations.get(partner, -1) >= 0:
                parents[partner] = node
                pending.append(partner)
    return []


def safe_boundary(neighbors: list[list[int]], observations: dict[int, float],
                  source: int) -> dict[int, int]:
    """Find unqueried neighbors and their depths from an observed-safe component."""
    safe_depth = {source: 0}
    boundary: dict[int, int] = {}
    pending = deque([source])
    while pending:
        node = pending.popleft()
        for partner in neighbors[node]:
            depth = safe_depth[node] + 1
            if partner not in observations:
                boundary[partner] = min(depth, boundary.get(partner, depth))
            elif observations[partner] >= 0 and partner not in safe_depth:
                safe_depth[partner] = depth
                pending.append(partner)
    return boundary


def viability_probabilities(features: np.ndarray, covariance: np.ndarray, weights: np.ndarray,
                             noise: float, observations: dict[int, float]) -> np.ndarray:
    """Use the same Gaussian predictive model for belief-aware control selectors."""
    variance = np.maximum(np.sum((features @ covariance) * features, axis=1) + noise, 1e-12)
    probabilities = ndtr((features @ weights) / np.sqrt(variance))
    for node, value in observations.items():
        probabilities[node] = float(value >= 0)
    return probabilities


def choose_control_query(neighbors: list[list[int]], observations: dict[int, float], source: int,
                         target: int, mode: str, probabilities: np.ndarray | None = None,
                         endpoint_distances: tuple[np.ndarray, np.ndarray] | None = None) -> int | None:
    """Adapt established search selectors to unit-cost, thresholded node observations."""
    if mode.startswith('bidirectional_'):
        boundaries = [safe_boundary(neighbors, observations, endpoint) for endpoint in [source, target]]
        if not any(boundaries):
            return None
        side = min([i for i in range(2) if boundaries[i]], key=lambda i: (len(boundaries[i]), i))
        boundary = boundaries[side]
        if mode == 'bidirectional_goal':
            if endpoint_distances is None:
                raise ValueError('goal-directed search requires label-free topology distances')
            distance = endpoint_distances[1 - side]
            return min(boundary, key=lambda node: (distance[node], boundary[node], node))
        return min(boundary, key=lambda node: (boundary[node], node))
    if mode == 'lazy_probability_failfast':
        if probabilities is None:
            raise ValueError('belief-weighted search requires probabilities')
        costs = -np.log(np.clip(probabilities, 1e-12, 1)) + 1e-9
        path = optimistic_shortest_path(neighbors, observations, source, target, costs)
    else:
        path = optimistic_shortest_path(neighbors, observations, source, target)
    positions = [index for index, node in enumerate(path) if node not in observations]
    if not positions:
        return None
    if mode == 'lazy_forward':
        return path[positions[0]]
    if mode == 'lazy_backward':
        return path[positions[-1]]
    if mode == 'lazy_alternate':
        return path[positions[0] if (len(observations) - 2) % 2 == 0 else positions[-1]]
    if mode == 'lazy_bisection':
        known = [index for index, node in enumerate(path) if node in observations]
        selected = max(positions, key=lambda index: min(abs(index - other) for other in known))
        return path[selected]
    if mode in {'lazy_failfast', 'lazy_probability_failfast'}:
        if probabilities is None:
            raise ValueError('fail-fast selector requires probabilities')
        return min([path[index] for index in positions], key=lambda node: probabilities[node])
    raise ValueError(f'unknown control: {mode}')
