"""Parser for the Human Disease Ontology (``HumanDO.obo``).

The Disease Ontology (DO) supplies standardized human disease terms with stable
``DOID`` accessions, definitions, synonyms, and ``is_a`` parent relations.  We
use it to *ground* the free-text disease names that appear in association
databases (HMDD, LncRNADisease) to DOIDs, and to provide disease-node text
(name + definition) for featurization and optional disease-disease ``is_a``
edges.  DO is never a source of RNA-disease edges itself.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from ..preprocessing.id_normalization import normalize_disease_name
from ..utils.logging_utils import get_logger

LOG = get_logger(__name__)


@dataclass
class DiseaseTerm:
    """One Disease Ontology term."""

    doid: str  # e.g. "DOID:5082"
    name: str
    definition: str = ""
    synonyms: List[str] = field(default_factory=list)
    parents: List[str] = field(default_factory=list)  # is_a parent DOIDs
    is_obsolete: bool = False


@dataclass
class DiseaseOntology:
    """Grounding index over Disease Ontology terms.

    ``match`` grounds a free-text disease name to a DOID, preferring an exact
    (normalized) primary-name match over a synonym match.
    """

    terms: Dict[str, DiseaseTerm] = field(default_factory=dict)
    name_index: Dict[str, str] = field(default_factory=dict)  # norm name -> DOID
    syn_index: Dict[str, str] = field(default_factory=dict)   # norm synonym -> DOID

    def match(self, disease_name: str) -> Optional[str]:
        """Ground a name to a DOID, trying comma-reversed (MeSH-style) variants.

        Association databases store inverted names ("Carcinoma, Hepatocellular")
        while DO stores natural order ("hepatocellular carcinoma"), so we also
        try the comma-reversed form.  Primary-name matches beat synonym matches
        across all candidate forms.
        """
        candidates = _name_candidates(disease_name)
        if not candidates:
            return None
        for cand in candidates:
            hit = self.name_index.get(cand)
            if hit:
                return hit
        for cand in candidates:
            hit = self.syn_index.get(cand)
            if hit:
                return hit
        return None

    def get(self, doid: str) -> Optional[DiseaseTerm]:
        return self.terms.get(doid)

    def __len__(self) -> int:
        return len(self.terms)


def _name_candidates(disease_name: str) -> List[str]:
    """Normalized lookup keys for a disease name (raw + comma-reversed)."""
    if not disease_name:
        return []
    out: List[str] = []
    seen = set()

    def _add(text: str) -> None:
        key = normalize_disease_name(text)
        if key and key not in seen:
            seen.add(key)
            out.append(key)

    _add(disease_name)
    if "," in disease_name:
        parts = [p.strip() for p in disease_name.split(",") if p.strip()]
        if len(parts) >= 2:
            _add(" ".join(reversed(parts)))
    return out


def _quoted(value: str) -> str:
    """Extract the first double-quoted substring (OBO ``def``/``synonym`` value)."""
    start = value.find('"')
    if start == -1:
        return value.strip()
    end = value.find('"', start + 1)
    if end == -1:
        return value[start + 1 :].strip()
    return value[start + 1 : end]


def load_disease_ontology(path: Path | str) -> DiseaseOntology:
    """Parse an OBO file into a :class:`DiseaseOntology`.

    Non-``[Term]`` stanzas (e.g. ``[Typedef]``) and obsolete terms are skipped
    for the grounding indexes; obsolete terms are still recorded in ``terms``.
    """
    terms: Dict[str, DiseaseTerm] = {}
    cur: Optional[DiseaseTerm] = None
    in_term = False

    def _flush() -> None:
        nonlocal cur, in_term
        if in_term and cur is not None and cur.doid:
            terms[cur.doid] = cur
        cur = None
        in_term = False

    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line.startswith("[") and line.endswith("]"):
                _flush()
                if line == "[Term]":
                    cur = DiseaseTerm(doid="", name="")
                    in_term = True
                continue
            if not in_term or cur is None:
                continue
            if not line.strip():
                _flush()
                continue
            key, _, val = line.partition(": ")
            val = val.strip()
            if key == "id" and val.startswith("DOID:"):
                cur.doid = val
            elif key == "name":
                cur.name = val
            elif key == "def":
                cur.definition = _quoted(val)
            elif key == "synonym":
                syn = _quoted(val)
                if syn:
                    cur.synonyms.append(syn)
            elif key == "is_a":
                parent = val.split("!", 1)[0].strip()
                if parent.startswith("DOID:"):
                    cur.parents.append(parent)
            elif key == "is_obsolete" and val.lower() == "true":
                cur.is_obsolete = True
    _flush()

    onto = DiseaseOntology(terms=terms)
    for term in terms.values():
        if term.is_obsolete or not term.name:
            continue
        norm = normalize_disease_name(term.name)
        if norm:
            onto.name_index.setdefault(norm, term.doid)
    # Synonyms are lower priority: only fill keys the primary names did not claim.
    for term in terms.values():
        if term.is_obsolete:
            continue
        for syn in term.synonyms:
            norm = normalize_disease_name(syn)
            if norm and norm not in onto.name_index:
                onto.syn_index.setdefault(norm, term.doid)

    LOG.info(
        "Disease Ontology: %d terms, %d name keys, %d synonym keys",
        len(terms), len(onto.name_index), len(onto.syn_index),
    )
    return onto
