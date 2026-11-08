"""Run independent smoke-to-training pipelines, preserving in-flight smoke workers."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(os.environ.get("RNA_PROJECT_ROOT",Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(ROOT))
from scripts.execute_meeting_matrix import available_gpus
from scripts.execute_parallel_graphgpt import process_alive
from scripts.run_meeting_benchmark import digest,write_json
from src.utils import get_logger,set_seed,setup_logging

LOG=get_logger(__name__)


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--plan",required=True)
    args=parser.parse_args()
    set_seed(0)
    plan=json.loads((ROOT / args.plan).read_text())
    out=ROOT / plan["pipeline_directory"]
    setup_logging("INFO",log_file=out / "execute.log")
    for relative,expected in plan["files_sha256"].items():
        assert digest(ROOT / relative)==expected,relative
    jobs={job["id"]:job for job in plan["pipelines"]}
    pending=[jobs[name] for name in plan["pending_pipeline_ids"]]
    external=list(plan["preserved_pipeline_smokes"])
    preserved=list(plan.get("preserved_pipeline_workers", []))
    active=[]
    finished=list(plan.get("previous_finished", []))
    def launch(job:dict,gpu:int,existing_smoke:bool=False) -> None:
        if existing_smoke:
            command=job["training_command"]
        else:
            command=[sys.executable,"-u",plan["pipeline_worker"],"--plan",args.plan,"--job",job["id"]]
        env={**os.environ,"RNA_PROJECT_ROOT":str(ROOT),"CUDA_VISIBLE_DEVICES":str(gpu),
             "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}","OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4"}
        handle=(out / (job["id"]+".log")).open("a")
        process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=handle,stderr=subprocess.STDOUT)
        active.append(dict(id=job["id"],batch=job["batch"],variant=job["variant"],phase="training" if existing_smoke else "smoke_then_training",
            gpu=gpu,pid=process.pid,command=command,process=process,handle=handle,
            smoke_summary=job["smoke_summary"],run_summary=job["run_summary"],same_gpu_continuation=existing_smoke))
        LOG.info("started %s on GPU %d: %s",job["id"],gpu,"full training after its preserved smoke" if existing_smoke else "smoke then full training")
    while pending or external or preserved or active:
        for item in preserved[:]:
            if not process_alive(item["pid"]):
                path=ROOT / item["run_summary"]
                record=json.loads(path.read_text()) if path.exists() else {}
                finished.append({**item,"exit_code":0 if record.get("status")=="completed" else 1})
                preserved.remove(item)
        for item in external[:]:
            if not process_alive(item["pid"]):
                path=ROOT / item["run_summary"]
                record=json.loads(path.read_text()) if path.exists() else {}
                job=jobs[item["pipeline_id"]]
                if record.get("status")=="completed":
                    launch(job,item["gpu"],existing_smoke=True)
                else:
                    finished.append(dict(id=job["id"],batch=job["batch"],variant=job["variant"],exit_code=1,failed_stage="smoke",smoke_summary=item["run_summary"]))
                external.remove(item)
        for item in active[:]:
            code=item["process"].poll()
            if code is not None:
                item["handle"].close()
                record={key:value for key,value in item.items() if key not in {"process","handle"}}
                record.update(exit_code=code)
                finished.append(record)
                active.remove(item)
                LOG.info("%s exited %d",item["id"],code)
        free=sorted(available_gpus()-{item["gpu"] for item in [*external,*preserved,*active]})
        for gpu,job in zip(free,pending[:]):
            launch(job,gpu)
            pending.remove(job)
        snapshot=[{key:value for key,value in item.items() if key not in {"process","handle"}} for item in active]
        write_json(out / "summary.json",dict(status="running",active=snapshot,preserved_smokes=external,preserved_workers=preserved,pending=pending,finished=finished))
        write_json(out.parent / "extension_queue/summary.json",dict(status="running",active_stage="individual_smoke_then_training",
            pipeline_summary=str(out / "summary.json"),active_jobs=len(active)+len(external)+len(preserved),pending_jobs=len(pending)))
        for batch in plan["parallel_batches"]:
            completed=[record for record in finished if record["batch"]==batch["name"]]
            if len(completed)==12:
                write_json(ROOT / batch["directory"] / "summary.json",dict(status="completed" if all(item["exit_code"]==0 for item in completed) else "failed",
                    variants=[batch["variant"]],expected_full_runs=12,shards=completed,pipeline_plan=args.plan))
        if pending or external or preserved or active:
            time.sleep(5)
    status="completed" if all(item["exit_code"]==0 for item in finished) else "failed"
    write_json(out / "summary.json",dict(status=status,active=[],pending=[],finished=finished))
    write_json(out.parent / "extension_queue/summary.json",dict(status=status,active_stage=None,pipeline_summary=str(out / "summary.json")))


if __name__=="__main__":
    main()
