"""Aggregate multiple seeded scripts/train_kg.py runs into mean +/- std tables.

Reads <results_dir>/runs/<run_name>/train_kg_summary.json for each run and
writes <results_dir>/tables/<out_name>.json (raw mean/std/n per model x
split@scheme x metric) and a human-readable <out_name>.md.

Usage:
    python scripts/aggregate_seeds.py --runs rna_rna_seed0 rna_rna_seed1 rna_rna_seed2 --out-name random_split
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev
from typing import Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils import get_logger, setup_logging  # noqa: E402

LOG = get_logger(__name__)

_SKIP_KEYS = {"primary_neg_scheme"}


def _load_summary(run_dir: Path) -> dict:
    path = run_dir / "train_kg_summary.json"
    if not path.exists():
        raise SystemExit(f"missing {path}; run scripts/train_kg.py first")
    return json.loads(path.read_text("utf-8"))


MetricValues = Dict[str, Dict[str, Dict[str, List[float]]]]


def collect_metric_values(summaries: List[dict]) -> MetricValues:
    """model -> "split@scheme" -> metric_name -> [values across seeds]."""
    out: MetricValues = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for summary in summaries:
        for model_name, res in summary.get("results", {}).items():
            for key, metrics in res.items():
                if key in _SKIP_KEYS or not isinstance(metrics, dict):
                    continue
                for metric_name, value in metrics.items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        out[model_name][key][metric_name].append(float(value))
    return out


def mean_std(values: List[float]) -> Optional[Dict[str, float]]:
    if not values:
        return None
    m = mean(values)
    s = pstdev(values) if len(values) > 1 else 0.0
    return {"mean": round(m, 4), "std": round(s, 4), "n": len(values)}


def _render_markdown(out_name: str, seeds: List[object], agg: MetricValues) -> str:
    lines = [f"# {out_name} ({len(seeds)} seeds: {seeds})", ""]
    all_keys = sorted({key for schemes in agg.values() for key in schemes})
    for key in all_keys:
        lines.append(f"## {key}")
        lines.append("")
        metric_names = sorted({m for schemes in agg.values() for m in schemes.get(key, {})})
        lines.append("| model | " + " | ".join(metric_names) + " |")
        lines.append("|---|" + "---|" * len(metric_names))
        for model in sorted(agg):
            row = [model]
            for m in metric_names:
                vals = agg[model].get(key, {}).get(m)
                cell = mean_std(vals) if vals else None
                row.append(f"{cell['mean']:.3f} +/- {cell['std']:.3f}" if cell else "n/a")
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", nargs="+", required=True,
                        help="run_name(s) under <results_dir>/runs/, one per seed")
    parser.add_argument("--results-dir", default=str(REPO_ROOT / "results"))
    parser.add_argument("--out-name", required=True)
    args = parser.parse_args()

    setup_logging("INFO")
    results_dir = Path(args.results_dir)
    run_dirs = [results_dir / "runs" / name for name in args.runs]
    summaries = [_load_summary(d) for d in run_dirs]
    seeds = [s.get("seed") for s in summaries]
    if len(set(seeds)) < len(seeds) and any(s is not None for s in seeds):
        LOG.warning("duplicate seeds among aggregated runs: %s", seeds)
    LOG.info("aggregating %d runs: %s (seeds=%s)", len(summaries), args.runs, seeds)

    agg = collect_metric_values(summaries)

    out_dir = results_dir / "tables"
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "runs": args.runs,
        "seeds": seeds,
        "n_seeds": len(summaries),
        "aggregate": {
            model: {
                key: {m: mean_std(v) for m, v in metrics.items()}
                for key, metrics in schemes.items()
            }
            for model, schemes in agg.items()
        },
    }
    json_path = out_dir / f"{args.out_name}.json"
    json_path.write_text(json.dumps(payload, indent=2), "utf-8")
    md_path = out_dir / f"{args.out_name}.md"
    md_path.write_text(_render_markdown(args.out_name, seeds, agg), "utf-8")

    print(f"\n==== Aggregated {len(summaries)} seeds -> {args.out_name} ====")
    print(f"seeds: {seeds}")
    print(f"json  -> {json_path}")
    print(f"table -> {md_path}")


if __name__ == "__main__":
    main()
