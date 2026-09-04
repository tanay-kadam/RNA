"""Link-type (relation) vocabulary for the RNA-RNA knowledge graph.

NPInter stores a free-text ``interaction_class`` on each edge (e.g.
``miRNA target interaction``, ``regulatory``, ``expression correlation``).  This
module collapses those raw tokens into a small controlled set of canonical
relations, each with a curated human-readable description.  The description is
what the relation encoder turns into an embedding -- i.e. the slide's
"understand the meaning of the link type, then embed it".
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List

import networkx as nx


@dataclass(frozen=True)
class RelationType:
    canonical_id: str
    label: str
    description: str
    priority: int  # higher = more specific; used to pick one relation per edge


# Canonical relations, most specific first.
RELATION_TYPES: List[RelationType] = [
    RelationType(
        "mirna_target",
        "miRNA-target interaction",
        "A microRNA binds a complementary site on a target RNA and represses it, "
        "typically guiding the RNA-induced silencing complex to degrade the "
        "target or block its translation.",
        priority=60,
    ),
    RelationType(
        "binding",
        "Physical RNA-RNA binding",
        "Two RNA molecules physically base-pair or form a stable complex, an "
        "interaction supported by binding assays such as CLIP or pull-down.",
        priority=50,
    ),
    RelationType(
        "coexpression",
        "Expression correlation",
        "The two RNAs show correlated expression across samples, suggesting "
        "co-regulation or shared functional context rather than direct binding.",
        priority=40,
    ),
    RelationType(
        "genetic",
        "Genetic interaction",
        "The two RNAs interact genetically: perturbing one alters the function "
        "or phenotype associated with the other.",
        priority=30,
    ),
    RelationType(
        "regulatory",
        "Regulatory effect",
        "One RNA regulates the expression, processing, stability, or function of "
        "another non-coding RNA.",
        priority=20,
    ),
    RelationType(
        "other",
        "Other / unspecified interaction",
        "An RNA-RNA interaction whose mechanism is not specified by the source "
        "database.",
        priority=0,
    ),
]

# Relations introduced when the graph includes disease nodes. These are assigned
# to edges by ``edge_kind`` (not by NPInter's interaction_class), so they are kept
# out of the RNA-RNA classification maps below.  They are embedded alongside the
# RNA-RNA relations to give the heterogeneous KG a single relation vocabulary.
DISEASE_RELATION_TYPES: List[RelationType] = [
    RelationType(
        "associated_with",
        "RNA-disease association",
        "A non-coding RNA is associated with a human disease: its expression, "
        "mutation, or activity is linked to disease onset, progression, or "
        "prognosis by curated experimental or clinical evidence.",
        priority=-1,
    ),
    RelationType(
        "is_a",
        "Disease ontology subtype",
        "A disease is a subtype of a broader disease category, as defined by the "
        "is_a hierarchy of the Human Disease Ontology.",
        priority=-2,
    ),
]

# Full relation vocabulary for the (possibly heterogeneous) knowledge graph.
KG_RELATION_TYPES: List[RelationType] = RELATION_TYPES + DISEASE_RELATION_TYPES

RELATION_BY_ID: Dict[str, RelationType] = {
    r.canonical_id: r for r in KG_RELATION_TYPES
}

# edge_kind -> canonical relation for non-RNA-RNA edges.
EDGE_KIND_RELATION: Dict[str, str] = {
    "rna_disease": "associated_with",
    "disease_disease": "is_a",
}


def relation_for_edge(edge_kind: str, interaction_class: str) -> str:
    """Canonical relation for an edge from its kind and interaction_class."""
    if edge_kind in EDGE_KIND_RELATION:
        return EDGE_KIND_RELATION[edge_kind]
    return primary_relation(interaction_class)

# Raw NPInter interaction_class tokens (normalized) -> canonical id.
_RAW_TO_CANONICAL: Dict[str, str] = {
    "mirna target interaction": "mirna_target",
    "mirna": "mirna_target",
    "ncrna targets mrna": "mirna_target",
    "rna-rna interaction": "binding",
    "ncrna-protein binding": "binding",
    "clip": "binding",
    "expression correlation": "coexpression",
    "genetic interaction": "genetic",
    "regulatory": "regulatory",
    "ncrna is regulated": "regulatory",
    "expression, or processing, or function of ncrna is affected": "regulatory",
    "ncrna affects synthesis or function of protein": "regulatory",
}


def _normalize_token(token: str) -> str:
    return re.sub(r"\s+", " ", token.strip().lower())


def classify_token(token: str) -> str:
    """Map one raw interaction_class token to a canonical relation id."""
    return _RAW_TO_CANONICAL.get(_normalize_token(token), "other")


def primary_relation(interaction_class: str) -> str:
    """Pick the single most specific canonical relation for an edge.

    Edge ``interaction_class`` may be a ';'-joined set of tokens; we choose the
    canonical relation with the highest priority among them.
    """
    if not interaction_class:
        return "other"
    best = RELATION_BY_ID["other"]
    for raw in interaction_class.split(";"):
        raw = raw.strip()
        if not raw:
            continue
        rel = RELATION_BY_ID[classify_token(raw)]
        if rel.priority > best.priority:
            best = rel
    return best.canonical_id


def categorize_link_types(graph: nx.Graph) -> Dict[str, Dict[str, object]]:
    """Count edges per canonical relation and per raw token.

    Returns a dict keyed by canonical relation id with the label, description,
    edge count (by primary relation), and the raw tokens that mapped to it.
    """
    primary_counts: Counter = Counter()
    raw_counts: Counter = Counter()
    raw_to_canonical: Dict[str, str] = {}

    for _, _, attrs in graph.edges(data=True):
        ic = str(attrs.get("interaction_class", ""))
        primary_counts[primary_relation(ic)] += 1
        for raw in ic.split(";"):
            raw = raw.strip()
            if not raw:
                continue
            raw_counts[raw] += 1
            raw_to_canonical[raw] = classify_token(raw)

    result: Dict[str, Dict[str, object]] = {}
    for rel in RELATION_TYPES:
        raws = sorted(r for r, c in raw_to_canonical.items() if c == rel.canonical_id)
        result[rel.canonical_id] = {
            "label": rel.label,
            "description": rel.description,
            "num_edges_primary": int(primary_counts.get(rel.canonical_id, 0)),
            "raw_tokens": {r: int(raw_counts[r]) for r in raws},
        }
    return result
