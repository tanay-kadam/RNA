"""Parser for HMDD v4 (``alldata_v4.txt``): human miRNA-disease associations.

The file is tab-separated with a header::

    code  PMID  miRNA  disease  description

Each row is one literature-supported miRNA-disease association.  We yield
source-faithful :class:`RnaDiseaseAssociation` records; canonicalization and
deduplication happen in :func:`src.datasets.rna_disease.build_processed_dataset`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

from ..utils.logging_utils import get_logger
from .rna_disease import RnaDiseaseAssociation

LOG = get_logger(__name__)

_MIN_COLUMNS = 4


def iter_hmdd_associations(path: Path | str) -> Iterator[RnaDiseaseAssociation]:
    """Yield one :class:`RnaDiseaseAssociation` per well-formed HMDD row."""
    path = Path(path)
    malformed = 0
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
            pmid, mirna, disease = parts[1].strip(), parts[2].strip(), parts[3].strip()
            if not mirna or not disease:
                malformed += 1
                continue
            yield RnaDiseaseAssociation(
                rna_name=mirna,
                rna_type="miRNA",
                disease_name=disease,
                source_db="hmdd",
                pmid=pmid,
            )
    if malformed:
        LOG.warning("%s: skipped %d malformed/empty rows", path.name, malformed)
