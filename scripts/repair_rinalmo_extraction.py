"""Preserve failed attempts and run one repaired RiNALMo shard smoke-to-full."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import set_seed
from src.utils.integrated_artifacts import digest, disk_precheck, write_json


def main() -> None:
    """Record each bounded attempt without replacing old failure receipts."""
    import fcntl
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--shard", type=int, required=True)
    parser.add_argument("--shards", type=int, required=True)
    parser.add_argument("--gpu", type=int, required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg["seed"])
    base = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"] / "extraction_repairs"
    base.mkdir(parents=True, exist_ok=True)
    lock = (base / f"shard{args.shard}.lock").open("a")
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    folder = base / f"shard{args.shard}_{time.time_ns()}"
    folder.mkdir()
    headers = ROOT / "third_party/integrated_python_headers/usr/include"
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(args.gpu),
           "PYTHONPATH": ".integrated_deps:.leaderboard_deps:.meeting_deps",
           "OMP_NUM_THREADS": str(cfg["training"]["threads"]),
           "MKL_NUM_THREADS": str(cfg["training"]["threads"]),
           "CPATH": f"{headers}:{headers / 'python3.10'}"}
    record = {"status": "running", "shard": args.shard, "shards": args.shards,
              "gpu": args.gpu, "pid": os.getpid(), "started_epoch": time.time(),
              "config_sha256": digest(ROOT / args.config),
              "adapter_sha256": digest(ROOT / "scripts/extract_rinalmo_compatible.py"), "steps": []}
    write_json(folder / "summary.json", record)
    for phase, extra, seconds in [("smoke", ["--smoke"], cfg["smoke"]["timeout_seconds"]),
                                   ("full", [], 96 * 3600)]:
        disk_precheck(ROOT, cfg["features"]["min_disk_free_gb"])
        command = ["timeout", "--signal=TERM", "--kill-after=30s", f"{seconds}s", sys.executable,
                   "-u", "scripts/extract_rinalmo_compatible.py", "--config", args.config,
                   "--encoder", "rinalmo", "--shard", str(args.shard), "--shards", str(args.shards), *extra]
        started = time.time()
        with (folder / f"{phase}.log").open("w") as handle:
            result = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                    stdout=handle, stderr=subprocess.STDOUT)
        record["steps"].append({"phase": phase, "command": command, "exit_code": result.returncode,
                                "elapsed_seconds": time.time() - started})
        record["status"] = "failed" if result.returncode else "smoke_passed" if phase == "smoke" else "completed"
        write_json(folder / "summary.json", record)
        if result.returncode:
            raise RuntimeError(f"{phase} failed; see {folder}")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
