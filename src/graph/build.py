"""Build an ncRNA-ncRNA interaction knowledge graph from parsed edges.

The graph is undirected by default (interactions are symmetric).  Nodes are RNA
molecules; edges are interactions.  All filtering is centralized here so the
parsers stay source-faithful:

  * keep only edges whose *both* endpoints normalize to an in-scope RNA type
    (this drops RNA-protein and RNA-DNA links automatically);
  * optionally restrict to a set of organisms;
  * optionally keep ncRNA-mRNA edges (mRNA is coding, off by default);
  * optionally prune low-degree nodes.

Disease nodes can be folded in afterwards (optional; enable via
``graph.include_disease``) via :func:`add_disease_edges`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set

import networkx as nx
import numpy as np

from ..datasets.npinter import InteractionEdge
from ..datasets.rfam import RfamCatalog
from ..preprocessing.id_normalization import is_noncoding_rna_type
from ..preprocessing.id_reconcile import RnaCrosswalk, _read_canonical_ids
from ..utils.logging_utils import get_logger
from .evidence import (
    best_tier,
    classify_evidence,
    normalize_case_fold_set,
    normalize_data_source_set,
    normalize_display_set,
    normalize_token_set,
)

LOG = get_logger(__name__)


@dataclass
class GraphConfig:
    rna_types: set[str]
    organisms: set[str] = field(default_factory=set)  # empty = keep all
    include_mrna: bool = False
    min_degree: int = 1
    dedupe_undirected: bool = True

    @classmethod
    def from_dict(cls, d: Dict) -> "GraphConfig":
        return cls(
            rna_types=set(d.get("rna_types", [])),
            organisms=set(d.get("organisms", []) or []),
            include_mrna=bool(d.get("include_mrna", False)),
            min_degree=int(d.get("min_degree", 1)),
            # Interactions are symmetric: the graph is an ``nx.Graph`` so A-B and
            # B-A are always collapsed into one edge (sources merged). The flag
            # is retained for config compatibility; there is no directed mode.
            dedupe_undirected=bool(d.get("dedupe_undirected", True)),
        )

    @property
    def allowed_types(self) -> set[str]:
        types = set(self.rna_types)
        if self.include_mrna:
            types.add("mRNA")
        return types


def _edge_in_scope(edge: InteractionEdge, cfg: GraphConfig) -> bool:
    if cfg.organisms and edge.organism not in cfg.organisms:
        return False
    allowed = cfg.allowed_types
    return edge.mol_a_type in allowed and edge.mol_b_type in allowed


def _derived_pair_category(edge: InteractionEdge) -> str:
    """Category derived from endpoint types, ignoring NPInter's stale label.

    Both endpoints are guaranteed to be RNA here; we only distinguish whether a
    coding mRNA partner is involved.
    """
    if is_noncoding_rna_type(edge.mol_a_type) and is_noncoding_rna_type(
        edge.mol_b_type
    ):
        return "ncRNA-ncRNA"
    return "ncRNA-mRNA"


def _annotate_node(
    graph: nx.Graph, key: str, name: str, rna_type: str, rfam: Optional[RfamCatalog]
) -> None:
    if graph.has_node(key):
        return
    attrs = {
        "name": name or key,
        "rna_type": rna_type,
        "node_kind": "rna",
        "rfam_acc": "",
        "rfam_id": "",
        "rfam_category": "",
    }
    if rfam is not None:
        fam = rfam.annotate(name=name, raw_id=key)
        if fam is not None:
            attrs["rfam_acc"] = fam.acc
            attrs["rfam_id"] = fam.rfam_id
            attrs["rfam_category"] = fam.category
    graph.add_node(key, **attrs)


def build_graph(
    edges: Iterable[InteractionEdge],
    cfg: GraphConfig,
    rfam: Optional[RfamCatalog] = None,
) -> nx.Graph:
    """Construct the filtered, deduplicated RNA-RNA knowledge graph."""
    graph = nx.Graph()
    kept = 0
    dropped_scope = 0
    dropped_selfloop = 0

    for edge in edges:
        if not _edge_in_scope(edge, cfg):
            dropped_scope += 1
            continue
        key_a = edge.node_key("a")
        key_b = edge.node_key("b")
        if not key_a or not key_b or key_a == key_b:
            dropped_selfloop += 1
            continue

        _annotate_node(graph, key_a, edge.mol_a_name, edge.mol_a_type, rfam)
        _annotate_node(graph, key_b, edge.mol_b_name, edge.mol_b_type, rfam)

        if not graph.has_edge(key_a, key_b):
            graph.add_edge(
                key_a,
                key_b,
                edge_kind="rna_rna",
                pair_category=_derived_pair_category(edge),
                interaction_class="",
                level="",
                organism=edge.organism,
                pubmed="",
                methods="",
                tissue_or_cell="",
                data_source="",
            )
        data = graph.edges[key_a, key_b]
        _append_set(data, "interaction_class", edge.interaction_class, normalize_case_fold_set)
        _append_set(data, "level", edge.level, normalize_case_fold_set)
        _append_set(data, "pubmed", edge.pubmed, normalize_token_strip)
        _append_set(data, "methods", edge.methods, normalize_case_fold_set)
        _append_set(data, "tissue_or_cell", edge.tissue_or_cell, normalize_display_set)
        _append_set(data, "data_source", edge.data_source, normalize_data_source_set)
        _merge_evidence(data, edge)
        kept += 1

    LOG.info(
        "build_graph: kept=%d dropped_out_of_scope=%d dropped_selfloop=%d",
        kept, dropped_scope, dropped_selfloop,
    )
    if cfg.min_degree > 1:
        _prune_min_degree(graph, cfg.min_degree)
    _finalize_evidence(graph)
    LOG.info(
        "graph: nodes=%d edges=%d", graph.number_of_nodes(), graph.number_of_edges()
    )
    return graph


def normalize_token_strip(raw: str) -> str:
    return raw.strip()


def _append_set(data: dict, key: str, value: str, token_norm=normalize_token_strip) -> None:
    """Maintain a ';'-joined, normalized, deduplicated set of tokens.

    Both the already-accumulated value and the incoming value are re-tokenized
    and normalized on every call, so merging is idempotent regardless of the
    order dumps are processed in and regardless of whitespace/case noise in
    the raw NPInter fields (see ``src.graph.evidence`` normalizers).
    """
    if not value:
        return
    existing = set(filter(None, str(data.get(key, "")).split(";")))
    existing.add(value)
    combined = ";".join(existing)
    data[key] = normalize_token_set(combined, token_norm)


def _merge_evidence(data: dict, edge: InteractionEdge) -> None:
    """Track de-duplicated (pubmed, method, data_source) evidence tuples.

    ``n_sources`` in the released ``edges.tsv`` counts distinct evidence
    tuples, not raw NPInter rows: the same undirected pair is emitted once per
    per-RNA-type dump it appears in (e.g. once from the miRNA dump, once from
    the lncRNA dump), so counting rows double-counts identical evidence and
    cannot be used as a confidence signal.
    """
    key = (
        edge.pubmed or "",
        normalize_case_fold_set(edge.methods),
        normalize_data_source_set(edge.data_source),
    )
    data.setdefault("_evidence", set()).add(key)
    tier = classify_evidence(edge.data_source, edge.methods, edge.level)
    data.setdefault("_tiers", set()).add(tier)


def _finalize_evidence(graph: nx.Graph) -> None:
    """Collapse the per-edge evidence bookkeeping into serializable fields."""
    for _, _, data in graph.edges(data=True):
        evidence = data.pop("_evidence", None)
        data["n_sources"] = len(evidence) if evidence else 1
        tiers = data.pop("_tiers", None)
        data["evidence_tier"] = best_tier(tiers) if tiers else "unspecified"


def _prune_min_degree(graph: nx.Graph, min_degree: int) -> None:
    while True:
        low = [n for n, d in graph.degree() if d < min_degree]
        if not low:
            return
        graph.remove_nodes_from(low)


@dataclass
class DiseaseMergeStats:
    """Outcome of folding RNA-disease datasets into the graph."""

    edges_added: int = 0
    rna_matched: int = 0
    rna_unmatched: int = 0
    rna_added_orphan: int = 0
    disease_nodes: int = 0

    @property
    def match_rate(self) -> float:
        total = self.rna_matched + self.rna_unmatched
        return self.rna_matched / total if total else 0.0


def _add_disease_node(graph: nx.Graph, key: str, name: str, doid: str, source: str) -> bool:
    if graph.has_node(key):
        return False
    graph.add_node(
        key,
        name=name or key,
        node_kind="disease",
        rna_type="",
        doid=doid,
        rfam_acc="",
        rfam_id="",
        rfam_category="",
        disease_source=source,
    )
    return True


def add_disease_edges(
    graph: nx.Graph,
    processed_dirs: Sequence[Path | str],
    crosswalk: Optional[RnaCrosswalk] = None,
    add_unmatched_rna: bool = False,
) -> DiseaseMergeStats:
    """Fold processed RNA-disease datasets into the graph.

    Reads the ``rna_ids.tsv`` / ``disease_ids.tsv`` / ``edges.npy`` layout and
    adds ``disease`` nodes plus ``rna_disease`` edges.  Each dataset RNA is
    reconciled to an existing RNA node via ``crosswalk``; unmatched RNAs are
    dropped (counted) unless ``add_unmatched_rna`` is set, in which case an RNA
    node keyed by the canonical id is created.  When ``crosswalk`` is None, the
    canonical id is used directly as the node key (legacy behavior).
    """
    stats = DiseaseMergeStats()
    disease_keys: Set[str] = set()

    for raw_dir in processed_dirs:
        d = Path(raw_dir)
        rna_path = d / "rna_ids.tsv"
        dis_path = d / "disease_ids.tsv"
        edge_path = d / "edges.npy"
        if not (rna_path.exists() and dis_path.exists() and edge_path.exists()):
            LOG.warning("disease merge: missing files in %s, skipping", d)
            continue

        rna_canon, _ = _read_canonical_ids(rna_path)
        dis_canon, dis_display = _read_canonical_ids(dis_path)
        edges = np.load(edge_path)

        resolved: Dict[int, Optional[str]] = {}
        for r_idx, cid in enumerate(rna_canon):
            node_key: Optional[str] = None
            if crosswalk is not None:
                node_key = crosswalk.resolve(cid)
            if node_key is None and graph.has_node(cid):
                node_key = cid
            if node_key is None and add_unmatched_rna:
                _annotate_orphan_rna(graph, cid)
                node_key = cid
                stats.rna_added_orphan += 1
            resolved[r_idx] = node_key
            if node_key is not None:
                stats.rna_matched += 1
            else:
                stats.rna_unmatched += 1

        for r_idx, dd_idx in edges.tolist():
            if r_idx >= len(rna_canon) or dd_idx >= len(dis_canon):
                continue
            rna_key = resolved.get(r_idx)
            if rna_key is None:
                continue
            dcid = dis_canon[dd_idx]
            doid = dcid[len("doid:"):] if dcid.startswith("doid:") else ""
            dis_key = f"disease::{dcid}"
            if _add_disease_node(graph, dis_key, dis_display[dd_idx], doid, d.name):
                disease_keys.add(dis_key)
            if not graph.has_edge(rna_key, dis_key):
                graph.add_edge(
                    rna_key, dis_key,
                    edge_kind="rna_disease",
                    pair_category="RNA-Disease",
                    interaction_class="associated_with",
                    level="",
                    organism="",
                    pubmed="",
                    data_source=str(d.name),
                    n_sources=1,
                    evidence_tier="curated_association",
                )
                stats.edges_added += 1

    stats.disease_nodes = len(disease_keys)
    LOG.info(
        "disease merge: +%d rna_disease edges, %d disease nodes; "
        "RNA match %d/%d (%.1f%%), orphans added %d",
        stats.edges_added, stats.disease_nodes, stats.rna_matched,
        stats.rna_matched + stats.rna_unmatched, 100 * stats.match_rate,
        stats.rna_added_orphan,
    )
    return stats


def _annotate_orphan_rna(graph: nx.Graph, key: str) -> None:
    if graph.has_node(key):
        return
    graph.add_node(
        key, name=key, rna_type="unknown", node_kind="rna",
        rfam_acc="", rfam_id="", rfam_category="",
    )


def add_disease_ontology_edges(graph: nx.Graph, ontology) -> int:
    """Add one-hop ``is_a`` edges between disease nodes using the Disease Ontology.

    For every disease node carrying a ``doid``, connect it to its direct DO
    parents (creating parent disease nodes as needed) so the ontology backbone
    links otherwise disconnected diseases.  Returns the number of edges added.
    """
    added = 0
    disease_nodes = [
        (n, a) for n, a in graph.nodes(data=True)
        if a.get("node_kind") == "disease" and a.get("doid")
    ]
    for node, attrs in disease_nodes:
        term = ontology.get(str(attrs.get("doid")))
        if term is None:
            continue
        for parent in term.parents:
            parent_term = ontology.get(parent)
            parent_key = f"disease::doid:{parent}"
            _add_disease_node(
                graph, parent_key,
                parent_term.name if parent_term else parent, parent, "disease_ontology",
            )
            if node != parent_key and not graph.has_edge(node, parent_key):
                graph.add_edge(
                    node, parent_key,
                    edge_kind="disease_disease",
                    pair_category="Disease-Disease",
                    interaction_class="is_a",
                    level="", organism="", pubmed="",
                    data_source="disease_ontology", n_sources=1,
                    evidence_tier="ontology",
                )
                added += 1
    LOG.info("disease ontology: added %d is_a edges", added)
    return added


def save_graph(graph: nx.Graph, out_dir: Path | str) -> None:
    """Persist the graph as nodes.tsv, edges.tsv, and graph.graphml."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    degrees = dict(graph.degree())
    with open(out_dir / "nodes.tsv", "w", encoding="utf-8") as f:
        f.write("node_id\tname\tnode_kind\trna_type\trfam_acc\trfam_id\trfam_category\tdegree\n")
        for node, attrs in graph.nodes(data=True):
            f.write(
                "\t".join(
                    [
                        str(node),
                        str(attrs.get("name", node)),
                        str(attrs.get("node_kind", "rna")),
                        str(attrs.get("rna_type", "")),
                        str(attrs.get("rfam_acc", "")),
                        str(attrs.get("rfam_id", "")),
                        str(attrs.get("rfam_category", "")),
                        str(degrees.get(node, 0)),
                    ]
                )
                + "\n"
            )

    with open(out_dir / "edges.tsv", "w", encoding="utf-8") as f:
        f.write(
            "node_a\tnode_b\tedge_kind\tpair_category\tinteraction_class\tlevel\t"
            "organism\tpubmed\tmethods\ttissue_or_cell\tdata_source\tn_sources\t"
            "evidence_tier\n"
        )
        for a, b, attrs in graph.edges(data=True):
            f.write(
                "\t".join(
                    [
                        str(a),
                        str(b),
                        str(attrs.get("edge_kind", "")),
                        str(attrs.get("pair_category", "")),
                        str(attrs.get("interaction_class", "")),
                        str(attrs.get("level", "")),
                        str(attrs.get("organism", "")),
                        str(attrs.get("pubmed", "")),
                        str(attrs.get("methods", "")),
                        str(attrs.get("tissue_or_cell", "")),
                        str(attrs.get("data_source", "")),
                        str(attrs.get("n_sources", 1)),
                        str(attrs.get("evidence_tier", "unspecified")),
                    ]
                )
                + "\n"
            )

    nx.write_graphml(graph, out_dir / "graph.graphml")
    LOG.info("saved graph to %s", out_dir)


def load_graph(out_dir: Path | str) -> nx.Graph:
    """Load a previously saved graph from graph.graphml."""
    out_dir = Path(out_dir)
    return nx.read_graphml(out_dir / "graph.graphml")
