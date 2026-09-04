"""Build the ncRNA-ncRNA interaction knowledge graph from NPInter + Rfam.

Reads the downloaded raw files, filters to RNA-RNA links between in-scope RNA
types, annotates nodes with Rfam families, and writes the graph to
``data/processed/rna_interactions/`` as nodes.tsv, edges.tsv, and graph.graphml.

Usage:
    python scripts/build_graph.py
    python scripts/build_graph.py --config configs/rna_interaction.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.datasets import (  # noqa: E402
    load_disease_ontology,
    load_rfam_families,
    parse_npinter_dir,
)
from src.graph import (  # noqa: E402
    GraphConfig,
    add_disease_edges,
    add_disease_ontology_edges,
    build_graph,
    save_graph,
)
from src.graph.stats import graph_statistics  # noqa: E402
from src.preprocessing import build_crosswalk  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _maybe_add_disease(cfg: dict, graph, run_dir: Path) -> dict:
    """Optionally fold RNA-disease (and disease-ontology) edges into the graph.

    Controlled by ``graph.include_disease`` (default False). Uses the RNA
    crosswalk so disease edges attach to existing RNA nodes.
    """
    graph_cfg = cfg.get("graph", {})
    if not graph_cfg.get("include_disease"):
        return {"included": False}

    dis_cfg = cfg.get("disease", {}) or {}
    processed_root = REPO_ROOT / cfg["paths"]["processed_dir"]
    dataset_names = dis_cfg.get("graph_datasets") or ["hmdd", "lncrna_disease"]
    processed_dirs = [processed_root / name for name in dataset_names]

    seq_cfg = cfg.get("features", {}).get("sequences", {})
    mirbase_fastas = [REPO_ROOT / p for p in seq_cfg.get("mirbase_files", [])]
    crosswalk = build_crosswalk(graph, mirbase_fastas=mirbase_fastas)

    stats = add_disease_edges(
        graph, processed_dirs, crosswalk=crosswalk,
        add_unmatched_rna=bool(dis_cfg.get("add_unmatched_rna", False)),
    )

    do_edges = 0
    if graph_cfg.get("include_do_edges"):
        obo = REPO_ROOT / dis_cfg.get(
            "disease_ontology", "data/raw/disease_ontology/HumanDO.obo"
        )
        if obo.exists():
            do_edges = add_disease_ontology_edges(graph, load_disease_ontology(obo))
        else:
            LOG.warning("include_do_edges set but %s missing; skipping", obo)

    return {
        "included": True,
        "datasets": dataset_names,
        "rna_disease_edges": stats.edges_added,
        "disease_nodes": stats.disease_nodes,
        "rna_match_rate": round(stats.match_rate, 4),
        "rna_matched": stats.rna_matched,
        "rna_unmatched": stats.rna_unmatched,
        "rna_orphans_added": stats.rna_added_orphan,
        "disease_disease_edges": do_edges,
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
    setup_logging("INFO", log_file=run_dir / "build_graph.log")
    set_seed(int(cfg.get("seed", 0)))

    raw_dir = REPO_ROOT / cfg["paths"]["raw_dir"]
    npinter_dir = raw_dir / "npinter"
    rfam_path = raw_dir / "rfam" / "family.txt"

    LOG.info("parsing NPInter interactions from %s", npinter_dir)
    edges = parse_npinter_dir(npinter_dir)
    LOG.info("parsed %d raw interaction rows", len(edges))

    rfam = None
    if rfam_path.exists():
        rfam = load_rfam_families(rfam_path)
    else:
        LOG.warning("Rfam family.txt not found at %s; nodes will not be "
                    "annotated with families", rfam_path)

    graph_cfg = GraphConfig.from_dict(cfg["graph"])
    graph = build_graph(edges, graph_cfg, rfam=rfam)

    disease_info = _maybe_add_disease(cfg, graph, run_dir)

    out_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    save_graph(graph, out_dir)

    stats = graph_statistics(graph)
    stats["disease_integration"] = disease_info
    with open(run_dir / "build_summary.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print("\n==== ncRNA knowledge graph ====")
    print(f"nodes: {stats['num_nodes']}  edges: {stats['num_edges']}  "
          f"(RNA-RNA: {stats['num_rna_rna_edges']})")
    print(f"nodes by RNA type: {stats['nodes_by_rna_type']}")
    if disease_info.get("included"):
        print(f"disease integration: +{disease_info['rna_disease_edges']} RNA-disease "
              f"edges, {disease_info['disease_nodes']} disease nodes "
              f"(RNA match rate {disease_info['rna_match_rate']*100:.1f}%)")
    print(f"connected components: {stats['num_connected_components']} "
          f"(largest: {stats['largest_component_size']})")
    print(f"saved graph -> {out_dir}")
    print(f"summary -> {run_dir / 'build_summary.json'}")


if __name__ == "__main__":
    main()
