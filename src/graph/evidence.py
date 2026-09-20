"""Evidence-field normalization and provenance classification for KG edges.

NPInter free-text fields (``interaction_class``, ``level``, ``methods``,
``data_source``) are merged across five per-RNA-type dumps into a single
undirected edge.  Raw values differ only by whitespace, case, or a trailing
GEO accession list (``GSE12345``) far more often than by actual content, so a
naive ``';'.join(sorted(set(...)))`` merge (the pre-existing behavior) creates
spurious distinct tokens such as ``'binding'`` vs ``' binding'`` vs
``'Binding'``, and ``'miRanda with Ago CLIP data'`` vs the same string
suffixed with a dozen different GSE ids.  This module provides the
deterministic normalizers used by :mod:`src.graph.build` so merging is
idempotent regardless of dump order, plus the (mechanism, evidence_tier)
classification used to build the relation vocabulary in
:mod:`src.graph.relations`.
"""
from __future__ import annotations

import re
from typing import Callable, Dict, Tuple

_WS_RE = re.compile(r"\s+")
_GSE_SUFFIX_RE = re.compile(r"\s*\bGSE\d+(?:\s*,\s*GSE\d+)*\s*$", re.IGNORECASE)

# Case-only duplicates observed in the raw NPInter dumps -> one canonical
# display string. Keys are casefolded post-GSE-stripping.
_DATA_SOURCE_CANON: Dict[str, str] = {
    "literature mining": "Literature Mining",
    "targetscan with ago clip data": "TargetScan with Ago CLIP data",
    "miranda with ago clip data": "miRanda with Ago CLIP data",
    "miranda and targetscan with ago clip data": "miRanda and TargetScan with Ago CLIP data",
    "rise database": "RISE database",
    "high-throughput data": "High-throughput data",
    "high-throughput data combine lncpro prediction": "High-throughput data combine LncPro prediction",
    "encode": "ENCODE",
}


def _norm_ws(s: str) -> str:
    return _WS_RE.sub(" ", s.strip())


def canonicalize_data_source_token(token: str) -> str:
    """Canonicalize one ``data_source`` token.

    Strips trailing GSE-accession suffixes (the underlying dataset is the
    same regardless of which GEO series is cited) and collapses case-only
    duplicates to one display string.
    """
    base = _norm_ws(token)
    if not base:
        return ""
    base = _GSE_SUFFIX_RE.sub("", base).strip()
    if not base:
        return ""
    return _DATA_SOURCE_CANON.get(base.casefold(), base)


def normalize_token_set(raw: str, token_fn: Callable[[str], str] = _norm_ws) -> str:
    """Split a ``';'``-joined field, normalize+dedupe tokens, stable-sort, rejoin."""
    if not raw:
        return ""
    seen: Dict[str, None] = {}
    for tok in raw.split(";"):
        norm = token_fn(tok)
        if norm:
            seen[norm] = None
    return ";".join(sorted(seen))


def normalize_case_fold_set(raw: str) -> str:
    """Token-set normalizer for fields used programmatically (interaction_class,
    level, methods): strip, casefold, dedupe, stable sort."""
    return normalize_token_set(raw, lambda t: _norm_ws(t).casefold())


def normalize_data_source_set(raw: str) -> str:
    """Token-set normalizer for ``data_source``: GSE-suffix-stripped + canonicalized."""
    return normalize_token_set(raw, canonicalize_data_source_token)


def normalize_display_set(raw: str) -> str:
    """Token-set normalizer that dedupes by casefold but preserves display casing
    (used for free-text provenance fields like ``tissue_or_cell`` that are not
    consumed by any classification rule)."""
    if not raw:
        return ""
    best: Dict[str, str] = {}
    for tok in raw.split(";"):
        t = _norm_ws(tok)
        if not t:
            continue
        key = t.casefold()
        if key not in best:
            best[key] = t
    return ";".join(best[k] for k in sorted(best))


# ---------------------------------------------------------------------------
# Evidence-tier classification
# ---------------------------------------------------------------------------
# Tiers are ordered most- to least-direct laboratory evidence for the SPECIFIC
# pairing recorded on the edge (not merely for one endpoint's binding
# activity). AGO-CLIP-anchored miRNA-target calls are ranked below
# literature-curated calls even though CLIP is a systematic, reproducible
# assay: CLIP only maps where a protein bound, and TargetScan/miRanda then
# *predict* the pairing from sequence complementarity within that window --
# the RNA-RNA pairing itself is not directly measured. A literature-mined
# edge, by contrast, cites one paper's specific reported assay (often a
# reporter/pull-down/RIP experiment targeting that exact pair), even though
# the per-edge method text is comparatively less standardized than a
# large-scale sequencing assay.
EVIDENCE_TIERS: Tuple[str, ...] = (
    "experimental_direct",
    "clip_anchored_prediction",
    "sequence_prediction",
    "literature_curated",
    "coexpression",
    "unspecified",
)
_TIER_RANK: Dict[str, int] = {t: i for i, t in enumerate(EVIDENCE_TIERS)}

_DIRECT_CAPTURE_METHODS = {
    "paris", "clash", "riaseq", "ligrseq", "ligr-seq", "splash",
    "chirp-ms", "chirp", "mario", "rap",
}
_CLIP_DATA_SOURCE_MARKER = "ago clip"


def _has_any(haystack: str, needles) -> bool:
    return any(n in haystack for n in needles)


def classify_evidence(data_source: str, methods: str, level: str) -> Tuple[str, str]:
    """Classify one (already-normalized-or-raw) evidence row into a tier.

    ``data_source``/``methods``/``level`` may be ``';'``-joined token sets, in
    either raw or normalized form; comparisons are casefolded internally so
    callers do not need to pre-normalize. Returns ``evidence_tier`` only
    (mechanism is derived from ``interaction_class`` in
    :mod:`src.graph.relations`, an orthogonal axis).
    """
    ds = (data_source or "").casefold()
    mt = (methods or "").casefold()
    lvl = (level or "").casefold()

    if "rise database" in ds or _has_any(mt, _DIRECT_CAPTURE_METHODS):
        return "experimental_direct"
    if _CLIP_DATA_SOURCE_MARKER in ds:
        return "clip_anchored_prediction"
    if "literature mining" in ds:
        return "literature_curated"
    if "coexpression" in lvl or "expression correlation" in lvl or "coexpression" in ds:
        return "coexpression"
    if ds.strip():
        return "sequence_prediction"
    return "unspecified"


def best_tier(tiers) -> str:
    """Most-direct tier among a collection (an edge may carry several)."""
    tiers = [t for t in tiers if t]
    if not tiers:
        return "unspecified"
    return min(tiers, key=lambda t: _TIER_RANK.get(t, len(EVIDENCE_TIERS)))
