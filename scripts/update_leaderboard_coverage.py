"""Trace every named variant to completed runs, active attempts or unmet scope."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import sys

import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
from src.utils import set_seed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / "results/runs" / cfg["run_name"]
    inventory = json.loads((suite / "inventory.json").read_text())
    old_audit = json.loads((ROOT / cfg["previous_suite"] / "audit_summary.json").read_text())
    assert old_audit["status"] == "passed"
    wanted = {(target, split, seed) for target in cfg["scope"]["datasets"] for split in cfg["scope"]["splits"] for seed in cfg["scope"]["seeds"]}
    latest, attempts = defaultdict(dict), defaultdict(list)
    for path in sorted(suite.parent.glob(cfg["run_name"] + "_*/summary.json")):
        r = json.loads(path.read_text())
        attempts[r["variant"]].append({"run_name": r["run_name"], "status": r["status"], "smoke": r["smoke"], "summary": str(path), "error": r.get("error")})
        if r["smoke"] or r["status"] != "completed":
            continue
        key = (r["target"], r["split"], r["seed"])
        previous = latest[r["variant"]].get(key)
        if previous is not None:
            raise RuntimeError(f"ambiguous duplicate completed full runs for {r['variant']}/{key}; select a declared revision explicitly")
        latest[r["variant"]][key] = r
    coverage = []
    for variant in inventory["variants"]:
        name = variant["method"]
        result_name = cfg.get("result_name_aliases", {}).get(name, name)
        row = {**variant, "result_name": result_name, "project_status": "pending_adapter", "completed_protocols": 0, "expected_protocols": len(wanted), "run_names": [], "attempts": attempts[result_name]}
        if name in cfg.get("not_applicable", {}):
            row.update(project_status="not_applicable", reason=cfg["not_applicable"][name]["reason"], source=cfg["not_applicable"][name]["source"],
                       authorization="User chose: Mark not applicable to RNA/PPI for variants requiring missing inputs.")
        elif result_name in latest:
            selected = latest[result_name]
            assert set(selected) <= wanted
            row.update(project_status="completed_pending_audit" if set(selected) == wanted else "partially_completed",
                       completed_protocols=len(selected), run_names=[selected[k]["run_name"] for k in sorted(selected)])
        elif name in cfg.get("prior_project_methods", {}):
            model = cfg["prior_project_methods"][name]
            verified = []
            for target, split, seed in sorted(wanted):
                folder = ROOT / cfg["previous_suite"]
                path = folder.parent / f"{folder.name}_{target}_{split}_target_only_{model}_seed{seed}" / "summary.json"
                record = json.loads(path.read_text())
                assert record["status"] == "completed" and not record["smoke"]
                verified.append(record["run_name"])
            row.update(project_status="completed_prior_audited", completed_protocols=len(verified), run_names=verified,
                       implementation_note="Reuse of the explicitly documented project adaptation and fixed-budget settings from the audited 20-method suite; not original OGB settings or a score reproduction.")
        elif any(a["status"] == "running" for a in attempts[result_name]):
            row["project_status"] = "running"
        elif attempts[result_name]:
            row["project_status"] = "smoke_only_or_failed"
        coverage.append(row)
    counts = Counter(r["project_status"] for r in coverage)
    entry_coverage = []
    by_name = {row["method"]: row for row in coverage}
    for entry in inventory["entries"]:
        parent = by_name[entry["method"]]
        name = cfg.get("entry_result_aliases", {}).get(entry["entry_id"], parent["result_name"])
        selected = latest.get(name, {})
        status = parent["project_status"]
        if name != parent["result_name"]:
            status = "completed_pending_audit" if set(selected) == wanted else "partially_completed" if selected else "pending_adapter"
        entry_coverage.append({"entry_id": entry["entry_id"], "leaderboard_method": entry["method"], "dataset": entry["dataset"],
            "result_name": name, "project_status": status, "completed_protocols": len(selected) if name in latest else parent["completed_protocols"] if name == parent["result_name"] else 0,
            "expected_protocols": len(wanted), "run_names": [selected[k]["run_name"] for k in sorted(selected)] if selected else parent["run_names"] if name == parent["result_name"] else [],
            "official_ogb_reproduction": False})
    for row in coverage:
        entries = [entry for entry in entry_coverage if entry["leaderboard_method"] == row["method"]]
        row["entry_status_counts"] = dict(Counter(entry["project_status"] for entry in entries))
        if row["project_status"].startswith("completed") and any(entry["project_status"] not in {"completed_pending_audit", "completed_prior_audited", "not_applicable"} for entry in entries):
            row["project_status"] = "partially_completed_entry_settings"
    counts = Counter(r["project_status"] for r in coverage)
    result = {"run_name": cfg["run_name"], "status": "in_progress", "named_variants": len(coverage), "leaderboard_entries": inventory["entry_count"],
              "status_counts": dict(counts), "new_full_runs_completed": sum(len(v) for v in latest.values()),
              "all_applicable_variants_completed": all(r["project_status"] in {"completed_prior_audited", "completed_pending_audit", "not_applicable"} for r in coverage),
              "all_new_results_audited": False, "entry_status_counts": dict(Counter(entry["project_status"] for entry in entry_coverage)), "entries": entry_coverage, "variants": coverage}
    (suite / "coverage.json").write_text(json.dumps(result, indent=2))
    (suite / "summary.json").write_text(json.dumps({k: result[k] for k in result if k not in {"variants", "entries"}}, indent=2))
    print(json.dumps({k: result[k] for k in result if k not in {"variants", "entries"}}))


if __name__ == "__main__":
    main()
