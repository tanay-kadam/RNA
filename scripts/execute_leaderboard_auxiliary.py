"""Run frozen CPU evaluation stages after their recorded dependencies complete."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--kind", choices=["eps", "relens", "ensemble"], required=True)
    parser.add_argument("--variants", nargs="+")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / "results/runs" / cfg["run_name"]
    out = suite / "auxiliary" / args.name
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "execute.log")
    source = ROOT / ("scripts/run_leaderboard_eps.py" if args.kind == "eps" else "scripts/run_leaderboard_ensembles.py")
    frozen = out / "run.py"
    config = out / "config.yaml"
    if not frozen.exists():
        shutil.copy2(source, frozen)
        shutil.copy2(args.config, config)
    predecessor = ROOT / args.after
    command = [sys.executable, "-u", str(frozen), "--config", str(config)]
    if args.kind in {"relens", "ensemble"}:
        command.extend(["--variants", *(args.variants or ["RelEns"])])
    record = {"status": "waiting", "dependency": str(predecessor), "command": command,
              "frozen_script_sha256": digest(frozen), "frozen_config_sha256": digest(config)}
    write_json(out / "summary.json", record)
    LOG.info("waiting for %s", predecessor)
    while True:
        if predecessor.exists():
            state = json.loads(predecessor.read_text())["status"]
            if state == "completed":
                break
            if state == "failed":
                record.update(status="failed", reason="dependency failed")
                write_json(out / "summary.json", record)
                raise SystemExit(1)
        time.sleep(5)
    record.update(status="running")
    write_json(out / "summary.json", record)
    environment = {**os.environ, "RNA_PROJECT_ROOT": str(ROOT)}
    with (out / "console.log").open("a") as log:
        result = subprocess.run(command, cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT, check=False)
    record.update(status="completed" if result.returncode == 0 else "failed", exit_code=result.returncode)
    write_json(out / "summary.json", record)
    (out / "links_report.txt").write_text(f"Dependency: {predecessor}\nFrozen runner: {frozen}\n")
    LOG.info("finished %s: %s", args.name, record["status"])
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
