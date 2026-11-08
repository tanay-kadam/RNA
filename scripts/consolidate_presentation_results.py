"""Consolidate audited experiment artifacts into reproducible presentation data."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed

LOG = get_logger(__name__)
WORK = ROOT / "results/presentation_20261029"
SOURCES = WORK / "sources/results/runs"
OUTPUT = ROOT / "docs/completed_experiments"
DISPLAY = {"ncn":"NCN", "buddy":"BUDDY", "elph":"ELPH", "gcn":"GCN", "sage":"GraphSAGE", "rgcn":"R-GCN", "hgt":"HGT-style", "mlp":"Sequence MLP", "common_neighbor":"Common neighbors", "adamic_adar":"Adamic-Adar", "resource_allocation":"Resource allocation", "matrix_factorization":"Matrix factorization", "jaccard":"Jaccard", "complex":"ComplEx", "distmult":"DistMult", "rotate":"RotatE", "transe":"TransE", "deepwalk":"DeepWalk", "node2vec":"Node2Vec", "popularity":"Popularity"}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def estimate(values: list[float]) -> dict:
    return dict(mean=statistics.mean(values), sd=statistics.stdev(values) if len(values)>1 else 0., seeds=values)


def main() -> None:
    set_seed(0)
    OUTPUT.mkdir(exist_ok=True, parents=True)
    base = read(SOURCES / "meeting_linkpred_20261022/audited_results.json")
    suite = SOURCES / "leaderboard_variants_20261024"
    final = read(suite / "final_verification/summary.json")
    audit = read(suite / "final_verification/audit_final.json")
    coverage = read(suite / "coverage.json")
    assert base["status"] == "passed" and final["status"] == "completed"
    groups = defaultdict(list)
    per_seed = []
    records = {}
    for checked in audit["records"]:
        path = SOURCES / checked["run_name"] / "summary.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == checked["summary_sha256"]
        row = read(path)
        assert row["status"] == "completed" and not row["smoke"]
        metrics = row["metrics"]
        values = dict(validation_auroc=metrics["validation"]["auroc"], auroc=metrics["test_matched"]["auroc"],
            average_precision=metrics["test_matched"]["average_precision"], f1=metrics["test_matched"]["f1_validation_threshold"],
            uniform_auroc=metrics["test_uniform"]["auroc"], mrr=metrics["ranking"].get("mrr"),
            hits_at_10=metrics["ranking"].get("hits_at_10"), elapsed_seconds=row["elapsed_seconds"])
        spec = row.get("adapter", {})
        record = dict(suite="expansion", model=row["variant"], target=row["target"], split=row["split"], context="target_only",
            seed=row["seed"], run_name=row["run_name"], validation_input=bool(spec.get("validation_input")), **values)
        per_seed.append(record)
        groups[(row["variant"], row["target"], row["split"])].append(record)
        records[row["run_name"]] = row
    expansion = []
    for (name,target,split), rows in sorted(groups.items()):
        rows.sort(key=lambda row:row["seed"])
        assert [row["seed"] for row in rows] == [0,1,2]
        expansion.append(dict(suite="expansion", model=name, label=name, target=target, split=split, context="target_only", n=3,
            validation_input=rows[0]["validation_input"], run_names=[row["run_name"] for row in rows],
            metrics={key:estimate([row[key] for row in rows]) for key in values if all(row[key] is not None for row in rows)}))
    core = [{**row, "suite":"core", "label":DISPLAY.get(row["model"],row["model"]), "validation_input":False} for row in base["aggregation"]]
    comparison = [row for row in core if row["context"]=="target_only"] + expansion
    winners, top = [], []
    for target in ["rri","ppi"]:
        for split in ["random","cold_node"]:
            rows = sorted([row for row in comparison if row["target"]==target and row["split"]==split and not row["validation_input"]], key=lambda row:-row["metrics"]["validation_auroc"]["mean"])
            winners.append(rows[0]);top.append(dict(target=target,split=split,rows=rows[:8]))
    graphgpt = [row for row in expansion if row["model"].startswith("GraphGPT")]
    diagnostics = read(SOURCES / "meeting_linkpred_20261022/diagnostics.json")
    data = dict(date="29 October 2026", base=base, diagnostics=diagnostics, core=core, expansion=expansion,
        comparison=comparison, winners=winners, top=top, graphgpt=graphgpt, coverage=coverage,
        final_verification=final, expansion_audit=dict(completed_runs_verified=audit["completed_runs_verified"], checkpoint_replay_status=audit["checkpoint_replay_status"]),
        feature_coverage=read(SOURCES / "meeting_linkpred_20261022/feature_coverage.json"),
        protein_features=read(SOURCES / "meeting_linkpred_20261022/protein_feature_coverage.json") if (SOURCES / "meeting_linkpred_20261022/protein_feature_coverage.json").exists() else None,
        not_applicable=[row for row in coverage["variants"] if row["project_status"]=="not_applicable"])
    histories = []
    for chosen in winners:
        for seed in [0,1,2]:
            name = next((name for name in chosen.get("run_names",[]) if records[name]["seed"]==seed),None)
            if name is None:
                name=f"meeting_linkpred_20261022_{chosen['target']}_{chosen['split']}_target_only_{chosen['model']}_seed{seed}"
            history = SOURCES / name / "history.json"
            if history.exists():
                entries = read(history)["epochs"]
                histories.append(dict(target=chosen["target"], split=chosen["split"], model=chosen["label"], seed=seed,
                    values=[item["validation_auroc"] for item in entries], losses=[item["train_loss"] for item in entries], run_name=name))
    data["histories"] = histories
    (WORK / "build/deck_data.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    metric_names=["validation_auroc","auroc","average_precision","f1","uniform_auroc","mrr","hits_at_10","elapsed_seconds"]
    with (OUTPUT / "all_aggregate_results.csv").open("w",newline="",encoding="utf-8-sig") as f:
        columns=["suite","model","target","split","context","n","validation_input"]+[f"{metric}_{stat}" for metric in metric_names for stat in ["mean","sd"]]
        writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader()
        for row in core+expansion:
            writer.writerow({**{key:row.get(key) for key in columns[:7]},**{f"{metric}_{stat}":row["metrics"].get(metric,{}).get(stat) for metric in metric_names for stat in ["mean","sd"]}})
    with (OUTPUT / "leaderboard_per_seed_results.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=list(per_seed[0]));writer.writeheader();writer.writerows(per_seed)
    concise = dict(expansion_methods=len(groups)//4, expansion_runs=len(per_seed), base_runs=base["completed_runs"],
        coverage=coverage["status_counts"], winners=[dict(target=row["target"],split=row["split"],model=row["label"],validation=row["metrics"]["validation_auroc"],test=row["metrics"]["auroc"],AP=row["metrics"]["average_precision"],MRR=row["metrics"].get("mrr")) for row in winners],
        budgets=Counter(records[name].get("effective_training",{}).get("epochs","other") for name in records))
    (WORK / "build/findings.json").write_text(json.dumps(concise,indent=2),encoding="utf-8")
    print(json.dumps(concise,indent=2))


if __name__ == "__main__":
    main()
