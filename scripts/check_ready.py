"""Verify the repo is ready to train on SSH (does not train).

Checks CUDA, raw/processed data, featurized integrated bundle, and that
``train_kg.Bundle`` can load. Exits 0 if ready, 1 otherwise.

Usage:
    python scripts/check_ready.py
    python scripts/check_ready.py --config configs/rna_interaction.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils import load_config  # noqa: E402


def _ok(msg: str) -> None:
    print(f"[OK]  {msg}")


def _fail(msg: str, errors: list[str]) -> None:
    print(f"[FAIL] {msg}")
    errors.append(msg)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml")
    )
    args = parser.parse_args()
    cfg = load_config(args.config)
    errors: list[str] = []

    try:
        import torch
        cuda = torch.cuda.is_available()
        _ok(f"torch {torch.__version__} cuda={cuda}"
            + (f" device={torch.cuda.get_device_name(0)}" if cuda else ""))
        if not cuda:
            _fail("CUDA not available (install GPU torch from requirements.txt)", errors)
        elif "+cpu" in torch.__version__:
            _fail("CPU-only torch wheel installed; need CUDA build", errors)
    except Exception as exc:  # noqa: BLE001
        _fail(f"torch import failed: {exc}", errors)

    raw = REPO_ROOT / cfg["paths"]["raw_dir"]
    for rel in ("npinter", "rfam/family.txt"):
        p = raw / rel
        if p.exists():
            _ok(f"raw {rel}")
        else:
            _fail(f"missing raw {p}", errors)

    graph = REPO_ROOT / cfg["paths"]["processed_dir"] / "rna_interactions"
    for name in ("nodes.tsv", "edges.tsv"):
        p = graph / name
        if p.exists() and p.stat().st_size > 0:
            _ok(f"graph {name} ({p.stat().st_size:,} bytes)")
        else:
            _fail(f"missing processed graph {p}", errors)

    feat = REPO_ROOT / cfg["features"]["out_dir"]
    cov_path = feat / "feature_coverage.json"
    if cov_path.exists():
        cov = json.loads(cov_path.read_text("utf-8"))
        _ok(
            f"feature_coverage: {cov.get('coverage_fraction', 0)*100:.1f}% real, "
            f"rna_fm_used={cov.get('rna_fm_used')}"
        )
        if not cov.get("rna_fm_used", False):
            _fail("rna_fm_used is false — do not train until RNA-FM loads", errors)
    else:
        _fail(f"missing {cov_path} (run extract_node_features.py)", errors)

    integ = feat / "integrated"
    required = [
        "nodes.tsv", "edges.tsv", "rna_features.npy",
        "relation_embeddings.npy", "manifest.json",
    ]
    missing = [n for n in required if not (integ / n).exists()]
    if missing:
        _fail(f"integrated bundle incomplete at {integ}: {missing}", errors)
    else:
        _ok(f"integrated bundle at {integ}")
        try:
            from scripts.train_kg import Bundle
            bundle = Bundle(integ)
            _ok(
                f"Bundle load: {bundle.n} nodes, {len(bundle.edges)} edges, "
                f"rna_dim={bundle.rna_features.shape[1]}, "
                f"disease={bundle.has_disease}"
            )
        except SystemExit as exc:
            _fail(str(exc), errors)
        except Exception as exc:  # noqa: BLE001
            _fail(f"Bundle load failed: {exc}", errors)

    # Helpful (non-fatal) sequence source hints for SSH staging.
    for label, path in (
        ("mirbase mature.fa", raw / "mirbase" / "mature.fa"),
        ("circbase fasta", raw / "circbase" / "human_hg19_circRNAs_putative_spliced_sequence.fa"),
        ("noncode fasta", raw / "noncode" / "NONCODEv6_human.fa"),
    ):
        if path.exists():
            _ok(f"optional sequence source: {label}")
        else:
            print(f"[WARN] optional missing: {path} (Ensembl may still cover many nodes)")

    print()
    if errors:
        print(f"NOT READY ({len(errors)} issue(s)). Fix above, then re-run this check.")
        print("Typical SSH prep:")
        print("  pip install -r requirements.txt && pip install -e .")
        print("  python scripts/download_data.py")
        print("  python scripts/download_data.py --only mirbase")
        print("  python scripts/build_graph.py")
        print("  python scripts/extract_node_features.py")
        print("  python scripts/build_relation_embeddings.py")
        print("  python scripts/featurize_graph.py")
        print("  python scripts/check_ready.py")
        sys.exit(1)
    print("READY to train on this machine / sync artifacts to SSH.")
    print("Start with: python scripts/train_kg.py")
    print("Or:         sbatch slurm/train_array.slurm")


if __name__ == "__main__":
    main()
