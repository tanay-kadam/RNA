"""One entrypoint for the full ncRNA knowledge-graph pipeline.

Primary path is RNA-RNA. Stages run in order as subprocesses:

    download -> [build_disease_edges] -> build_graph -> extract_node_features
    -> [extract_disease_features] -> build_relation_embeddings -> featurize_graph
    -> report_links -> train_kg

Bracketed disease stages are skipped when ``graph.include_disease`` is false
(the default). Use ``--from``/``--to`` or ``--only`` to run a subset, and
``--skip-download`` when raw data is already present. On HPC, featurize with
``slurm/pipeline.slurm`` then train with ``slurm/train_array.slurm``.

Usage:
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py --skip-download --to featurize_graph
    python scripts/run_pipeline.py --only train_kg -- --model hgt --split cold_rna
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils import get_logger, load_config, setup_logging  # noqa: E402

LOG = get_logger(__name__)

# Ordered pipeline stages -> script filename.
STAGES = [
    "download_data",
    "build_disease_edges",
    "build_graph",
    "extract_node_features",
    "extract_disease_features",
    "build_relation_embeddings",
    "featurize_graph",
    "report_links",
    "train_kg",
]

DISEASE_STAGES = {"build_disease_edges", "extract_disease_features"}


def _run(stage: str, config: str, extra: list[str]) -> None:
    script = REPO_ROOT / "scripts" / f"{stage}.py"
    cmd = [sys.executable, str(script), "--config", config, *extra]
    LOG.info("=" * 72)
    LOG.info("STAGE %s: %s", stage, " ".join(cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        LOG.error("stage %s failed (exit %d); stopping pipeline", stage, result.returncode)
        sys.exit(result.returncode)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml"))
    parser.add_argument("--from", dest="from_stage", default=None, choices=STAGES)
    parser.add_argument("--to", dest="to_stage", default=None, choices=STAGES)
    parser.add_argument("--only", default=None, choices=STAGES)
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--skip-train", action="store_true")
    parser.add_argument(
        "extra", nargs=argparse.REMAINDER,
        help="args after '--' are forwarded to the (single) --only stage",
    )
    args = parser.parse_args()

    setup_logging("INFO")
    cfg = load_config(args.config)
    include_disease = bool(cfg.get("graph", {}).get("include_disease"))

    extra = [a for a in args.extra if a != "--"]

    if args.only:
        # Explicit single-stage request bypasses the auto-skip filters.
        planned = [args.only]
    else:
        start = STAGES.index(args.from_stage) if args.from_stage else 0
        end = STAGES.index(args.to_stage) + 1 if args.to_stage else len(STAGES)
        stages = STAGES[start:end]
        planned = []
        for stage in stages:
            if stage in DISEASE_STAGES and not include_disease:
                LOG.info("skip %s (graph.include_disease is false)", stage)
                continue
            if stage == "download_data" and args.skip_download:
                LOG.info("skip download_data (--skip-download)")
                continue
            if stage == "train_kg" and args.skip_train:
                LOG.info("skip train_kg (--skip-train)")
                continue
            planned.append(stage)

    LOG.info("pipeline stages: %s", planned)
    for stage in planned:
        # Only the single --only stage receives forwarded extra args.
        _run(stage, args.config, extra if (args.only and stage == args.only) else [])

    print("\n==== pipeline complete ====")
    print(f"stages run: {planned}")


if __name__ == "__main__":
    main()
