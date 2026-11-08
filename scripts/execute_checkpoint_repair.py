"""Retry failed checkpoint replays in isolated GPU processes, then reverify results."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
from scripts.execute_meeting_matrix import available_gpus
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    args = parser.parse_args()
    set_seed(0)
    plan = json.loads((ROOT / args.plan).read_text())
    out = ROOT / plan["repair_directory"]
    setup_logging("INFO", log_file=out / "execute.log")
    for file, expected in plan["files_sha256"].items():
        assert digest(ROOT / file) == expected, file
    pending = list(plan["repair_jobs"])
    active, finished = [], []
    while pending or active:
        for item in active[:]:
            code = item["process"].poll()
            if code is None:
                continue
            item["handle"].close()
            record = {key:value for key,value in item.items() if key not in {"process", "handle"}}
            path = ROOT / item["report"]
            reports = json.loads(path.read_text())["reports"] if path.exists() else []
            passed = code == 0 and len(reports) == 1 and reports[0]["run_name"] == item["run_name"] and reports[0]["status"] == "passed"
            record.update(exit_code=code, status="passed" if passed else "failed")
            finished.append(record)
            active.remove(item)
            LOG.info("%s: %s", item["run_name"], record["status"])
        free = sorted((available_gpus() & set(plan["repair_gpus"])) - {item["gpu"] for item in active})
        for gpu, job in zip(free, pending[:]):
            env = {**os.environ, "CUDA_VISIBLE_DEVICES":str(gpu), "RNA_PROJECT_ROOT":str(ROOT),
                "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}", "OMP_NUM_THREADS":"4", "MKL_NUM_THREADS":"4"}
            command = [sys.executable, "-u", plan["verification_scripts"]["replay"], "--config", plan["repair_config"],
                "--device", "cuda", "--run-name", job["run_name"], "--output", job["report"]]
            handle = (ROOT / job["report"]).with_suffix(".console.log").open("w")
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
            active.append({**job, "gpu":gpu, "pid":process.pid, "command":command, "process":process, "handle":handle})
            pending.remove(job)
        write_json(out / "summary.json", dict(status="running", phase="checkpoint_repairs", pending=pending,
            active=[{k:v for k,v in item.items() if k not in {"process", "handle"}} for item in active], finished=finished))
        if pending or active:
            time.sleep(5)
    suite = out.parent
    old = json.loads((ROOT / plan["previous_replay_report"]).read_text())
    reports = {item["run_name"]:item for item in old["reports"]}
    for item in finished:
        path = ROOT / item["report"]
        for report in json.loads(path.read_text())["reports"] if path.exists() else []:
            reports[report["run_name"]] = report
    passed = all(item["status"] == "passed" for item in finished) and all(item["status"] == "passed" for item in reports.values())
    write_json(suite / "checkpoint_replays_cuda.json", dict(status="passed_for_completed_snapshot" if passed else "failed", reports=list(reports.values()), repair_plan=args.plan))
    state = dict(status="running" if passed else "failed", phase="final_verification" if passed else "checkpoint_repairs_failed", finished=finished, pending=[], active=[])
    write_json(out / "summary.json", state)
    if not passed:
        raise SystemExit(1)
    command = [sys.executable, "-u", plan["verification_controller"], "--config", plan["repair_config"], "--plan", args.plan]
    env = {**os.environ, "RNA_PROJECT_ROOT":str(ROOT), "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}", "OMP_NUM_THREADS":"4"}
    with (out / "final_verification_console.log").open("w") as log:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)
    state.update(status="completed" if result.returncode == 0 else "failed", verification_exit_code=result.returncode)
    write_json(out / "summary.json", state)
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
