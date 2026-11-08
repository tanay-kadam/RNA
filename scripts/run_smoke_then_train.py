"""Keep one GPU assigned from an experiment's smoke test through its full run."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(os.environ.get("RNA_PROJECT_ROOT",Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(ROOT))
from scripts.run_meeting_benchmark import write_json
from src.utils import set_seed


def run_pipeline(job: dict, output: Path) -> int:
    """A failed smoke prevents only its own full run; the GPU assignment is inherited."""
    state=dict(status="running",gpu=os.environ.get("CUDA_VISIBLE_DEVICES"),stages=[])
    output.mkdir(parents=True,exist_ok=True)
    for phase in ["smoke","training"]:
        stage=dict(phase=phase,status="running",command=job[phase+"_command"])
        state["stages"].append(stage)
        write_json(output / "summary.json",state)
        with (output / (phase+".log")).open("a") as log:
            result=subprocess.run(stage["command"],cwd=ROOT,env=os.environ.copy(),stdout=log,stderr=subprocess.STDOUT,check=False)
        stage.update(status="completed" if result.returncode==0 else "failed",exit_code=result.returncode)
        if result.returncode:
            state.update(status="failed",failed_stage=phase)
            write_json(output / "summary.json",state)
            return result.returncode
        write_json(output / "summary.json",state)
    state["status"]="completed"
    write_json(output / "summary.json",state)
    return 0


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--plan",required=True)
    parser.add_argument("--job",required=True)
    args=parser.parse_args()
    set_seed(0)
    plan=json.loads((ROOT / args.plan).read_text())
    job=next(item for item in plan["pipelines"] if item["id"]==args.job)
    raise SystemExit(run_pipeline(job,ROOT / plan["pipeline_directory"] / "jobs" / job["id"]))


if __name__=="__main__":
    main()
