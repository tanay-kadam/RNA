"""Measure node-pair-level evidence-tier overlap and identity redundancy.

Re-parses the raw NPInter dumps (the shipped graph already collapses each
pair to a single "best" evidence tier -- see
``src.graph.build._finalize_evidence`` -- so pair-level tier overlap can only
be measured from the pre-collapse per-row tiers) and reports:

  1. how many node pairs are recorded under more than one evidence tier
     across the raw rows, broken down by tier combination;
  2. how many ``experimental_direct``/``literature_curated`` pairs would
     survive removing any pair that also appears under
     ``clip_anchored_prediction``;
  3. reverse-edge duplication (the same ordered pair appearing in both
     directions across raw rows);
  4. NONCODE transcript-vs-gene identifier redundancy in the *shipped* graph
     (same interaction represented under both a gene and one of its
     transcript ids).

Does NOT modify the shipped graph. Writes
``results/runs/rna_rna_kg/tier_pair_overlap.json``.

Usage:
    python scripts/measure_tier_pair_overlap.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.datasets.npinter import parse_npinter_dir  # noqa: E402
from src.graph.build import GraphConfig, _edge_in_scope  # noqa: E402
from src.graph.dedup import (  # noqa: E402
    collect_pair_tiers,
    count_reverse_duplicate_rows,
    find_transcript_gene_redundant_edges,
    surviving_after_removing_clip_overlap,
    tier_overlap_summary,
)
from src.graph.evidence import classify_evidence  # noqa: E402
from src.preprocessing import noncode_gene_to_transcripts  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _read_graph_edges(edges_path: Path) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    with open(edges_path, "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t")
            out.append((parts[0], parts[1]))
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    args = parser.parse_args()

    cfg = load_config(args.config)
    setup_logging("INFO")
    set_seed(int(cfg.get("seed", 0)))

    raw_dir = REPO_ROOT / cfg["paths"]["raw_dir"] / "npinter"
    raw_edges = parse_npinter_dir(raw_dir)
    LOG.info("parsed %d raw NPInter rows", len(raw_edges))

    graph_cfg = GraphConfig.from_dict(cfg["graph"])
    in_scope = [e for e in raw_edges if _edge_in_scope(e, graph_cfg)]
    LOG.info("%d rows in scope (of %d parsed)", len(in_scope), len(raw_edges))

    tier_rows: List[Tuple[str, str, str]] = []
    ordered_rows: List[Tuple[str, str]] = []
    n_selfloop = 0
    for e in in_scope:
        a, b = e.node_key("a"), e.node_key("b")
        if not a or not b or a == b:
            n_selfloop += 1
            continue
        ordered_rows.append((a, b))
        tier = classify_evidence(e.data_source, e.methods, e.level)
        tier_rows.append((a, b, tier))

    pair_tiers = collect_pair_tiers(tier_rows)
    overlap = tier_overlap_summary(pair_tiers)
    survival = surviving_after_removing_clip_overlap(pair_tiers)
    reverse_dup = count_reverse_duplicate_rows(ordered_rows)

    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    graph_edges = _read_graph_edges(graph_dir / "edges.tsv")
    seq_cfg = cfg["features"]["sequences"]
    bed_path = REPO_ROOT / seq_cfg.get("noncode_mapping", "")
    xref_paths = [REPO_ROOT / p for p in seq_cfg.get("rnacentral_xrefs", [])]
    gene_to_tx = (
        noncode_gene_to_transcripts(bed_path, xref_paths) if bed_path.exists() else {}
    )
    tx_gene_redundant = find_transcript_gene_redundant_edges(graph_edges, gene_to_tx)

    out = {
        "n_raw_rows_parsed": len(raw_edges),
        "n_rows_in_scope": len(in_scope),
        "n_rows_dropped_selfloop_or_empty_id": n_selfloop,
        "cross_tier_pair_overlap": overlap,
        "experimental_or_literature_surviving_clip_removal": survival,
        "reverse_edge_duplication": reverse_dup,
        "transcript_gene_redundancy": {
            "n_genes_with_transcript_mapping": len(gene_to_tx),
            "n_redundant_edge_triples": len(tx_gene_redundant),
            "examples": tx_gene_redundant[:20],
        },
    }

    run_name = cfg.get("run_name", "rna_rna_kg")
    out_dir = REPO_ROOT / "results" / "runs" / run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "tier_pair_overlap.json"
    out_path.write_text(json.dumps(out, indent=2), "utf-8")

    print("\n==== Tier / pair overlap measurement ====")
    print(f"in-scope raw rows: {len(in_scope)}  distinct pairs: {overlap['n_pairs']}")
    print(f"pairs with >1 evidence tier: {overlap['n_pairs_multi_tier']} "
          f"({(overlap['frac_pairs_multi_tier'] or 0)*100:.2f}%)")
    print(f"experimental_direct/literature_curated pairs: "
          f"{survival['n_pairs_with_target_tier']}, surviving clip-overlap removal: "
          f"{survival['n_surviving_after_removing_clip_overlap']} "
          f"(dropped {survival['n_dropped']})")
    print(f"reverse-order duplicate pairs: {reverse_dup['n_pairs_with_both_orders_present']} "
          f"of {reverse_dup['n_distinct_pairs']} distinct pairs")
    print(f"transcript/gene redundant edge triples: {len(tx_gene_redundant)}")
    print(f"saved -> {out_path}")


if __name__ == "__main__":
    main()
