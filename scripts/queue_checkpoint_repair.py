"""Freeze replay-only repairs and preserve all prior verification evidence."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import set_seed


def main() -> None:
    set_seed(0)
    suite = ROOT / "results/runs/leaderboard_variants_20261024"
    out = suite / "checkpoint_repair_v1"
    assert not out.exists(), "repair queue already exists"
    tests = suite / "checkpoint_repair_tests_exit.json"
    assert json.loads(tests.read_text())["exit_code"] == 0
    manifest = json.loads((suite / "persistent_queue_manifest.json").read_text())
    original = Path(manifest["pipeline_queue_plan"])
    plan = copy.deepcopy(json.loads(original.read_text()))
    for path, expected in plan["files_sha256"].items():
        assert digest(ROOT / path) == expected, path
    assert json.loads((original.parent / "summary.json").read_text())["status"] == "completed"
    assert json.loads((suite / "final_verification/summary.json").read_text())["status"] == "failed"
    reports = json.loads((suite / "checkpoint_replays_cuda.json").read_text())
    failures = [item for item in reports["reports"] if item["status"] != "passed"]
    assert failures
    out.mkdir()
    shutil.copytree(suite / "final_verification", out / "previous_final_verification")
    shutil.copy2(suite / "checkpoint_replays_cuda.json", out / "previous_checkpoint_replays_cuda.json")
    relative = lambda path: str(path.relative_to(ROOT))

    def freeze(source: Path, name: str) -> str:
        target = out / name
        shutil.copy2(source, target)
        plan["files_sha256"][relative(target)] = digest(target)
        return relative(target)

    scheduler = freeze(ROOT / "scripts/execute_checkpoint_repair.py", "execute_checkpoint_repair.py")
    replay = freeze(ROOT / "scripts/replay_leaderboard_checkpoints.py", "replay_leaderboard_checkpoints.py")
    verifier = freeze(original.parent / "execute_leaderboard_verification.py", "execute_leaderboard_verification.py")
    plan["verification_scripts"]["replay"] = replay
    plan.update(repair_directory=relative(out), repair_config=relative(suite / "remaining_extension_v2/config.yaml"),
        repair_jobs=[dict(run_name=item["run_name"], variant=item["variant"], report=relative(out / (item["run_name"] + ".json"))) for item in failures],
        repair_gpus=list(range(8)), verification_controller=verifier,
        previous_replay_report=relative(out / "previous_checkpoint_replays_cuda.json"),
        repair_scope="Verification only: one fresh process per checkpoint, exact original evaluation-batch context, unchanged 2e-5 tolerances. No checkpoint or prediction artifacts modified; no retraining.")
    write_json(out / "plan.json", plan)
    env = {**os.environ, "RNA_PROJECT_ROOT":str(ROOT), "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}", "OMP_NUM_THREADS":"4"}
    command = [sys.executable, "-u", scheduler, "--plan", relative(out / "plan.json")]
    with (out / "console.log").open("w") as log:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    write_json(out / "processes.json", dict(pid=process.pid, command=command))
    manifest.update(checkpoint_repair_plan=str(out / "plan.json"), checkpoint_repair_pid=process.pid, final_verification_plan=str(out / "plan.json"))
    write_json(suite / "persistent_queue_manifest.json", manifest)
    (out / "links_report.txt").write_text(f"Plan: {out / 'plan.json'}\nPrevious failures: {out / 'previous_final_verification'}\n")
    print(json.dumps(dict(status="queued", replay_jobs=len(failures), pid=process.pid, plan=str(out / "plan.json"))))


if __name__ == "__main__":
    main()
