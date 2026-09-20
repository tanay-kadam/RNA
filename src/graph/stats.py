"""Statistics and link summaries over the RNA-RNA knowledge graph."""
from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Tuple

import networkx as nx


def _type_pair_label(graph: nx.Graph, a: str, b: str) -> str:
    ta = graph.nodes[a].get("rna_type", "unknown")
    tb = graph.nodes[b].get("rna_type", "unknown")
    return "--".join(sorted([str(ta), str(tb)]))


def graph_statistics(graph: nx.Graph) -> Dict[str, Any]:
    """Compute counts that answer 'are there links between RNAs, and which?'."""
    num_nodes = graph.number_of_nodes()
    num_edges = graph.number_of_edges()

    nodes_by_type: Counter = Counter()
    nodes_by_kind: Counter = Counter()
    rfam_annotated = 0
    for _, attrs in graph.nodes(data=True):
        nodes_by_kind[str(attrs.get("node_kind", "rna"))] += 1
        nodes_by_type[str(attrs.get("rna_type", "unknown"))] += 1
        if attrs.get("rfam_acc"):
            rfam_annotated += 1

    edges_by_pair_category: Counter = Counter()
    edges_by_interaction_class: Counter = Counter()
    edges_by_type_pair: Counter = Counter()
    edges_by_evidence_tier: Counter = Counter()
    edges_by_data_source: Counter = Counter()
    n_sources_values: List[int] = []
    with_pubmed = 0
    rna_rna_edges = 0
    for a, b, attrs in graph.edges(data=True):
        edges_by_pair_category[str(attrs.get("pair_category", "unknown"))] += 1
        for cls in str(attrs.get("interaction_class", "")).split(";"):
            cls = cls.strip()
            if cls:
                edges_by_interaction_class[cls] += 1
        edges_by_type_pair[_type_pair_label(graph, a, b)] += 1
        if attrs.get("edge_kind") == "rna_rna":
            rna_rna_edges += 1
            edges_by_evidence_tier[str(attrs.get("evidence_tier", "unspecified"))] += 1
            for src in str(attrs.get("data_source", "")).split(";"):
                src = src.strip()
                if src:
                    edges_by_data_source[src] += 1
            n_sources_values.append(int(attrs.get("n_sources", 1)))
            if str(attrs.get("pubmed", "")).strip():
                with_pubmed += 1

    degrees = [d for _, d in graph.degree()]
    degrees.sort(reverse=True)
    if num_nodes:
        components = list(nx.connected_components(graph))
        largest = max((len(c) for c in components), default=0)
        num_components = len(components)
        mean_degree = sum(degrees) / num_nodes
    else:
        largest = 0
        num_components = 0
        mean_degree = 0.0

    top_hubs: List[Tuple[str, int, str]] = [
        (str(n), int(d), str(graph.nodes[n].get("rna_type", "unknown")))
        for n, d in sorted(graph.degree(), key=lambda x: x[1], reverse=True)[:25]
    ]

    n_sources_arr = sorted(n_sources_values)
    return {
        "num_nodes": num_nodes,
        "num_edges": num_edges,
        "num_rna_rna_edges": rna_rna_edges,
        "nodes_by_kind": dict(nodes_by_kind),
        "nodes_by_rna_type": dict(nodes_by_type.most_common()),
        "rfam_annotated_nodes": rfam_annotated,
        "edges_by_pair_category": dict(edges_by_pair_category.most_common()),
        "edges_by_interaction_class": dict(edges_by_interaction_class.most_common(20)),
        "edges_by_type_pair": dict(edges_by_type_pair.most_common(20)),
        "edges_by_evidence_tier": dict(edges_by_evidence_tier.most_common()),
        "edges_by_data_source": dict(edges_by_data_source.most_common(20)),
        "edges_with_pubmed": with_pubmed,
        "edges_with_pubmed_fraction": (
            round(with_pubmed / rna_rna_edges, 4) if rna_rna_edges else 0.0
        ),
        "n_sources": {
            "mean": round(sum(n_sources_arr) / len(n_sources_arr), 3) if n_sources_arr else 0,
            "median": n_sources_arr[len(n_sources_arr) // 2] if n_sources_arr else 0,
            "max": n_sources_arr[-1] if n_sources_arr else 0,
            "num_edges_with_multiple_sources": sum(1 for v in n_sources_arr if v > 1),
        },
        "degree": {
            "mean": round(mean_degree, 3),
            "max": degrees[0] if degrees else 0,
            "median": degrees[len(degrees) // 2] if degrees else 0,
        },
        "num_connected_components": num_components,
        "largest_component_size": largest,
        "top_hubs": [
            {"node": n, "degree": d, "rna_type": t} for n, d, t in top_hubs
        ],
    }


def example_links(graph: nx.Graph, k: int = 20) -> List[Dict[str, str]]:
    """Return up to k example RNA-RNA links for the human-readable report."""
    examples: List[Dict[str, str]] = []
    for a, b, attrs in graph.edges(data=True):
        if attrs.get("edge_kind") != "rna_rna":
            continue
        examples.append(
            {
                "rna_a": str(graph.nodes[a].get("name", a)),
                "rna_a_type": str(graph.nodes[a].get("rna_type", "unknown")),
                "rna_b": str(graph.nodes[b].get("name", b)),
                "rna_b_type": str(graph.nodes[b].get("rna_type", "unknown")),
                "interaction_class": str(attrs.get("interaction_class", "")),
                "n_sources": str(attrs.get("n_sources", 1)),
            }
        )
        if len(examples) >= k:
            break
    return examples
