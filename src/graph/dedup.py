"""Pair-level dedup / overlap utilities for the RNA-RNA edge tables.

Used to *measure* (not fix -- the shipped graph is not modified) three
data-hygiene risks that must be ruled out before any provenance-shift
experiment (train on ``clip_anchored_prediction``, test on
``literature_curated``/``experimental_direct``) can be trusted:

1. Cross-tier pair overlap: the same ``(u, v)`` pair recorded under more than
   one evidence tier across the raw per-dump rows. The shipped graph already
   collapses this to a single "best" (most direct) tier per pair and discards
   the rest (see ``src.graph.build._finalize_evidence``), so overlap can only
   be measured by re-deriving per-row tiers from the raw NPInter dumps before
   that collapse.
2. Reverse-edge duplication: the literal same ordered ``(a, b)`` / ``(b, a)``
   pair appearing as two separate raw rows (harmless once collapsed into an
   undirected graph, but worth quantifying as a data-hygiene fact).
3. Transcript-vs-gene identifier redundancy: the same interaction represented
   once under a NONCODE gene id (``NONHSAG...``) and once under one of its
   transcript ids (``NONHSAT...``), which would otherwise silently double-count
   one biological interaction as two independent node pairs.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, FrozenSet, Iterable, List, Sequence, Set, Tuple

Pair = Tuple[str, str]


def canonical_pair(a: str, b: str) -> Pair:
    return (a, b) if a <= b else (b, a)


def collect_pair_tiers(rows: Iterable[Tuple[str, str, str]]) -> Dict[Pair, Set[str]]:
    """``rows``: ``(node_a, node_b, evidence_tier)``. Returns pair -> tier set."""
    out: Dict[Pair, Set[str]] = defaultdict(set)
    for a, b, tier in rows:
        out[canonical_pair(a, b)].add(tier)
    return dict(out)


def tier_overlap_summary(pair_tiers: Dict[Pair, Set[str]]) -> dict:
    n_pairs = len(pair_tiers)
    n_multi = sum(1 for tiers in pair_tiers.values() if len(tiers) > 1)
    combo_counts: Counter = Counter()
    for tiers in pair_tiers.values():
        if len(tiers) > 1:
            combo_counts[frozenset(tiers)] += 1
    return {
        "n_pairs": n_pairs,
        "n_pairs_multi_tier": n_multi,
        "frac_pairs_multi_tier": (n_multi / n_pairs) if n_pairs else None,
        "tier_combination_counts": {
            " + ".join(sorted(combo)): count for combo, count in combo_counts.items()
        },
    }


def surviving_after_removing_clip_overlap(
    pair_tiers: Dict[Pair, Set[str]],
    target_tiers: Sequence[str] = ("experimental_direct", "literature_curated"),
    contaminant_tier: str = "clip_anchored_prediction",
) -> dict:
    """How many pairs carrying a ``target_tiers`` label would survive if any
    pair also seen under ``contaminant_tier`` were removed."""
    target_set = set(target_tiers)
    n_target_pairs = 0
    n_surviving = 0
    for tiers in pair_tiers.values():
        if tiers & target_set:
            n_target_pairs += 1
            if contaminant_tier not in tiers:
                n_surviving += 1
    return {
        "n_pairs_with_target_tier": n_target_pairs,
        "n_surviving_after_removing_clip_overlap": n_surviving,
        "n_dropped": n_target_pairs - n_surviving,
    }


def count_reverse_duplicate_rows(rows: Iterable[Tuple[str, str]]) -> dict:
    """``rows``: raw ordered ``(node_a, node_b)`` as literally recorded per row."""
    seen_orders: Dict[Pair, Set[Tuple[str, str]]] = defaultdict(set)
    n_rows = 0
    for a, b in rows:
        n_rows += 1
        seen_orders[canonical_pair(a, b)].add((a, b))
    n_pairs_both_orders = sum(1 for orders in seen_orders.values() if len(orders) > 1)
    return {
        "n_rows": n_rows,
        "n_distinct_pairs": len(seen_orders),
        "n_pairs_with_both_orders_present": n_pairs_both_orders,
    }


def find_transcript_gene_redundant_edges(
    edges: Iterable[Tuple[str, str]], gene_to_transcripts: Dict[str, List[str]]
) -> List[Tuple[str, str, str]]:
    """Detect edges present under both a gene id and one of its transcript
    ids, connected to the SAME partner node -- a duplicate representation of
    one biological interaction under two node identities.

    Returns a list of ``(gene_id, transcript_id, shared_partner)`` triples.
    """
    partners: Dict[str, Set[str]] = defaultdict(set)
    for a, b in edges:
        partners[a].add(b)
        partners[b].add(a)

    out: List[Tuple[str, str, str]] = []
    for gene, transcripts in gene_to_transcripts.items():
        if gene not in partners:
            continue
        for tx in transcripts:
            if tx not in partners or tx == gene:
                continue
            for partner in partners[gene] & partners[tx]:
                out.append((gene, tx, partner))
    return out
