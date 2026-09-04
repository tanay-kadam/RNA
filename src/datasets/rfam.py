"""Rfam family catalog for categorizing RNA nodes.

Rfam does NOT contain RNA-RNA interactions; it is a catalog of RNA *families*
(alignments + covariance models).  We use ``family.txt`` only to annotate nodes
with a family and a coarse RNA category, as a best-effort enrichment on top of
NPInter's own molecule typing.

``family.txt`` is a tab-separated MySQL dump.  Relevant columns::

    0   rfam_acc      e.g. RF00001
    1   rfam_id       e.g. 5S_rRNA
    3   description   e.g. 5S ribosomal RNA
    18  type          e.g. 'Gene; rRNA;'  /  'Gene; snRNA; snoRNA; CD-box;'

Mapping individual NPInter molecules to Rfam families is only possible when a
node is identified by an Rfam accession (``RF#####``) or its name matches an
Rfam family id; coverage is therefore partial by design.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from ..preprocessing.id_normalization import normalize_rna_type
from ..utils.logging_utils import get_logger

LOG = get_logger(__name__)

_ACC_COL = 0
_ID_COL = 1
_DESC_COL = 3
_TYPE_COL = 18
_TYPE_PREFIXES = ("Gene;", "Cis-reg;", "Intron;", "antisense;", "ribozyme;")


def _coarse_category(type_full: str) -> str:
    """Reduce an Rfam type string to a single coarse RNA category."""
    if not type_full:
        return "unknown"
    segments = [s.strip() for s in type_full.split(";") if s.strip()]
    # Try the most specific (last) segments first for a controlled-vocab hit.
    for seg in reversed(segments):
        normalized = normalize_rna_type(seg)
        if normalized != "unknown":
            return normalized
    # Fall back to the top-level Rfam category (e.g. Cis-reg, Intron).
    return segments[0] if segments else "unknown"


@dataclass
class RfamFamily:
    acc: str
    rfam_id: str
    description: str
    type_full: str
    category: str


@dataclass
class RfamCatalog:
    by_acc: Dict[str, RfamFamily]
    by_id_lower: Dict[str, RfamFamily]

    def __len__(self) -> int:
        return len(self.by_acc)

    def annotate(self, name: str, raw_id: str = "") -> Optional[RfamFamily]:
        """Return the matching family for a node, or None.

        Matches when the id is an Rfam accession or the name equals an Rfam
        family id (case-insensitive).
        """
        for candidate in (raw_id, name):
            if not candidate:
                continue
            token = candidate.strip()
            if token.upper().startswith("RF") and token.upper() in self.by_acc:
                return self.by_acc[token.upper()]
            fam = self.by_id_lower.get(token.lower())
            if fam is not None:
                return fam
        return None


def load_rfam_families(path: Path | str) -> RfamCatalog:
    """Parse Rfam ``family.txt`` into a :class:`RfamCatalog`."""
    path = Path(path)
    by_acc: Dict[str, RfamFamily] = {}
    by_id_lower: Dict[str, RfamFamily] = {}
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) <= _TYPE_COL:
                continue
            acc = parts[_ACC_COL].strip()
            if not acc:
                continue
            type_full = parts[_TYPE_COL].strip()
            if not any(type_full.startswith(p) for p in _TYPE_PREFIXES):
                # Defensive: scan for the type field if the layout drifted.
                type_full = next(
                    (
                        p.strip()
                        for p in parts
                        if p.strip().startswith(_TYPE_PREFIXES)
                    ),
                    type_full,
                )
            family = RfamFamily(
                acc=acc.upper(),
                rfam_id=parts[_ID_COL].strip(),
                description=parts[_DESC_COL].strip(),
                type_full=type_full,
                category=_coarse_category(type_full),
            )
            by_acc[family.acc] = family
            if family.rfam_id:
                by_id_lower[family.rfam_id.lower()] = family
    LOG.info("loaded %d Rfam families from %s", len(by_acc), path.name)
    return RfamCatalog(by_acc=by_acc, by_id_lower=by_id_lower)
