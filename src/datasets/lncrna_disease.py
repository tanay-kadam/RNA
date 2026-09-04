"""Parser for LncRNADisease (``all_ncrna_disease_information.tsv``).

The file is tab-separated with a header whose leading columns are::

    ncRNA Symbol  ncRNA Category  Species  Disease Name  ...

It mixes ncRNA categories (LncRNA, CircRNA, miRNA, ...) and organisms.  Callers
select a category (default ``LncRNA``) and, by default, restrict to
``Homo sapiens``.  We yield source-faithful :class:`RnaDiseaseAssociation`
records; canonicalization happens downstream.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator, Optional

from ..utils.logging_utils import get_logger
from .rna_disease import RnaDiseaseAssociation

LOG = get_logger(__name__)

_MIN_COLUMNS = 4


def iter_lncrna_disease_associations(
    path: Path | str,
    category: str = "LncRNA",
    species: Optional[str] = "Homo sapiens",
) -> Iterator[RnaDiseaseAssociation]:
    """Yield associations for one ncRNA ``category`` (and optional ``species``).

    ``category`` and ``species`` are matched case-insensitively.  Pass
    ``species=None`` to keep all organisms.
    """
    path = Path(path)
    want_cat = category.strip().lower()
    want_sp = species.strip().lower() if species else None
    malformed = 0
    kept = 0
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        next(handle, None)  # header
        for line in handle:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) < _MIN_COLUMNS:
                malformed += 1
                continue
            symbol = parts[0].strip()
            cat = parts[1].strip()
            sp = parts[2].strip()
            disease = parts[3].strip()
            if not symbol or not disease:
                malformed += 1
                continue
            if cat.lower() != want_cat:
                continue
            if want_sp is not None and sp.lower() != want_sp:
                continue
            kept += 1
            yield RnaDiseaseAssociation(
                rna_name=symbol,
                rna_type=cat,
                disease_name=disease,
                source_db="lncrnadisease",
                pmid=parts[11].strip() if len(parts) > 11 else "",
            )
    LOG.info(
        "%s: kept %d %s/%s rows (skipped %d malformed)",
        path.name, kept, category, species or "all-species", malformed,
    )
