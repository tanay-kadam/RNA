"""Serialize frozen experiment batches behind an explicitly named predecessor."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--queue", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--batches", nargs="+", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / "results/runs" / cfg["run_name"]
    out = suite / "queues" / args.queue
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "queue.log")
    record = {"status": "waiting", "after": args.after, "batches": args.batches, "finished": []}
    write_json(out / "summary.json", record)
    predecessor = suite / "batches" / args.after / "summary.json"
    LOG.info("waiting for %s", predecessor)
    while not predecessor.exists():
        time.sleep(5)
    if json.loads(predecessor.read_text())["status"] != "completed":
        raise RuntimeError("predecessor failed; dependent queue was not launched")
    for batch in args.batches:
        record.update(status="running", active_batch=batch)
        write_json(out / "summary.json", record)
        frozen_config = suite / "batches" / batch / "config.yaml"
        configuration = str(frozen_config) if frozen_config.exists() else args.config
        command = [sys.executable, "-u", "scripts/execute_leaderboard_batch.py", "--config", configuration, "--batch", batch]
        LOG.info("starting %s", batch)
        result = subprocess.run(command, cwd=ROOT, check=False)
        record["finished"].append({"batch": batch, "exit_code": result.returncode})
        if result.returncode:
            record.update(status="failed")
            write_json(out / "summary.json", record)
            raise SystemExit(result.returncode)
    record.update(status="completed", active_batch=None)
    write_json(out / "summary.json", record)
    LOG.info("queue completed")


if __name__ == "__main__":
    main()
