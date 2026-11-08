"""Migrate batch-wide gates to independent same-GPU smoke/full experiment pipelines."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_meeting_benchmark import digest,write_json
from scripts.execute_parallel_graphgpt import process_alive
from src.utils import set_seed


def main() -> None:
    set_seed(0)
    suite=ROOT / "results/runs/leaderboard_variants_20261024"
    prior=suite / "parallel_graphgpt_v1"
    out=suite / "gpu_pipelines_v1"
    assert not out.exists(),"pipeline queue already exists"
    assert json.loads((suite / "gpu_pipeline_tests_exit.json").read_text())["exit_code"]==0
    processes=json.loads((prior / "processes.json").read_text())["processes"]
    for item in processes:
        command=Path(f"/proc/{item['pid']}/cmdline").read_bytes().decode().replace("\0"," ")
        assert "parallel_graphgpt_v1/execute_" in command,command
    plan=copy.deepcopy(json.loads((prior / "plan.json").read_text()))
    for relative,expected in plan["files_sha256"].items():
        assert digest(ROOT / relative)==expected,relative
    relative=lambda path:str(path.relative_to(ROOT))
    def freeze(source:Path,target:Path) -> str:
        shutil.copy2(source,target)
        plan["files_sha256"][relative(target)]=digest(target)
        return relative(target)
    for item in processes:
        os.kill(item["pid"],signal.SIGSTOP)
    try:
        old=json.loads((prior / "summary.json").read_text())
        assert all(item["phase"] in {"verification","smoke"} for item in old["finished"]),"training moved during migration"
        external=[*old["preserved_workers"],*old["active"],*[item for item in old["finished"] if item["phase"]=="smoke"]]
        assert all(item["phase"]=="smoke" for item in external),"full training already started"
        assert json.loads((suite / "final_verification/summary.json").read_text())["status"]=="waiting"
        pipelines=[]
        for task in plan["parallel_jobs"]:
            if task["phase"]!="training":
                continue
            pipelines.append(dict(id=task["id"],batch=task["batch"],variant=task["variant"],
                smoke_command=[*task["command"],"--smoke"],training_command=task["command"],
                smoke_summary=str(Path(task["run_summary"]).parent)+"_smoke/summary.json",run_summary=task["run_summary"]))
        by_id={job["id"]:job for job in pipelines}
        preserved=[]
        for item in external:
            pipeline_id=item["id"].removesuffix("_smoke")
            assert pipeline_id in by_id
            assert by_id[pipeline_id]["smoke_summary"]==item["run_summary"]
            if process_alive(item["pid"]):
                command=Path(f"/proc/{item['pid']}/cmdline").read_bytes().decode().replace("\0"," ")
                assert "run_variant.py" in command and "--smoke" in command
            preserved.append({**item,"pipeline_id":pipeline_id})
        pending=[job["id"] for job in pipelines if job["id"] not in {item["pipeline_id"] for item in preserved}]
        out.mkdir()
        scheduler=freeze(ROOT / "scripts/execute_gpu_pipelines.py",out / "execute_gpu_pipelines.py")
        worker=freeze(ROOT / "scripts/run_smoke_then_train.py",out / "run_smoke_then_train.py")
        verifier=freeze(prior / "execute_leaderboard_verification.py",out / "execute_leaderboard_verification.py")
        for source in ["scripts/execute_meeting_matrix.py","scripts/execute_parallel_graphgpt.py","scripts/run_meeting_benchmark.py"]:
            plan["files_sha256"][source]=digest(ROOT / source)
        plan.update(pipeline_directory=relative(out),pipeline_worker=worker,pipelines=pipelines,
            pending_pipeline_ids=pending,preserved_pipeline_smokes=preserved,verification_controller=verifier,
            queue_policy="Each independent dataset/split/seed first passes its own smoke test, then runs its full protocol on the same GPU immediately. Failure blocks only that experiment. Final verification follows all training.")
        plan["wait_for"]=[path for path in plan["wait_for"] if path!=relative(prior / "summary.json")]
        plan["wait_for"].append(relative(out / "summary.json"))
        write_json(out / "plan.json",plan)
        write_json(out / "migration.json",dict(previous_summary=old,retired_controllers=processes,preserved_smokes=preserved))
    except Exception:
        for item in processes:
            os.kill(item["pid"],signal.SIGCONT)
        raise
    for item in processes:
        os.kill(item["pid"],signal.SIGKILL)
    env={**os.environ,"RNA_PROJECT_ROOT":str(ROOT),"PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}","OMP_NUM_THREADS":"4"}
    launched=[]
    for name,script,arguments in [("pipelines",scheduler,["--plan",relative(out / "plan.json")]),
        ("verification",verifier,["--config",relative(suite / "remaining_extension_v2/config.yaml"),"--plan",relative(out / "plan.json")])]:
        command=[sys.executable,"-u",script,*arguments]
        with (out / (name+"_console.log")).open("w") as log:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        launched.append(dict(name=name,pid=process.pid,command=command))
    write_json(out / "processes.json",dict(status="launched",processes=launched))
    manifest=json.loads((suite / "persistent_queue_manifest.json").read_text())
    manifest.update(pipeline_queue_plan=str(out / "plan.json"),pipeline_queue_processes=launched,final_verification_plan=str(out / "plan.json"),
                    scheduling_policy=plan["queue_policy"])
    write_json(suite / "persistent_queue_manifest.json",manifest)
    (out / "links_report.txt").write_text(f"Frozen plan: {out / 'plan.json'}\nMigration: {out / 'migration.json'}\n")
    print(json.dumps(dict(status="queued",individual_pipelines=len(pipelines),preserved_smokes=len(preserved),processes=launched)))


if __name__=="__main__":
    main()
