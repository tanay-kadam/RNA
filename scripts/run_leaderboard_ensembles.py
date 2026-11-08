"""Fit native ensemble objectives using validation evidence only."""
from __future__ import annotations

import argparse
import ast
import copy
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np
from scipy.stats import rankdata
from sklearn.metrics import roc_auc_score
import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path[:0] = [str(ROOT), str(ROOT / ".leaderboard_deps"), str(ROOT / ".meeting_deps")]
from hyperopt import Trials, fmin, hp, tpe
from scripts.run_leaderboard_variant import variant_slug
from scripts.run_meeting_benchmark import digest, evaluate, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
GROUPS = {"validation": "val_pairs", "test_matched": "test_pairs", "test_uniform": "uniform_pairs",
          "ranking_positive": "ranking_positive", "ranking_negative": "ranking_negative"}


def native_objective(source: Path, kind: str, values: np.ndarray, labels: np.ndarray) -> object:
    """Extract the author objective; bind its metric to project validation AUROC."""
    notebook = json.loads(source.read_text())
    cell = next("".join(c["source"]) for c in notebook["cells"] if "def objective(" in "".join(c["source"]))
    if kind == "elgnn":
        cell = cell.replace("results.get('Hits@20')[1]", "results.get('Hits@20')[0]")
    tree = ast.parse(cell)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "objective"]
    context = {"np": np}
    if kind == "elgnn":
        positive, negative = labels == 1, labels == 0
        for i, name in enumerate(["agdn", "psg", "gidn"]):
            context[name + "_val_pos"] = values[i, positive]
            context[name + "_val_neg"] = values[i, negative]
            # The released function computes test mixtures before choosing its
            # objective. Dummy arrays ensure fitting cannot read test scores.
            context[name + "_test_pos"] = context[name + "_test_neg"] = np.zeros(1)
        def metric(evaluator, pos, neg, test_pos, test_neg):
            return {"Hits@20": (roc_auc_score(np.r_[np.ones(len(pos)), np.zeros(len(neg))], np.r_[pos, neg]), None)}
        context.update(evaluate_hits=metric, evaluator=None)
    else:
        context["eval_model"] = lambda ranks: {"mrr": float(roc_auc_score(labels, -ranks))}
    exec(compile(tree, str(source), "exec"), context)
    return context["objective"]


def empirical_ranks(validation: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Use validation score distributions as fixed, label-free rank references."""
    reference = np.sort(validation)
    left, right = np.searchsorted(reference, values, side="left"), np.searchsorted(reference, values, side="right")
    return (len(reference) - (left + right) / 2) / len(reference)


def fit_weights(spec: dict, source: Path, validation: np.ndarray, labels: np.ndarray, seed: int) -> tuple[np.ndarray, list[dict]]:
    """Run the native uniform/TPE search without accessing held-out predictions."""
    kind = spec["kind"]
    if kind == "hyperf":
        weights, incidence = hyperfusion_weights(source, validation, labels)
        value = float(roc_auc_score(labels, weights @ validation))
        return weights, [{"weights": weights.tolist(), "validation_auroc":value,
                          "validation_incidence":incidence.tolist()}]
    values = validation if kind == "elgnn" else np.stack([empirical_ranks(row, row) for row in validation])
    objective = native_objective(source, kind, values, labels)
    keys = ["x", "y", "z"] if kind == "elgnn" else [f"w_{i}" for i in range(len(values))]
    records = []
    def loss(parameters):
        weights = [parameters[key] for key in keys]
        value = -float(objective(weights)) if kind == "elgnn" else float(objective(parameters, values)["mrr"])
        records.append({"weights": weights, "validation_auroc": value})
        return -value
    space = {key: hp.uniform(key, 0, 1) for key in keys}
    fmin(loss, space, algo=tpe.suggest, max_evals=spec["trials"], trials=Trials(),
         rstate=np.random.default_rng(seed), show_progressbar=False, verbose=False)
    selected = records[int(np.argmax([r["validation_auroc"] for r in records]))]
    return np.asarray(selected["weights"]), records


def hyperfusion_weights(source: Path, validation: np.ndarray, labels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Run native fusion with validation modalities only, removing test-label access."""
    from sklearn.metrics.pairwise import pairwise_distances
    tree = ast.parse(source.read_text())
    loop = next(node for node in tree.body if isinstance(node, ast.For))
    names = lambda node: [target.id for target in node.targets if isinstance(target, ast.Name)] if isinstance(node, ast.Assign) else []
    start = next(i for i, node in enumerate(loop.body) if "d1" in names(node))
    end = next(i for i, node in enumerate(loop.body) if "A" in names(node))
    nodes = []
    for node in loop.body[start:end+1]:
        targets = names(node)
        if "d3" in targets or "d4" in targets:
            continue
        if "d" in targets:
            node.value = ast.List(elts=[ast.Name(id="d1", ctx=ast.Load()), ast.Name(id="d2", ctx=ast.Load())], ctx=ast.Load())
        if "H" in targets:
            node.value.args[0].elts[1] = ast.Constant(value=2)
        nodes.append(node)
    native = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    context = dict(np=np, pairwise_distances=pairwise_distances, val_pos=validation[:,labels==1], val_neg=validation[:,labels==0])
    exec(compile(native, str(source), "exec"), context)
    return context["A"].sum(axis=0), context["H"]


def find_bases(cfg: dict, spec: dict, target: str, split: str, seed: int) -> list[tuple[Path, dict]]:
    """Require one complete, matching protocol per explicitly named expert."""
    found = {}
    for file in (ROOT / "results/runs").glob(cfg["run_name"] + "_*/summary.json"):
        record = json.loads(file.read_text())
        name = record["variant"]
        if name in spec["experts"] and record["status"] == "completed" and not record["smoke"] and (record["target"], record["split"], record["seed"]) == (target, split, seed):
            if name in found:
                raise RuntimeError("ambiguous ensemble expert revision")
            found[name] = (file, record)
    if set(found) != set(spec["experts"]):
        raise RuntimeError(f"ensemble experts not completed: {set(spec['experts']) - set(found)}")
    return [found[name] for name in spec["experts"]]


def run_one(cfg: dict, name: str, target: str, split: str, seed: int, smoke: bool) -> dict:
    """Save native weight search, expert provenance, scores and actual status."""
    set_seed(seed)
    spec = copy.deepcopy(cfg["ensembles"][name])
    out = ROOT / "results/runs" / f"{cfg['run_name']}_{variant_slug(name)}_{target}_{split}_seed{seed}{'_smoke' if smoke else ''}"
    if (out / "summary.json").exists():
        old = json.loads((out / "summary.json").read_text())
        if old["status"] == "completed" and old["adapter"] == spec:
            return old
        raise RuntimeError("refusing to overwrite an existing ensemble attempt")
    experts = find_bases(cfg, spec, target, split, seed)
    protocol = Path(experts[0][1]["protocol"])
    p = dict(np.load(protocol / "candidates.npz"))
    p["metadata"] = json.loads((protocol / "protocol.json").read_text())
    assert digest(protocol / "candidates.npz") == p["metadata"]["candidates_sha256"]
    out.mkdir(parents=True, exist_ok=True)
    source = ROOT / "third_party/leaderboard" / spec["source"]
    repo = ROOT / "third_party/leaderboard" / spec["source"].split("/")[0]
    record = {"run_name": out.name, "variant": name, "model": name, "target": target, "split": split, "seed": seed,
        "smoke": smoke, "status": "running", "adapter": spec, "training": spec, "device": "cpu-native-objective",
        "protocol": str(protocol), "protocol_sha256": p["metadata"]["candidates_sha256"], "official_ogb_reproduction": False,
        "author_commit": subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip(),
        "code_sha256": {str(f.relative_to(ROOT)): digest(f) for f in [Path(__file__), source]},
        "expert_artifacts": [], "implementation": "Native author ensemble objective with declared validation-only project adaptation"}
    write_json(out / "summary.json", record)
    (out / "resolved_config.yaml").write_text(yaml.safe_dump({"suite": cfg, "variant": spec}, sort_keys=False))
    (out / "links_report.txt").write_text(f"Native ensemble objective: {source}\nExpert models: {spec['experts']}\n")
    started = time.time()
    try:
        predictions = []
        for file, expert in experts:
            assert expert["protocol_sha256"] == record["protocol_sha256"]
            assert digest(Path(expert["predictions"])) == expert["predictions_sha256"]
            predictions.append(dict(np.load(expert["predictions"])))
            record["expert_artifacts"].append({"variant": expert["variant"], "summary": str(file),
                "summary_sha256": digest(file), "predictions": expert["predictions"], "predictions_sha256": expert["predictions_sha256"]})
        if spec.get("expert_transform") == "sigmoid":
            from scipy.special import expit
            predictions = [{key: expit(value) for key,value in prediction.items()} for prediction in predictions]
        validation = np.stack([v["validation"].reshape(-1) for v in predictions])
        fitting = {**spec, "trials": 2} if smoke else spec
        weights, trials = fit_weights(fitting, source, validation, p["val_labels"], seed)
        codes, scores = [], []
        n = len(p["types"])
        for prediction_key, pair_key in GROUPS.items():
            queries = np.sort(p[pair_key].reshape(-1, 2), axis=1)
            values = np.stack([v[prediction_key].reshape(-1) for v in predictions])
            if spec["kind"] == "relens":
                values = np.stack([empirical_ranks(reference, value) for reference, value in zip(validation, values)])
                score = -np.average(values, weights=weights, axis=0)
            else:
                score = weights @ values
            codes.append(queries @ np.array([n, 1]))
            scores.append(score)
        all_codes, all_scores = np.concatenate(codes), np.concatenate(scores)
        unique, first = np.unique(all_codes, return_index=True)
        canonical_scores = all_scores[first]
        assert np.allclose(canonical_scores[np.searchsorted(unique, all_codes)], all_scores, atol=1e-5, rtol=1e-5)
        def scorer(queries):
            keys = np.sort(queries, axis=1) @ np.array([n, 1])
            index = np.searchsorted(unique, keys)
            assert np.array_equal(unique[index], keys)
            return canonical_scores[index]
        metrics = evaluate(scorer, p, out)
        np.savez(out / "ensemble_checkpoint.npz", weights=weights, validation_reference=validation)
        write_json(out / "weight_trials.json", {"trials": trials})
        (out / "train.log").write_text("\n".join(f"trial={i+1} validation_auroc={v['validation_auroc']:.8f}" for i,v in enumerate(trials)) + "\nCOMPLETED\n")
        record.update(status="completed", metrics=metrics, elapsed_seconds=time.time()-started,
            weights_checkpoint=str(out / "ensemble_checkpoint.npz"), weights_sha256=digest(out / "ensemble_checkpoint.npz"),
            trials_sha256=digest(out / "weight_trials.json"), model_selection={"best_trial": int(np.argmax([v["validation_auroc"] for v in trials])) + 1,
                "best_validation_auroc": max(v["validation_auroc"] for v in trials)},
            predictions=str(out / "predictions.npz"), predictions_sha256=digest(out / "predictions.npz"))
    except Exception as exc:
        record.update(status="failed", error=str(exc), traceback=traceback.format_exc())
        (out / "train.log").write_text(record["traceback"])
        LOG.exception("ensemble failed: %s", out.name)
    write_json(out / "summary.json", record)
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--variants", nargs="+", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / "results/runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "ensemble_execution.log")
    for name in args.variants:
        for target, split in [("rri", "random"), ("ppi", "cold_node")]:
            assert run_one(cfg, name, target, split, 0, True)["status"] == "completed", "ensemble smoke failed"
        for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"]):
            report = run_one(cfg, name, target, split, seed, False)
            LOG.info("%s %s/%s/seed%d: %s", name, target, split, seed, report["status"])
            if report["status"] != "completed":
                raise SystemExit(1)


if __name__ == "__main__":
    main()
