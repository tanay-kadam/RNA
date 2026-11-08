"""Restart heavy smoke attempts with bounded checks while preserving full training."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.execute_parallel_graphgpt import process_alive
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import set_seed


def command_line(pid: int) -> list[str]:
    """Read actual arguments before signaling a previously recorded process."""
    return [part.decode() for part in Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0") if part]


def main() -> None:
    set_seed(0)
    suite = ROOT / "results/runs/leaderboard_variants_20261024"
    prior = suite / "gpu_pipelines_v1"
    out = suite / "gpu_pipelines_v2_bounded"
    assert not out.exists(), "bounded queue already exists"
    assert json.loads((suite / "bounded_smoke_tests_exit.json").read_text())["exit_code"] == 0
    plan = copy.deepcopy(json.loads((prior / "plan.json").read_text()))
    for path, expected in plan["files_sha256"].items():
        assert digest(ROOT / path) == expected, path
    processes = json.loads((prior / "processes.json").read_text())["processes"]
    for item in processes:
        assert any("gpu_pipelines_v1/execute_" in arg for arg in command_line(item["pid"]))
    paused = []
    committed = False
    try:
        for item in processes:
            os.kill(item["pid"], signal.SIGSTOP)
            paused.append(item["pid"])
        old = json.loads((prior / "summary.json").read_text())
        assert json.loads((suite / "final_verification/summary.json").read_text())["status"] == "waiting"
        jobs = {job["id"]: copy.deepcopy(job) for job in plan["pipelines"]}
        preserved = list(old.get("preserved_workers", []))
        external = []
        restart = []
        for item in old.get("active", []):
            if item["phase"] == "training":
                if process_alive(item["pid"]):
                    assert "--smoke" not in command_line(item["pid"])
                preserved.append(item)
                continue
            assert item["phase"] == "smoke_then_training"
            if process_alive(item["pid"]):
                assert any("run_smoke_then_train.py" in arg for arg in command_line(item["pid"]))
                os.kill(item["pid"], signal.SIGSTOP)
                paused.append(item["pid"])
            stage_path = prior / "jobs" / item["id"] / "summary.json"
            stage = json.loads(stage_path.read_text()) if stage_path.exists() else {}
            if any(v["phase"] == "training" for v in stage.get("stages", [])) or (
                stage.get("stages") and stage["stages"][-1].get("status") == "completed"):
                preserved.append(item)
                continue
            child_path = Path(f"/proc/{item['pid']}/task/{item['pid']}/children")
            children = [int(pid) for pid in child_path.read_text().split()] if child_path.exists() else []
            for pid in children:
                args = command_line(pid)
                assert "--smoke" in args and any("run_variant.py" in arg for arg in args), args
                os.kill(pid, signal.SIGSTOP)
                paused.append(pid)
            restart.append(dict(job_id=item["id"], gpu=item["gpu"], pids=[item["pid"], *children],
                smoke_summary=item["smoke_summary"], wrapper_summary=str(stage_path.relative_to(ROOT))))
        for item in old.get("preserved_smokes", []):
            if not process_alive(item["pid"]):
                external.append(item)
                continue
            args = command_line(item["pid"])
            assert "--smoke" in args and any("run_variant.py" in arg for arg in args), args
            os.kill(item["pid"], signal.SIGSTOP)
            paused.append(item["pid"])
            restart.append(dict(job_id=item["pipeline_id"], gpu=item["gpu"], pids=[item["pid"]],
                smoke_summary=item["run_summary"]))
        out.mkdir()
        relative = lambda path: str(path.relative_to(ROOT))

        def freeze(source: Path, name: str) -> str:
            target = out / name
            shutil.copy2(source, target)
            plan["files_sha256"][relative(target)] = digest(target)
            return relative(target)

        scheduler = freeze(ROOT / "scripts/execute_gpu_pipelines.py", "execute_gpu_pipelines.py")
        worker = freeze(ROOT / "scripts/run_smoke_then_train.py", "run_smoke_then_train.py")
        runner = freeze(ROOT / "scripts/run_leaderboard_variant.py", "run_variant.py")
        verifier = freeze(prior / "execute_leaderboard_verification.py", "execute_leaderboard_verification.py")
        limits = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())["smoke_test"]
        config_paths = {}
        queued = [item["job_id"] for item in sorted(restart, key=lambda item: item["gpu"])]
        queued.extend(item["id"] for item in old["pending"])
        assert len(queued) == len(set(queued))
        for job_id in queued:
            job = jobs[job_id]
            original = job["training_command"]
            config = Path(original[original.index("--config") + 1])
            if str(config) not in config_paths:
                cfg = yaml.safe_load(config.read_text())
                cfg["smoke_test"] = limits
                target = out / (job["batch"] + "_smoke_config.yaml")
                target.write_text(yaml.safe_dump(cfg, sort_keys=False))
                plan["files_sha256"][relative(target)] = digest(target)
                config_paths[str(config)] = str(target)
            command = list(original)
            command[2] = str(ROOT / runner)
            command[command.index("--config") + 1] = config_paths[str(config)]
            job["smoke_command"] = [*command, "--smoke"]
            job["smoke_summary"] = str(Path(job["run_summary"]).parent) + "_" + limits["revision"] + "_smoke/summary.json"
            assert job["training_command"] == original
        plan.update(pipeline_directory=relative(out), pipeline_worker=worker, pipelines=list(jobs.values()),
            pending_pipeline_ids=queued, preserved_pipeline_smokes=external, preserved_pipeline_workers=preserved,
            previous_finished=old.get("finished", []), verification_controller=verifier, smoke_test=limits,
            queue_policy="Bounded smoke per experiment, followed immediately by its unchanged full training on the same GPU; final verification after all training.")
        plan["wait_for"] = [path for path in plan["wait_for"] if path != relative(prior / "summary.json")]
        plan["wait_for"].append(relative(out / "summary.json"))
        write_json(out / "plan.json", plan)
        write_json(out / "migration.json", dict(previous_summary=old, restarted_smokes=restart,
            preserved_training=preserved, retired_controllers=processes))
        for item in processes:
            os.kill(item["pid"], signal.SIGKILL)
            paused.remove(item["pid"])
        committed = True
        for item in restart:
            for pid in item["pids"]:
                if process_alive(pid):
                    os.kill(pid, signal.SIGKILL)
                if pid in paused:
                    paused.remove(pid)
            for path in [item["smoke_summary"], item.get("wrapper_summary")]:
                if path and (ROOT / path).exists():
                    record = json.loads((ROOT / path).read_text())
                    record.update(status="interrupted", interruption_reason="Replaced by explicitly requested bounded smoke test; partial artifacts retained.",
                        superseded_by=jobs[item["job_id"]]["smoke_summary"], interrupted_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                    write_json(ROOT / path, record)
        for pid in paused[:]:
            if process_alive(pid):
                os.kill(pid, signal.SIGCONT)
            paused.remove(pid)
        env = {**os.environ, "RNA_PROJECT_ROOT":str(ROOT), "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}", "OMP_NUM_THREADS":"4", "MKL_NUM_THREADS":"4"}
        launched = []
        for name, script, args in [("pipelines", scheduler, ["--plan", relative(out / "plan.json")]),
            ("verification", verifier, ["--config", relative(suite / "remaining_extension_v2/config.yaml"), "--plan", relative(out / "plan.json")])]:
            command = [sys.executable, "-u", script, *args]
            with (out / (name + "_console.log")).open("w") as log:
                proc = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            launched.append(dict(name=name, pid=proc.pid, command=command))
        write_json(out / "processes.json", dict(status="launched", processes=launched))
        manifest = json.loads((suite / "persistent_queue_manifest.json").read_text())
        manifest.update(pipeline_queue_plan=str(out / "plan.json"), pipeline_queue_processes=launched,
            final_verification_plan=str(out / "plan.json"), scheduling_policy=plan["queue_policy"])
        write_json(suite / "persistent_queue_manifest.json", manifest)
        (out / "links_report.txt").write_text(f"Plan: {out / 'plan.json'}\nMigration: {out / 'migration.json'}\n")
        print(json.dumps(dict(status="queued", restarted_smokes=len(restart), preserved_training=len(preserved), queued=len(queued), processes=launched)))
    except Exception:
        for pid in paused:
            if process_alive(pid):
                os.kill(pid, signal.SIGCONT)
        if committed:
            raise RuntimeError(f"Migration needs recovery from recorded plan at {out}")
        raise


if __name__ == "__main__":
    main()
