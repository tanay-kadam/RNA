"""Prepare exact protocol caches concurrently, protected by per-cache locks."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
from pathlib import Path
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def execute(command: list[str], directory: Path) -> dict:
    """Keep independent process logs and actual completion codes."""
    name = "_".join(command[-5::2])
    log = directory / (name + ".log")
    LOG.info("starting %s", name)
    with log.open("w") as handle:
        result = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT, check=False)
    LOG.info("finished %s exit=%d", name, result.returncode)
    return {"command": command, "log": str(log), "exit_code": result.returncode}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    out = ROOT / "results/runs" / cfg["run_name"] / "cache_preparation"
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "execute.log")
    commands = [[sys.executable, "-u", "scripts/cache_leaderboard_subgraphs.py", "--config", args.config,
                 "--target", target, "--split", split, "--seed", str(seed)]
                for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"])]
    with ThreadPoolExecutor(max_workers=cfg["subgraphs"]["concurrent_protocols"]) as pool:
        reports = list(pool.map(lambda command: execute(command, out), commands))
    write_json(out / "summary.json", {"status": "completed" if all(r["exit_code"] == 0 for r in reports) else "failed", "protocols": reports})
    if any(r["exit_code"] for r in reports):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
