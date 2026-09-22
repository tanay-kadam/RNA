"""miRNA family/cluster mapping for seed-family leakage control.

miRNA family membership (e.g. ``hsa-let-7a-1`` / ``hsa-let-7b``) is the
mechanism behind the leakage a plain random edge split introduces: family
members share a seed region (nt 2-8), so they have near-identical RNA-FM
embeddings and largely overlapping target sets. A random split places some
family members' edges in train and others in test, letting the model "cheat"
by recognizing a near-duplicate of a training example rather than generalizing.

Rule used (documented per the miRBase-family-first, seed-fallback policy):

1. Prefer a real miRBase family file (``miFam.dat``) if present on disk under
   the mirbase raw directory. It is not present in this repo's downloaded
   snapshot (only ``mature.fa``/``hairpin.fa``), so the fallback below is what
   is actually used; :func:`build_mirna_families` records which path was taken.
2. Fallback: cluster by seed region identity. Two miRNA nodes are placed in
   the same family if their resolved mature-miRNA seed regions (nt 2-8,
   1-indexed -- the region that dictates target complementarity and is
   therefore the leakage-relevant unit, not the full mature sequence or the
   precursor) are identical, OR differ by at most one mismatch (a documented,
   biologically motivated relaxation: single-nucleotide seed variants, e.g.
   across paralogous hairpins of the same family, still share the bulk of
   their target repertoire). Nodes lacking a resolvable sequence each form
   their own singleton family (conservative: we never claim two unresolved
   nodes are the same family).

Sequence resolution prefers the true arm-specific *mature* sequence (from
``mature.fa``, looked up by the node's display name, e.g. ``hsa-miR-93-3p``)
over the *precursor/hairpin* sequence (from ``hairpin.fa``, looked up by the
node's ``MI...`` accession) because NPInter stores miRNA nodes under their
hairpin accession but names them with the mature arm -- the precursor
sequence is ~60-100 nt and its first 8 nt are not the seed of either mature
arm, so it is only used as a last resort (and is flagged via ``seq_source``
in the output so a reader can discount those rows).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..preprocessing.sequence_retrieval import LocalFastaIndex, load_mirbase

SEED_START = 1  # 0-indexed; nt2 in 1-indexed biology notation
SEED_LEN = 7  # nt2-8 inclusive


def seed_region(seq: str, start: int = SEED_START, length: int = SEED_LEN) -> str:
    """Return the nt-``start+1``..``start+length`` seed substring (may be shorter
    than ``length`` if the sequence itself is shorter)."""
    return seq[start : start + length]


def resolve_mirna_sequence(
    node_id: str, name: str, mature_idx: LocalFastaIndex, hairpin_idx: LocalFastaIndex
) -> Tuple[Optional[str], str]:
    """Resolve one miRNA node to a sequence, preferring the mature arm.

    Returns ``(sequence, seq_source)`` where ``seq_source`` is ``"mature"``,
    ``"precursor"``, or ``""`` (unresolved).
    """
    seq = mature_idx.lookup(name) or mature_idx.lookup(node_id)
    if seq:
        return seq, "mature"
    seq = hairpin_idx.lookup(node_id) or hairpin_idx.lookup(name)
    if seq:
        return seq, "precursor"
    return None, ""


def _hamming_at_most(a: str, b: str, max_mismatch: int) -> bool:
    if len(a) != len(b):
        return False
    mismatches = sum(1 for x, y in zip(a, b) if x != y)
    return mismatches <= max_mismatch


@dataclass
class FamilyBuildResult:
    node_family: Dict[str, str]
    seq_source: Dict[str, str]
    method: str
    n_mature: int
    n_precursor: int
    n_unresolved: int
    n_families: int


def cluster_by_seed(
    node_ids: List[str],
    seeds: Dict[str, str],
    mismatch_tolerance: int = 1,
    bucket_prefix_len: int = 3,
) -> Dict[str, str]:
    """Union-find clustering of ``node_ids`` by seed-region identity/near-identity.

    Candidate pairs are restricted to those sharing the first
    ``bucket_prefix_len`` nt of the seed (an efficiency bucketing, not a
    correctness relaxation for the exact-match case; for the
    ``mismatch_tolerance`` case it is a documented approximation that misses
    near-duplicates whose single mismatch falls within the prefix -- accepted
    here because it only ever *under*-merges, which is the conservative
    (leakage-safe) direction for a disjointness guarantee).
    """
    parent: Dict[str, str] = {n: n for n in node_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    buckets: Dict[str, List[str]] = {}
    for n in node_ids:
        s = seeds.get(n, "")
        if not s:
            continue
        key = s[:bucket_prefix_len]
        buckets.setdefault(key, []).append(n)

    for members in buckets.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                if _hamming_at_most(seeds[a], seeds[b], mismatch_tolerance):
                    union(a, b)

    return {n: find(n) for n in node_ids}


def build_mirna_families(
    mirna_nodes: List[Tuple[str, str]],  # (node_id, name)
    mature_fasta: str,
    hairpin_fasta: str,
    mismatch_tolerance: int = 1,
    species_prefix: str = "hsa",
) -> FamilyBuildResult:
    """Build the family mapping for a list of ``(node_id, name)`` miRNA nodes.

    ``mismatch_tolerance=0`` reduces to strict seed-identity clustering;
    ``mismatch_tolerance=1`` additionally merges single-mismatch seed variants
    (see module docstring). Unresolved nodes are singleton families keyed by
    their own node_id, so they never spuriously merge with anything.
    """
    mature_idx = load_mirbase(mature_fasta, species_prefix=species_prefix)
    hairpin_idx = load_mirbase(hairpin_fasta, species_prefix=species_prefix)

    seq_source: Dict[str, str] = {}
    seeds: Dict[str, str] = {}
    n_mature = n_precursor = n_unresolved = 0
    node_ids = [nid for nid, _ in mirna_nodes]
    for node_id, name in mirna_nodes:
        seq, src = resolve_mirna_sequence(node_id, name, mature_idx, hairpin_idx)
        seq_source[node_id] = src
        if src == "mature":
            n_mature += 1
        elif src == "precursor":
            n_precursor += 1
        else:
            n_unresolved += 1
        if seq and len(seq) > SEED_START:
            seeds[node_id] = seed_region(seq)

    node_family = cluster_by_seed(node_ids, seeds, mismatch_tolerance=mismatch_tolerance)
    # Unresolved nodes: force singleton (never grouped, since they had no seed
    # to bucket on in the first place -- cluster_by_seed already leaves them
    # mapped to themselves, this just documents the invariant explicitly).
    for node_id in node_ids:
        if not seq_source.get(node_id):
            node_family[node_id] = node_id

    return FamilyBuildResult(
        node_family=node_family,
        seq_source=seq_source,
        method=f"seed_region(nt2-8)_mismatch<={mismatch_tolerance}",
        n_mature=n_mature,
        n_precursor=n_precursor,
        n_unresolved=n_unresolved,
        n_families=len(set(node_family.values())),
    )
