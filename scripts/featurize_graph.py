"""Assemble the integrated, featurized ncRNA knowledge graph.

Combines the graph topology with RNA-FM node embeddings, PubMedBERT disease-node
embeddings (when the graph includes disease nodes), and relation embeddings into
a single heterogeneous bundle under <out_dir>/integrated/, and writes a
featurize_summary.json with link-type categories and connectivity stats.

Bundle layout (integrated/):
    nodes.tsv               node_id, name, node_kind, node_type, feat_row, degree
    edges.tsv               node_a, node_b, edge_kind, relation_id, relation_index, interaction_class
    rna_features.npy        (num_rna, rna_dim)   -- feat_row for node_kind=rna
    rna_has_sequence.npy    (num_rna,) float32 0/1 -- aligned to rna_features.npy rows,
                             sourced from node_index.tsv's has_sequence column
    disease_features.npy    (num_disease, dis_dim) -- feat_row for node_kind=disease
    relation_embeddings.npy (num_relations, rel_dim)
    relation_vocab.json
    manifest.json

Prerequisites: extract_node_features.py, build_relation_embeddings.py, and
(for disease-augmented graphs) extract_disease_features.py.

Usage:
    python scripts/featurize_graph.py
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


class _UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def _read_has_sequence(path: Path, num_rows: int) -> np.ndarray:
    """Read node_index.tsv's has_sequence column, aligned by row position.

    node_index.tsv's ``idx`` column equals the row position in
    node_features.npy (both are written in the same node-iteration order by
    extract_node_features.py), so this array lines up 1:1 with
    rna_features.npy rows once copied by ``main()``.
    """
    has_seq = np.zeros(num_rows, dtype=np.float32)
    with open(path, "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t")
            idx, has = int(parts[0]), int(parts[3])
            if 0 <= idx < num_rows:
                has_seq[idx] = float(has)
    return has_seq


def _assert_no_feature_contamination(features: np.ndarray, has_sequence: np.ndarray) -> None:
    """Guard against a stale hash-vector fallback (or an all-zero collision)
    leaking into a genuine RNA-FM row.

    Compares by exact byte content via a hash set, so this stays O(N) even at
    tens of thousands of rows (a naive N x M comparison would not).
    """
    if features.shape[0] != has_sequence.shape[0]:
        raise AssertionError(
            f"rna_features.npy has {features.shape[0]} rows but has_sequence "
            f"array has {has_sequence.shape[0]} rows; alignment is broken."
        )
    has_seq_mask = has_sequence.astype(bool)
    no_seq_row_bytes = {features[i].tobytes() for i in np.flatnonzero(~has_seq_mask)}
    zero_row_bytes = np.zeros(features.shape[1], dtype=features.dtype).tobytes()
    for i in np.flatnonzero(has_seq_mask):
        row_bytes = features[i].tobytes()
        if row_bytes in no_seq_row_bytes:
            raise AssertionError(
                f"feature-path contamination: rna_features.npy row {i} is "
                "flagged has_sequence=1 but is bitwise-identical to a "
                "has_sequence=0 row (stale hash vector / zero collision?)."
            )
        if row_bytes == zero_row_bytes:
            raise AssertionError(
                f"feature-path contamination: rna_features.npy row {i} is "
                "flagged has_sequence=1 but is all-zero; a genuine RNA-FM "
                "mean-pooled embedding should never be exactly zero."
            )


def _component_stats(edges_relation_path: Path, all_nodes: List[str]) -> dict:
    uf = _UnionFind()
    for node in all_nodes:
        uf.find(node)
    with open(edges_relation_path, "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            a, b, _ = line.rstrip("\n").split("\t")
            uf.union(a, b)
    sizes: Counter = Counter()
    for node in all_nodes:
        sizes[uf.find(node)] += 1
    comp_sizes = sorted(sizes.values(), reverse=True)
    total = sum(comp_sizes) or 1
    return {
        "num_components": len(comp_sizes),
        "largest_component_size": comp_sizes[0] if comp_sizes else 0,
        "largest_component_fraction": round((comp_sizes[0] if comp_sizes else 0) / total, 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml")
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    run_name = cfg.get("run_name", "rna_rna_kg")
    run_dir = REPO_ROOT / cfg["paths"]["results_dir"] / "runs" / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run_dir / "featurize_graph.log")
    set_seed(int(cfg.get("seed", 0)))

    feat_dir = REPO_ROOT / cfg["features"]["out_dir"]
    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    integ_dir = feat_dir / "integrated"
    integ_dir.mkdir(parents=True, exist_ok=True)

    required = [
        feat_dir / "node_features.npy",
        feat_dir / "node_index.tsv",
        feat_dir / "relation_embeddings.npy",
        feat_dir / "relation_vocab.json",
        feat_dir / "edges_relation.tsv",
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        LOG.error("Missing prerequisites: %s", missing)
        LOG.error("Run extract_node_features.py and build_relation_embeddings.py first.")
        sys.exit(1)

    relation_embeddings = np.load(feat_dir / "relation_embeddings.npy")
    relation_vocab = json.loads((feat_dir / "relation_vocab.json").read_text("utf-8"))
    rel_index = {r["canonical_id"]: r["index"] for r in relation_vocab["relations"]}

    rna_features = np.load(feat_dir / "node_features.npy")
    rna_row = _read_index(feat_dir / "node_index.tsv")
    rna_has_sequence = _read_has_sequence(feat_dir / "node_index.tsv", rna_features.shape[0])
    _assert_no_feature_contamination(rna_features, rna_has_sequence)

    disease_features, disease_row = _load_disease_features(feat_dir)

    # Integrated nodes.tsv (topology + per-type feature row).
    all_nodes: List[str] = []
    kind_counts: Counter = Counter()
    with open(graph_dir / "nodes.tsv", "r", encoding="utf-8") as fin, open(
        integ_dir / "nodes.tsv", "w", encoding="utf-8"
    ) as fout:
        next(fin)
        fout.write("node_id\tname\tnode_kind\tnode_type\tfeat_row\tdegree\n")
        for line in fin:
            p = line.rstrip("\n").split("\t")
            node_id, name, node_kind, rna_type, degree = p[0], p[1], p[2], p[3], p[7]
            all_nodes.append(node_id)
            kind_counts[node_kind] += 1
            if node_kind == "disease":
                node_type = "disease"
                feat_row = disease_row.get(node_id, -1)
            else:
                node_type = rna_type
                feat_row = rna_row.get(node_id, -1)
            fout.write(f"{node_id}\t{name}\t{node_kind}\t{node_type}\t{feat_row}\t{degree}\n")

    # Drop stale disease features when the current graph is RNA-only.
    if kind_counts.get("disease", 0) == 0:
        disease_features, disease_row = None, {}
        stale = integ_dir / "disease_features.npy"
        if stale.exists():
            stale.unlink()
            LOG.info("removed stale %s (graph has no disease nodes)", stale)

    # Integrated edges.tsv (topology + relation id/index).
    rel_for_edge: Dict[tuple, str] = {}
    with open(feat_dir / "edges_relation.tsv", "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            a, b, rel = line.rstrip("\n").split("\t")
            rel_for_edge[(a, b)] = rel

    rel_counts: Counter = Counter()
    edge_kind_counts: Counter = Counter()
    with open(graph_dir / "edges.tsv", "r", encoding="utf-8") as fin, open(
        integ_dir / "edges.tsv", "w", encoding="utf-8"
    ) as fout:
        next(fin)
        fout.write("node_a\tnode_b\tedge_kind\trelation_id\trelation_index\t"
                   "interaction_class\n")
        for line in fin:
            p = line.rstrip("\n").split("\t")
            a, b, edge_kind, ic = p[0], p[1], p[2], p[4]
            rel = rel_for_edge.get((a, b), "other")
            rel_counts[rel] += 1
            edge_kind_counts[edge_kind] += 1
            fout.write(f"{a}\t{b}\t{edge_kind}\t{rel}\t{rel_index.get(rel, -1)}\t{ic}\n")

    np.save(integ_dir / "rna_features.npy", rna_features)
    np.save(integ_dir / "rna_has_sequence.npy", rna_has_sequence)
    if disease_features is not None:
        np.save(integ_dir / "disease_features.npy", disease_features)
    shutil.copy2(feat_dir / "relation_embeddings.npy", integ_dir / "relation_embeddings.npy")
    shutil.copy2(feat_dir / "relation_vocab.json", integ_dir / "relation_vocab.json")

    comp = _component_stats(feat_dir / "edges_relation.tsv", all_nodes)
    coverage = _read_json(feat_dir / "feature_coverage.json")
    disease_coverage = _read_json(feat_dir / "disease_feature_coverage.json")

    files = ["nodes.tsv", "edges.tsv", "rna_features.npy", "rna_has_sequence.npy",
             "relation_embeddings.npy", "relation_vocab.json"]
    if disease_features is not None:
        files.insert(4, "disease_features.npy")

    manifest = {
        "num_nodes": len(all_nodes),
        "nodes_by_kind": dict(kind_counts),
        "rna_feature_dim": int(rna_features.shape[1]),
        "disease_feature_dim": int(disease_features.shape[1]) if disease_features is not None else 0,
        "num_edges": int(sum(edge_kind_counts.values())),
        "edges_by_kind": dict(edge_kind_counts),
        "num_relations": int(relation_embeddings.shape[0]),
        "relation_embedding_dim": int(relation_embeddings.shape[1]),
        "relation_schema_version": relation_vocab.get("schema_version", "unknown"),
        "alignment": "rna_features/disease_features row = nodes.tsv feat_row (by node_kind); "
                     "rna_has_sequence.npy row i <-> rna_features.npy row i; "
                     "relation_embeddings.npy row j <-> edges.tsv relation_index",
        "files": files,
    }
    (integ_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), "utf-8")

    summary = {
        "run_name": run_name,
        "manifest": manifest,
        "link_type_categories": {
            r["canonical_id"]: {
                "label": r["label"],
                "num_edges": rel_counts.get(r["canonical_id"], 0),
                "description": r["description"],
            }
            for r in relation_vocab["relations"]
        },
        "connectivity": comp,
        "node_feature_coverage": coverage,
        "disease_feature_coverage": disease_coverage,
    }
    (run_dir / "featurize_summary.json").write_text(json.dumps(summary, indent=2), "utf-8")

    print("\n==== Integrated featurized knowledge graph ====")
    print(f"nodes: {manifest['num_nodes']} {manifest['nodes_by_kind']} "
          f"(rna dim {manifest['rna_feature_dim']}, disease dim {manifest['disease_feature_dim']})")
    print(f"edges: {manifest['num_edges']} {manifest['edges_by_kind']}")
    print(f"relations: {manifest['num_relations']} (emb dim {manifest['relation_embedding_dim']})")
    print(f"link types: { {k: v['num_edges'] for k, v in summary['link_type_categories'].items()} }")
    print(f"connectivity: {comp}")
    if coverage:
        print(f"RNA feature coverage: {coverage.get('coverage_fraction', 0)*100:.1f}% real")
    print(f"bundle -> {integ_dir}")
    print(f"summary -> {run_dir / 'featurize_summary.json'}")


def _read_index(path: Path) -> Dict[str, int]:
    row: Dict[str, int] = {}
    with open(path, "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            idx, node_id, *_ = line.rstrip("\n").split("\t")
            row[node_id] = int(idx)
    return row


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def _load_disease_features(feat_dir: Path):
    """Return (disease_features, node_id->row) if present and non-empty, else (None, {})."""
    fpath = feat_dir / "disease_features.npy"
    ipath = feat_dir / "disease_index.tsv"
    if not (fpath.exists() and ipath.exists()):
        return None, {}
    feats = np.load(fpath)
    if feats.shape[0] == 0:
        return None, {}
    return feats, _read_index(ipath)


if __name__ == "__main__":
    main()
