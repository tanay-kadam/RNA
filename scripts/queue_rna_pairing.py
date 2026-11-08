"""Bounded validation-only development, locked selection, then final evaluation."""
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
from scripts.develop_rna_pairing import diagnose, evaluate, select, suite_path, trial_path
from scripts.run_protein_context_transfer import check_plan, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    """No test is opened when either validation-development gate fails."""
    import fcntl
    parser = argparse.ArgumentParser();parser.add_argument("--config", required=True);args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text());set_seed(cfg["seed"])
    suite = suite_path(cfg);setup_logging("INFO", log_file=suite / "queue.log")
    lock = (suite / "queue.lock").open("a");fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    plan = json.loads((suite / "plan.json").read_text());check_plan(plan)
    diagnostic = json.loads((suite / "diagnostic.json").read_text()) if (suite / "diagnostic.json").exists() else diagnose(cfg)
    if not diagnostic["proceed_to_neural_development"]:
        write_json(suite / "summary.json", {"status": "development_stopped", "reason": "no diagnostic validation advantage", "test_evaluated": False})
        return
    env = {**os.environ, "OMP_NUM_THREADS": str(cfg["training"]["threads"]), "MKL_NUM_THREADS": str(cfg["training"]["threads"])}
    pending, active, finished = list(plan["jobs"]), [], []
    while pending or active:
        for item in active[:]:
            code = item["process"].poll()
            if code is None: continue
            item["handle"].close()
            finished.append({k: v for k, v in item.items() if k not in {"process", "handle"}} | {"exit_code": code})
            active.remove(item)
        reserved = {a["gpu"] for a in active}
        free = [g for g in idle_gpus(cfg["execution"]["gpus"]) if g not in reserved]
        for gpu, job in zip(free, pending[:]):
            run = trial_path(cfg, job["condition"], job["hidden"], job["dropout"], job["seed"])
            handle = (suite / (run.name + ".log")).open("a")
            command = [sys.executable, "-u", "scripts/develop_rna_pairing.py", "--config", args.config, "--action", "pipeline",
                "--condition", job["condition"], "--hidden", str(job["hidden"]), "--dropout", str(job["dropout"]), "--init-seed", str(job["seed"])]
            process = subprocess.Popen(command, cwd=ROOT, env={**env, "CUDA_VISIBLE_DEVICES": str(gpu)}, stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
            active.append({"job": job, "gpu": gpu, "pid": process.pid, "process": process, "handle": handle})
            pending.remove(job)
            LOG.info("GPU %d own smoke then full: %s", gpu, run.name)
        snapshot = [{k: v for k, v in item.items() if k not in {"process", "handle"}} for item in active]
        write_json(suite / "queue_status.json", {"status": "developing", "active": snapshot, "pending": pending, "finished": finished, "test_evaluated": False})
        if pending or active: time.sleep(cfg["execution"]["poll_seconds"])
    if any(f["exit_code"] for f in finished):
        write_json(suite / "summary.json", {"status": "development_failed", "test_evaluated": False, "failed": [f for f in finished if f["exit_code"]]})
        raise SystemExit(1)
    selection = select(cfg)
    if not selection["proceed_to_test"]:
        write_json(suite / "summary.json", {"status": "development_stopped", "reason": "tuned candidate did not exceed both controls on validation", "test_evaluated": False})
        return
    free = idle_gpus(cfg["execution"]["gpus"])
    while not free:
        time.sleep(cfg["execution"]["poll_seconds"]);free = idle_gpus(cfg["execution"]["gpus"])
    with (suite / "evaluation.log").open("a") as log:
        result = subprocess.run([sys.executable, "-u", "scripts/develop_rna_pairing.py", "--config", args.config, "--action", "evaluate"],
                                cwd=ROOT, env={**env, "CUDA_VISIBLE_DEVICES": str(free[0])}, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        write_json(suite / "summary.json", {"status": "evaluation_failed", "selection_locked": True, "exit_code": result.returncode})
        raise SystemExit(result.returncode)
    write_json(suite / "queue_status.json", {"status": "completed", "active": [], "pending": [], "finished": finished, "selection_locked": True})


if __name__ == "__main__": main()
