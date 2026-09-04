"""Report the RNA-RNA links found in the knowledge graph.

Answers the core question from the slides -- "are there links between RNAs, and
which?" -- by loading the built graph, computing counts/hubs/components, writing
``results/runs/<run>/summary.json`` plus a human-readable ``links_report.txt``.

If RNA-RNA links are sparse (below ``report.small_sample_threshold``) and
``fallback_disease.enabled`` is set, disease edges are folded in per the slides'
"if small interaction then include disease" instruction.

Usage:
    python scripts/report_links.py
    python scripts/report_links.py --config configs/rna_interaction.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.graph import add_disease_edges, load_graph, save_graph  # noqa: E402
from src.graph.stats import example_links, graph_statistics  # noqa: E402
from src.preprocessing import build_crosswalk  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _write_report(path: Path, stats: dict, examples: list, notes: list[str]) -> None:
    lines: list[str] = []
    lines.append("RNA-RNA INTERACTION KNOWLEDGE GRAPH -- LINK REPORT")
    lines.append("=" * 52)
    lines.append("")
    lines.append(f"Total nodes: {stats['num_nodes']}")
    lines.append(f"Total edges: {stats['num_edges']}")
    lines.append(f"RNA-RNA links: {stats['num_rna_rna_edges']}")
    lines.append(f"Rfam-annotated nodes: {stats['rfam_annotated_nodes']}")
    lines.append(
        f"Connected components: {stats['num_connected_components']} "
        f"(largest: {stats['largest_component_size']})"
    )
    lines.append(
        f"Degree -- mean: {stats['degree']['mean']}, "
        f"median: {stats['degree']['median']}, max: {stats['degree']['max']}"
    )
    lines.append("")
    lines.append("Nodes by RNA type:")
    for rna_type, count in stats["nodes_by_rna_type"].items():
        lines.append(f"  {rna_type:>12}: {count}")
    lines.append("")
    lines.append("Links by RNA-type pair:")
    for pair, count in stats["edges_by_type_pair"].items():
        lines.append(f"  {pair:>20}: {count}")
    lines.append("")
    lines.append("Links by interaction class:")
    for cls, count in stats["edges_by_interaction_class"].items():
        lines.append(f"  {cls}: {count}")
    lines.append("")
    lines.append("Top hub RNAs (by degree):")
    for hub in stats["top_hubs"]:
        lines.append(f"  {hub['node']} ({hub['rna_type']}): {hub['degree']}")
    lines.append("")
    lines.append("Example RNA-RNA links:")
    for ex in examples:
        lines.append(
            f"  {ex['rna_a']} ({ex['rna_a_type']}) -- {ex['rna_b']} "
            f"({ex['rna_b_type']})  [{ex['interaction_class']}]"
        )
    if notes:
        lines.append("")
        lines.append("Notes:")
        for note in notes:
            lines.append(f"  - {note}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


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
    setup_logging("INFO", log_file=run_dir / "report_links.log")
    set_seed(int(cfg.get("seed", 0)))

    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    if not (graph_dir / "graph.graphml").exists():
        LOG.error("No graph found at %s. Run scripts/build_graph.py first.", graph_dir)
        sys.exit(1)

    graph = load_graph(graph_dir)
    stats = graph_statistics(graph)
    notes: list[str] = []

    threshold = int(cfg.get("report", {}).get("small_sample_threshold", 200))
    is_sparse = stats["num_rna_rna_edges"] < threshold
    fallback_cfg = cfg.get("fallback_disease", {})

    if is_sparse:
        notes.append(
            f"RNA-RNA links ({stats['num_rna_rna_edges']}) below threshold "
            f"({threshold}); sample space is small."
        )
        if fallback_cfg.get("enabled"):
            processed_dirs = [
                REPO_ROOT / p for p in fallback_cfg.get("processed_dirs", [])
            ]
            seq_cfg = cfg.get("features", {}).get("sequences", {})
            mirbase_fastas = [REPO_ROOT / p for p in seq_cfg.get("mirbase_files", [])]
            crosswalk = build_crosswalk(graph, mirbase_fastas=mirbase_fastas)
            merge = add_disease_edges(graph, processed_dirs, crosswalk=crosswalk)
            notes.append(
                f"Disease fallback applied: added {merge.edges_added} RNA-disease "
                f"edges ({merge.disease_nodes} disease nodes, RNA match rate "
                f"{merge.match_rate*100:.1f}%)."
            )
            save_graph(graph, graph_dir)
            stats = graph_statistics(graph)
        else:
            notes.append(
                "Enable fallback_disease.enabled in the config to fold in "
                "RNA-disease edges."
            )
    else:
        notes.append(
            f"RNA-RNA links ({stats['num_rna_rna_edges']}) above threshold "
            f"({threshold}); RNA-only graph is sufficient."
        )

    top_k = int(cfg.get("report", {}).get("top_hubs", 25))
    examples = example_links(graph, k=top_k)

    summary = {
        "run_name": run_name,
        "config": str(Path(args.config).name),
        "is_sparse": is_sparse,
        "small_sample_threshold": threshold,
        "fallback_disease_enabled": bool(fallback_cfg.get("enabled")),
        "stats": stats,
        "example_links": examples,
        "notes": notes,
    }
    with open(run_dir / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    _write_report(run_dir / "links_report.txt", stats, examples, notes)

    print("\n==== Are there links between RNAs? ====")
    if stats["num_rna_rna_edges"] > 0:
        print(f"YES -- found {stats['num_rna_rna_edges']} RNA-RNA links among "
              f"{stats['nodes_by_kind'].get('rna', 0)} RNA nodes.")
    else:
        print("NO RNA-RNA links found with the current filters.")
    print(f"Links by RNA-type pair: {stats['edges_by_type_pair']}")
    for note in notes:
        print(f"  note: {note}")
    print(f"summary -> {run_dir / 'summary.json'}")
    print(f"report  -> {run_dir / 'links_report.txt'}")


if __name__ == "__main__":
    main()
