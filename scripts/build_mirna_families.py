"""Build the miRNA seed-family map used by the ``family_disjoint`` split.

Reads the processed RNA-RNA graph's miRNA nodes, resolves each to a mature (or
precursor-fallback) sequence via the local miRBase FASTA files, clusters them
by seed-region (nt 2-8) identity/near-identity (see
``src.graph.mirna_families`` for the exact rule and why a miRBase family file
was not used -- ``miFam.dat`` is not present in this repo's downloaded
miRBase snapshot), and writes the mapping plus summary statistics to
``results/runs/<run_name>/mirna_families.json``.

Usage:
    python scripts/build_mirna_families.py
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.graph.mirna_families import build_mirna_families  # noqa: E402
from src.utils import get_logger, load_config, set_seed, setup_logging  # noqa: E402

LOG = get_logger(__name__)


def _read_mirna_nodes(nodes_path: Path) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    with open(nodes_path, "r", encoding="utf-8") as f:
        header = next(f).rstrip("\n").split("\t")
        idx = {name: i for i, name in enumerate(header)}
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if parts[idx["rna_type"]] == "miRNA":
                out.append((parts[idx["node_id"]], parts[idx["name"]]))
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    parser.add_argument("--mismatch-tolerance", type=int, default=1,
                        help="max seed-region (nt2-8) mismatches still merged into one family")
    parser.add_argument("--out", default=None,
                        help="output json path (default: results/runs/<run_name>/mirna_families.json)")
    args = parser.parse_args()

    cfg = load_config(args.config)
    setup_logging("INFO")
    set_seed(int(cfg.get("seed", 0)))

    graph_dir = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    mirna_nodes = _read_mirna_nodes(graph_dir / "nodes.tsv")
    LOG.info("loaded %d miRNA nodes", len(mirna_nodes))

    seq_cfg = cfg["features"]["sequences"]
    mirbase_files = [REPO_ROOT / p for p in seq_cfg.get("mirbase_files", [])]
    mature_fasta = next((p for p in mirbase_files if "mature" in p.name.lower()), None)
    hairpin_fasta = next((p for p in mirbase_files if "hairpin" in p.name.lower()), None)
    if mature_fasta is None or hairpin_fasta is None:
        raise SystemExit(
            f"expected mature.fa and hairpin.fa in features.sequences.mirbase_files "
            f"(got {mirbase_files})"
        )

    result = build_mirna_families(
        mirna_nodes,
        str(mature_fasta),
        str(hairpin_fasta),
        mismatch_tolerance=args.mismatch_tolerance,
        species_prefix=str(seq_cfg.get("species_prefix", "hsa")),
    )

    family_sizes = Counter(result.node_family.values())
    size_hist = Counter(family_sizes.values())
    n_multi_member = sum(1 for s in family_sizes.values() if s > 1)
    n_nodes_in_multi = sum(s for s in family_sizes.values() if s > 1)

    run_name = cfg.get("run_name", "rna_rna_kg")
    out_path = Path(args.out) if args.out else REPO_ROOT / "results" / "runs" / run_name / "mirna_families.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "method": result.method,
        "miFam_dat_available": False,
        "note": (
            "miRBase family file (miFam.dat) is not present under data/raw/mirbase/ "
            "(only mature.fa/hairpin.fa); using the seed-region fallback documented "
            "in src/graph/mirna_families.py."
        ),
        "n_mirna_nodes": len(mirna_nodes),
        "n_mature": result.n_mature,
        "n_precursor": result.n_precursor,
        "n_unresolved": result.n_unresolved,
        "n_families": result.n_families,
        "n_families_multi_member": n_multi_member,
        "n_nodes_in_multi_member_families": n_nodes_in_multi,
        "family_size_histogram": {str(k): v for k, v in sorted(size_hist.items())},
        "seq_source": result.seq_source,
        "node_family": result.node_family,
    }
    out_path.write_text(json.dumps(payload, indent=2), "utf-8")

    print("\n==== miRNA family mapping ====")
    print(f"miRNA nodes: {len(mirna_nodes)}  resolved (mature/precursor/unresolved): "
          f"{result.n_mature}/{result.n_precursor}/{result.n_unresolved}")
    print(f"families: {result.n_families} total, {n_multi_member} with >1 member "
          f"({n_nodes_in_multi} nodes)")
    print(f"saved -> {out_path}")


if __name__ == "__main__":
    main()
