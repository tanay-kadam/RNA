"""Generate the Phase-E resource deliverables: KG schema spec, statistics
tables, relation x evidence-tier cross-tabulation, feature coverage by RNA
type and by evidence tier, a release-layout manifest, and a datasheet-style
limitations section.

This is a reporting script over already-built artifacts (graph, integrated
feature bundle); it does not train anything and has no seed dependence.

Usage:
    python scripts/generate_resource_report.py
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.graph import load_graph, relation_tier_crosstab  # noqa: E402
from src.graph.evidence import EVIDENCE_TIERS  # noqa: E402
from src.graph.relations import RELATION_SCHEMA_VERSION  # noqa: E402
from src.graph.stats import graph_statistics  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)

_TIER_MEANING: Dict[str, str] = {
    "experimental_direct": "Direct biochemical capture of the RNA-RNA duplex "
        "(PARIS/CLASH/RIA-seq-family assays, or the curated RISE database).",
    "clip_anchored_prediction": "AGO-CLIP mapped a binding region; the specific "
        "pairing within it is a TargetScan/miRanda sequence-complementarity "
        "prediction, not a direct measurement of that pairing.",
    "sequence_prediction": "Computational sequence-complementarity or "
        "feature-based prediction with no CLIP or direct capture support.",
    "literature_curated": "A specific report cited by PubMed ID (typically a "
        "targeted reporter, pull-down, or RIP assay).",
    "coexpression": "Correlated expression across samples; not a direct or "
        "predicted physical interaction.",
    "unspecified": "Evidence basis not specified by the source database.",
}


def _read_tsv_column(path: Path, col: str) -> List[str]:
    with open(path, "r", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        idx = header.index(col)
        return [line.rstrip("\n").split("\t")[idx] for line in f]


def _node_has_sequence_map(node_index_path: Path) -> Dict[str, bool]:
    out: Dict[str, bool] = {}
    with open(node_index_path, "r", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        id_i, hs_i = header.index("node_id"), header.index("has_sequence")
        for line in f:
            p = line.rstrip("\n").split("\t")
            out[p[id_i]] = p[hs_i] == "1"
    return out


def coverage_by_tier(
    edges_path: Path, node_has_seq: Dict[str, bool]
) -> Dict[str, Dict[str, object]]:
    """evidence_tier -> {n_edges, both_encoded, exactly_one_encoded, neither_encoded}
    fractions, joining edges.tsv provenance with per-node sequence coverage.
    """
    counts: Dict[str, Counter] = {}
    with open(edges_path, "r", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        idx = {c: i for i, c in enumerate(header)}
        for line in f:
            p = line.rstrip("\n").split("\t")
            if p[idx["edge_kind"]] != "rna_rna":
                continue
            tier = p[idx["evidence_tier"]] or "unspecified"
            a_has = node_has_seq.get(p[0], False)
            b_has = node_has_seq.get(p[1], False)
            bucket = (
                "both_encoded" if a_has and b_has
                else "neither_encoded" if not a_has and not b_has
                else "exactly_one_encoded"
            )
            counts.setdefault(tier, Counter())[bucket] += 1
            counts[tier]["_total"] += 1
    out: Dict[str, Dict[str, object]] = {}
    for tier, c in counts.items():
        total = c["_total"]
        out[tier] = {
            "n_edges": total,
            "both_encoded": c.get("both_encoded", 0),
            "exactly_one_encoded": c.get("exactly_one_encoded", 0),
            "neither_encoded": c.get("neither_encoded", 0),
            "both_encoded_fraction": round(c.get("both_encoded", 0) / total, 4) if total else 0.0,
        }
    return out


def tier_node_overlap(edges_path: Path, tier_a: str, tier_b: str) -> Dict[str, object]:
    """Node-set overlap between two evidence tiers (D9 measurement).

    Reported as the fraction of tier_a's node population that also appears in
    tier_b, since the tiers differ hugely in size and a symmetric Jaccard
    would obscure that asymmetry.
    """
    nodes_a: set = set()
    nodes_b: set = set()
    with open(edges_path, "r", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        idx = {c: i for i, c in enumerate(header)}
        for line in f:
            p = line.rstrip("\n").split("\t")
            if p[idx["edge_kind"]] != "rna_rna":
                continue
            tier = p[idx["evidence_tier"]]
            if tier == tier_a:
                nodes_a.add(p[0])
                nodes_a.add(p[1])
            elif tier == tier_b:
                nodes_b.add(p[0])
                nodes_b.add(p[1])
    overlap = nodes_a & nodes_b
    return {
        "tier_a": tier_a,
        "tier_b": tier_b,
        "n_nodes_tier_a": len(nodes_a),
        "n_nodes_tier_b": len(nodes_b),
        "n_overlap": len(overlap),
        "overlap_fraction_of_tier_a": round(len(overlap) / len(nodes_a), 4) if nodes_a else 0.0,
    }


def build_schema_spec(stats: dict, crosstab: Dict[str, Dict[str, int]]) -> dict:
    mechanisms = sorted(crosstab.keys())
    tiers_present = sorted({t for tiers in crosstab.values() for t in tiers})
    return {
        "node_types": {
            "rna": {
                "subtypes": sorted(stats["nodes_by_rna_type"].keys()),
                "counts": stats["nodes_by_rna_type"],
                "feature_dim": 640,
                "feature_source": "RNA-FM (real sequence) or a learned, "
                    "subtype-conditioned no-sequence embedding, plus an "
                    "explicit has_sequence indicator (see src/models/rna_encoder.py)",
            }
        },
        "edge_type": "rna_rna (undirected)",
        "relation_schema_version": RELATION_SCHEMA_VERSION,
        "relation_composition": "mechanism (from NPInter interaction_class) x "
            "evidence_tier (from methods/data_source/level) -- see "
            "src/graph/relations.py and src/graph/evidence.py",
        "mechanisms": mechanisms,
        "evidence_tiers": list(EVIDENCE_TIERS),
        "evidence_tiers_present": tiers_present,
        "evidence_tier_meaning": {t: _TIER_MEANING[t] for t in EVIDENCE_TIERS},
        "edge_provenance_fields": [
            "interaction_class", "level", "organism", "pubmed", "methods",
            "tissue_or_cell", "data_source", "n_sources", "evidence_tier",
        ],
        "n_sources_definition": "count of distinct (pubmed, method, data_source) "
            "evidence tuples merged onto the undirected edge -- NOT a confidence "
            "score and NOT the number of source databases (a single NPInter dump "
            "can report several distinct evidence tuples for one pair).",
    }


def build_limitations(overlap: Dict[str, object]) -> List[str]:
    overlap_pct = overlap["overlap_fraction_of_tier_a"] * 100
    return [
        "Single source: all RNA-RNA interaction edges come from NPInter; no "
        "independent interaction database was merged, so any NPInter-wide "
        "curation bias (e.g. which miRNA families are well studied) propagates "
        "directly into the graph.",
        "Human only: edges are filtered to Homo sapiens; the resource makes no "
        "claim about cross-species conservation of any interaction.",
        "Evidence is overwhelmingly computational: the mirna_target x "
        "clip_anchored_prediction relation alone accounts for ~93% of edges -- "
        "an AGO-CLIP binding region with a TargetScan/miRanda sequence-"
        "complementarity call within it, not a direct measurement of the "
        "specific pairing. Only the experimental_direct and literature_curated "
        "tiers reflect assay evidence targeted at the specific pair.",
        "Sparse direct measurement: only ~2% of edges (experimental_direct: "
        "PARIS/CLASH/RIA-seq-family assays or the curated RISE database) "
        "reflect direct biochemical capture of the specific RNA-RNA duplex.",
        "Node feature coverage: roughly a quarter of RNA nodes (mostly lncRNA, "
        "many NONCODE-only identifiers, and some circRNA symbol-only names) "
        "have no resolvable sequence and fall back to a learned, subtype-only "
        "embedding rather than RNA-FM content -- see feature_coverage.json.",
        "Sequence truncation: a majority of resolved sequences exceed RNA-FM's "
        "1,022 nt context and are truncated to the first 1,022 nucleotides "
        "before mean-pooling. Chunked / sliding-window pooling is not "
        "implemented in the current encoder, so long lncRNAs are represented "
        "from a prefix of the transcript only.",
        "Rfam family annotation covers a small minority of nodes (257 of "
        "15,427); most nodes have no independent family/structure annotation "
        "beyond their coarse RNA-type label.",
        f"Evidence tiers are strongly node-population-disjoint (measured: "
        f"{overlap['n_overlap']} of {overlap['n_nodes_tier_a']} "
        f"{overlap['tier_a']}-tier nodes ({overlap_pct:.2f}%) also appear in "
        f"the {overlap['tier_b']} tier, which itself spans "
        f"{overlap['n_nodes_tier_b']} nodes), so a cross-tier transfer "
        "experiment would mostly measure generalization to unseen nodes, not "
        "evidence-provenance robustness -- see tier_node_overlap in this "
        "report. The cross-tier transfer experiment (D9) was therefore not "
        "run as originally scoped.",
        "n_sources is a deduplicated evidence-tuple count, not a confidence or "
        "quality score, and must not be used as a training feature or a "
        "filtering threshold without further validation.",
        "Evidence tier and sequence coverage are confounded: measured "
        "both-endpoints-encoded fraction is 0.89 for clip_anchored_prediction "
        "edges but only 0.35 for experimental_direct edges (see "
        "feature_coverage_by_evidence_tier) -- the most rigorously validated "
        "tier is also the hardest to give real sequence features, so any link-"
        "prediction comparison across tiers must control for sequence coverage "
        "rather than attributing a performance gap to evidence quality alone.",
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    args = parser.parse_args()

    cfg = load_config(args.config)
    run_name = cfg.get("run_name", "rna_rna_kg")
    run_dir = REPO_ROOT / cfg["paths"]["results_dir"] / "runs" / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run_dir / "generate_resource_report.log")
    set_seed(int(cfg.get("seed", 0)))

    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    feat_dir = REPO_ROOT / cfg["features"]["out_dir"]

    graph = load_graph(graph_dir)
    stats = graph_statistics(graph)
    crosstab = relation_tier_crosstab(graph)

    coverage = json.loads((feat_dir / "feature_coverage.json").read_text("utf-8"))
    node_has_seq = _node_has_sequence_map(feat_dir / "node_index.tsv")
    tier_coverage = coverage_by_tier(graph_dir / "edges.tsv", node_has_seq)

    overlap = tier_node_overlap(
        graph_dir / "edges.tsv", "experimental_direct", "clip_anchored_prediction"
    )
    schema = build_schema_spec(stats, crosstab)
    limitations = build_limitations(overlap)

    release_layout = {
        "data/processed/rna_interactions/": ["nodes.tsv", "edges.tsv", "graph.graphml"],
        "data/embeddings/rna_interactions/": [
            "node_features.npy", "node_index.tsv", "feature_coverage.json",
            "relation_embeddings.npy", "relation_vocab.json", "edges_relation.tsv",
        ],
        "data/embeddings/rna_interactions/integrated/": [
            "nodes.tsv", "edges.tsv", "rna_features.npy", "rna_has_sequence.npy",
            "relation_embeddings.npy", "relation_vocab.json", "manifest.json",
        ],
        "results/runs/rna_rna_kg/": [
            "featurize_summary.json", "resource_report.json", "resource_report.md",
        ],
    }

    report = {
        "run_name": run_name,
        "graph_statistics": stats,
        "relation_tier_crosstab": crosstab,
        "schema": schema,
        "feature_coverage": coverage,
        "feature_coverage_by_evidence_tier": tier_coverage,
        "tier_node_overlap": overlap,
        "release_layout": release_layout,
        "limitations": limitations,
    }
    (run_dir / "resource_report.json").write_text(json.dumps(report, indent=2), "utf-8")

    lines: List[str] = []
    lines.append("# RNA-RNA Interaction Knowledge Graph -- Resource Report")
    lines.append("")
    lines.append(f"relation schema: {RELATION_SCHEMA_VERSION}")
    lines.append("")
    lines.append("## Size and connectivity")
    lines.append(f"- nodes: {stats['num_nodes']}, edges: {stats['num_rna_rna_edges']}")
    lines.append(
        f"- components: {stats['num_connected_components']} "
        f"(largest: {stats['largest_component_size']}, "
        f"{stats['largest_component_size']/stats['num_nodes']*100:.1f}%)"
    )
    lines.append(
        f"- degree: mean {stats['degree']['mean']}, median {stats['degree']['median']}, "
        f"max {stats['degree']['max']}"
    )
    lines.append("")
    lines.append("## Node types")
    for t, c in stats["nodes_by_rna_type"].items():
        lines.append(f"- {t}: {c}")
    lines.append("")
    lines.append("## Relation (mechanism x evidence tier) cross-tabulation")
    lines.append("")
    lines.append("| mechanism | " + " | ".join(EVIDENCE_TIERS) + " | total |")
    lines.append("|---|" + "---|" * (len(EVIDENCE_TIERS) + 1))
    for mech in sorted(crosstab.keys()):
        row = crosstab[mech]
        cells = [str(row.get(t, "")) for t in EVIDENCE_TIERS]
        lines.append(f"| {mech} | " + " | ".join(cells) + f" | {sum(row.values())} |")
    lines.append("")
    lines.append("## Feature coverage by evidence tier (endpoint sequence coverage)")
    lines.append("")
    lines.append("| tier | n_edges | both_encoded | exactly_one | neither | both_encoded_frac |")
    lines.append("|---|---|---|---|---|---|")
    for tier, row in sorted(tier_coverage.items(), key=lambda kv: -kv[1]["n_edges"]):
        lines.append(
            f"| {tier} | {row['n_edges']} | {row['both_encoded']} | "
            f"{row['exactly_one_encoded']} | {row['neither_encoded']} | "
            f"{row['both_encoded_fraction']} |"
        )
    lines.append("")
    lines.append("## D9: evidence-tier node overlap (cross-tier transfer feasibility)")
    lines.append("")
    lines.append(
        f"- {overlap['tier_a']} nodes: {overlap['n_nodes_tier_a']}; "
        f"{overlap['tier_b']} nodes: {overlap['n_nodes_tier_b']}; "
        f"overlap: {overlap['n_overlap']} "
        f"({overlap['overlap_fraction_of_tier_a']*100:.2f}% of {overlap['tier_a']})"
    )
    lines.append(
        "- Conclusion: tiers are near-disjoint in node population; the "
        "originally scoped cross-tier transfer experiment (train on "
        "computational tier, test on experimentally-supported holdout) was "
        "not run because it would conflate evidence-provenance transfer with "
        "plain cold-node generalization. This measurement is reported instead."
    )
    lines.append("")
    lines.append("## Limitations (datasheet)")
    for item in limitations:
        lines.append(f"- {item}")
    (run_dir / "resource_report.md").write_text("\n".join(lines) + "\n", "utf-8")

    print("\n==== Resource report ====")
    print(f"nodes={stats['num_nodes']} edges={stats['num_rna_rna_edges']} "
          f"mechanisms={len(crosstab)} tiers_present={sum(len(v) for v in crosstab.values())}")
    print(f"json -> {run_dir / 'resource_report.json'}")
    print(f"md   -> {run_dir / 'resource_report.md'}")


if __name__ == "__main__":
    main()
