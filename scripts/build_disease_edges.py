"""Build processed RNA-disease datasets from raw HMDD + LncRNADisease sources.

Reads the raw association tables and the Disease Ontology, grounds disease names
to DOIDs, canonicalizes RNA ids, and writes the processed layout consumed by the
graph builder (``rna_ids.tsv`` / ``disease_ids.tsv`` / ``edges.npy`` /
``manifest.json``) under ``data/processed/<name>/``.

This regenerates the disease datasets reproducibly; nothing here touches the
network.  Run ``scripts/download_data.py --only hmdd`` etc. first if the raw
files are missing.

Usage:
    python scripts/build_disease_edges.py
    python scripts/build_disease_edges.py --config configs/rna_interaction.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.datasets import (  # noqa: E402
    DiseaseOntology,
    build_processed_dataset,
    iter_hmdd_associations,
    iter_lncrna_disease_associations,
    load_disease_ontology,
)
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)

# Default dataset specs (used when the config omits a `disease.datasets` block).
_DEFAULT_DATASETS = [
    {"name": "hmdd", "parser": "hmdd", "raw": "data/raw/hmdd/alldata_v4.txt"},
    {
        "name": "lncrna_disease",
        "parser": "lncrna_disease",
        "raw": "data/raw/lncrna_disease/all_ncrna_disease_information.tsv",
        "category": "LncRNA",
    },
    {
        "name": "lncrna_disease_circrna",
        "parser": "lncrna_disease",
        "raw": "data/raw/lncrna_disease/all_ncrna_disease_information.tsv",
        "category": "CircRNA",
    },
]


def _load_ontology(cfg: dict) -> Optional[DiseaseOntology]:
    dis_cfg = cfg.get("disease", {}) or {}
    obo_rel = dis_cfg.get("disease_ontology", "data/raw/disease_ontology/HumanDO.obo")
    obo_path = REPO_ROOT / obo_rel
    if not obo_path.exists():
        LOG.warning(
            "Disease Ontology not found at %s; disease names stay free-text.", obo_path
        )
        return None
    return load_disease_ontology(obo_path)


def _iter_for(spec: dict):
    raw = REPO_ROOT / spec["raw"]
    if not raw.exists():
        LOG.error("raw source missing: %s (skipping %s)", raw, spec["name"])
        return None
    if spec["parser"] == "hmdd":
        return iter_hmdd_associations(raw)
    if spec["parser"] == "lncrna_disease":
        return iter_lncrna_disease_associations(
            raw,
            category=spec.get("category", "LncRNA"),
            species=spec.get("species", "Homo sapiens"),
        )
    LOG.error("unknown parser %r for %s", spec["parser"], spec["name"])
    return None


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
    setup_logging("INFO", log_file=run_dir / "build_disease_edges.log")
    set_seed(int(cfg.get("seed", 0)))

    processed_root = REPO_ROOT / cfg["paths"]["processed_dir"]
    datasets = (cfg.get("disease", {}) or {}).get("datasets") or _DEFAULT_DATASETS
    ontology = _load_ontology(cfg)

    manifests = {}
    for spec in datasets:
        assocs = _iter_for(spec)
        if assocs is None:
            continue
        out_dir = processed_root / spec["name"]
        manifest = build_processed_dataset(
            assocs, out_dir=out_dir, name=spec["name"], ontology=ontology
        )
        manifests[spec["name"]] = manifest

    summary = {
        "run_name": run_name,
        "disease_ontology_loaded": ontology is not None,
        "num_ontology_terms": len(ontology) if ontology else 0,
        "datasets": manifests,
    }
    (run_dir / "disease_datasets_summary.json").write_text(
        json.dumps(summary, indent=2), "utf-8"
    )

    print("\n==== Processed RNA-disease datasets ====")
    for name, man in manifests.items():
        grounded = "DO-grounded" if man["grounded_to_do"] else "free-text only"
        print(
            f"  {name:>24}: {man['num_rnas']:>6} RNAs  {man['num_diseases']:>5} "
            f"diseases  {man['num_edges']:>7} edges  ({grounded})"
        )
    if not manifests:
        print("  (no datasets built -- check raw files under data/raw/)")
    print(f"summary -> {run_dir / 'disease_datasets_summary.json'}")


if __name__ == "__main__":
    main()
