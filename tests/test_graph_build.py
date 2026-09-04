"""Tests for RNA-RNA graph construction, filtering, dedup, and stats."""
from __future__ import annotations

import numpy as np

from src.datasets.npinter import InteractionEdge
from src.graph import (
    GraphConfig,
    add_disease_edges,
    build_graph,
    load_graph,
    save_graph,
)
from src.graph.stats import example_links, graph_statistics


def _edge(a_id, a_type, b_id, b_type, organism="Homo sapiens", cls="regulatory"):
    return InteractionEdge(
        interaction_id="x",
        mol_a_name=a_id,
        mol_a_id=a_id,
        mol_a_type=a_type,
        mol_b_name=b_id,
        mol_b_id=b_id,
        mol_b_type=b_type,
        interaction_class=cls,
        level="regulatory",
        pair_category="RNA-RNA",
        organism=organism,
        pubmed="1",
        data_source="test",
    )


def _config(**overrides):
    base = {
        "rna_types": ["lncRNA", "miRNA", "circRNA", "snoRNA", "snRNA"],
        "organisms": ["Homo sapiens"],
        "include_mrna": False,
        "min_degree": 1,
        "dedupe_undirected": True,
    }
    base.update(overrides)
    return GraphConfig.from_dict(base)


def test_protein_and_dna_edges_dropped():
    edges = [
        _edge("MALAT1", "lncRNA", "miR-9", "miRNA"),
        _edge("SNORD27", "snoRNA", "FIP1", "protein"),
    ]
    graph = build_graph(edges, _config())
    assert graph.number_of_edges() == 1
    assert graph.has_edge("MALAT1", "miR-9")
    assert not graph.has_node("FIP1")


def test_mrna_inclusion_flag():
    edges = [_edge("SNORD27", "snoRNA", "E2F7", "mRNA")]
    assert build_graph(edges, _config()).number_of_edges() == 0
    assert build_graph(edges, _config(include_mrna=True)).number_of_edges() == 1


def test_organism_filter():
    edges = [_edge("A", "lncRNA", "B", "miRNA", organism="Mus musculus")]
    assert build_graph(edges, _config()).number_of_edges() == 0
    assert build_graph(edges, _config(organisms=[])).number_of_edges() == 1


def test_undirected_dedup_counts_sources():
    edges = [
        _edge("A", "lncRNA", "B", "miRNA"),
        _edge("B", "miRNA", "A", "lncRNA", cls="binding"),
    ]
    graph = build_graph(edges, _config())
    assert graph.number_of_edges() == 1
    data = graph.edges["A", "B"]
    assert data["n_sources"] == 2
    assert set(data["interaction_class"].split(";")) == {"regulatory", "binding"}


def test_min_degree_pruning():
    edges = [
        _edge("A", "lncRNA", "B", "miRNA"),
        _edge("B", "miRNA", "C", "lncRNA"),
    ]
    # B has degree 2, A and C have degree 1; min_degree=2 keeps only B's...
    graph = build_graph(edges, _config(min_degree=2))
    assert graph.number_of_nodes() == 0  # all collapse iteratively


def test_statistics_and_examples():
    edges = [
        _edge("MALAT1", "lncRNA", "miR-9", "miRNA"),
        _edge("HOTAIR", "lncRNA", "miR-9", "miRNA"),
    ]
    graph = build_graph(edges, _config())
    stats = graph_statistics(graph)
    assert stats["num_rna_rna_edges"] == 2
    assert stats["nodes_by_rna_type"]["lncRNA"] == 2
    assert stats["nodes_by_rna_type"]["miRNA"] == 1
    assert stats["top_hubs"][0]["node"] == "miR-9"
    assert len(example_links(graph, k=10)) == 2


def test_save_and_load_roundtrip(tmp_path):
    edges = [_edge("MALAT1", "lncRNA", "miR-9", "miRNA")]
    graph = build_graph(edges, _config())
    save_graph(graph, tmp_path)
    assert (tmp_path / "nodes.tsv").exists()
    assert (tmp_path / "edges.tsv").exists()
    assert (tmp_path / "graph.graphml").exists()
    reloaded = load_graph(tmp_path)
    assert reloaded.number_of_edges() == 1


def test_disease_fallback_adds_edges(tmp_path):
    graph = build_graph([_edge("MALAT1", "lncRNA", "miR-9", "miRNA")], _config())
    processed = tmp_path / "hmdd"
    processed.mkdir()
    (processed / "rna_ids.tsv").write_text(
        "idx\tcanonical_id\tsource\n0\tMALAT1\thgnc\n", encoding="utf-8"
    )
    (processed / "disease_ids.tsv").write_text(
        "idx\tcanonical_id\tdisplay_name\n0\tdoid:1612\tbreast cancer\n", encoding="utf-8"
    )
    np.save(processed / "edges.npy", np.array([[0, 0]], dtype=np.int64))

    stats = add_disease_edges(graph, [processed])
    assert stats.edges_added == 1
    assert stats.disease_nodes == 1
    assert graph.has_edge("MALAT1", "disease::doid:1612")
    assert graph.nodes["disease::doid:1612"]["node_kind"] == "disease"
