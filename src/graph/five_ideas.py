"""Auditable mechanism and feasibility tests for five research proposals."""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from typing import Any, Iterable
import xml.etree.ElementTree as ET

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

Pair = tuple[int, int]


def canonical_pair(a: int, b: int) -> Pair:
    """Represent an undirected pair in one orientation."""
    return min(int(a), int(b)), max(int(a), int(b))


def witness_adjacency(support: dict[Pair, frozenset[str]],
                      failed: frozenset[str] = frozenset()) -> dict[int, set[int]]:
    """Retain an edge while any independent publication witness survives."""
    adjacency: dict[int, set[int]] = defaultdict(set)
    for (a, b), witnesses in support.items():
        if not witnesses:
            raise ValueError('a source-supported edge requires a witness')
        if witnesses - failed:
            adjacency[a].add(b)
            adjacency[b].add(a)
    return dict(adjacency)


def common_neighbor_bounds(support: dict[Pair, frozenset[str]], pairs: np.ndarray,
                           budget: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Bound common-neighbor counts; the one-source lower bound is exact."""
    if budget < 0:
        raise ValueError('negative failure budget')
    adjacency = witness_adjacency(support)
    upper, lower = [], []
    for a, b in pairs:
        neighbors = adjacency.get(int(a), set()) & adjacency.get(int(b), set())
        upper.append(len(neighbors))
        removed: Counter[str] = Counter()
        for middle in neighbors:
            left = support[canonical_pair(a, middle)]
            right = support[canonical_pair(b, middle)]
            if budget == 1:
                vulnerable = set()
                if len(left) == 1:
                    vulnerable.update(left)
                if len(right) == 1:
                    vulnerable.update(right)
                removed.update(vulnerable)
            else:
                # Counting each vulnerable path once per possible failed source
                # overestimates removals, hence remains a conservative bound.
                removed.update((set(left) if len(left) <= budget else set()) |
                               (set(right) if len(right) <= budget else set()))
        loss = sum(sorted(removed.values(), reverse=True)[:budget])
        lower.append(max(0, len(neighbors) - loss))
    return np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)


def enumerate_failure_scores(support: dict[Pair, frozenset[str]], pairs: np.ndarray,
                             budget: int) -> tuple[list[list[str]], np.ndarray]:
    """Evaluate every allowed source failure for a small exact reference."""
    groups = sorted(set().union(*support.values())) if support else []
    failures = [list(c) for k in range(budget + 1) for c in combinations(groups, k)]
    scores = []
    for failure in failures:
        adjacency = witness_adjacency(support, frozenset(failure))
        scores.append([len(adjacency.get(int(a), set()) & adjacency.get(int(b), set()))
                       for a, b in pairs])
    return failures, np.asarray(scores, dtype=float)


def reference_average_precision(labels: np.ndarray, scores: np.ndarray) -> float:
    """Recompute threshold AP, treating tied scores as a single threshold."""
    if len(labels) != len(scores) or not np.isfinite(scores).all():
        raise ValueError('invalid prediction alignment')
    if not np.isin(labels, [0, 1]).all() or labels.sum() == 0:
        raise ValueError('binary labels with at least one positive required')
    order = np.argsort(-scores, kind='stable')
    y, s = labels[order], scores[order]
    ends = np.r_[np.flatnonzero(s[:-1] != s[1:]), len(s) - 1]
    cumulative = np.cumsum(y)[ends]
    return float(np.sum(np.diff(np.r_[0., cumulative]) * cumulative / (ends + 1)) / y.sum())


def select_top(scores: np.ndarray, k: int, tie_order: np.ndarray | None = None) -> np.ndarray:
    """Break ties independently of labels, preserving a common ordering across methods."""
    if k < 1 or not np.isfinite(scores).all():
        raise ValueError('invalid selection')
    priority = np.arange(len(scores)) if tie_order is None else tie_order
    return np.lexsort((priority, -scores))[:k]


def maximin_shortlist(worlds: np.ndarray, k: int) -> tuple[np.ndarray, dict[str, Any]]:
    """Solve finite-world worst-case expected positive yield without outcome labels."""
    worlds = np.asarray(worlds, dtype=float)
    if worlds.ndim != 2 or not np.isfinite(worlds).all() or np.any((worlds < 0) | (worlds > 1)):
        raise ValueError('worlds must contain probabilities')
    n = worlds.shape[1]
    if not 0 < k <= n:
        raise ValueError('invalid shortlist budget')
    objective = np.r_[np.zeros(n), -1.]
    matrix = np.vstack([np.r_[np.ones(n), 0.], np.c_[-worlds, np.ones(len(worlds))]])
    constraint = LinearConstraint(matrix, np.r_[k, np.full(len(worlds), -np.inf)],
                                  np.r_[k, np.zeros(len(worlds))])
    solution = milp(objective, integrality=np.r_[np.ones(n), 0],
                    bounds=Bounds(np.zeros(n + 1), np.r_[np.ones(n), float(k)]),
                    constraints=constraint, options={'time_limit': 30, 'mip_rel_gap': 0.0})
    if not solution.success or solution.x is None:
        raise RuntimeError(f'maximin solver did not finish: {solution.message}')
    chosen = np.flatnonzero(solution.x[:n] > .5)
    if len(chosen) != k:
        raise AssertionError('solver returned wrong cardinality')
    return chosen, {'status': int(solution.status), 'objective': float(-solution.fun),
                    'mip_gap': float(solution.mip_gap), 'worst_yield': float(worlds[:, chosen].sum(1).min())}


def acquire_shared_nodes(pairs: np.ndarray, cheap_scores: np.ndarray, budget: int,
                          policy: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Choose reusable node computations without receiving expensive scores or labels."""
    pairs = np.asarray(pairs, dtype=int)
    if len(pairs) != len(cheap_scores) or budget < 0 or not np.isfinite(cheap_scores).all():
        raise ValueError('invalid acquisition inputs')
    nodes, remap = np.unique(pairs, return_inverse=True)
    indexed = remap.reshape(pairs.shape)
    acquired = np.zeros(len(nodes), dtype=bool)
    rng = np.random.default_rng(seed)
    tie = rng.random(len(nodes))
    probability = 1 / (1 + np.exp(-np.clip(cheap_scores, -30, 30)))
    if policy == 'uncertainty':
        weight = probability * (1 - probability)
    elif policy == 'score_cascade':
        weight = probability
    elif policy in {'group_size', 'random'}:
        weight = np.ones(len(pairs))
    else:
        raise ValueError(policy)
    order = []
    for _ in range(min(budget, len(nodes))):
        if policy == 'random':
            chosen = int(rng.choice(np.flatnonzero(~acquired)))
        else:
            missing = (~acquired[indexed]).sum(1)
            priority = np.divide(weight, missing, out=np.zeros(len(weight)), where=missing > 0)
            counts = np.bincount(indexed.ravel(), weights=np.repeat(priority, 2), minlength=len(nodes))
            counts[acquired] = -np.inf
            chosen = int(np.lexsort((tie, -counts))[0])
        acquired[chosen] = True
        order.append(int(nodes[chosen]))
    revealed = acquired[indexed].all(1)
    return np.asarray(order, dtype=int), revealed


def assay_design(cells: Iterable[tuple[str, str]]) -> dict[str, Any]:
    """Measure connectedness and crossings of an additive assay/context design."""
    unique = sorted(set((a.strip(), c.strip()) for a, c in cells if a.strip() and c.strip()))
    assays = sorted({a for a, _ in unique})
    contexts = sorted({c for _, c in unique})
    adjacency: dict[str, set[str]] = defaultdict(set)
    for a, c in unique:
        adjacency['a:' + a].add('c:' + c)
        adjacency['c:' + c].add('a:' + a)
    seen: set[str] = set()
    components = 0
    for start in adjacency:
        if start in seen:
            continue
        components += 1
        stack = [start]
        while stack:
            node = stack.pop()
            if node not in seen:
                seen.add(node)
                stack.extend(adjacency[node] - seen)
    rectangles = 0
    for left, right in combinations(assays, 2):
        common = len(adjacency['a:' + left] & adjacency['a:' + right])
        rectangles += common * (common - 1) // 2
    return {'assays': len(assays), 'contexts': len(contexts), 'observed_cells': len(unique),
            'connected_components': components,
            'additive_design_rank': len(assays) + len(contexts) - components,
            'assays_with_multiple_contexts': sum(len(adjacency['a:' + a]) >= 2 for a in assays),
            'contexts_with_multiple_assays': sum(len(adjacency['c:' + c]) >= 2 for c in contexts),
            'crossed_rectangles': rectangles,
            'scope': 'necessary additive-design information, not latent endpoint identifiability'}


def mutation_inventory(xml_text: str) -> dict[str, Any]:
    """Inventory primary mutation designs without inventing experimental response labels."""
    root = ET.fromstring(xml_text)
    records = []
    tables = []
    for wrapper in root.iter('table-wrap'):
        caption = ' '.join(''.join(wrapper.find('caption').itertext()).split()) if wrapper.find('caption') is not None else ''
        if 'CoMs from literature' not in caption and 'CoMs from literature' not in ''.join(wrapper.itertext()):
            continue
        for row in wrapper.findall('.//tbody/tr'):
            values = [''.join(cell.itertext()).strip() for cell in row if cell.tag in {'td', 'th'}]
            if len(values) >= 4:
                records.append({'rna1': values[0], 'rna2': values[1], 'mutation': values[2],
                                'source_reference': values[3], 'table_id': wrapper.get('id')})
        tables.append({'id': wrapper.get('id'), 'caption': caption,
                       'headers': [''.join(c.itertext()).strip() for c in wrapper.findall('.//thead//th')]})
    if not tables:
        raise ValueError('mutation-design tables not found in primary XML')
    parents = {(r['rna1'], r['rna2']) for r in records}
    return {'designs': len(records), 'parent_pairs': len(parents),
            'rna1_families': len({r['rna1'].split('_NC_')[0] for r in records}),
            'tables': tables, 'records': records,
            'measured_four_state_response_columns_in_design_tables': False,
            'unsuccessful_rescue_outcomes_in_design_tables': False,
            'scope': 'published successful designs; no complete response dataset inferred'}
