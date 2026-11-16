"""Small RNA method prototypes with explicit sequence and graph constraints."""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
from typing import Any

import numpy as np
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
import torch
from torch import nn
import torch.nn.functional as F

from src.models.rna_pairing import count_sites, reverse_complement


def onehot_local(guide: str, target: str, anchor: int, guide_length: int,
                 window: int, left: int) -> np.ndarray:
    """Encode a guide and an anchor-centered target window, padding with unknowns."""
    if min(guide_length, window) < 1 or not 0 <= left < window or not 0 <= anchor < len(target):
        raise ValueError('invalid local window')
    begin = anchor - left
    context = ''.join(target[i] if 0 <= i < len(target) else 'N' for i in range(begin, begin + window))
    text = guide[:guide_length].ljust(guide_length, 'N') + context
    return np.array([[float(c == b) for b in 'ACGU'] for c in text], dtype=np.float32).ravel()


def seed_sites(guide: str, target: str, start: int, end: int, flank: int) -> tuple[np.ndarray, np.ndarray]:
    """Canonicalize nested seed classes at a common six-base anchor."""
    if start < 0 or end <= start or flank < 0:
        raise ValueError('invalid seed or flank')
    if len(guide) <= end or set(guide[start:end + 1]) - set('ACGU'):
        return np.empty((0, 2), dtype=np.int64), np.empty((0, 10), dtype=np.float32)
    motif = reverse_complement(guide[start:end])
    position, intervals, rows = target.find(motif), [], []
    while position >= 0:
        extended = position > 0 and target[position - 1] == reverse_complement(guide[end])
        adenine = position + len(motif) < len(target) and target[position + len(motif)] == 'A'
        kind = 2 * int(extended) + int(adenine)
        lo, hi = position - int(extended), position + len(motif) + int(adenine)
        context = target[max(0, lo - flank):min(len(target), hi + flank)]
        supplementary = []
        for gp in range(end + 4, min(len(guide), end + 12)):
            tp = position + end - 1 - gp
            if 0 <= tp < len(target):
                supplementary.append(float(target[tp] == reverse_complement(guide[gp])))
        rows.append([float(kind == i) for i in range(4)] + [
            position / max(1, len(target) - 1),
            (context.count('A') + context.count('U')) / max(1, len(context)),
            (context.count('G') + context.count('C')) / max(1, len(context)),
            float(np.mean(supplementary)) if supplementary else 0.,
            np.log1p(len(target)), (hi - lo) / max(1, end - start + 2)])
        intervals.append((lo, hi))
        position = target.find(motif, position + 1)
    order = sorted(range(len(intervals)), key=lambda i: (intervals[i][1], intervals[i][0]))
    return np.array([intervals[i] for i in order], dtype=np.int64).reshape(-1, 2), np.array(
        [rows[i] for i in order], dtype=np.float32).reshape(-1, 10)


def interval_predecessors(intervals: np.ndarray) -> np.ndarray:
    """Return compatible-prefix lengths for intervals sorted by their right endpoint."""
    intervals = np.asarray(intervals, dtype=np.int64).reshape(-1, 2)
    if np.any(intervals[:, 1] <= intervals[:, 0]) or np.any(np.diff(intervals[:, 1]) < 0):
        raise ValueError('positive intervals must be end-sorted')
    return np.array([np.searchsorted(intervals[:i, 1], a, side='right')
                     for i, (a, _) in enumerate(intervals)], dtype=np.int64)


def interval_log_partition(values: torch.Tensor, previous: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    """Sum weights of all nonoverlapping interval subsets, including the empty set."""
    if values.shape != previous.shape or mask.shape != values.shape:
        raise ValueError('interval tensor shapes differ')
    shape = values.shape[:-1]
    scores, pred, valid = values.reshape(-1, values.shape[-1]), previous.reshape(-1, previous.shape[-1]), mask.reshape(-1, mask.shape[-1])
    states = [torch.zeros(len(scores), dtype=values.dtype, device=values.device)]
    for i in range(scores.shape[1]):
        earlier = torch.stack(states, 1).gather(1, pred[:, i:i + 1]).squeeze(1)
        added = torch.logaddexp(states[-1], scores[:, i] + earlier)
        states.append(torch.where(valid[:, i], added, states[-1]))
    return states[-1].reshape(shape)


def quartet_contrast(values: torch.Tensor) -> torch.Tensor:
    """Compute original plus double minus the two single-edit logits."""
    if values.shape[-1] != 4:
        raise ValueError('four logits required')
    return values[..., 0] + values[..., 3] - values[..., 1] - values[..., 2]


def edit_quartets(guide: str, target: str, fc: dict[str, Any], limit: int,
                  seed: int) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Generate isolated canonical-pair edits and composition-matched outside-site shams."""
    start, end = int(fc['seed_start']), int(fc['seed_end'])
    width = (int(fc['local_guide_length']) + int(fc['local_window'])) * 4
    if len(guide) <= end or set(guide[start:end]) - set('ACGU'):
        return np.empty((0, 8, width), dtype=np.float32), []
    old_motif = reverse_complement(guide[start:end])
    if count_sites(target, old_motif) != 1:
        return np.empty((0, 8, width), dtype=np.float32), []
    anchor = target.index(old_motif)
    rng = np.random.default_rng(seed)
    options = [(gp, base) for gp in range(start, end) for base in 'ACGU' if base != guide[gp]]
    rng.shuffle(options)
    arrays, metadata = [], []
    for gp, base in options:
        new_guide = guide[:gp] + base + guide[gp + 1:]
        new_motif = reverse_complement(new_guide[start:end])
        tp = anchor + end - 1 - gp
        replacement = reverse_complement(base)
        edited = target[:tp] + replacement + target[tp + 1:]
        if count_sites(target, new_motif) or count_sites(edited, old_motif) or count_sites(edited, new_motif) != 1:
            continue
        lo, hi = max(0, anchor - fc['local_left']), min(len(target), anchor - fc['local_left'] + fc['local_window'])
        shams = [i for i in range(lo, hi) if not anchor <= i < anchor + end - start and target[i] == target[tp]]
        rng.shuffle(shams)
        for sp in shams:
            sham = target[:sp] + replacement + target[sp + 1:]
            if count_sites(sham, old_motif) != 1 or count_sites(sham, new_motif):
                continue
            versions = [(guide, target), (new_guide, target), (guide, edited), (new_guide, edited),
                        (guide, target), (new_guide, target), (guide, sham), (new_guide, sham)]
            arrays.append(np.stack([onehot_local(g, t, anchor, fc['local_guide_length'], fc['local_window'], fc['local_left'])
                                    for g, t in versions]))
            metadata.append({'guide_position': gp, 'target_position': tp, 'sham_position': sp,
                             'anchor': anchor, 'guide_from': guide[gp], 'guide_to': base,
                             'target_from': target[tp], 'target_to': replacement,
                             'old_motif': old_motif, 'new_motif': new_motif})
            break
        if len(arrays) >= limit:
            break
    return np.stack(arrays) if arrays else np.empty((0, 8, width), dtype=np.float32), metadata


def family_neighborhoods(edges: np.ndarray, arms: list[list[str]], limit: int, seed: int,
                         start: int, end: int) -> dict[str, np.ndarray]:
    """Build training-only neighbors and overlapping seed-family memberships."""
    if limit < 1:
        raise ValueError('positive neighbor limit required')
    n = len(arms)
    neighbors: dict[int, set[int]] = defaultdict(set)
    for a, b in np.asarray(edges).reshape(-1, 2):
        if not 0 <= a < n or not 0 <= b < n or a == b:
            raise ValueError('invalid graph edge')
        neighbors[int(a)].add(int(b)); neighbors[int(b)].add(int(a))
    seeds = [sorted({m[start:end] for m in node if len(m) > end and not set(m[start:end]) - set('ACGU')}) for node in arms]
    rng = np.random.default_rng(seed)
    warm = sorted(neighbors)
    shuffled = list(seeds)
    for destination, source in zip(warm, rng.permutation(warm)):
        shuffled[destination] = seeds[int(source)]
    indices = np.zeros((n, limit), dtype=np.int64)
    mask = np.zeros((n, limit), dtype=bool)
    memberships, shuffled_memberships, known_rows, shuffled_known_rows = [], [], [], []
    for node in range(n):
        selected = sorted(neighbors.get(node, set()), key=lambda j: hashlib.sha256(f'{seed}:{node}:{j}'.encode()).digest())[:limit]
        indices[node, :len(selected)] = selected; mask[node, :len(selected)] = True
        for source, storage in [(seeds, memberships), (shuffled, shuffled_memberships)]:
            keys = sorted({s for j in selected for s in (source[j] or [f'unknown:{j}'])})
            mem = np.zeros((len(keys), limit), dtype=bool)
            for r, key in enumerate(keys):
                for c, j in enumerate(selected):
                    mem[r, c] = key in (source[j] or [f'unknown:{j}'])
            storage.append(mem)
            if source is seeds:
                known_rows.append(np.array([not k.startswith('unknown:') for k in keys], dtype=bool))
            else:
                shuffled_known_rows.append(np.array([not k.startswith('unknown:') for k in keys], dtype=bool))
    groups = max(1, max((len(a) for a in memberships + shuffled_memberships), default=0))
    result = {'indices': indices, 'mask': mask}
    for name, rows in [('membership', memberships), ('shuffled_membership', shuffled_memberships)]:
        packed = np.zeros((n, groups, limit), dtype=bool)
        active = np.zeros((n, groups), dtype=bool)
        for i, row in enumerate(rows):
            packed[i, :len(row)] = row
            active[i, :len(row)] = row.any(1)
        result[name] = packed; result[name + '_active'] = active
    known = np.zeros((n, groups), dtype=bool)
    for i, row in enumerate(known_rows):
        known[i, :len(row)] = row
    result['known'] = known
    shuffled_known = np.zeros((n, groups), dtype=bool)
    for i, row in enumerate(shuffled_known_rows):
        shuffled_known[i, :len(row)] = row
    result['shuffled_membership'] &= shuffled_known[..., None]
    return result


def cap_family_weights(weights: torch.Tensor, membership: torch.Tensor,
                       cap: float) -> torch.Tensor:
    """Satisfy every overlapping family cap by contraction, moving lost mass to self."""
    if not 0 < cap <= 1 or weights.shape[-1] != membership.shape[-1] + 1:
        raise ValueError('invalid family cap or self channel')
    neighbors = weights[..., :-1]
    masses = (membership.to(weights.dtype) * neighbors.unsqueeze(-2)).sum(-1)
    ratios = (cap / masses.clamp_min(torch.finfo(weights.dtype).tiny)).clamp(max=1)
    scales = torch.where(membership, ratios.unsqueeze(-1), torch.ones_like(ratios.unsqueeze(-1))).amin(-2)
    contracted = neighbors * scales
    own = weights[..., -1:] + (neighbors - contracted).sum(-1, keepdim=True)
    return torch.cat([contracted, own], -1)


def assign_unreported(positives: np.ndarray, forbidden: set[tuple[int, int]], nuisance: np.ndarray,
                      strata: np.ndarray, mode: str, sc: dict[str, Any], seed: int) -> tuple[np.ndarray, dict[str, Any]]:
    """Sample or assign capacity-one pairs, preserving declared endpoint marginals."""
    positives = np.asarray(positives, dtype=np.int64).reshape(-1, 2)
    if not len(positives):
        raise ValueError('no positive cohort')
    rng = np.random.default_rng(seed)
    guides, dg = np.unique(positives[:, 0], return_counts=True)
    targets, dt = np.unique(positives[:, 1], return_counts=True)
    row_of = {int(g): i for i, g in enumerate(guides)}
    col_of = {int(t): i for i, t in enumerate(targets)}
    centers = {int(g): nuisance[positives[positives[:, 0] == g, 1]].mean(0) for g in guides}
    admissible = {int(g): [int(t) for t in targets if g != t and tuple(sorted((int(g), int(t)))) not in forbidden] for g in guides}
    if any(len(admissible[int(g)]) < d for g, d in zip(guides, dg)):
        raise ValueError('insufficient distinct admissible targets for a guide')
    all_cost = {(int(g), t): float(np.abs(nuisance[t] - centers[int(g)]).mean()) for g in guides for t in admissible[int(g)]}
    if mode in {'independent', 'nuisance'}:
        chosen = []
        for g, demand in zip(guides, dg):
            pool = admissible[int(g)]
            if mode == 'nuisance':
                pool = sorted(pool, key=lambda t: (all_cost[int(g), t], t))
                selected = pool[:int(demand)]
            else:
                selected = rng.choice(pool, int(demand), replace=False)
            chosen.extend((int(g), int(t)) for t in selected)
        termination: dict[str, Any] = {'solver': 'independent sampling', 'success': True}
    else:
        edges = []
        for g in guides:
            pool = admissible[int(g)]
            budget = int(sc['candidates_per_guide'])
            if len(pool) > budget:
                order = sorted(pool, key=lambda t: all_cost[int(g), t])
                half = budget // 2
                pool = order[:half] + list(rng.choice(order[half:], budget - half, replace=False))
            edges.extend((int(g), int(t)) for t in pool)
        covered = {t for _, t in edges}
        for t in set(map(int, targets)) - covered:
            edges.extend((int(g), t) for g in guides if t in admissible[int(g)])
        edges = sorted(set(edges))
        e = len(edges); ng, nt = len(guides), len(targets)
        costs = np.array([all_cost[g, t] for g, t in edges])
        rows = [row_of[g] for g, _ in edges] + [ng + col_of[t] for _, t in edges]
        cols = list(range(e)) * 2
        values = [1.] * (2 * e)
        rhs = list(map(float, dg)) + list(map(float, dt))
        if mode == 'joint':
            cells = sorted({(g, int(strata[t])) for g, t in edges} | {(int(g), int(strata[t])) for g, t in positives})
            cell_of = {cell: i for i, cell in enumerate(cells)}
            expected = Counter((int(g), int(strata[t])) for g, t in positives)
            rows += [ng + nt + cell_of[g, int(strata[t])] for g, t in edges]
            cols += list(range(e)); values += [1.] * e
            for c in range(len(cells)):
                rows.extend([ng + nt + c, ng + nt + c])
                cols.extend([e + 2 * c, e + 2 * c + 1]); values.extend([1., -1.])
            rhs += [float(expected[cell]) for cell in cells]
            nvars = e + 2 * len(cells)
            matrix = sparse.coo_matrix((values, (rows, cols)), shape=(len(rhs), nvars)).tocsc()
            objective = np.r_[costs + rng.uniform(0, 1e-6, e), np.full(nvars - e, sc['slack_penalty'])]
            solution = milp(objective, integrality=np.r_[np.ones(e), np.zeros(nvars - e)],
                            bounds=Bounds(np.zeros(nvars), np.r_[np.ones(e), np.full(nvars - e, np.inf)]),
                            constraints=LinearConstraint(matrix, np.array(rhs), np.array(rhs)),
                            options={'time_limit': float(sc['assignment_time_limit']), 'mip_rel_gap': .001})
            termination = {'solver': 'scipy.milp', 'success': bool(solution.success), 'status': int(solution.status),
                           'message': solution.message, 'objective': float(solution.fun) if solution.fun is not None else None,
                           'mip_gap': float(solution.mip_gap) if getattr(solution, 'mip_gap', None) is not None else None}
        else:
            matrix = sparse.coo_matrix((values, (rows, cols)), shape=(len(rhs), e)).tocsr()
            objective = rng.uniform(0, 1, e) if mode == 'degree' else costs + rng.uniform(0, 1e-6, e)
            solution = linprog(objective, A_eq=matrix, b_eq=rhs, bounds=(0, 1), method='highs')
            termination = {'solver': 'scipy.linprog', 'success': bool(solution.success), 'status': int(solution.status),
                           'message': solution.message, 'objective': float(solution.fun) if solution.fun is not None else None}
        if solution.x is None:
            raise RuntimeError(f'assignment has no feasible solution: {termination}')
        selected_values = solution.x[:e]
        if np.max(np.abs(selected_values - np.round(selected_values))) > 1e-5:
            raise RuntimeError('assignment is not integral')
        chosen = [pair for pair, value in zip(edges, selected_values) if value > .5]
        if Counter(g for g, _ in chosen) != Counter(map(int, positives[:, 0])) or Counter(t for _, t in chosen) != Counter(map(int, positives[:, 1])):
            raise RuntimeError('assignment endpoint marginals do not match')
        termination['candidate_edges'] = e
    pairs = np.array(chosen, dtype=np.int64).reshape(-1, 2)
    if len(set(map(tuple, pairs))) != len(pairs) or any(tuple(sorted(map(int, r))) in forbidden for r in pairs):
        raise AssertionError('duplicate or forbidden assigned pair')
    expected_cells = Counter((int(g), int(strata[t])) for g, t in positives)
    actual_cells = Counter((int(g), int(strata[t])) for g, t in pairs)
    target_actual = Counter(map(int, pairs[:, 1])); target_expected = Counter(map(int, positives[:, 1]))
    audit = {**termination, 'pairs': len(pairs), 'unique_pairs': len(set(map(tuple, pairs))),
             'target_marginal_l1': sum(abs(target_actual[k] - target_expected[k]) for k in target_actual.keys() | target_expected.keys()),
             'guide_stratum_l1': sum(abs(actual_cells[k] - expected_cells[k]) for k in actual_cells.keys() | expected_cells.keys()),
             'mean_nuisance_cost': float(np.mean([all_cost[int(g), int(t)] for g, t in pairs]))}
    return pairs, audit


def small_network(dim: int, hidden: int, dropout: float) -> nn.Sequential:
    """Construct a shared-size small logit regressor."""
    return nn.Sequential(nn.Linear(dim, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, 1))


class EditPredictor(nn.Module):
    """Fixed original-RNA context plus a local edited-sequence compatibility branch."""
    def __init__(self, base_dim: int, local_dim: int, hidden: int, dropout: float, mode: str) -> None:
        super().__init__(); self.mode = mode
        self.base = small_network(base_dim, hidden, dropout)
        self.local = small_network(local_dim, hidden, 0.)

    def forward(self, base: torch.Tensor, local: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        values = self.local(local).squeeze(-1)
        pooled = (values * mask).sum(-1) / mask.sum(-1).clamp_min(1)
        return self.base(base).squeeze(-1) + (0. if self.mode == 'seed_only' else 1.) * pooled

    def penalty(self, quartets: torch.Tensor, margin: float) -> torch.Tensor:
        if not len(quartets) or self.mode in {'seed_only', 'local'}:
            return self.base[0].weight.sum() * 0
        values = self.local(quartets).squeeze(-1)
        paired, sham = quartet_contrast(values[:, :4]), quartet_contrast(values[:, 4:])
        if self.mode == 'augmentation':
            return values.var(-1, unbiased=False).mean()
        if self.mode == 'smooth':
            return (paired.square() + sham.square()).mean()
        if self.mode == 'sham':
            return F.softplus(margin - sham).mean()
        return F.softplus(margin - (paired - sham)).mean()


class ArmPredictor(nn.Module):
    """Complete-record multiple-instance and matched-reference arm pooling."""
    def __init__(self, base_dim: int, hidden: int, dropout: float, mode: str) -> None:
        super().__init__(); self.mode = mode
        self.base = small_network(base_dim, hidden, dropout)
        self.encoder = nn.Sequential(nn.Linear(48, hidden), nn.ReLU())
        self.output = nn.Linear(hidden, 1)
        self.dispersion = nn.Linear(hidden, 1, bias=False)
        self.attention = nn.Linear(hidden, 1)

    def pool(self, hidden: torch.Tensor, mask: torch.Tensor, gate: torch.Tensor | None = None) -> torch.Tensor:
        logits = self.attention(hidden if gate is None else gate).squeeze(-1)
        if self.mode == 'mean': logits = logits * 0
        logits = logits.masked_fill(~mask, -1e4)
        weights = logits.softmax(-1) * mask
        weights = weights / weights.sum(-1, keepdim=True).clamp_min(1e-8)
        mean = (weights.unsqueeze(-1) * hidden).sum(-2)
        variance = (weights.unsqueeze(-1) * (hidden - mean.unsqueeze(-2)).square()).sum(-2)
        return self.output(mean).squeeze(-1) + self.dispersion(variance).squeeze(-1)

    def forward(self, base: torch.Tensor, raw: torch.Tensor, references: torch.Tensor,
                null_features: torch.Tensor, aggregate: torch.Tensor, legacy: torch.Tensor,
                mask: torch.Tensor) -> torch.Tensor:
        active = mask.any(-1)
        if self.mode in {'feature_max', 'legacy_null'}:
            value = self.output(self.encoder(aggregate if self.mode == 'feature_max' else legacy)).squeeze(-1)
        else:
            h = self.encoder(null_features if self.mode == 'null_attention' else raw)
            if self.mode == 'matched_null':
                refs = self.encoder(references)
                half = refs.shape[-2] // 2
                first, second = refs[..., :half, :].mean(-2), refs[..., half:, :].mean(-2)
                value = .5 * (self.pool(h - second, mask, h - first) + self.pool(h - first, mask, h - second))
            elif self.mode == 'score_max':
                value = self.output(h).squeeze(-1).masked_fill(~mask, -1e4).max(-1).values
            else:
                value = self.pool(h, mask)
        return self.base(base).squeeze(-1) + value * active


class FamilyPredictor(nn.Module):
    """One-hop graph scorer with overlapping seed-family mass constraints."""
    def __init__(self, node_dim: int, hidden: int, channels: int, dropout: float, mode: str, cap: float) -> None:
        super().__init__(); self.mode, self.cap = mode, cap
        self.projection = nn.Linear(node_dim, hidden)
        self.attention = nn.Linear(hidden, hidden, bias=False)
        self.graph = nn.Linear(hidden * 2, hidden)
        self.decoder = small_network(2 * hidden + channels, hidden, dropout)

    def encode(self, nodes: torch.Tensor, indices: torch.Tensor, mask: torch.Tensor,
               membership: torch.Tensor, shuffled: torch.Tensor, known: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        own = F.relu(self.projection(nodes)); neighbors = own[indices]
        scores = (self.attention(own).unsqueeze(1) * neighbors).sum(-1) / own.shape[-1] ** .5
        if self.mode == 'mean': scores = scores * 0
        if self.mode == 'inverse':
            counts = membership.sum(-1).clamp_min(1)
            frequency = torch.where(membership, counts.unsqueeze(-1), torch.ones_like(counts.unsqueeze(-1))).amax(1)
            scores = scores - frequency.to(scores.dtype).log()
        scores = scores.masked_fill(~mask, -1e4)
        weights = torch.cat([scores, torch.zeros_like(scores[:, :1])], -1).softmax(-1)
        if self.mode in {'cap', 'shuffled_cap'}:
            mem = membership & known.unsqueeze(-1) if self.mode == 'cap' else shuffled
            weights = cap_family_weights(weights, mem, self.cap)
        if self.mode == 'family_mean':
            fm = membership.to(own.dtype)
            group_mean = torch.einsum('ngk,nkh->ngh', fm, neighbors) / fm.sum(-1, keepdim=True).clamp_min(1)
            valid = membership.any(-1)
            context = (group_mean * valid.unsqueeze(-1)).sum(1) / valid.sum(-1, keepdim=True).clamp_min(1)
            context = torch.where(mask.any(-1, keepdim=True), .5 * (context + own), own)
        else:
            context = (weights[:, :-1].unsqueeze(-1) * neighbors).sum(1) + weights[:, -1:] * own
        return F.relu(self.graph(torch.cat([own, context], -1))), weights

    def forward(self, nodes: torch.Tensor, indices: torch.Tensor, mask: torch.Tensor,
                membership: torch.Tensor, shuffled: torch.Tensor, known: torch.Tensor,
                pairs: torch.Tensor, channels: torch.Tensor) -> torch.Tensor:
        h, _ = self.encode(nodes, indices, mask, membership, shuffled, known)
        a, b = h[pairs[:, 0]], h[pairs[:, 1]]
        return self.decoder(torch.cat([a * b, (a - b).abs(), channels], -1)).squeeze(-1)


class SitePredictor(nn.Module):
    """Learned candidate-site scores with count, attention or exclusion pooling."""
    def __init__(self, base_dim: int, hidden: int, dropout: float, mode: str, bound: float) -> None:
        super().__init__(); self.mode, self.bound = mode, bound
        self.base = small_network(base_dim, hidden, dropout)
        self.site = small_network(10, hidden, 0.)
        self.fixed_type = nn.Linear(4, 1)
        self.readout = nn.Linear(3, 1)

    def forward(self, base: torch.Tensor, features: torch.Tensor, previous: torch.Tensor,
                mask: torch.Tensor, shuffled_features: torch.Tensor,
                shuffled_previous: torch.Tensor, arm_mask: torch.Tensor) -> torch.Tensor:
        if self.mode == 'counts': return self.base(base).squeeze(-1)
        x = shuffled_features if self.mode == 'shuffled_interval' else features
        values = self.fixed_type(x[..., :4]).squeeze(-1) if self.mode == 'fixed_interval' else self.site(x).squeeze(-1)
        values = self.bound * torch.tanh(values / self.bound)
        if self.mode in {'interval', 'fixed_interval', 'shuffled_interval'}:
            pooled = interval_log_partition(values, shuffled_previous if self.mode == 'shuffled_interval' else previous, mask)
        elif self.mode == 'lse':
            pooled = torch.logaddexp(torch.zeros_like(values[..., 0]), values.masked_fill(~mask, -1e4).logsumexp(-1))
        elif self.mode == 'max':
            pooled = values.masked_fill(~mask, -1e4).max(-1).values * mask.any(-1)
        else:
            weights = values.masked_fill(~mask, -1e4).softmax(-1) * mask
            pooled = (weights * values).sum(-1) / weights.sum(-1).clamp_min(1e-8)
        observed, reference = pooled[..., 0], pooled[..., 1:].mean(-1)
        records = torch.stack([observed, reference, observed - reference], -1)
        combined = (records * arm_mask.unsqueeze(-1)).sum(-2) / arm_mask.sum(-1, keepdim=True).clamp_min(1)
        return self.base(base).squeeze(-1) + self.readout(combined).squeeze(-1) * arm_mask.any(-1)
