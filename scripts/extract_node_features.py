"""Extract RNA-FM node embeddings for the RNA-RNA knowledge graph.

Reads data/processed/rna_interactions/nodes.tsv, resolves a sequence for each
node (miRBase local, then RNAcentral), runs RNA-FM, and writes:

  <out_dir>/node_features.npy      (N, 640) aligned to node_index.tsv
  <out_dir>/node_index.tsv         idx, node_id, rna_type, has_sequence, seq_len
  <out_dir>/feature_coverage.json  real vs fallback counts, by RNA type

Usage:
    python scripts/extract_node_features.py
    python scripts/extract_node_features.py --config configs/rna_interaction.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import List, Optional

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.models import RNAFMEncoder  # noqa: E402
from src.preprocessing import (  # noqa: E402
    EnsemblResolver,
    SequenceFetcher,
    build_rnacentral_fasta_index,
    load_circbase,
    load_mirbase,
    load_noncode,
    load_rnacentral_xrefs,
    looks_like_ensg,
    looks_like_symbol,
)
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _read_nodes(path: Path) -> List[dict]:
    """Read RNA nodes only (disease nodes are featurized separately)."""
    nodes: List[dict] = []
    with open(path, "r", encoding="utf-8") as handle:
        next(handle)  # header
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 4:
                continue
            if parts[2] != "rna":  # node_kind column
                continue
            nodes.append({"node_id": parts[0], "name": parts[1], "rna_type": parts[3]})
    return nodes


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
    setup_logging("INFO", log_file=run_dir / "extract_node_features.log")
    set_seed(int(cfg.get("seed", 0)))

    feat_cfg = cfg["features"]
    seq_cfg = feat_cfg["sequences"]
    fm_cfg = feat_cfg["rna_fm"]

    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    nodes = _read_nodes(graph_dir / "nodes.tsv")
    LOG.info("loaded %d nodes", len(nodes))

    mirbase = None
    if seq_cfg.get("use_mirbase"):
        paths = [REPO_ROOT / p for p in seq_cfg.get("mirbase_files", [])]
        mirbase = load_mirbase(*paths, species_prefix=seq_cfg.get("species_prefix", ""))

    noncode = None
    if seq_cfg.get("use_noncode"):
        fasta = REPO_ROOT / seq_cfg.get("noncode_fasta", "")
        if fasta.exists():
            mapping = seq_cfg.get("noncode_mapping", "")
            mapping_path = REPO_ROOT / mapping if mapping else None
            noncode = load_noncode(
                fasta,
                mapping_path,
                xref_paths=[REPO_ROOT / p for p in seq_cfg.get("rnacentral_xrefs", [])],
            )
        else:
            LOG.warning("NONCODE FASTA missing (%s); skipping. See download_data.py.", fasta)

    circbase = None
    if seq_cfg.get("use_circbase"):
        fasta = REPO_ROOT / seq_cfg.get("circbase_fasta", "")
        if fasta.exists():
            circbase = load_circbase(fasta)
        else:
            LOG.warning("circBase FASTA missing (%s); skipping. See download_data.py.", fasta)

    fetcher = SequenceFetcher(
        cache_dir=REPO_ROOT / feat_cfg["seq_cache_dir"],
        mirbase=mirbase,
        noncode=noncode,
        circbase=circbase,
        use_rnacentral=bool(seq_cfg.get("use_rnacentral", True)),
    )

    limit = int(seq_cfg.get("limit", 0))
    ids: List[str] = []
    names: List[str] = []
    seqs: List[Optional[str]] = []
    source: List[str] = []
    unresolved: List[int] = []
    for i, node in enumerate(nodes):
        ids.append(node["node_id"])
        names.append(node["name"])
        if limit and i >= limit:
            seqs.append(None)
            source.append("")
            continue
        seq, src = fetcher.fetch_with_source(node["node_id"], node["name"])
        seqs.append(seq)
        source.append(src if seq else "")
        # Only queue for Ensembl if not already attempted (cached negative marker).
        if not seq and not fetcher.cache.has(f"enstried::{node['node_id']}::{node['name']}"):
            unresolved.append(i)
        if (i + 1) % 2000 == 0:
            LOG.info("local sequence lookup %d/%d", i + 1, len(nodes))

    # Batch-resolve the rest against Ensembl (ENSG ids + gene symbols).
    if seq_cfg.get("use_ensembl", True) and unresolved:
        LOG.info("Ensembl batch resolving %d nodes", len(unresolved))
        items = [
            (
                str(i),
                nodes[i]["node_id"] if looks_like_ensg(nodes[i]["node_id"]) else "",
                nodes[i]["name"] if looks_like_symbol(nodes[i]["name"]) else "",
            )
            for i in unresolved
        ]
        resolved = EnsemblResolver().resolve(items)
        n_new = 0
        for i in unresolved:
            seq = resolved.get(str(i))
            key = f"{nodes[i]['node_id']}::{nodes[i]['name']}"
            if seq:
                seqs[i] = seq
                source[i] = "ensembl"
                fetcher.cache.put(f"seq::{key}", seq)
                fetcher.cache.put(f"src::{key}", "ensembl")
                n_new += 1
            # Mark as attempted so future runs skip the network lookup.
            fetcher.cache.put(f"enstried::{key}", "1")
        LOG.info("Ensembl resolved %d/%d unresolved nodes", n_new, len(unresolved))

    # Fill remaining gaps via RNAcentral database_mappings (miRBase + NONCODE xrefs).
    still_missing = [i for i, s in enumerate(seqs) if not s]
    xref_files = [
        REPO_ROOT / p for p in seq_cfg.get("rnacentral_xrefs", [
            "data/raw/rnacentral/mirbase.tsv",
            "data/raw/rnacentral/noncode.tsv",
        ])
    ]
    if seq_cfg.get("use_rnacentral_xrefs", True) and still_missing and any(p.exists() for p in xref_files):
        LOG.info("RNAcentral xref resolving %d missing nodes", len(still_missing))
        xref_map = load_rnacentral_xrefs(*[p for p in xref_files if p.exists()])
        needed: list[str] = []
        for i in still_missing:
            needed.append(nodes[i]["node_id"])
            needed.append(nodes[i]["name"])
        rna_idx = build_rnacentral_fasta_index(
            xref_map, needed,
            timeout=int(seq_cfg.get("rnacentral_timeout", 30)),
            workers=int(seq_cfg.get("rnacentral_workers", 16)),
        )
        n_new = 0
        for i in still_missing:
            hit = rna_idx.lookup(nodes[i]["node_id"]) or rna_idx.lookup(nodes[i]["name"])
            if not hit:
                continue
            seqs[i] = hit
            source[i] = "rnacentral"
            key = f"{nodes[i]['node_id']}::{nodes[i]['name']}"
            fetcher.cache.put(f"seq::{key}", hit)
            fetcher.cache.put(f"src::{key}", "rnacentral")
            n_new += 1
        LOG.info("RNAcentral xref filled %d/%d missing nodes", n_new, len(still_missing))
    elif still_missing:
        LOG.warning(
            "%d nodes still lack sequences; place RNAcentral xref TSVs under "
            "data/raw/rnacentral/ (mirbase.tsv, noncode.tsv) or local miRBase/NONCODE FASTAs",
            len(still_missing),
        )

    encoder = RNAFMEncoder(
        layer=int(fm_cfg.get("layer", 12)),
        max_len=int(fm_cfg.get("max_len", 1024)),
        batch_size=int(fm_cfg.get("batch_size", 8)),
        device=str(fm_cfg.get("device", "auto")),
        cache_dir=REPO_ROOT / feat_cfg["out_dir"] / "rna_fm_cache",
        checkpoint=(
            REPO_ROOT / fm_cfg["checkpoint"]
            if fm_cfg.get("checkpoint") else None
        ),
    )
    features = encoder.encode(ids, seqs)

    out_dir = REPO_ROOT / feat_cfg["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(out_dir / "node_features.npy", features)

    by_type_real: Counter = Counter()
    by_type_total: Counter = Counter()
    by_source: Counter = Counter()
    truncated = 0
    max_len = int(fm_cfg.get("max_len", 1024))
    with open(out_dir / "node_index.tsv", "w", encoding="utf-8") as f:
        f.write("idx\tnode_id\trna_type\thas_sequence\tseq_len\tsource\n")
        for i, node in enumerate(nodes):
            seq = seqs[i]
            has = bool(seq)
            seq_len = len(seq) if seq else 0
            if seq and seq_len > max_len:
                truncated += 1
            by_type_total[node["rna_type"]] += 1
            by_source[source[i] or "fallback"] += 1
            if has:
                by_type_real[node["rna_type"]] += 1
            f.write(f"{i}\t{node['node_id']}\t{node['rna_type']}\t{int(has)}\t"
                    f"{seq_len}\t{source[i] or 'fallback'}\n")

    encoded_mask = getattr(encoder, "encoded_mask", None)
    n_encoded = int(encoded_mask.sum()) if encoded_mask is not None else 0
    encoded_by_type: Counter = Counter()
    if encoded_mask is not None:
        for i, node in enumerate(nodes):
            if encoded_mask[i]:
                encoded_by_type[node["rna_type"]] += 1

    real = int(sum(by_type_real.values()))
    coverage = {
        "num_nodes": len(nodes),
        "embedding_dim": int(features.shape[1]),
        "with_real_sequence": real,
        "with_fallback": len(nodes) - real,
        "coverage_fraction": round(real / max(len(nodes), 1), 4),
        # A resolved sequence does not imply a genuine RNA-FM forward pass;
        # report the encoded count separately so the two cannot diverge silently.
        "rna_fm_encoded": n_encoded,
        "rna_fm_encoded_fraction": round(n_encoded / max(len(nodes), 1), 4),
        "rna_fm_encoded_by_rna_type": dict(encoded_by_type),
        "truncated_over_max_len": truncated,
        "max_len": max_len,
        "by_source": dict(by_source),
        "by_rna_type": {
            t: {"total": by_type_total[t], "real": by_type_real.get(t, 0)}
            for t in sorted(by_type_total)
        },
        "rna_fm_used": not encoder._load_failed,  # noqa: SLF001
    }
    with open(out_dir / "feature_coverage.json", "w", encoding="utf-8") as f:
        json.dump(coverage, f, indent=2)

    print("\n==== Node features ====")
    print(f"nodes: {len(nodes)}  dim: {features.shape[1]}")
    print(f"real sequences: {real} ({coverage['coverage_fraction']*100:.1f}%)  "
          f"fallback: {len(nodes) - real}")
    print(f"RNA-FM encoded: {n_encoded} ({coverage['rna_fm_encoded_fraction']*100:.1f}%)")
    print(f"RNA-FM used: {coverage['rna_fm_used']}  truncated>{max_len}: {truncated}")
    print(f"saved -> {out_dir / 'node_features.npy'}")


if __name__ == "__main__":
    main()
