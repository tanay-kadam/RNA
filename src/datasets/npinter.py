"""Parser for NPInter v5 interaction tables into a normalized edge schema.

NPInter rows are tab-separated with **no header**.  The column layout (observed
in the v5 per-RNA-type downloads) is::

    0  interaction_id        e.g. ncRI-40970488
    1  mol_a_name            e.g. SNORD27
    2  mol_a_id              e.g. ENSG... or '-'
    3  mol_a_type            e.g. snoRNA
    4  mol_b_name            e.g. E2F7
    5  mol_b_id              e.g. ENSG... / UniProt / '-'
    6  mol_b_type            e.g. mRNA / protein / lncRNA
    7  description           free text
    8  methods               experimental methods
    9  pubmed                PubMed id(s)
    10 organism              e.g. Homo sapiens
    11 tissue_or_cell        e.g. HeLa S3
    12 interaction_class     e.g. regulatory;RNA-RNA interaction
    13 level                 e.g. binding / regulatory
    14 pair_category         e.g. RNA-RNA / RNA-Protein / RNA-DNA
    15 data_source           e.g. Literature Mining

The parser normalizes the two molecule types to the controlled vocabulary in
:mod:`src.preprocessing.id_normalization` and leaves all filtering decisions
(RNA-RNA only, organism, mRNA inclusion) to the graph builder.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List

from ..preprocessing.id_normalization import normalize_rna_type
from ..utils.logging_utils import get_logger

LOG = get_logger(__name__)

_MIN_COLUMNS = 15
_MISSING = {"", "-", "NA", "N/A", "null", "None"}


@dataclass
class InteractionEdge:
    """One molecule-molecule interaction with normalized molecule types."""

    interaction_id: str
    mol_a_name: str
    mol_a_id: str
    mol_a_type: str  # normalized
    mol_b_name: str
    mol_b_id: str
    mol_b_type: str  # normalized
    interaction_class: str
    level: str
    pair_category: str
    organism: str
    pubmed: str
    data_source: str
    methods: str = ""
    tissue_or_cell: str = ""
    source_db: str = "npinter"

    def node_key(self, which: str) -> str:
        """Stable node identifier for endpoint 'a' or 'b'.

        Prefers the database id; falls back to the (case-folded) name when the
        id is missing so that named-only molecules still merge consistently.
        """
        if which == "a":
            raw_id, name = self.mol_a_id, self.mol_a_name
        else:
            raw_id, name = self.mol_b_id, self.mol_b_name
        if raw_id and raw_id not in _MISSING:
            return raw_id.strip()
        return name.strip().lower()


def _clean(value: str) -> str:
    value = (value or "").strip()
    return "" if value in _MISSING else value


def iter_npinter_rows(path: Path | str) -> Iterator[InteractionEdge]:
    """Yield a normalized :class:`InteractionEdge` for every well-formed row."""
    path = Path(path)
    malformed = 0
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) < _MIN_COLUMNS:
                malformed += 1
                continue
            pair_category = parts[14].strip() if len(parts) > 14 else ""
            data_source = parts[15].strip() if len(parts) > 15 else ""
            yield InteractionEdge(
                interaction_id=parts[0].strip(),
                mol_a_name=_clean(parts[1]),
                mol_a_id=_clean(parts[2]),
                mol_a_type=normalize_rna_type(parts[3]),
                mol_b_name=_clean(parts[4]),
                mol_b_id=_clean(parts[5]),
                mol_b_type=normalize_rna_type(parts[6]),
                interaction_class=parts[12].strip(),
                level=parts[13].strip(),
                pair_category=pair_category,
                organism=parts[10].strip(),
                pubmed=_clean(parts[9]),
                data_source=data_source,
                methods=_clean(parts[8]),
                tissue_or_cell=_clean(parts[11]),
            )
    if malformed:
        LOG.warning("%s: skipped %d malformed rows", path.name, malformed)


def parse_npinter_dir(raw_npinter_dir: Path | str) -> List[InteractionEdge]:
    """Parse every ``*_interaction.txt`` / ``interaction_*.txt`` file in a dir."""
    raw_npinter_dir = Path(raw_npinter_dir)
    files = sorted(raw_npinter_dir.glob("*interaction*.txt"))
    if not files:
        raise FileNotFoundError(
            f"No NPInter interaction .txt files found in {raw_npinter_dir}. "
            "Run scripts/download_data.py first."
        )
    edges: List[InteractionEdge] = []
    for f in files:
        n_before = len(edges)
        edges.extend(iter_npinter_rows(f))
        LOG.info("parsed %s: %d rows", f.name, len(edges) - n_before)
    return edges
