"""Run token-width retries while preserving active large-model smoke workers."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def resume_scheduler(pid: int, expected: str) -> None:
    """Resume only the exact recorded scheduler, never a reused process ID."""
    command_file = Path(f"/proc/{pid}/cmdline")
    if command_file.exists():
        command = command_file.read_bytes().decode().replace("\0", " ")
        if expected not in command:
            raise RuntimeError("large-model scheduler PID identity changed")
        os.kill(pid, signal.SIGCONT)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    args = parser.parse_args()
    plan = json.loads((ROOT / args.plan).read_text())
    set_seed(0)
    out = ROOT / plan["repair_directory"]
    setup_logging("INFO", log_file=out / "execute.log")
    record = dict(status="running", plan_sha256=digest(ROOT / args.plan), stages=[])
    write_json(out / "summary.json", record)
    environment = {**os.environ, "RNA_PROJECT_ROOT":str(ROOT), "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}",
                   "OMP_NUM_THREADS":"4"}
    try:
        for relative, expected in plan["repair_files_sha256"].items():
            assert digest(ROOT / relative) == expected, relative
        for batch in plan["repair_batches"]:
            command = [sys.executable,"-u",plan["batch_runner"],"--config",batch["config"],"--batch",batch["name"]]
            stage = dict(name=batch["name"],status="running",command=command,started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))
            record["stages"].append(stage)
            write_json(out / "summary.json",record)
            with (out / (batch["name"] + ".log")).open("w") as log:
                result = subprocess.run(command,cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT,check=False)
            stage.update(status="completed" if result.returncode == 0 else "failed",exit_code=result.returncode)
            write_json(out / "summary.json",record)
            LOG.info("%s: %s",batch["name"],stage["status"])
        record["status"] = "completed" if all(stage["status"] == "completed" for stage in record["stages"]) else "failed"
    except Exception as exc:
        record.update(status="failed",error=str(exc),traceback=traceback.format_exc())
        LOG.exception("width repair controller failed")
    finally:
        resume_scheduler(plan["large_scheduler_pid"],plan["large_scheduler_identity"])
        record["large_scheduler_resumed"] = True
        write_json(out / "summary.json",record)
    raise SystemExit(0 if record["status"] == "completed" else 1)


if __name__ == "__main__":
    main()
