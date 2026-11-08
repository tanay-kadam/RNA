"""Admit independent GraphGPT protocols through one GPU scheduler after smoke gates."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(ROOT))
from scripts.execute_meeting_matrix import available_gpus
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def process_alive(pid: int) -> bool:
    """Zombie processes have released GPU resources and are terminal."""
    path=Path(f"/proc/{pid}/stat")
    return path.exists() and path.read_text().split(") ",1)[1].split()[0] != "Z"


def ready_jobs(jobs: list[dict], finished: list[dict]) -> tuple[list[dict], list[dict]]:
    """Full protocols require all smoke outcomes for their own model to pass."""
    ready,blocked=[],[]
    for job in jobs:
        required=job.get("requires",[])
        outcomes={item["id"]:item["exit_code"] for item in finished}
        if any(name in outcomes and outcomes[name] != 0 for name in required):
            blocked.append(job)
        elif all(name in outcomes for name in required):
            ready.append(job)
    return ready,blocked


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--plan",required=True)
    args=parser.parse_args()
    plan=json.loads((ROOT / args.plan).read_text())
    set_seed(0)
    out=ROOT / plan["parallel_directory"]
    setup_logging("INFO",log_file=out / "execute.log")
    for relative,expected in plan["files_sha256"].items():
        assert digest(ROOT / relative)==expected,relative
    pending=list(plan["parallel_jobs"])
    external=list(plan["preserved_workers"])
    active=[]
    finished=[]
    blocked=[]
    while pending or active or external:
        for item in external[:]:
            if not process_alive(item["pid"]):
                path=ROOT / item["run_summary"]
                record=json.loads(path.read_text()) if path.exists() else {}
                finished.append({**item,"exit_code":0 if record.get("status")=="completed" else 1})
                external.remove(item)
        for item in active[:]:
            code=item["process"].poll()
            if code is not None:
                item["handle"].close()
                report={key:value for key,value in item.items() if key not in {"process","handle"}}
                report.update(exit_code=code,finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))
                finished.append(report)
                active.remove(item)
                LOG.info("%s exited %d",item["id"],code)
        ready,new_blocked=ready_jobs(pending,finished)
        for item in new_blocked:
            pending.remove(item)
            blocked.append({**item,"reason":"required smoke test failed"})
        free=sorted(available_gpus()-{item["gpu"] for item in [*active,*external]})
        for gpu,job in zip(free,ready):
            env={**os.environ,"CUDA_VISIBLE_DEVICES":str(gpu),"RNA_PROJECT_ROOT":str(ROOT),
                 "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}","OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4"}
            log=out / (job["id"]+".log")
            handle=log.open("a")
            process=subprocess.Popen(job["command"],cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=handle,stderr=subprocess.STDOUT)
            active.append({**job,"gpu":gpu,"pid":process.pid,"log":str(log),"process":process,"handle":handle,
                           "started_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})
            pending.remove(job)
            LOG.info("started %s on GPU %d PID %d",job["id"],gpu,process.pid)
        snapshot=[{key:value for key,value in item.items() if key not in {"process","handle"}} for item in active]
        write_json(out / "summary.json",dict(status="running",pending=pending,active=snapshot,preserved_workers=external,finished=finished,blocked=blocked))
        write_json(out.parent / "extension_queue/summary.json",dict(status="running",active_stage="parallel_graphgpt",
            parallel_summary=str(out / "summary.json"),active_jobs=len(snapshot)+len(external),pending_jobs=len(pending)))
        for batch in plan["parallel_batches"]:
            for phase in ["smoke","training"]:
                items=[item for item in finished if item.get("batch")==batch["name"] and item["phase"]==phase]
                live=[item for item in [*snapshot,*external] if item.get("batch")==batch["name"] and item["phase"]==phase]
                queued=[item for item in pending if item.get("batch")==batch["name"] and item["phase"]==phase]
                write_json(ROOT / batch["directory"] / (phase+"_execution.json"),dict(phase=phase,status="running" if live or queued else "completed",active=live,pending=len(queued),finished=items))
            trained=[item for item in finished if item.get("batch")==batch["name"] and item["phase"]=="training"]
            denied=[item for item in blocked if item.get("batch")==batch["name"]]
            if len(trained)+len(denied)==12:
                write_json(ROOT / batch["directory"] / "summary.json",dict(status="completed" if not denied and all(item["exit_code"]==0 for item in trained) else "failed",
                    variants=[batch["variant"]],expected_full_runs=12,shards=trained,blocked=denied,parallel_plan=args.plan))
        if pending or active or external:
            time.sleep(5)
    suite=out.parent
    replays={}
    for path in [suite / "checkpoint_replays_cuda.json",*(ROOT / path for path in plan["early_replay_reports"])]:
        if path.exists():
            for record in json.loads(path.read_text())["reports"]:
                if record["status"]=="passed":
                    replays[record["run_name"]]=record
    write_json(suite / "checkpoint_replays_cuda.json",dict(status="passed_for_completed_snapshot",reports=list(replays.values())))
    status="completed" if not blocked and all(item["exit_code"]==0 for item in finished) else "failed"
    write_json(out / "summary.json",dict(status=status,
        finished=finished,blocked=blocked,early_checkpoint_replays_merged=len(replays),pending=[],active=[]))
    write_json(out.parent / "extension_queue/summary.json",dict(status=status,active_stage=None,parallel_summary=str(out / "summary.json")))


if __name__ == "__main__":
    main()
