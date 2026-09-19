"""Embed link-type (relation) descriptions and assign a relation to each edge.

Reads data/processed/rna_interactions/edges.tsv, maps each edge's
interaction_class to a canonical relation, embeds each relation's curated
description with the text encoder, and writes:

  <out_dir>/relation_vocab.json       canonical relations + index + counts + meaning
  <out_dir>/relation_embeddings.npy   (R, H) aligned to relation_vocab order
  <out_dir>/edges_relation.tsv        node_a, node_b, relation_id

Usage:
    python scripts/build_relation_embeddings.py
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.graph.relations import (  # noqa: E402
    KG_RELATION_TYPES,
    classify_token,
    relation_for_edge,
)
from src.models import TextEncoder  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)

_KIND_COL = 2  # edge_kind column index in edges.tsv
_IC_COL = 4  # interaction_class column index in edges.tsv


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
    LOG.info("assigning relations to edges from %s", edges_path)
    with open(edges_path, "r", encoding="utf-8") as fin, open(
        out_dir / "edges_relation.tsv", "w", encoding="utf-8"
    ) as fout:
        next(fin)  # header
        fout.write("node_a\tnode_b\trelation_id\n")
        for line in fin:
            parts = line.rstrip("\n").split("\t")
            if len(parts) <= _IC_COL:
                continue
            edge_kind = parts[_KIND_COL]
            ic = parts[_IC_COL]
            rel = relation_for_edge(edge_kind, ic)
            primary_counts[rel] += 1
            if edge_kind == "rna_rna":
                for raw in ic.split(";"):
                    raw = raw.strip()
                    if raw:
                        raw_counts[(classify_token(raw), raw)] += 1
            fout.write(f"{parts[0]}\t{parts[1]}\t{rel}\n")

    # Embed canonical relation descriptions (RNA-RNA + disease relations).
    descriptions = [r.description for r in KG_RELATION_TYPES]
    encoder = TextEncoder(
        model_name=str(rel_cfg.get("model")),
        max_tokens=int(rel_cfg.get("max_tokens", 64)),
        device=str(rel_cfg.get("device", "auto")),
        cache_dir=out_dir / "relation_text_cache",
    )
    embeddings = encoder.encode(descriptions, ids=[r.canonical_id for r in KG_RELATION_TYPES])
    np.save(out_dir / "relation_embeddings.npy", embeddings)

    vocab = []
    for idx, rel in enumerate(KG_RELATION_TYPES):
        raws = {
            raw: cnt for (canon, raw), cnt in raw_counts.items()
            if canon == rel.canonical_id
        }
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
            "embedding_dim": int(embeddings.shape[1]),
            "encoder_model": rel_cfg.get("model"),
            "encoder_used": not encoder._load_failed,  # noqa: SLF001
            "relations": vocab,
        }, f, indent=2)

    print("\n==== Relation embeddings ====")
    print(f"relations: {len(KG_RELATION_TYPES)}  dim: {embeddings.shape[1]}  "
          f"encoder_used: {not encoder._load_failed}")  # noqa: SLF001
    for v in vocab:
        print(f"  {v['canonical_id']:>14}: {v['num_edges_primary']:>7,} edges  "
              f"({v['label']})")
    print(f"saved -> {out_dir / 'relation_embeddings.npy'}")


if __name__ == "__main__":
    main()
