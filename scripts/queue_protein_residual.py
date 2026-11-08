"""Parallel CPU caches, independent per-GPU smoke/full jobs, then final verification."""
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
from scripts.queue_protein_context_transfer_v2 import idle_gpus
from scripts.run_protein_residual import run_path, suite_path, validate_plan
from scripts.run_protein_context_transfer import write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    """Detach safely from SSH; each job starts training after its own smoke."""
    import fcntl
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg["seed"])
    suite = suite_path(cfg)
    lock = (suite / "queue.lock").open("a")
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    setup_logging("INFO", log_file=suite / "queue.log")
    plan = validate_plan(cfg)
    env = {**os.environ, "OMP_NUM_THREADS": str(cfg["training"]["threads"]), "MKL_NUM_THREADS": str(cfg["training"]["threads"])}
    caches, active, finished = [], [], []
    pending = list(plan["jobs"])
    failed_seeds = set()
    for seed in cfg["experiments"]["seeds"]:
        if (suite / f"seed{seed}/prepared.json").exists():
            continue
        handle = (suite / f"seed{seed}_console.log").open("a")
        command = [sys.executable, "-u", "scripts/run_protein_residual.py", "--config", args.config, "--action", "cache", "--seed", str(seed)]
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
        caches.append({"seed": seed, "process": process, "handle": handle, "pid": process.pid})
    while pending or active or caches:
        for item in caches[:]:
            code = item["process"].poll()
            if code is None:
                continue
            item["handle"].close()
            if code:
                failed_seeds.add(item["seed"])
            caches.remove(item)
        for item in active[:]:
            code = item["process"].poll()
            if code is None:
                continue
            item["handle"].close()
            finished.append({k: v for k, v in item.items() if k not in {"process", "handle"}} | {"exit_code": code})
            active.remove(item)
        failed_jobs = {(j["job"]["regime"], j["job"]["seed"], j["job"]["model"]) for j in finished if j["exit_code"]}
        ready = []
        for job in pending[:]:
            if job["seed"] in failed_seeds or (job["regime"], job["seed"], job["depends_on"]) in failed_jobs:
                pending.remove(job)
                finished.append({"job": job, "exit_code": 1, "reason": "cache or baseline dependency failed"})
                continue
            if not (suite / f"seed{job['seed']}/prepared.json").exists():
                continue
            dep = run_path(cfg, job["regime"], job["seed"], job["depends_on"]) / "summary.json" if job["depends_on"] else None
            if dep is not None and (not dep.exists() or json.loads(dep.read_text())["status"] not in {"trained", "completed"}):
                continue
            ready.append(job)
        reserved = {item["gpu"] for item in active}
        free = [g for g in idle_gpus(cfg["execution"]["gpus"]) if g not in reserved]
        for gpu, job in zip(free, ready):
            handle = (suite / (Path(job["run"]).name + ".log")).open("a")
            command = [sys.executable, "-u", "scripts/run_protein_residual.py", "--config", args.config, "--action", "pipeline",
                       "--seed", str(job["seed"]), "--regime", job["regime"], "--model", job["model"]]
            process = subprocess.Popen(command, cwd=ROOT, env={**env, "CUDA_VISIBLE_DEVICES": str(gpu)},
                stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
            active.append({"job": job, "pid": process.pid, "gpu": gpu, "process": process, "handle": handle})
            pending.remove(job)
            LOG.info("GPU %d smoke then full: %s", gpu, job["run"])
        snapshot = [{k: v for k, v in item.items() if k not in {"process", "handle"}} for item in active]
        write_json(suite / "queue_status.json", {"status": "running", "active": snapshot, "pending": pending, "finished": finished,
                                               "cpu_caches": [{"seed": x["seed"], "pid": x["pid"]} for x in caches]})
        write_json(suite / "summary.json", {"status": "preparing_or_training", "expected": len(plan["jobs"]),
            "trained_processes": len(finished), "active": len(active), "pending": len(pending), "cpu_caches": len(caches)})
        if pending or active or caches:
            time.sleep(cfg["execution"]["poll_seconds"])
    if any(j["exit_code"] for j in finished):
        write_json(suite / "summary.json", {"status": "failed", "finished": finished, "verification": "blocked_by_training"})
        raise SystemExit(1)
    write_json(suite / "summary.json", {"status": "verifying", "trained": len(finished)})
    free = idle_gpus(cfg["execution"]["gpus"])
    while not free:
        time.sleep(cfg["execution"]["poll_seconds"])
        free = idle_gpus(cfg["execution"]["gpus"])
    command = [sys.executable, "-u", "scripts/run_protein_residual.py", "--config", args.config, "--action", "verify"]
    with (suite / "verification_console.log").open("a") as log:
        result = subprocess.run(command, cwd=ROOT, env={**env, "CUDA_VISIBLE_DEVICES": str(free[0])}, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        write_json(suite / "summary.json", {"status": "verification_failed", "trained": len(finished), "exit_code": result.returncode})
        raise SystemExit(result.returncode)
    write_json(suite / "queue_status.json", {"status": "completed", "active": [], "pending": [], "finished": finished, "verification": "passed"})


if __name__ == "__main__":
    main()
