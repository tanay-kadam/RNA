"""Embed link-type (relation) descriptions and assign a relation to each edge.

Reads data/processed/rna_interactions/edges.tsv, composes each RNA-RNA edge's
relation as mechanism (from interaction_class) x evidence_tier -- see
src/graph/relations.py -- embeds each relation's curated description with the
text encoder, and writes:

  <out_dir>/relation_vocab.json       canonical relations + index + counts + meaning
  <out_dir>/relation_embeddings.npy   (R, H) aligned to relation_vocab order
  <out_dir>/edges_relation.tsv        node_a, node_b, relation_id

The vocabulary (and hence the row order of relation_embeddings.npy) is built
from the (mechanism, evidence_tier) pairs actually observed on this build's
edges, not a fixed cross product, so it changes if the graph changes;
relation_vocab.json records RELATION_SCHEMA_VERSION so a stale vocabulary
built under a prior scheme (e.g. priority-collapsed mechanism-only) can be
detected.

Usage:
    python scripts/build_relation_embeddings.py
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.graph.relations import (  # noqa: E402
    RELATION_SCHEMA_VERSION,
    build_composed_relation_types,
    classify_token,
    primary_relation,
    relation_for_edge,
)
from src.models import TextEncoder  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)

_KIND_COL = 2  # edge_kind column index in edges.tsv
_IC_COL = 4  # interaction_class column index in edges.tsv
_EVIDENCE_TIER_COL = 12  # evidence_tier column index in edges.tsv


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
    setup_logging("INFO", log_file=run_dir / "build_relation_embeddings.log")
    set_seed(int(cfg.get("seed", 0)))

    feat_cfg = cfg["features"]
    rel_cfg = feat_cfg["relation_encoder"]
    out_dir = REPO_ROOT / feat_cfg["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    edges_path = graph_dir / "edges.tsv"

    primary_counts: Counter = Counter()
    raw_counts: Counter = Counter()
    mechanism_tier_pairs: set = set()
    rows: List[tuple] = []
    LOG.info("assigning relations to edges from %s", edges_path)
    with open(edges_path, "r", encoding="utf-8") as fin:
        next(fin)  # header
        for line in fin:
            parts = line.rstrip("\n").split("\t")
            if len(parts) <= _IC_COL:
                continue
            edge_kind = parts[_KIND_COL]
            ic = parts[_IC_COL]
            tier = parts[_EVIDENCE_TIER_COL] if len(parts) > _EVIDENCE_TIER_COL else ""
            rows.append((parts[0], parts[1], edge_kind, ic, tier))
            if edge_kind == "rna_rna":
                mechanism_tier_pairs.add((primary_relation(ic), tier or "unspecified"))
                for raw in ic.split(";"):
                    raw = raw.strip()
                    if raw:
                        raw_counts[(classify_token(raw), raw)] += 1

    kg_relation_types = build_composed_relation_types(mechanism_tier_pairs)
    LOG.info(
        "composed %d relations from %d observed (mechanism, evidence_tier) pairs "
        "+ %d disease relations",
        len(kg_relation_types), len(mechanism_tier_pairs),
        len(kg_relation_types) - len(mechanism_tier_pairs),
    )

    with open(out_dir / "edges_relation.tsv", "w", encoding="utf-8") as fout:
        fout.write("node_a\tnode_b\trelation_id\n")
        for node_a, node_b, edge_kind, ic, tier in rows:
            rel = relation_for_edge(edge_kind, ic, tier)
            primary_counts[rel] += 1
            fout.write(f"{node_a}\t{node_b}\t{rel}\n")

    # Embed canonical relation descriptions (RNA-RNA mechanism x tier + disease).
    descriptions = [r.description for r in kg_relation_types]
    encoder = TextEncoder(
        model_name=str(rel_cfg.get("model")),
        max_tokens=int(rel_cfg.get("max_tokens", 64)),
        device=str(rel_cfg.get("device", "auto")),
        cache_dir=out_dir / "relation_text_cache",
    )
    embeddings = encoder.encode(descriptions, ids=[r.canonical_id for r in kg_relation_types])
    np.save(out_dir / "relation_embeddings.npy", embeddings)

    mechanism_of: Dict[str, str] = {}
    for mech_id, tier in mechanism_tier_pairs:
        mechanism_of[f"{mech_id}__{tier}"] = mech_id

    vocab = []
    for idx, rel in enumerate(kg_relation_types):
        mech_id = mechanism_of.get(rel.canonical_id)
        raws = {
            raw: cnt for (canon, raw), cnt in raw_counts.items()
            if canon == mech_id
        } if mech_id is not None else {}
        vocab.append({
            "index": idx,
            "canonical_id": rel.canonical_id,
            "label": rel.label,
            "description": rel.description,
            "num_edges_primary": int(primary_counts.get(rel.canonical_id, 0)),
            "raw_tokens": dict(sorted(raws.items(), key=lambda kv: -kv[1])),
        })
    with open(out_dir / "relation_vocab.json", "w", encoding="utf-8") as f:
        json.dump({
            "schema_version": RELATION_SCHEMA_VERSION,
            "embedding_dim": int(embeddings.shape[1]),
            "encoder_model": rel_cfg.get("model"),
            "encoder_used": not encoder._load_failed,  # noqa: SLF001
            "relations": vocab,
        }, f, indent=2)

    print("\n==== Relation embeddings ====")
    print(f"schema: {RELATION_SCHEMA_VERSION}  relations: {len(kg_relation_types)}  "
          f"dim: {embeddings.shape[1]}  encoder_used: {not encoder._load_failed}")  # noqa: SLF001
    for v in sorted(vocab, key=lambda x: -x["num_edges_primary"]):
        print(f"  {v['canonical_id']:>45}: {v['num_edges_primary']:>7,} edges  "
              f"({v['label']})")
    print(f"saved -> {out_dir / 'relation_embeddings.npy'}")


if __name__ == "__main__":
    main()
