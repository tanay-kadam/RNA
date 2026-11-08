"""Prepare pinned native walk encodings without claiming model training results."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import itertools
import json
from pathlib import Path
import sys

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / ".leaderboard_deps"), str(ROOT / ".meeting_deps")]
from scripts.run_meeting_benchmark import digest, write_json
from src.models.leaderboard_variants import native_walk_tokens, resolve_adapter
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def prepare(task: tuple[dict, str, str, str, int]) -> dict:
    """Bind the native sampler to one immutable training-positive protocol."""
    cfg, name, target, split, seed = task
    set_seed(seed)
    spec = resolve_adapter(name, cfg["adapters"])
    protocol = ROOT / cfg["previous_suite"] / "protocols" / f"{target}_{split}_seed{seed}"
    metadata = json.loads((protocol / "protocol.json").read_text())
    assert digest(protocol / "candidates.npz") == metadata["candidates_sha256"]
    with np.load(protocol / "candidates.npz") as saved:
        graph = saved["train_positive"]
        n = len(saved["types"])
        assert not np.isin(graph, np.concatenate([saved["val_nodes"], saved["test_nodes"]])).any()
    edges = np.concatenate([graph.T, graph[:, ::-1].T], axis=1)
    tokens = native_walk_tokens(ROOT, spec, n, edges)
    return {"variant": name, "target": target, "split": split, "seed": seed,
            "protocol_sha256": metadata["candidates_sha256"], "cache_fingerprint": tokens["fingerprint"], "status": "completed"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    out = ROOT / "results/runs" / cfg["run_name"] / "walk_preparation"
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "preparation.log")
    names = [name for name in cfg["adapters"] if resolve_adapter(name, cfg["adapters"])["kind"] == "author_surel"]
    tasks = [(cfg, *task) for task in itertools.product(names, cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"])]
    records = []
    with ProcessPoolExecutor(max_workers=cfg["walk_preparation_workers"]) as pool:
        for record in pool.map(prepare, tasks):
            records.append(record)
            LOG.info("completed %s/%s/%s/seed%d", record["variant"], record["target"], record["split"], record["seed"])
            write_json(out / "summary.json", {"status": "running", "records": records})
    write_json(out / "summary.json", {"status": "completed", "records": records})
    (out / "links_report.txt").write_text("Native SUREL/SUREL+ random-walk caches; training-positive protocols only.\n")


if __name__ == "__main__":
    main()
