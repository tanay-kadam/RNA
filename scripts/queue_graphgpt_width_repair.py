"""Freeze both tokenizer-width retries and attach final verification to them."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import set_seed


def main() -> None:
    set_seed(0)
    suite = ROOT / "results/runs/leaderboard_variants_20261024"
    old = suite / "remaining_extension_v3"
    out = suite / "graphgpt_width_repair_v1"
    if out.exists():
        raise RuntimeError("repair already exists; inspect instead of launching duplicates")
    tests = json.loads((suite / "graphgpt_width_repair_tests_exit.json").read_text())
    assert tests["exit_code"] == 0
    state = json.loads((suite / "extension_queue/summary.json").read_text())
    assert state.get("active_stage") == "graphgpt_large_31_remaining_r2", state
    smoke = json.loads((suite / "batches/graphgpt_large_31_remaining_r2/smoke_execution.json").read_text())
    assert smoke["status"] == "running" and len(smoke["active"]) == 2 and not smoke["pending"], smoke
    workers = smoke["active"]
    parents = set()
    for worker in workers:
        command = Path(f"/proc/{worker['pid']}/cmdline").read_bytes().decode().replace("\0"," ")
        assert "graphgpt_large_31_remaining_r2/run_variant.py" in command and "--smoke" in command
        parents.add(int(Path(f"/proc/{worker['pid']}/stat").read_text().split(") ",1)[1].split()[1]))
    assert len(parents) == 1
    scheduler = parents.pop()
    identity = "--batch graphgpt_large_31_remaining_r2"
    assert identity in Path(f"/proc/{scheduler}/cmdline").read_bytes().decode().replace("\0"," ")
    plan = copy.deepcopy(json.loads((old / "plan.json").read_text()))
    for relative,expected in plan["files_sha256"].items():
        assert digest(ROOT / relative) == expected, relative
    out.mkdir()
    repair_hashes = {}
    relative = lambda path:str(path.relative_to(ROOT))
    def freeze(source: Path, target: Path) -> str:
        shutil.copy2(source,target)
        repair_hashes[relative(target)] = digest(target)
        return relative(target)
    adapter = freeze(ROOT / "src/models/graphgpt_author.py",out / "graphgpt_author.py")
    controller = freeze(ROOT / "scripts/execute_graphgpt_width_repair.py",out / "execute_graphgpt_width_repair.py")
    verifier = freeze(old / "execute_leaderboard_verification.py",out / "execute_leaderboard_verification.py")
    batches=[]
    for previous, name in [("graphgpt_native_30_medium_remaining_r2","GraphGPT(SMTP) [citation medium]"),
                           ("graphgpt_native_30_d1n30_remaining_r2","GraphGPT(d1n30)")]:
        source=suite / "batches" / previous
        target=suite / "batches" / (previous + "_width_r2")
        assert not target.exists()
        target.mkdir()
        cfg=yaml.safe_load((source / "config.yaml").read_text())
        spec=cfg["adapters"][name]
        spec.update(revision=2,project_adapter_module=adapter,project_sources=[adapter])
        spec["note"] += " Token stack width and SMTP output width are derived from native tokenization (two columns for citation configuration)."
        cfg["execution"].update(gpus=[2,3,4,5,6,7],max_concurrent_jobs=6)
        cfg["batches"][target.name]=[name]
        factory=freeze(source / "adapters.py",target / "adapters.py")
        freeze(source / "run_variant.py",target / "run_variant.py")
        cfg["adapter_module"]=factory
        (target / "config.yaml").write_text(yaml.safe_dump(cfg,sort_keys=False))
        repair_hashes[relative(target / "config.yaml")]=digest(target / "config.yaml")
        batches.append(dict(name=target.name,variant=name,config=relative(target / "config.yaml"),expected_full_runs=12))
        plan["wait_for"].append(relative(target / "summary.json"))
    plan.update(repair_directory=relative(out),repair_batches=batches,repair_files_sha256=repair_hashes,
        batch_runner=relative(suite / "remaining_extension_v2/execute_leaderboard_batch.py"),
        large_scheduler_pid=scheduler,large_scheduler_identity=identity,verification_controller=verifier,
        repair_test_record=str(suite / "graphgpt_width_repair_tests_exit.json"),repair_test_log_sha256=digest(Path(tests["log"])),
        repair_policy="Retries use GPUs 2-7. Existing 2B smoke workers on GPUs 0-1 continue. Only their admission scheduler is paused until retries finish, then automatically resumed. Completed and failed attempts are immutable.")
    plan["files_sha256"].update(repair_hashes)
    plan["wait_for"].append(relative(out / "summary.json"))
    write_json(out / "plan.json",plan)
    old_processes=json.loads((old / "processes.json").read_text())["processes"]
    old_verifier=next(p for p in old_processes if p["name"]=="verification")
    command=Path(f"/proc/{old_verifier['pid']}/cmdline").read_bytes().decode().replace("\0"," ")
    assert "remaining_extension_v3/execute_leaderboard_verification.py" in command
    verification=json.loads((suite / "final_verification/summary.json").read_text())
    assert verification["status"] == "waiting"
    os.kill(scheduler,signal.SIGSTOP)
    environment={**os.environ,"RNA_PROJECT_ROOT":str(ROOT),"PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}","OMP_NUM_THREADS":"4"}
    processes=[]
    try:
        for name,script,arguments in [("repair",controller,["--plan",relative(out / "plan.json")]),
             ("verification",verifier,["--config",relative(suite / "remaining_extension_v2/config.yaml"),"--plan",relative(out / "plan.json")])]:
            if name=="verification":
                write_json(out / "prior_verification_state.json",verification)
                os.kill(old_verifier["pid"],signal.SIGTERM)
            command=[sys.executable,"-u",script,*arguments]
            with (out / (name + "_console.log")).open("w") as log:
                process=subprocess.Popen(command,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            processes.append(dict(name=name,pid=process.pid,command=command))
    except Exception:
        os.kill(scheduler,signal.SIGCONT)
        raise
    write_json(out / "processes.json",dict(status="launched",processes=processes,unchanged_large_smoke_workers=workers,paused_scheduler=scheduler))
    manifest=json.loads((suite / "persistent_queue_manifest.json").read_text())
    manifest.update(width_repair_plan=str(out / "plan.json"),width_repair_processes=processes,final_verification_plan=str(out / "plan.json"))
    write_json(suite / "persistent_queue_manifest.json",manifest)
    (out / "links_report.txt").write_text(f"Repair plan: {out / 'plan.json'}\nProcesses: {out / 'processes.json'}\n")
    print(json.dumps(dict(status="queued",full_runs=24,processes=processes,preserved_smoke_pids=[w["pid"] for w in workers])))


if __name__ == "__main__":
    main()
