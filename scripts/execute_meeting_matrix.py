"""Schedule the declared experiment matrix on idle SSH GPUs and record exits."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.run_meeting_benchmark import load_inputs, prepare_target, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def prepare_protocol(job: tuple[str, str, int, str]) -> str:
    """Prepare one uniquely owned protocol before GPU workers read it."""
    target, split, seed, config_path = job
    cfg = yaml.safe_load(Path(config_path).read_text())
    data, _, _ = load_inputs(cfg)
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    protocol = prepare_target(cfg, data, target, split, seed, suite)
    return str(protocol["path"])


def available_gpus() -> set[int]:
    """Use idle GPUs without stopping or reconfiguring existing processes."""
    result = subprocess.check_output(["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu", "--format=csv,noheader,nounits"], text=True)
    available = set()
    for line in result.splitlines():
        index, memory, utilization = [int(item.strip()) for item in line.split(",")]
        if memory < 256 and utilization < 10:
            available.add(index)
    return available


def execute_jobs(jobs: list[dict], cfg: dict, suite: Path, phase: str) -> list[dict]:
    """Run one process per GPU and retain the exact command and exit code."""
    queue = list(jobs)
    active, finished = [], []
    gpu_ids = set(cfg["execution"]["gpus"])
    maximum = cfg["execution"]["max_concurrent_jobs"]
    last_log = 0.
    while queue or active:
        for item in active[:]:
            code = item["process"].poll()
            if code is not None:
                item["handle"].close()
                record = {key: value for key, value in item.items() if key not in {"process", "handle"}}
                record.update(exit_code=code, status="completed" if code == 0 else "failed", finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                finished.append(record)
                active.remove(item)
                LOG.info("%s shard %s exited %d", phase, record["name"], code)
        free = sorted((available_gpus() & gpu_ids) - {item["gpu"] for item in active})
        while queue and free and len(active) < maximum:
            job = queue.pop(0)
            gpu = free.pop(0)
            env = os.environ.copy()
            env["CUDA_VISIBLE_DEVICES"] = str(gpu)
            env["PYTHONPATH"] = str(ROOT / ".meeting_deps")
            env["OMP_NUM_THREADS"] = str(cfg["training"]["threads"])
            env["MKL_NUM_THREADS"] = str(cfg["training"]["threads"])
            log = suite / "shards" / f"{phase}_{job['name']}.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            handle = log.open("a")
            process = subprocess.Popen(job["command"], cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT)
            active.append({**job, "gpu": gpu, "pid": process.pid, "process": process, "handle": handle,
                           "log": str(log), "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            LOG.info("%s starting %s on GPU %d, PID %d", phase, job["name"], gpu, process.pid)
        progress = {"phase": phase, "status": "running" if active or queue else "completed", "pending": len(queue),
                    "active": [{key: value for key, value in item.items() if key not in {"process", "handle"}} for item in active], "finished": finished}
        write_json(suite / f"{phase}_execution.json", progress)
        if time.time() - last_log >= 30:
            LOG.info("%s: %d finished, %d active, %d pending", phase, len(finished), len(active), len(queue))
            last_log = time.time()
        if active or queue:
            time.sleep(5)
    return finished


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--skip-smoke", action="store_true")
    args = parser.parse_args()
    config_path = str(Path(args.config).resolve())
    cfg = yaml.safe_load(Path(config_path).read_text())
    set_seed(cfg["seed"])
    load_inputs(cfg)
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "execute_matrix.log")
    config_path = str(suite / "execution_config.yaml")
    Path(config_path).write_text(yaml.safe_dump(cfg, sort_keys=False))
    python = sys.executable
    base = [python, "-u", "scripts/run_meeting_benchmark.py", "--config", config_path]
    jobs = list(itertools.product(["rri", "ppi"], cfg["experiments"]["splits"], cfg["experiments"]["seeds"]))
    protocol_jobs = [(target, split, seed, config_path) for target, split, seed in jobs]
    protocol_jobs.extend(("rpi", "random", seed, config_path) for seed in cfg["experiments"]["seeds"])
    LOG.info("preparing %d saved protocols", len(protocol_jobs))
    with ProcessPoolExecutor(max_workers=4) as pool:
        for path in pool.map(prepare_protocol, protocol_jobs):
            LOG.info("protocol ready: %s", path)
    if not args.skip_smoke:
        smoke = [{"name": "joint_rri", "command": base + ["--smoke", "--targets", "rri", "--splits", "random", "--seeds", "0", "--contexts", "joint", "--models", "gcn", "sage", "rgcn", "hgt"]},
                 {"name": "unified_rgcn", "command": [python, "-u", "scripts/run_meeting_multitask.py", "--config", config_path, "--model", "rgcn", "--seed", "0", "--smoke"]}]
        results = execute_jobs(smoke, cfg, suite, "matrix_smoke")
        if any(item["exit_code"] != 0 for item in results):
            raise SystemExit("matrix smoke failed; full runs were not launched")
    full = [{"name": f"{target}_{split}_seed{seed}", "command": base + ["--targets", target, "--splits", split, "--seeds", str(seed)]} for target, split, seed in jobs]
    results = execute_jobs(full, cfg, suite, "controlled")
    unified = [{"name": f"{model}_seed{seed}", "command": [python, "-u", "scripts/run_meeting_multitask.py", "--config", config_path, "--model", model, "--seed", str(seed)]}
               for model, seed in itertools.product(cfg["multitask"]["models"], cfg["experiments"]["seeds"])]
    results += execute_jobs(unified, cfg, suite, "unified")
    failures = [r for r in results if r["exit_code"] != 0]
    write_json(suite / "execution_summary.json", {"status": "completed" if not failures else "failed", "shards": results,
        "expected_controlled_runs": len(jobs) * (len(cfg["experiments"]["models"]) + 2 * len(cfg["experiments"]["joint_models"])),
        "expected_unified_runs": len(unified), "failed_shards": len(failures)})
    if failures:
        raise SystemExit("one or more experiment shards failed; inspect preserved logs")
    print(json.dumps({"status": "completed", "shards": len(results)}))


if __name__ == "__main__":
    main()
