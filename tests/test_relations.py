"""Tests for the link-type (relation) vocabulary."""
from __future__ import annotations

import networkx as nx

from src.graph.relations import (
    RELATION_BY_ID,
    build_composed_relation_types,
    categorize_link_types,
    classify_token,
    compose_canonical_id,
    observed_mechanism_tier_pairs,
    primary_relation,
    relation_for_edge,
    relation_tier_crosstab,
)


def test_classify_token_known_and_unknown():
    assert classify_token("miRNA target interaction") == "mirna_target"
    assert classify_token("MIRNA") == "mirna_target"
    assert classify_token("expression correlation") == "coexpression"
    assert classify_token("RNA-RNA interaction") == "binding"
    assert classify_token("genetic interaction") == "genetic"
    assert classify_token("regulatory") == "regulatory"
    assert classify_token("tag16") == "other"


def test_primary_relation_picks_most_specific():
    # regulatory (low priority) vs miRNA target (high) -> miRNA target wins.
    assert primary_relation("regulatory;miRNA target interaction") == "mirna_target"
    assert primary_relation("regulatory") == "regulatory"
    assert primary_relation("") == "other"
    assert primary_relation("RNA-RNA interaction;regulatory") == "binding"


def test_all_relations_have_descriptions():
    for rel in RELATION_BY_ID.values():
        assert rel.description
        assert rel.label


def test_categorize_link_types_counts():
    g = nx.Graph()
    g.add_edge("a", "b", interaction_class="miRNA target interaction")
    g.add_edge("b", "c", interaction_class="regulatory;miRNA target interaction")
    g.add_edge("c", "d", interaction_class="expression correlation")
    cats = categorize_link_types(g)
    assert cats["mirna_target"]["num_edges_primary"] == 2
    assert cats["coexpression"]["num_edges_primary"] == 1
    assert "expression correlation" in cats["coexpression"]["raw_tokens"]


def test_relation_for_edge_composes_mechanism_and_tier():
    # Same mechanism (mirna_target), two different evidence tiers -> two
    # distinct relations, not the pre-existing priority-collapse into one.
    clip = relation_for_edge("rna_rna", "miRNA target interaction", "clip_anchored_prediction")
    direct = relation_for_edge("rna_rna", "miRNA target interaction", "experimental_direct")
    assert clip != direct
    assert clip == "mirna_target__clip_anchored_prediction"
    assert direct == "mirna_target__experimental_direct"


def test_relation_for_edge_unknown_tier_falls_back_to_unspecified():
    assert relation_for_edge("rna_rna", "regulatory", "") == "regulatory__unspecified"
    assert relation_for_edge("rna_rna", "regulatory", "not_a_real_tier") == "regulatory__unspecified"


def test_relation_for_edge_disease_kinds_ignore_tier():
    assert relation_for_edge("rna_disease", "", "experimental_direct") == "associated_with"
    assert relation_for_edge("disease_disease", "", "") == "is_a"


def test_build_composed_relation_types_one_per_observed_pair_plus_disease():
    pairs = {
        ("mirna_target", "clip_anchored_prediction"),
        ("mirna_target", "experimental_direct"),
        ("binding", "experimental_direct"),
    }
    rels = build_composed_relation_types(pairs)
    ids = {r.canonical_id for r in rels}
    assert ids == {
        "mirna_target__clip_anchored_prediction",
        "mirna_target__experimental_direct",
        "binding__experimental_direct",
        "associated_with",
        "is_a",
    }
    for rel in rels:
        assert rel.description
        assert rel.label


def test_build_composed_relation_types_is_deterministically_ordered():
    pairs = {("binding", "sequence_prediction"), ("mirna_target", "literature_curated")}
    rels_a = build_composed_relation_types(pairs)
    rels_b = build_composed_relation_types(pairs)
    assert [r.canonical_id for r in rels_a] == [r.canonical_id for r in rels_b]


def test_compose_canonical_id_format():
    assert compose_canonical_id("mirna_target", "sequence_prediction") == (
        "mirna_target__sequence_prediction"
    )


def test_observed_mechanism_tier_pairs_and_crosstab():
    g = nx.Graph()
    g.add_edge(
        "a", "b", edge_kind="rna_rna",
        interaction_class="miRNA target interaction", evidence_tier="clip_anchored_prediction",
    )
    g.add_edge(
        "b", "c", edge_kind="rna_rna",
        interaction_class="miRNA target interaction", evidence_tier="clip_anchored_prediction",
    )
    g.add_edge(
        "c", "d", edge_kind="rna_rna",
        interaction_class="regulatory", evidence_tier="literature_curated",
    )
    g.add_edge("d", "e", edge_kind="rna_disease")  # excluded: not rna_rna

    pairs = observed_mechanism_tier_pairs(g)
    assert pairs == [
        ("mirna_target", "clip_anchored_prediction"),
        ("regulatory", "literature_curated"),
    ]

    crosstab = relation_tier_crosstab(g)
    assert crosstab["mirna_target"]["clip_anchored_prediction"] == 2
    assert crosstab["regulatory"]["literature_curated"] == 1
    assert "rna_disease" not in crosstab
