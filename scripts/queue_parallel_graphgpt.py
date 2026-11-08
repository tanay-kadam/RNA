"""Replace waiting admission controllers with one queue while keeping their workers."""
from __future__ import annotations

import copy
import itertools
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys

import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_leaderboard_variant import variant_slug
from scripts.run_meeting_benchmark import digest,write_json
from src.utils import set_seed


def main() -> None:
    set_seed(0)
    suite=ROOT / "results/runs/leaderboard_variants_20261024"
    prior=suite / "graphgpt_width_repair_v1"
    out=suite / "parallel_graphgpt_v1"
    assert not out.exists(),"parallel queue already exists"
    test=json.loads((suite / "parallel_queue_tests_exit.json").read_text())
    assert test["exit_code"]==0
    plan=copy.deepcopy(json.loads((prior / "plan.json").read_text()))
    for relative,expected in plan["files_sha256"].items():
        assert digest(ROOT / relative)==expected,relative
    batches=[("graphgpt_large_31_remaining_r2","GraphGPT(SMTP) [2B architecture]"),
             ("graphgpt_native_30_medium_remaining_r2_width_r2","GraphGPT(SMTP) [citation medium]"),
             ("graphgpt_native_30_d1n30_remaining_r2_width_r2","GraphGPT(d1n30)")]
    snapshots=[]
    for batch,variant in batches[:2]:
        snapshot=json.loads((suite / "batches" / batch / "smoke_execution.json").read_text())
        assert snapshot["status"]=="running" and len(snapshot["active"])==2
        snapshots.append(snapshot)
    out.mkdir()
    def freeze(source:Path,target:Path) -> str:
        shutil.copy2(source,target)
        relative=str(target.relative_to(ROOT))
        plan["files_sha256"][relative]=digest(target)
        return relative
    controller=freeze(ROOT / "scripts/execute_parallel_graphgpt.py",out / "execute_parallel_graphgpt.py")
    verifier=freeze(prior / "execute_leaderboard_verification.py",out / "execute_leaderboard_verification.py")
    replay=freeze(ROOT / "scripts/replay_leaderboard_checkpoints.py",out / "replay.py")
    relative=lambda path:str(path.relative_to(ROOT))
    jobs=[]
    preserved=[]
    batch_records=[]
    schedulers=set()
    for position,(batch,variant) in enumerate(batches):
        directory=suite / "batches" / batch
        cfg=yaml.safe_load((directory / "config.yaml").read_text())
        spec=cfg["adapters"][variant]
        command=[sys.executable,"-u",str(directory / "run_variant.py"),"--config",str(directory / "config.yaml"),"--variants",variant]
        revision=f"_r{spec['revision']}" if "revision" in spec else ""
        def task(target:str,split:str,seed:int,smoke:bool) -> dict:
            run=f"{cfg['run_name']}_{variant_slug(variant)}_{target}_{split}_seed{seed}{revision}{'_smoke' if smoke else ''}"
            return dict(id=f"{batch}_{target}_{split}_{seed}{'_smoke' if smoke else ''}",batch=batch,variant=variant,
                phase="smoke" if smoke else "training",run_summary=relative(suite.parent / run / "summary.json"),
                command=[*command,"--target",target,"--split",split,"--seed",str(seed),*(["--smoke"] if smoke else [])])
        smoke_jobs=[task("rri","random",0,True),task("ppi","cold_node",0,True)]
        if position<2:
            for job,worker in zip(smoke_jobs,sorted(snapshots[position]["active"],key=lambda item:0 if item["name"]=="rri_random" else 1)):
                pid=worker["pid"]
                text=Path(f"/proc/{pid}/cmdline").read_bytes().decode().replace("\0"," ")
                assert batch+"/run_variant.py" in text and "--smoke" in text,text
                stat=Path(f"/proc/{pid}/stat").read_text().split(") ",1)[1].split()
                schedulers.add(int(stat[1]))
                preserved.append({**job,"pid":pid,"gpu":worker["gpu"],"log":worker["log"]})
        else:
            jobs.extend(smoke_jobs)
        batch_records.append(dict(name=batch,directory=relative(directory),variant=variant))
        for target,split,seed in itertools.product(cfg["scope"]["datasets"],cfg["scope"]["splits"],cfg["scope"]["seeds"]):
            job=task(target,split,seed,False)
            job["requires"]=[smoke["id"] for smoke in smoke_jobs]
            jobs.append(job)
    replay_jobs=[]
    reports=[]
    for name,variant in [("base_checkpoint_replay","GraphGPT(SMTP)"),("cfg_checkpoint_replay","CFG")]:
        report=relative(out / (name+".json"))
        reports.append(report)
        replay_jobs.append(dict(id=name,phase="verification",command=[sys.executable,"-u",replay,"--config",
            relative(suite / "remaining_extension_v2/config.yaml"),"--device","cuda","--variant",variant,"--output",report]))
    # Independent smoke checks and already completed checkpoint replay are ready
    # immediately; full protocols stay behind their own model's smoke gate.
    jobs=[*[job for job in jobs if job["phase"]=="smoke"],*replay_jobs,*[job for job in jobs if job["phase"]=="training"]]
    plan.update(parallel_directory=relative(out),parallel_jobs=jobs,preserved_workers=preserved,parallel_batches=batch_records,
        early_replay_reports=reports,verification_controller=verifier,parallel_test_record=str(suite / "parallel_queue_tests_exit.json"))
    plan["wait_for"]=[path for path in plan["wait_for"] if path not in
        {relative(suite / "extension_queue/summary.json"),relative(prior / "summary.json")}]
    plan["wait_for"].append(relative(out / "summary.json"))
    write_json(out / "plan.json",plan)
    repair=json.loads((prior / "processes.json").read_text())
    extension=json.loads((suite / "remaining_extension_v3/processes.json").read_text())
    owners=[p for p in repair["processes"] if p["name"] in {"repair","verification"}]
    owners += [p for p in extension["processes"] if p["name"]=="extension"]
    for pid in schedulers:
        text=Path(f"/proc/{pid}/cmdline").read_bytes().decode().replace("\0"," ")
        assert "execute_leaderboard_batch.py" in text and any(batch in text for batch,_ in batches[:2]),text
    for owner in owners:
        text=Path(f"/proc/{owner['pid']}/cmdline").read_bytes().decode().replace("\0"," ")
        assert any(path in text for path in ["graphgpt_width_repair_v1/execute_","remaining_extension_v3/execute_leaderboard_extension.py"]),text
    stopped=[]
    try:
        for owner in owners:
            os.kill(owner["pid"],signal.SIGSTOP)
            stopped.append(owner["pid"])
        for pid in schedulers:
            os.kill(pid,signal.SIGSTOP)
            stopped.append(pid)
        for batch,_ in batches[:2]:
            assert not (suite / "batches" / batch / "training_execution.json").exists(),"training started during migration"
        assert json.loads((suite / "final_verification/summary.json").read_text())["status"]=="waiting"
    except Exception:
        for pid in stopped:
            os.kill(pid,signal.SIGCONT)
        raise
    write_json(out / "migration.json",dict(retired_controllers=owners,retired_batch_schedulers=list(schedulers),preserved_workers=preserved))
    for pid in stopped:
        os.kill(pid,signal.SIGKILL)
    env={**os.environ,"RNA_PROJECT_ROOT":str(ROOT),"PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}","OMP_NUM_THREADS":"4"}
    processes=[]
    for name,script,arguments in [("parallel",controller,["--plan",relative(out / "plan.json")]),
        ("verification",verifier,["--config",relative(suite / "remaining_extension_v2/config.yaml"),"--plan",relative(out / "plan.json")])]:
        command=[sys.executable,"-u",script,*arguments]
        with (out / (name+"_console.log")).open("w") as log:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        processes.append(dict(name=name,pid=process.pid,command=command))
    write_json(out / "processes.json",dict(status="launched",processes=processes))
    manifest=json.loads((suite / "persistent_queue_manifest.json").read_text())
    manifest.update(parallel_queue_plan=str(out / "plan.json"),parallel_queue_processes=processes,final_verification_plan=str(out / "plan.json"))
    write_json(suite / "persistent_queue_manifest.json",manifest)
    (out / "links_report.txt").write_text(f"Frozen plan: {out / 'plan.json'}\nPreserved workers: {out / 'migration.json'}\n")
    print(json.dumps(dict(status="queued",full_runs=36,preserved_workers=[worker["pid"] for worker in preserved],processes=processes)))


if __name__=="__main__":
    main()
