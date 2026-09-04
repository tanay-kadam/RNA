"""RNA identifier and RNA-type canonicalization.

RNA identifiers
    Input formats we see across NPInter / RNAInter / miRBase / Rfam:
        - miRBase IDs:  'hsa-miR-21-5p', 'hsa-mir-21', 'MIMAT0000076'
        - miRBase acc:  'MI0000001'
        - HGNC symbols: 'HOTAIR', 'MALAT1'
        - Ensembl IDs:  'ENSG00000245694', 'ENST00000424518'
        - RNAcentral:   'URS0000A15E5E_9606'
        - NONCODE:      'NONHSAT...'
    We canonicalize to a tuple (source, id) and provide helpers to strip
    version suffixes, normalize case, and collapse mir/miR aliases.

RNA types
    NPInter / RNAInter label molecules with free-text RNA classes
    ('lncRNA', 'miRNA', 'circRNA', 'snoRNA', 'snRNA', 'mRNA', 'pseudo', ...).
    `normalize_rna_type` collapses common spellings to a small controlled
    vocabulary so the knowledge graph can filter and categorize cleanly.
"""
from __future__ import annotations

import re
from typing import Dict, Iterable, Optional, Protocol, Tuple

# ---------------------------------------------------------------------------
# RNA ID normalization
# ---------------------------------------------------------------------------

_MIRNA_PREFIX_RE = re.compile(r"^(hsa|mmu|rno|dre|cel|dme)[-_]", re.IGNORECASE)
_VERSION_SUFFIX_RE = re.compile(r"\.\d+$")


def canonicalize_rna_id(raw_id: str) -> Tuple[str, str]:
    """Classify + normalize a raw RNA identifier.

    Returns (source, canonical_id) where:
        source in {"mirbase", "mimat", "mirbase_acc", "ensembl_gene",
                   "ensembl_tx", "rnacentral", "noncode", "hgnc", "unknown"}

    The canonical form strips version numbers and normalizes 'mir' vs 'miR'
    for miRBase-style identifiers (miRBase itself uses 'mir' for hairpins and
    'miR' for mature forms; we preserve the distinction when possible).
    """
    if raw_id is None:
        return ("unknown", "")
    s = str(raw_id).strip()
    if not s:
        return ("unknown", "")

    # Strip trailing '.N' version numbers (common on Ensembl + LNCipedia)
    s = _VERSION_SUFFIX_RE.sub("", s)

    if s.upper().startswith("URS") and "_" in s:
        return ("rnacentral", s.upper())
    if s.upper().startswith("MIMAT"):
        return ("mimat", s.upper())
    if s.upper().startswith("MI0"):
        # miRBase precursor accession (e.g. MI0000001)
        return ("mirbase_acc", s.upper())
    if s.upper().startswith("ENSG"):
        return ("ensembl_gene", s.upper())
    if s.upper().startswith("ENST"):
        return ("ensembl_tx", s.upper())
    if s.upper().startswith("NONHS") or s.upper().startswith("NONCODE"):
        return ("noncode", s.upper())

    if _MIRNA_PREFIX_RE.match(s):
        # e.g. 'hsa-miR-21-5p', 'hsa-mir-21'
        # Normalize: keep species prefix, preserve miR vs mir in the middle.
        parts = s.split("-", 1)
        species = parts[0].lower()
        rest = parts[1] if len(parts) > 1 else ""
        # Do NOT uppercase the full ID -- 'miR' vs 'mir' is biologically meaningful.
        return ("mirbase", f"{species}-{rest}")

    # Default: assume HGNC-like gene symbol
    return ("hgnc", s.upper())


def build_rna_alias_map(rows: Iterable[str]) -> Dict[str, Tuple[str, str]]:
    """Build an alias map: raw_id -> (source, canonical_id).  Pure and cheap."""
    out: Dict[str, Tuple[str, str]] = {}
    for r in rows:
        out[r] = canonicalize_rna_id(r)
    return out


# ---------------------------------------------------------------------------
# RNA type normalization
# ---------------------------------------------------------------------------

# Controlled vocabulary of RNA node types.  Anything outside the non-coding
# set is treated as out-of-scope for the core ncRNA-ncRNA graph.
NONCODING_RNA_TYPES = frozenset(
    {"lncRNA", "miRNA", "circRNA", "snoRNA", "snRNA", "piRNA", "tRNA", "rRNA", "ncRNA"}
)
NON_RNA_TYPES = frozenset({"protein", "dna", "mRNA"})

_RNA_TYPE_ALIASES: Dict[str, str] = {
    "lncrna": "lncRNA",
    "long non-coding rna": "lncRNA",
    "long noncoding rna": "lncRNA",
    "lincrna": "lncRNA",
    "mirna": "miRNA",
    "microrna": "miRNA",
    "mir": "miRNA",
    "circrna": "circRNA",
    "circular rna": "circRNA",
    "snorna": "snoRNA",
    "small nucleolar rna": "snoRNA",
    "snrna": "snRNA",
    "small nuclear rna": "snRNA",
    "pirna": "piRNA",
    "trna": "tRNA",
    "rrna": "rRNA",
    "ncrna": "ncRNA",
    "non-coding rna": "ncRNA",
    "noncoding rna": "ncRNA",
    "mrna": "mRNA",
    "messenger rna": "mRNA",
    "protein": "protein",
    "tf": "protein",
    "rbp": "protein",
    "dna": "dna",
    "genomic dna": "dna",
}


def normalize_rna_type(raw_type: str) -> str:
    """Map a free-text molecule/RNA class to the controlled vocabulary.

    Returns the canonical type label, or 'unknown' when unrecognized.
    """
    if not raw_type:
        return "unknown"
    key = re.sub(r"\s+", " ", str(raw_type).strip().lower())
    if key in _RNA_TYPE_ALIASES:
        return _RNA_TYPE_ALIASES[key]
    # Heuristic substring matching for noisy labels.
    for alias, canon in _RNA_TYPE_ALIASES.items():
        if alias in key:
            return canon
    return "unknown"


def is_noncoding_rna_type(rna_type: str) -> bool:
    """True if the (already normalized) type is a non-coding RNA in scope."""
    return rna_type in NONCODING_RNA_TYPES


# ---------------------------------------------------------------------------
# Disease name normalization + grounding
# ---------------------------------------------------------------------------

_DISEASE_CLEAN_RE = re.compile(r"[^a-z0-9]+")


class _OntologyMatcher(Protocol):
    """Anything that can ground a free-text disease name to a DOID."""

    def match(self, disease_name: str) -> Optional[str]:  # pragma: no cover - protocol
        ...


def normalize_disease_name(name: str) -> str:
    """Lowercase and strip punctuation to a whitespace-collapsed key.

    ``"Carcinoma, Non-Small-Cell Lung"`` -> ``"carcinoma non small cell lung"``.
    Used both to build the Disease Ontology name index and to look names up in
    it, so the two sides normalize identically.
    """
    if not name:
        return ""
    return _DISEASE_CLEAN_RE.sub(" ", name.lower()).strip()


def canonicalize_disease_id(
    name: str, ontology: Optional[_OntologyMatcher] = None
) -> Tuple[str, str]:
    """Ground a free-text disease name to a canonical id + display name.

    Returns ``(canonical_id, display_name)`` where ``canonical_id`` is
    ``"doid:DOID:<n>"`` when the name (or one of its synonyms) resolves against
    the supplied Disease Ontology, else ``"freetext:<normalized>"``.  Returns
    ``("", "")`` for empty input.  ``display_name`` preserves the original text.
    """
    display = (name or "").strip()
    norm = normalize_disease_name(display)
    if not norm:
        return ("", "")
    if ontology is not None:
        doid = ontology.match(display)
        if doid:
            return (f"doid:{doid}", display)
    return (f"freetext:{norm}", display)
