"""Schedule declared CPU-only author scorers independently of GPU training."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def execute(command: list[str], output: Path) -> dict:
    """Retain each command's completion status, timing and full console log."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / ".meeting_deps")
    env["OMP_NUM_THREADS"] = "4"
    env["MKL_NUM_THREADS"] = "4"
    started = time.time()
    with output.open("a") as handle:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT)
        LOG.info("CPU shard %s started PID %d", output.stem, process.pid)
        code = process.wait()
    return {"command": command, "log": str(output), "pid": process.pid, "exit_code": code,
            "status": "completed" if code == 0 else "failed", "elapsed_seconds": time.time() - started}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / "results/runs" / cfg["run_name"] / "batches/cpu_heuristics_04"
    suite.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=suite / "execute.log")
    config = suite / "config.yaml"
    config.write_text(yaml.safe_dump(cfg, sort_keys=False))
    jobs = [(target, split, seed) for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"])]
    records = []
    with ThreadPoolExecutor(max_workers=cfg["execution"].get("cpu_workers", 4)) as pool:
        futures = [pool.submit(execute, [sys.executable, "-u", "scripts/run_leaderboard_heuristics.py", "--config", str(config),
                                        "--target", target, "--split", split, "--seed", str(seed)], suite / f"{target}_{split}_seed{seed}.log") for target, split, seed in jobs]
        for future in as_completed(futures):
            records.append(future.result())
            (suite / "execution.json").write_text(json.dumps({"finished": records, "pending_or_active": len(jobs) - len(records)}, indent=2))
            LOG.info("CPU: %d/%d finished; latest exit %d", len(records), len(jobs), records[-1]["exit_code"])
    summary = {"status": "completed" if all(r["exit_code"] == 0 for r in records) else "failed", "shards": records, "expected_full_runs": len(jobs) * len(cfg["heuristics"])}
    (suite / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({"status": summary["status"], "shards": len(records)}))
    if summary["status"] != "completed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
