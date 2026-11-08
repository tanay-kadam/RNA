"""Versioned scheduler using the numerically robust, saved-prediction verifier."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_protein_context_transfer import check_plan, digest, run_directory, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def idle_gpus(allowed: list[int]) -> list[int]:
    """Inspect GPU occupancy before assigning a new process."""
    result = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                            check=True, capture_output=True, text=True)
    free = []
    for line in result.stdout.splitlines():
        index, memory, utilization = map(int, line.split(","))
        if index in allowed and memory < 1024 and utilization < 10:
            free.append(index)
    return free


def dependency_state(job: dict[str, Any], cfg: dict[str, Any]) -> str:
    """A failed teacher blocks only its dependent students."""
    if not job["depends_on"]:
        return "ready"
    path = run_directory(cfg, job["split"], job["seed"], job["depends_on"]) / "summary.json"
    if not path.exists():
        return "waiting"
    status = json.loads(path.read_text())["status"]
    return "ready" if status in {"trained", "completed"} else "blocked" if status == "failed" else "waiting"


def main() -> None:
    """Keep jobs detached from SSH and execute final verification after training."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(int(cfg["seed"]))
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "queue.log")
    plan = json.loads((suite / "plan.json").read_text())
    check_plan(plan)
    import fcntl
    queue_lock = (suite / "queue_controller.lock").open("a")
    fcntl.flock(queue_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    write_json(suite / "queue_controller_receipt.json", {
        "controller_sha256": digest(Path(__file__)), "frozen_plan_sha256": digest(suite / "plan.json"),
        "verification_script": "scripts/verify_protein_context_transfer_v3.py",
        "verification_script_sha256": digest(ROOT / "scripts/verify_protein_context_transfer_v3.py")})
    env = {**os.environ, "OMP_NUM_THREADS": str(cfg["training"]["threads"]), "MKL_NUM_THREADS": str(cfg["training"]["threads"])}
    pending, active, finished = list(plan["jobs"]), [], []
    while pending or active:
        for item in active[:]:
            exit_code = item["process"].poll()
            if exit_code is None:
                continue
            item["handle"].close()
            record = {k: v for k, v in item.items() if k not in {"process", "handle"}}
            record.update(exit_code=exit_code)
            finished.append(record)
            active.remove(item)
            LOG.info("finished %s exit=%d", item["job"]["run"], exit_code)
        failed_dependencies = {(item["job"]["split"], item["job"]["seed"], item["job"]["model"])
                               for item in finished if item["exit_code"] != 0}
        for job in pending[:]:
            teacher_failed = (job["split"], job["seed"], job["depends_on"]) in failed_dependencies
            if teacher_failed or dependency_state(job, cfg) == "blocked":
                finished.append({"job": job, "exit_code": 1, "status": "blocked_by_failed_teacher"})
                pending.remove(job)
        reserved = {item["gpu"] for item in active}
        free = [gpu for gpu in idle_gpus(cfg["execution"]["gpus"]) if gpu not in reserved]
        ready = [job for job in pending if dependency_state(job, cfg) == "ready"]
        for gpu, job in zip(free, ready):
            run = ROOT / job["run"]
            log = suite / (run.name + "_console.log")
            handle = log.open("a")
            command = [sys.executable, "-u", "scripts/run_protein_context_transfer.py", "--config", args.config,
                       "--action", "pipeline", "--split", job["split"], "--seed", str(job["seed"]), "--model", job["model"]]
            process = subprocess.Popen(command, cwd=ROOT, env={**env, "CUDA_VISIBLE_DEVICES": str(gpu)},
                                       stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
            active.append({"job": job, "gpu": gpu, "pid": process.pid, "process": process, "handle": handle, "command": command})
            pending.remove(job)
            LOG.info("GPU %d: individual smoke then training %s", gpu, run.name)
        snapshot = [{k: v for k, v in item.items() if k not in {"process", "handle"}} for item in active]
        write_json(suite / "queue_status.json", {"status": "running", "active": snapshot, "pending": pending, "finished": finished,
                                               "policy": "each job smoke then full on same GPU; test evaluation after all training"})
        write_json(suite / "summary.json", {"status": "training", "expected_full_runs": len(plan["jobs"]),
            "finished_processes": len(finished), "active": len(active), "pending": len(pending)})
        if pending or active:
            time.sleep(cfg["execution"]["poll_seconds"])
    failed = [item for item in finished if item["exit_code"] != 0]
    if failed:
        write_json(suite / "summary.json", {"status": "failed", "failed_jobs": failed, "verification": "blocked_by_training_failure"})
        raise SystemExit("training failures retained; no final test evaluation")
    write_json(suite / "summary.json", {"status": "verifying", "full_runs_trained": len(finished)})
    while True:
        free = idle_gpus(cfg["execution"]["gpus"])
        if free:
            break
        time.sleep(cfg["execution"]["poll_seconds"])
    with (suite / "verification_console.log").open("a") as handle:
        command = [sys.executable, "-u", "scripts/verify_protein_context_transfer_v3.py", "--config", args.config]
        result = subprocess.run(command, cwd=ROOT, env={**env, "CUDA_VISIBLE_DEVICES": str(free[0])},
                                stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
    if result.returncode:
        write_json(suite / "summary.json", {"status": "verification_failed", "full_runs_trained": len(finished),
                                           "exit_code": result.returncode})
        raise SystemExit(result.returncode)
    write_json(suite / "queue_status.json", {"status": "completed", "active": [], "pending": [], "finished": finished, "verification": "passed"})


if __name__ == "__main__":
    main()
