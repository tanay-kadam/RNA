"""Freeze and execute one expanding batch without relabeling incomplete scope."""
from __future__ import annotations

import argparse
import itertools
import json
import os
from pathlib import Path
import shutil
import sys

import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.execute_meeting_matrix import execute_jobs
from scripts.run_meeting_benchmark import load_inputs, write_json
from src.utils import set_seed, setup_logging


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--variants", nargs="+")
    parser.add_argument("--skip-smoke", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    base = yaml.safe_load((ROOT / cfg["base_config"]).read_text())
    load_inputs(base)
    suite = ROOT / "results/runs" / cfg["run_name"]
    phase = suite / "batches" / args.batch
    phase.mkdir(parents=True, exist_ok=True)
    cfg["adapters"] = {name: cfg["adapters"][name] for name in cfg["adapters"]}
    names = args.variants or cfg.get("batches", {}).get(args.batch) or list(cfg["adapters"])
    from src.models.leaderboard_variants import resolve_adapter
    for name in names:
        spec = resolve_adapter(name, cfg["adapters"])
        if spec["kind"] in {"author_seal", "author_s3grl"}:
            for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"]):
                cache = ROOT / cfg["subgraphs"]["directory"] / f"{target}_{split}_seed{seed}"
                required = [cache / "train_graph/manifest.json", cache / "train_graph/cache.npz"]
                if spec.get("validation_input"):
                    required.extend([cache / "validation_input_graph/manifest.json", cache / "validation_input_graph/cache.npz"])
                if spec.get("architecture") == "sieg":
                    pair_file = cache / "train_graph" / spec.get("pair_feature_file", "pair_features.npz")
                    required.extend([pair_file.with_suffix(".json"), pair_file])
                missing = [str(file) for file in required if not file.is_file()]
                if missing:
                    raise RuntimeError(f"batch dependencies are not ready for {name}: {missing}")
    if (phase / "config.yaml").exists():
        old = yaml.safe_load((phase / "config.yaml").read_text())
        if old["adapters"] != cfg["adapters"] or old["training"] != cfg["training"]:
            raise RuntimeError("batch config changed; use a new batch identifier")
        cfg = old
    else:
        shutil.copyfile(ROOT / "scripts/run_leaderboard_variant.py", phase / "run_variant.py")
        shutil.copyfile(ROOT / "src/models/leaderboard_variants.py", phase / "adapters.py")
        cfg["adapter_module"] = str((phase / "adapters.py").relative_to(ROOT))
        (phase / "config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    cfg["training"]["threads"] = cfg["execution"]["threads"]
    setup_logging("INFO", log_file=phase / "execute.log")
    os.environ["RNA_PROJECT_ROOT"] = str(ROOT)
    command = [sys.executable, "-u", str(phase / "run_variant.py"), "--config", str(phase / "config.yaml"), "--variants", *names]
    if not args.skip_smoke:
        smoke = [{"name": "rri_random", "command": command + ["--target", "rri", "--split", "random", "--seed", "0", "--smoke"]},
                 {"name": "ppi_cold", "command": command + ["--target", "ppi", "--split", "cold_node", "--seed", "0", "--smoke"]}]
        results = execute_jobs(smoke, cfg, phase, "smoke")
        if any(r["exit_code"] for r in results):
            write_json(phase / "summary.json", {"status": "failed", "stage": "smoke", "variants": names, "shards": results})
            raise SystemExit("smoke batch failed; full batch not launched")
    jobs = [{"name": f"{target}_{split}_seed{seed}", "command": command + ["--target", target, "--split", split, "--seed", str(seed)]}
            for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"])]
    results = execute_jobs(jobs, cfg, phase, "training")
    write_json(phase / "summary.json", {"status": "completed" if all(r["exit_code"] == 0 for r in results) else "failed", "variants": names,
                                       "expected_full_runs": len(jobs) * len(names), "shards": results})
    print(json.dumps({"batch": args.batch, "status": "completed" if all(r["exit_code"] == 0 for r in results) else "failed"}))
    if any(r["exit_code"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
