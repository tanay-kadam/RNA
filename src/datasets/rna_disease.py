"""Shared types and builder for RNA-disease association datasets.

Association parsers (HMDD, LncRNADisease) yield :class:`RnaDiseaseAssociation`
records; :func:`build_processed_dataset` canonicalizes RNA and disease
identifiers, deduplicates edges, and writes the processed layout consumed by
``src.graph.build.add_disease_edges``::

    <out_dir>/rna_ids.tsv       idx, canonical_id, source, rna_type
    <out_dir>/disease_ids.tsv   idx, canonical_id, display_name
    <out_dir>/edges.npy         int64 (num_edges, 2) of (rna_idx, disease_idx)
    <out_dir>/manifest.json     counts + degree summary
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

import numpy as np

from ..preprocessing.id_normalization import (
    canonicalize_disease_id,
    canonicalize_rna_id,
)
from ..utils.logging_utils import get_logger
from .disease_ontology import DiseaseOntology

LOG = get_logger(__name__)


@dataclass
class RnaDiseaseAssociation:
    """One curated RNA-disease association (source-faithful, pre-canonical)."""

    rna_name: str
    rna_type: str
    disease_name: str
    source_db: str
    pmid: str = ""


def build_processed_dataset(
    associations: Iterable[RnaDiseaseAssociation],
    out_dir: Path | str,
    name: str,
    ontology: Optional[DiseaseOntology] = None,
) -> dict:
    """Canonicalize, deduplicate, and persist an RNA-disease dataset.

    Returns the manifest dict.  RNA and disease indexes follow first-appearance
    order so runs are deterministic; ``(rna_idx, disease_idx)`` pairs are unique.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rna_index: Dict[str, int] = {}
    rna_rows: List[Tuple[str, str, str]] = []  # canonical_id, source, rna_type
    dis_index: Dict[str, int] = {}
    dis_rows: List[Tuple[str, str]] = []  # canonical_id, display_name
    seen_edges: Set[Tuple[int, int]] = set()
    edges: List[Tuple[int, int]] = []
    skipped = 0

    for assoc in associations:
        source, cid = canonicalize_rna_id(assoc.rna_name)
        if not cid:
            skipped += 1
            continue
        rna_key = f"{source}:{cid}"
        dcanon, ddisplay = canonicalize_disease_id(assoc.disease_name, ontology)
        if not dcanon:
            skipped += 1
            continue

        if rna_key not in rna_index:
            rna_index[rna_key] = len(rna_rows)
            rna_rows.append((rna_key, source, assoc.rna_type))
        if dcanon not in dis_index:
            dis_index[dcanon] = len(dis_rows)
            dis_rows.append((dcanon, ddisplay))

        pair = (rna_index[rna_key], dis_index[dcanon])
        if pair in seen_edges:
            continue
        seen_edges.add(pair)
        edges.append(pair)

    with open(out_dir / "rna_ids.tsv", "w", encoding="utf-8") as fh:
        fh.write("idx\tcanonical_id\tsource\trna_type\n")
        for idx, (cid, src, rtype) in enumerate(rna_rows):
            fh.write(f"{idx}\t{cid}\t{src}\t{rtype}\n")

    with open(out_dir / "disease_ids.tsv", "w", encoding="utf-8") as fh:
        fh.write("idx\tcanonical_id\tdisplay_name\n")
        for idx, (cid, display) in enumerate(dis_rows):
            fh.write(f"{idx}\t{cid}\t{display}\n")

    edge_arr = (
        np.array(edges, dtype=np.int64)
        if edges
        else np.empty((0, 2), dtype=np.int64)
    )
    np.save(out_dir / "edges.npy", edge_arr)

    manifest = {
        "name": name,
        "num_rnas": len(rna_rows),
        "num_diseases": len(dis_rows),
        "num_edges": len(edges),
        "skipped_associations": skipped,
        "grounded_to_do": bool(ontology is not None),
        "summary": _degree_summary(edge_arr, len(rna_rows), len(dis_rows)),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), "utf-8")

    LOG.info(
        "%s: %d RNAs, %d diseases, %d edges (skipped %d)",
        name, len(rna_rows), len(dis_rows), len(edges), skipped,
    )
    return manifest


def _degree_summary(edges: np.ndarray, num_rnas: int, num_diseases: int) -> dict:
    if edges.size == 0:
        return {
            "num_rnas": num_rnas,
            "num_diseases": num_diseases,
            "num_edges": 0,
            "mean_rna_degree": 0.0,
            "mean_disease_degree": 0.0,
            "max_rna_degree": 0,
            "max_disease_degree": 0,
        }
    rna_deg = np.bincount(edges[:, 0], minlength=num_rnas)
    dis_deg = np.bincount(edges[:, 1], minlength=num_diseases)
    return {
        "num_rnas": num_rnas,
        "num_diseases": num_diseases,
        "num_edges": int(edges.shape[0]),
        "mean_rna_degree": float(rna_deg.mean()) if num_rnas else 0.0,
        "mean_disease_degree": float(dis_deg.mean()) if num_diseases else 0.0,
        "max_rna_degree": int(rna_deg.max()) if num_rnas else 0,
        "max_disease_degree": int(dis_deg.max()) if num_diseases else 0,
    }
