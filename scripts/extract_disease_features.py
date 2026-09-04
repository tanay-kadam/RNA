"""Extract disease-node text embeddings for the knowledge graph.

Reads the disease nodes from ``data/processed/rna_interactions/nodes.tsv``,
builds a short text per disease (name + Disease Ontology definition when the node
is DO-grounded), embeds it with a biomedical text encoder (PubMedBERT), and
writes:

  <out_dir>/disease_features.npy      (D, H) aligned to disease_index.tsv
  <out_dir>/disease_index.tsv         idx, node_id, doid, has_definition
  <out_dir>/disease_feature_coverage.json

This is a no-op (writes empty artifacts) when the graph has no disease nodes,
so it is safe to run on an RNA-only KG.

Usage:
    python scripts/extract_disease_features.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.datasets import DiseaseOntology, load_disease_ontology  # noqa: E402
from src.models import TextEncoder  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _doid_from_node_id(node_id: str) -> str:
    """Recover the DOID from a disease node key like ``disease::doid:DOID:5082``."""
    prefix = "disease::doid:"
    if node_id.startswith(prefix):
        return node_id[len(prefix):]
    return ""


def _read_disease_nodes(path: Path) -> List[dict]:
    nodes: List[dict] = []
    with open(path, "r", encoding="utf-8") as handle:
        next(handle)  # header
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 4 or parts[2] != "disease":
                continue
            nodes.append(
                {"node_id": parts[0], "name": parts[1], "doid": _doid_from_node_id(parts[0])}
            )
    return nodes


def _disease_text(name: str, doid: str, ontology: Optional[DiseaseOntology]) -> tuple[str, bool]:
    definition = ""
    if doid and ontology is not None:
        term = ontology.get(doid)
        if term is not None and term.definition:
            definition = term.definition
    if definition:
        return f"Disease: {name}. Definition: {definition}", True
    return f"Disease: {name}.", False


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
    setup_logging("INFO", log_file=run_dir / "extract_disease_features.log")
    set_seed(int(cfg.get("seed", 0)))

    feat_cfg = cfg["features"]
    out_dir = REPO_ROOT / feat_cfg["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    nodes = _read_disease_nodes(graph_dir / "nodes.tsv")
    LOG.info("loaded %d disease nodes", len(nodes))

    dis_cfg = cfg.get("disease", {}) or {}
    enc_cfg = dis_cfg.get("encoder") or feat_cfg.get("relation_encoder", {})
    embed_dim = int(enc_cfg.get("embed_dim", 768))

    if not nodes:
        np.save(out_dir / "disease_features.npy", np.empty((0, embed_dim), dtype=np.float32))
        with open(out_dir / "disease_index.tsv", "w", encoding="utf-8") as f:
            f.write("idx\tnode_id\tdoid\thas_definition\n")
        (out_dir / "disease_feature_coverage.json").write_text(
            json.dumps({"num_disease_nodes": 0, "embedding_dim": embed_dim}, indent=2),
            "utf-8",
        )
        print("\n==== Disease features ====\nno disease nodes in graph; wrote empty artifacts.")
        return

    ontology = None
    obo = REPO_ROOT / dis_cfg.get("disease_ontology", "data/raw/disease_ontology/HumanDO.obo")
    if obo.exists():
        ontology = load_disease_ontology(obo)
    else:
        LOG.warning("Disease Ontology missing at %s; disease text = names only.", obo)

    texts: List[str] = []
    has_def: List[bool] = []
    for node in nodes:
        text, ok = _disease_text(node["name"], node["doid"], ontology)
        texts.append(text)
        has_def.append(ok)

    encoder = TextEncoder(
        model_name=str(enc_cfg.get("model", "microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract")),
        max_tokens=int(enc_cfg.get("max_tokens", 128)),
        device=str(enc_cfg.get("device", "auto")),
        cache_dir=out_dir / "disease_text_cache",
    )
    features = encoder.encode(texts, ids=[n["node_id"] for n in nodes])
    np.save(out_dir / "disease_features.npy", features)

    with open(out_dir / "disease_index.tsv", "w", encoding="utf-8") as f:
        f.write("idx\tnode_id\tdoid\thas_definition\n")
        for i, node in enumerate(nodes):
            f.write(f"{i}\t{node['node_id']}\t{node['doid']}\t{int(has_def[i])}\n")

    with_def = int(sum(has_def))
    coverage = {
        "num_disease_nodes": len(nodes),
        "embedding_dim": int(features.shape[1]),
        "with_definition": with_def,
        "definition_coverage": round(with_def / max(len(nodes), 1), 4),
        "encoder_model": enc_cfg.get("model"),
        "encoder_used": not encoder._load_failed,  # noqa: SLF001
    }
    (out_dir / "disease_feature_coverage.json").write_text(
        json.dumps(coverage, indent=2), "utf-8"
    )

    print("\n==== Disease features ====")
    print(f"disease nodes: {len(nodes)}  dim: {features.shape[1]}")
    print(f"with DO definition: {with_def} ({coverage['definition_coverage']*100:.1f}%)")
    print(f"encoder used: {coverage['encoder_used']}")
    print(f"saved -> {out_dir / 'disease_features.npy'}")


if __name__ == "__main__":
    main()
