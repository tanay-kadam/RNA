"""Persistently wait for the training plan, then verify actual result artifacts."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import digest, write_json
from scripts.execute_meeting_matrix import available_gpus
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def terminal_state(path: Path, parents: dict[str, list[str]], root: Path = ROOT,
                   seen: frozenset[str] = frozenset()) -> str:
    """Propagate recorded dependency failures so verification cannot wait forever."""
    relative = str(path.relative_to(root))
    if relative in seen:
        raise ValueError("cyclic verification dependencies")
    record = json.loads(path.read_text()) if path.exists() else {}
    if record.get("status") in {"completed", "failed", "blocked"}:
        return record["status"]
    for parent in parents.get(relative, []):
        if terminal_state(root / parent, parents, root, seen | {relative}) in {"failed", "blocked"}:
            return "blocked"
    return "waiting"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--plan", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    plan_path = ROOT / args.plan
    set_seed(cfg["seed"])
    out = ROOT / "results/runs" / cfg["run_name"] / "final_verification"
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "execute.log")
    state = {"status": "waiting", "plan": str(plan_path), "stages": []}
    write_json(out / "summary.json", state)
    (out / "links_report.txt").write_text(f"Training plan: {plan_path}\nVerification logs: {out}\n")
    try:
        while True:
            plan = json.loads(plan_path.read_text())
            pending = []
            for relative in plan["wait_for"]:
                path = ROOT / relative
                if terminal_state(path, plan.get("dependency_edges", {})) not in {"completed", "failed", "blocked"}:
                    pending.append(relative)
            if plan.get("sealed") and not pending:
                break
            state.update(pending=pending, plan_sealed=plan.get("sealed", False))
            write_json(out / "summary.json", state)
            time.sleep(30)
        for relative, expected in plan["files_sha256"].items():
            if digest(ROOT / relative) != expected:
                raise RuntimeError(f"frozen queue artifact changed: {relative}")
        state.update(status="running", plan_sha256=digest(plan_path))
        write_json(out / "summary.json", state)
        environment = {**os.environ, "RNA_PROJECT_ROOT":str(ROOT), "PYTHONPATH": f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}",
                       "OMP_NUM_THREADS": "4"}

        def run_stage(name: str, command: list[str], gpu: int | None = None) -> None:
            log = out / (name + ".log")
            stage = dict(name=name, command=command, status="running", log=str(log), started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            state["stages"].append(stage)
            write_json(out / "summary.json", state)
            env = {**environment, **({"CUDA_VISIBLE_DEVICES": str(gpu)} if gpu is not None else {})}
            with log.open("w") as stream:
                result = subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, check=False)
            stage.update(status="passed" if result.returncode == 0 else "failed", exit_code=result.returncode,
                         log_sha256=digest(log), finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            write_json(out / "summary.json", state)

        run_stage("coverage", [sys.executable, plan["verification_scripts"]["coverage"], "--config", args.config])
        run_stage("metric_artifact_audit", [sys.executable, plan["verification_scripts"]["audit"], "--config", args.config])
        state.update(status="waiting_for_replay_gpu")
        write_json(out / "summary.json", state)
        while not (gpus := sorted(available_gpus() & set(cfg["execution"]["gpus"]))):
            time.sleep(30)
        state.update(status="running")
        run_stage("checkpoint_replay", [sys.executable, plan["verification_scripts"]["replay"], "--config", args.config,
                  "--device", "cuda", "--resume-verified"], gpu=gpus[0])
        run_stage("repository_tests", [sys.executable, "-m", "pytest", "tests/", "-q"])
        suite = out.parent
        coverage = json.loads((suite / "coverage.json").read_text())
        gaps = [entry for entry in coverage["entries"] if entry["project_status"] not in
                {"completed_pending_audit", "completed_prior_audited", "not_applicable"}]
        write_json(out / "coverage_gaps.json", {"entries": gaps, "implementation_blocks": plan.get("implementation_blocks", [])})
        passed = all(stage["status"] == "passed" for stage in state["stages"])
        if passed:
            from collections import Counter
            audit = json.loads((suite / "audit_snapshot.json").read_text())
            replay = suite / "checkpoint_replays_cuda.json"
            audit.update(checkpoint_replay_status="passed_representative_protocol_replays", checkpoint_replay_report=str(replay),
                         checkpoint_replay_sha256=digest(replay))
            write_json(out / "audit_final.json", audit)
            for rows in [coverage["variants"], coverage["entries"]]:
                for row in rows:
                    if row["project_status"] == "completed_pending_audit":
                        row["project_status"] = "completed_audited"
            coverage.update(all_new_results_audited=True, status="completed" if not gaps else "incomplete_verified_snapshot",
                status_counts=dict(Counter(row["project_status"] for row in coverage["variants"])),
                entry_status_counts=dict(Counter(row["project_status"] for row in coverage["entries"])))
            write_json(suite / "coverage.json", coverage)
            write_json(suite / "summary.json", {key:value for key,value in coverage.items() if key not in {"entries","variants"}})
        state.update(status="completed" if passed and not gaps else "failed", verification_checks_passed=passed,
            all_applicable_entries_complete=not gaps, unresolved_entry_count=len(gaps),
            scope="Metric recomputation and artifact/source/split/checkpoint-selection audit of every completed run; checkpoint inference replay on declared representative seed-0 protocols; full repository tests. Failed/missing methods prevent an overall pass.")
    except Exception as exc:
        LOG.exception("verification controller failed")
        state.update(status="failed", error=str(exc), traceback=traceback.format_exc())
    write_json(out / "summary.json", state)
    raise SystemExit(0 if state["status"] == "completed" else 1)


if __name__ == "__main__":
    main()
