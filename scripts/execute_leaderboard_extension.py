"""Run the frozen remaining variants serially, preserving failures per stage."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
from src.models.author_linkpred import load_module
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--plan", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    plan = json.loads((ROOT / args.plan).read_text())
    for relative, expected in plan["files_sha256"].items():
        if digest(ROOT / relative) != expected:
            raise RuntimeError(f"frozen queue artifact changed: {relative}")
    terminal_state = load_module("extension_frozen_verification", ROOT / plan["verification_controller"]).terminal_state
    set_seed(cfg["seed"])
    out = ROOT / "results/runs" / cfg["run_name"] / "extension_queue"
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "execute.log")
    record = dict(status="waiting", plan_sha256=digest(ROOT / args.plan), stages=[])
    write_json(out / "summary.json", record)
    (out / "links_report.txt").write_text(f"Frozen config: {ROOT / args.config}\nFrozen plan: {ROOT / args.plan}\n")
    while terminal_state(ROOT / plan["extension_after"], plan["dependency_edges"]) == "waiting":
        time.sleep(30)
    environment = {**os.environ, "RNA_PROJECT_ROOT":str(ROOT), "PYTHONPATH": f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}", "OMP_NUM_THREADS":"4"}
    for stage in plan["extension_stages"]:
        record.update(status="running", active_stage=stage["name"])
        command = [sys.executable, *stage["arguments"]]
        result_record = dict(name=stage["name"], status="running", command=command)
        record["stages"].append(result_record)
        write_json(out / "summary.json", record)
        if any(s["name"] in stage.get("requires", []) and s["status"] != "completed" for s in record["stages"]):
            result_record.update(status="blocked", reason="required preprocessing failed")
            continue
        with (out / (stage["name"] + ".log")).open("w") as log:
            result = subprocess.run(command, cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT, check=False)
        result_record.update(status="completed" if result.returncode == 0 else "failed", exit_code=result.returncode)
        write_json(out / "summary.json", record)
        LOG.info("%s: %s", stage["name"], result_record["status"])
    record.update(status="completed" if all(s["status"] == "completed" for s in record["stages"]) else "failed", active_stage=None)
    write_json(out / "summary.json", record)
    raise SystemExit(0 if record["status"] == "completed" else 1)


if __name__ == "__main__":
    main()
