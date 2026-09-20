"""Link-type (relation) vocabulary for the RNA-RNA knowledge graph.

NPInter stores a free-text ``interaction_class`` on each edge (e.g.
``miRNA target interaction``, ``regulatory``, ``expression correlation``).  This
module collapses those raw tokens into a small controlled set of canonical
*mechanism* relations, each with a curated human-readable description.

A mechanism alone is not the final relation on an edge: 96.4% of edges share
the ``mirna_target`` mechanism (priority-collapse used to pick that one token
and discard the rest of ``interaction_class``), but the *evidence* behind that
mechanism call ranges from a curated database entry to an AGO-CLIP-anchored
sequence prediction with no PubMed id -- collapsing those into one relation
embedding would erase exactly the provenance distinction this resource exists
to make visible (see ``src.graph.evidence``). The final relation composed here
is therefore ``mechanism x evidence_tier``, e.g.
``mirna_target__clip_anchored_prediction`` vs ``mirna_target__experimental_direct``,
each with its own description for the relation text encoder to embed.

The composed vocabulary is built from the (mechanism, evidence_tier) pairs
actually observed in the graph (:func:`build_composed_relation_types`) rather
than the full cross product, so every relation in ``relation_vocab.json`` has a
nonzero edge count and ``relation_embeddings.npy`` stays exactly row-aligned
with what :mod:`scripts.build_relation_embeddings` assigns to edges.
``RELATION_SCHEMA_VERSION`` is recorded in ``relation_vocab.json`` so a
consumer can tell whether a vocabulary predates this mechanism x tier scheme.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

import networkx as nx

from .evidence import EVIDENCE_TIERS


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

RELATION_BY_ID: Dict[str, RelationType] = {
    r.canonical_id: r for r in RELATION_TYPES + DISEASE_RELATION_TYPES
}

# edge_kind -> canonical relation for non-RNA-RNA edges.
EDGE_KIND_RELATION: Dict[str, str] = {
    "rna_disease": "associated_with",
    "disease_disease": "is_a",
}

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


# ---------------------------------------------------------------------------
# Mechanism x evidence-tier composition (the final per-edge relation).
# ---------------------------------------------------------------------------

RELATION_SCHEMA_VERSION = "mechanism_x_tier.v1"

_TIER_DISPLAY: Dict[str, str] = {
    "experimental_direct": "direct experimental capture",
    "clip_anchored_prediction": "CLIP-anchored sequence prediction",
    "sequence_prediction": "sequence-complementarity prediction",
    "literature_curated": "literature-curated report",
    "coexpression": "expression-correlation evidence",
    "unspecified": "unspecified evidence",
}

_TIER_EVIDENCE_TEXT: Dict[str, str] = {
    "experimental_direct": (
        "Evidence for this specific edge comes from direct biochemical capture of "
        "the RNA-RNA duplex (an assay such as PARIS, CLASH, or RIA-seq, or the "
        "curated RISE database), the most direct evidence tier in this resource."
    ),
    "clip_anchored_prediction": (
        "Evidence for this specific edge comes from an AGO-CLIP experiment that "
        "mapped a binding region, within which the exact pairing was then predicted "
        "from sequence complementarity by TargetScan or miRanda; the pairing itself "
        "was not directly measured."
    ),
    "sequence_prediction": (
        "Evidence for this specific edge is a computational sequence-complementarity "
        "or feature-based prediction, with no CLIP mapping or direct capture support."
    ),
    "literature_curated": (
        "Evidence for this specific edge is a specific report cited by PubMed ID, "
        "typically a targeted reporter, pull-down, or RIP assay described in one "
        "publication."
    ),
    "coexpression": (
        "Evidence for this specific edge is correlated expression across samples, "
        "not a direct or predicted physical interaction."
    ),
    "unspecified": (
        "The evidence basis for this specific edge was not specified by the source "
        "database."
    ),
}


def compose_canonical_id(mechanism_id: str, evidence_tier: str) -> str:
    return f"{mechanism_id}__{evidence_tier}"


def compose_label(mechanism: RelationType, evidence_tier: str) -> str:
    return f"{mechanism.label} ({_TIER_DISPLAY.get(evidence_tier, evidence_tier)})"


def compose_description(mechanism: RelationType, evidence_tier: str) -> str:
    tier_text = _TIER_EVIDENCE_TEXT.get(evidence_tier, _TIER_EVIDENCE_TEXT["unspecified"])
    return f"{mechanism.description} {tier_text}"


def relation_for_edge(edge_kind: str, interaction_class: str, evidence_tier: str = "") -> str:
    """Canonical relation for an edge from its kind, mechanism, and evidence tier.

    Non-RNA-RNA edges (disease association/ontology) get a fixed relation by
    ``edge_kind``. RNA-RNA edges compose the mechanism (from ``interaction_class``,
    via :func:`primary_relation`) with ``evidence_tier`` so that, e.g., a
    CLIP-anchored sequence prediction and a curated database entry sharing the
    same ``mirna_target`` mechanism get distinct relations instead of collapsing
    into one (the pre-existing, priority-collapse-only behavior). An
    ``evidence_tier`` outside :data:`src.graph.evidence.EVIDENCE_TIERS`
    (including ``""``) falls back to ``"unspecified"``.
    """
    if edge_kind in EDGE_KIND_RELATION:
        return EDGE_KIND_RELATION[edge_kind]
    mechanism_id = primary_relation(interaction_class)
    tier = evidence_tier if evidence_tier in EVIDENCE_TIERS else "unspecified"
    return compose_canonical_id(mechanism_id, tier)


def build_composed_relation_types(
    observed: Iterable[Tuple[str, str]],
) -> List[RelationType]:
    """One :class:`RelationType` per (mechanism, evidence_tier) pair observed on an
    RNA-RNA edge, plus the fixed disease relations.

    Building the vocabulary from the pairs actually present -- rather than
    statically enumerating the full mechanism x tier cross product, most of
    which never occurs -- keeps every relation non-empty and keeps
    ``relation_embeddings.npy`` exactly row-aligned with what
    :mod:`scripts.build_relation_embeddings` assigns to edges: both are ordered
    by the same ``sorted(set(observed))``.
    """
    out: List[RelationType] = []
    for mechanism_id, tier in sorted(set(observed)):
        mechanism = RELATION_BY_ID.get(mechanism_id, RELATION_BY_ID["other"])
        out.append(RelationType(
            canonical_id=compose_canonical_id(mechanism_id, tier),
            label=compose_label(mechanism, tier),
            description=compose_description(mechanism, tier),
            priority=mechanism.priority,
        ))
    out.extend(DISEASE_RELATION_TYPES)
    return out


def _edge_mechanism_tier(attrs: Dict[str, object]) -> Tuple[str, str]:
    mechanism_id = primary_relation(str(attrs.get("interaction_class", "")))
    tier = str(attrs.get("evidence_tier", "")) or "unspecified"
    if tier not in EVIDENCE_TIERS:
        tier = "unspecified"
    return mechanism_id, tier


def observed_mechanism_tier_pairs(graph: nx.Graph) -> List[Tuple[str, str]]:
    """Distinct (mechanism, evidence_tier) pairs among the graph's RNA-RNA edges."""
    return sorted({
        _edge_mechanism_tier(attrs)
        for _, _, attrs in graph.edges(data=True)
        if attrs.get("edge_kind") == "rna_rna"
    })


def relation_tier_crosstab(graph: nx.Graph) -> Dict[str, Dict[str, int]]:
    """mechanism_id -> evidence_tier -> edge count, for the relation x tier table."""
    counts: Dict[str, Counter] = defaultdict(Counter)
    for _, _, attrs in graph.edges(data=True):
        if attrs.get("edge_kind") != "rna_rna":
            continue
        mechanism_id, tier = _edge_mechanism_tier(attrs)
        counts[mechanism_id][tier] += 1
    return {m: dict(c) for m, c in counts.items()}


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
