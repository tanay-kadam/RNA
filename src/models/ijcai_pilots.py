"""Restricted, auditable algorithmic probes for the five November 9 proposals."""
from __future__ import annotations

from functools import lru_cache
import heapq
import math
from pathlib import Path
import re
import tarfile
from typing import Iterator

import numpy as np


def parse_bpseq(text: str) -> tuple[str, tuple[tuple[int, int], ...]]:
    """Read reciprocal one-based BPSEQ partners without silently repairing labels."""
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if not parts or not parts[0].isdigit():
            continue
        if len(parts) != 3:
            raise ValueError("BPSEQ row must have three fields")
        rows.append((int(parts[0]), parts[1].upper().replace("T", "U"), int(parts[2])))
    if not rows or [r[0] for r in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("BPSEQ indices are not consecutive")
    for i, base, partner in rows:
        if base not in "ACGUN" or partner < 0 or partner > len(rows) or partner == i:
            raise ValueError("invalid BPSEQ base or partner")
        if partner and rows[partner - 1][2] != i:
            raise ValueError("nonreciprocal BPSEQ partners")
    return "".join(r[1] for r in rows), tuple((i - 1, j - 1) for i, _, j in rows if j > i)


def structure_records(path: Path, errors: list[dict] | None = None) -> Iterator[tuple[str, str, tuple[tuple[int, int], ...]]]:
    """Stream archive members in stable order without extracting their paths."""
    with tarfile.open(path) as archive:
        for member in sorted(archive.getmembers(), key=lambda x: x.name):
            if member.isfile() and member.name.endswith(".bpseq"):
                handle = archive.extractfile(member)
                if handle is None:
                    raise ValueError("unreadable structure member")
                try:
                    sequence, pairs = parse_bpseq(handle.read().decode("utf-8"))
                except ValueError as exc:
                    if errors is None:
                        raise
                    errors.append({"member": member.name, "error": str(exc)})
                    continue
                yield member.name, sequence, pairs


def feasible_pairs(sequence: str, pairs: tuple[tuple[int, int], ...], min_loop: int) -> bool:
    """Check the exact grammar used by the probe, including absence of pseudoknots."""
    allowed = {"AU", "UA", "GC", "CG", "GU", "UG"}
    if any(j - i <= min_loop or sequence[i] + sequence[j] not in allowed for i, j in pairs):
        return False
    return not any(i < k < j < ell for i, j in pairs for k, ell in pairs)


def fold_weights(sequence: str, min_loop: int) -> np.ndarray:
    """A declared simple Nussinov score, not a physical ensemble probability."""
    table = {"GC": 3., "CG": 3., "AU": 2., "UA": 2., "GU": 1., "UG": 1.}
    n = len(sequence)
    weights = np.full((n, n), -np.inf)
    for i in range(n):
        for j in range(i + min_loop + 1, n):
            weights[i, j] = table.get(sequence[i] + sequence[j], -np.inf)
    return weights


def fold_max_marginals(weights: np.ndarray, min_loop: int) -> tuple[float, np.ndarray, np.ndarray]:
    """Exact inside/outside max-sum inference for a leftmost-base folding grammar."""
    n = len(weights)
    inside = np.zeros((n + 1, n + 1))
    for width in range(1, n + 1):
        for i in range(n - width + 1):
            j = i + width
            best = inside[i + 1, j]
            for k in range(i + min_loop + 1, j):
                best = max(best, weights[i, k] + inside[i + 1, k] + inside[k + 1, j])
            inside[i, j] = best
    outside = np.full_like(inside, -np.inf)
    outside[0, n] = 0.
    pair_best = np.full((n, n), -np.inf)
    for width in range(n, 0, -1):
        for i in range(n - width + 1):
            j = i + width
            context = outside[i, j]
            outside[i + 1, j] = max(outside[i + 1, j], context)
            for k in range(i + min_loop + 1, j):
                score = context + weights[i, k] + inside[i + 1, k] + inside[k + 1, j]
                pair_best[i, k] = max(pair_best[i, k], score)
                outside[i + 1, k] = max(outside[i + 1, k], context + weights[i, k] + inside[k + 1, j])
                outside[k + 1, j] = max(outside[k + 1, j], context + weights[i, k] + inside[i + 1, k])
    return float(inside[0, n]), pair_best, inside


def enumerate_folds(sequence: str, min_loop: int) -> tuple[tuple[tuple[int, int], ...], ...]:
    """Enumerate tiny grammar instances as an independent correctness oracle."""
    weights = fold_weights(sequence, min_loop)

    @lru_cache(None)
    def visit(i: int, j: int) -> tuple:
        if i >= j:
            return ((),)
        output = list(visit(i + 1, j))
        for k in range(i + min_loop + 1, j):
            if np.isfinite(weights[i, k]):
                for left in visit(i + 1, k):
                    for right in visit(k + 1, j):
                        output.append(((i, k),) + left + right)
        return tuple(output)

    return visit(0, len(sequence))


def conformal_quantile(values: np.ndarray, alpha: float) -> float:
    """Finite-sample split-conformal rank, including a genuinely infinite cutoff."""
    if len(values) == 0 or not 0 < alpha < 1:
        raise ValueError("nonempty calibration scores and valid alpha required")
    rank = math.ceil((len(values) + 1) * (1 - alpha))
    return float(np.sort(values)[rank - 1]) if rank <= len(values) else math.inf


def ridge_solution(x: np.ndarray, y: np.ndarray, regularization: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Regularized least squares with an exact sufficient-statistics replay target."""
    gram = x.T @ x + regularization * np.eye(x.shape[1])
    rhs = x.T @ y
    return np.linalg.solve(gram, rhs), gram, rhs


def repair_ridge(gram: np.ndarray, rhs: np.ndarray, old: np.ndarray, old_y: np.ndarray,
                 new: np.ndarray, new_y: np.ndarray) -> np.ndarray:
    """Standard remove/add sufficient-statistics baseline; no new-method claim."""
    return np.linalg.solve(gram - old.T @ old + new.T @ new, rhs - old.T @ old_y + new.T @ new_y)


def graph_design(edges: np.ndarray, candidates: np.ndarray, features: np.ndarray,
                 mapping: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Rebuild pooled identity features, one-hop structure and deduplicated labels."""
    n, dim = features.shape
    pooled = np.zeros_like(features)
    counts = np.bincount(mapping, minlength=n)
    np.add.at(pooled, mapping, features)
    pooled /= np.maximum(1, counts)[:, None]
    structure = np.unique(np.sort(mapping[edges], axis=1), axis=0)
    structure = structure[structure[:, 0] != structure[:, 1]]
    degree = np.bincount(structure.ravel(), minlength=n)
    neighbor = np.zeros_like(features)
    np.add.at(neighbor, structure[:, 0], pooled[structure[:, 1]])
    np.add.at(neighbor, structure[:, 1], pooled[structure[:, 0]])
    neighbor /= np.maximum(1, degree)[:, None]
    z = np.column_stack([pooled, neighbor, np.log1p(degree)])
    canon = np.sort(mapping[candidates], axis=1)
    unique, inverse = np.unique(canon, axis=0, return_inverse=True)
    a, b = z[unique[:, 0]], z[unique[:, 1]]
    design = np.column_stack([np.ones(len(unique)), a * b, np.abs(a - b)])
    return design, inverse


def rna_windows(sequence: str, length: int) -> np.ndarray:
    """Encode every full-length window; invalid bases make the record ineligible."""
    sequence = sequence.upper().replace("T", "U")
    if len(sequence) < length or set(sequence) - set("ACGU"):
        raise ValueError("short sequence or unsupported nucleotide")
    codes = np.array(["ACGU".index(base) for base in sequence], dtype=np.int64)
    return np.lib.stride_tricks.sliding_window_view(codes, length).copy()


def score_windows(a: np.ndarray, b: np.ndarray, table: np.ndarray, w1: np.ndarray,
                  w2: np.ndarray, scale: float) -> np.ndarray:
    """Additive alignment plus a bounded neural residual for all supplied pairs."""
    base = table[a, b].sum(axis=1)
    one_a, one_b = np.eye(4)[a].reshape(len(a), -1), np.eye(4)[b].reshape(len(b), -1)
    hidden = np.tanh(np.column_stack([one_a + one_b, np.abs(one_a - one_b)]) @ w1)
    return base + scale * np.tanh(hidden @ w2)


def exhaustive_windows(a: np.ndarray, b: np.ndarray, table: np.ndarray, w1: np.ndarray,
                       w2: np.ndarray, scale: float) -> float:
    """Vectorized exhaustive baseline using precisely the proposed scorer."""
    return float(score_windows(np.repeat(a, len(b), axis=0), np.tile(b, (len(a), 1)), table, w1, w2, scale).max())


def filtered_windows(a: np.ndarray, b: np.ndarray, table: np.ndarray, w1: np.ndarray,
                     w2: np.ndarray, scale: float) -> tuple[float, int, int]:
    """Ordinary exact cheap-score filtering under a uniformly bounded residual."""
    base = sum(table[a[:, i, None], b[None, :, i]] for i in range(a.shape[1]))
    indices = np.argwhere(base >= base.max() - 2 * scale)
    scores = score_windows(a[indices[:, 0]], b[indices[:, 1]], table, w1, w2, scale)
    return float(scores.max()), len(indices), base.size


def window_bound(a: np.ndarray, b: np.ndarray, table: np.ndarray, scale: float) -> float:
    """Sound coordinate relaxation; the neural residual lies in [-scale, scale]."""
    return sum(float(table[np.ix_(np.unique(a[:, i]), np.unique(b[:, i]))].max())
               for i in range(a.shape[1])) + scale


def bounded_windows(a: np.ndarray, b: np.ndarray, table: np.ndarray, w1: np.ndarray,
                    w2: np.ndarray, scale: float, block: int) -> tuple[float, int, int]:
    """Branch-and-bound over exact window pairs, with an exhaustive fallback."""
    heap = []
    for i in range(0, len(a), block):
        for j in range(0, len(b), block):
            end_i, end_j = min(i + block, len(a)), min(j + block, len(b))
            upper = window_bound(a[i:end_i], b[j:end_j], table, scale)
            heapq.heappush(heap, (-upper, i, end_i, j, end_j))
    incumbent, evaluated, bounds = -math.inf, 0, len(heap)
    while heap:
        negative, i, end_i, j, end_j = heapq.heappop(heap)
        if -negative <= incumbent:
            break
        if end_i - i == 1 and end_j - j == 1:
            incumbent = max(incumbent, float(score_windows(a[i:end_i], b[j:end_j], table, w1, w2, scale)[0]))
            evaluated += 1
            continue
        if end_i - i >= end_j - j:
            middle = (i + end_i) // 2
            children = [(i, middle, j, end_j), (middle, end_i, j, end_j)]
        else:
            middle = (j + end_j) // 2
            children = [(i, end_i, j, middle), (i, end_i, middle, end_j)]
        for u, v, x, y in children:
            upper = window_bound(a[u:v], b[x:y], table, scale)
            bounds += 1
            if upper > incumbent:
                heapq.heappush(heap, (-upper, u, v, x, y))
    return incumbent, evaluated, bounds


def fast_bounded_windows(a: np.ndarray, b: np.ndarray, table: np.ndarray, w1: np.ndarray,
                         w2: np.ndarray, scale: float, block: int, leaf_pairs: int) -> tuple[float, int, int]:
    """The same relaxation with cached occupancy masks and vectorized terminal blocks."""
    lookup = np.full((16, 16), -np.inf)
    for left in range(1, 16):
        for right in range(1, 16):
            lookup[left, right] = table[np.ix_([i for i in range(4) if left & (1 << i)],
                [i for i in range(4) if right & (1 << i)])].max()
    prefixes = [np.concatenate([np.zeros((1, values.shape[1], 4)), np.eye(4)[values].cumsum(0)]) for values in [a, b]]

    @lru_cache(None)
    def masks(which: int, start: int, end: int) -> np.ndarray:
        return ((prefixes[which][end] - prefixes[which][start] > 0) * (1 << np.arange(4))).sum(1)

    def bound(i: int, end_i: int, j: int, end_j: int) -> float:
        return float(lookup[masks(0, i, end_i), masks(1, j, end_j)].sum() + scale)

    heap = []
    for i in range(0, len(a), block):
        for j in range(0, len(b), block):
            end_i, end_j = min(i + block, len(a)), min(j + block, len(b))
            heapq.heappush(heap, (-bound(i, end_i, j, end_j), i, end_i, j, end_j))
    incumbent, evaluated, bounds = -math.inf, 0, len(heap)
    while heap:
        negative, i, end_i, j, end_j = heapq.heappop(heap)
        if -negative <= incumbent:
            break
        size = (end_i - i) * (end_j - j)
        if size <= leaf_pairs:
            value = exhaustive_windows(a[i:end_i], b[j:end_j], table, w1, w2, scale)
            incumbent = max(incumbent, value); evaluated += size
            continue
        if end_i - i >= end_j - j:
            middle = (i + end_i) // 2
            children = [(i, middle, j, end_j), (middle, end_i, j, end_j)]
        else:
            middle = (j + end_j) // 2
            children = [(i, end_i, j, middle), (i, end_i, middle, end_j)]
        for u, v, x, y in children:
            upper = bound(u, v, x, y); bounds += 1
            if upper > incumbent:
                heapq.heappush(heap, (-upper, u, v, x, y))
    return incumbent, evaluated, bounds


def parse_modifications(text: str, length: int) -> tuple[tuple[int, str], ...]:
    """Keep positional chemistry labels and terminal conjugates as separate tokens."""
    result = []
    for token in str(text).split("||"):
        token = token.strip()
        if not token or token.lower() == "nan":
            continue
        match = re.fullmatch(r"(\d+)\*(.+)", token)
        if match:
            position = int(match[1]) - 1
            if position < 0 or position >= length:
                raise ValueError("chemical position outside unmodified sequence")
            result.append((position, match[2].strip()))
        else:
            result.append((-1, "terminal:" + token))
    return tuple(result)


def chemical_tokens(sequence: str, modifications: tuple[tuple[int, str], ...],
                    strand: str, contextual: bool) -> dict[str, float]:
    """Shared edit features; descriptors are defined independently of labels."""
    output: dict[str, float] = {}

    def add(key: str) -> None:
        output[key] = output.get(key, 0.) + 1.

    for position, chemistry in modifications:
        add(f"{strand}|position={position}|{chemistry}")
        add(f"{strand}|count|{chemistry}")
        if contextual and position >= 0:
            context = ("^" + sequence + "$")[position:position + 3]
            add(f"{strand}|context={context}|{chemistry}")
    if contextual:
        for (i, left), (j, right) in zip(modifications, modifications[1:]):
            if 0 <= i < j and j - i <= 2:
                add(f"{strand}|neighbor={j-i}|{left}|{right}")
    return output


def zero_failure_panels(alpha: float, delta: float) -> int:
    """Independent panels needed for a one-sided zero-failure binomial bound."""
    return math.ceil(math.log(delta) / math.log(1 - alpha))
