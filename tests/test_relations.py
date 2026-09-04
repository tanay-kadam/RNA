"""Tests for the link-type (relation) vocabulary."""
from __future__ import annotations

import networkx as nx

from src.graph.relations import (
    RELATION_BY_ID,
    categorize_link_types,
    classify_token,
    primary_relation,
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
