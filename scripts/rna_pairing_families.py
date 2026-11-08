"""Strong model-family references selected before final-test feature construction."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.develop_rna_pairing import (feature_bank, load_development, score, suite_path, trial_path)
from scripts.queue_protein_context_transfer_v2 import idle_gpus
from scripts.run_protein_context_transfer import check_plan, digest, prediction_metrics, write_json
from scripts.verify_protein_context_transfer_v3 import validate_validation_ap
from src.models.rna_pairing import PairingPredictor, pairing_channels
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def tree_path(cfg: dict[str, Any], condition: str, seed: int) -> Path:
    """Keep standard tree reference trials separate from the neural trials."""
    return suite_path(cfg).parent / f"{cfg['run_name']}_{condition}_hist_seed{seed}"


def classifier_inputs(x: np.ndarray, pairs: np.ndarray, channels: np.ndarray) -> np.ndarray:
    """Use symmetric RNA-FM/unary pair features and the identical pairing channels."""
    a, b = x[pairs[:, 0]], x[pairs[:, 1]]
    return np.concatenate([a * b, np.abs(a - b), channels], axis=1)


def tree_train(cfg: dict[str, Any], condition: str, seed: int) -> dict[str, Any]:
    """Fit a fixed strong reference using train labels and validation selection only."""
    suite = suite_path(cfg)
    if (suite / "family_selection.json").exists():
        raise RuntimeError("family selection is locked")
    plan = json.loads((suite / "plan.json").read_text());check_plan(plan)
    run = tree_path(cfg, condition, seed)
    if (run / "summary.json").exists():
        r = json.loads((run / "summary.json").read_text())
        if r["status"] == "trained" and digest(run / "checkpoint.joblib") == r["checkpoint_sha256"]:
            return r
        raise RuntimeError("existing reference attempt retained")
    run.mkdir(parents=True, exist_ok=True);setup_logging("INFO", log_file=run / "train.log");set_seed(seed)
    started = time.time()
    protocol = dict(np.load(suite / "protocol.npz"));inputs = dict(np.load(suite / "inputs.npz"));features = dict(np.load(suite / "development_features.npz"))
    arrays = {phase: classifier_inputs(inputs["x"], protocol[phase + "_pairs"], pairing_channels(features[phase + "_observed"], features[phase + "_decoys"], condition)) for phase in ["train", "val"]}
    model = HistGradientBoostingClassifier(max_iter=150, max_leaf_nodes=7, l2_regularization=1., early_stopping=False, random_state=seed)
    model.fit(arrays["train"], protocol["train_labels"])
    val = model.predict_proba(arrays["val"])[:, 1]
    joblib.dump(model, run / "checkpoint.joblib")
    record = {"status": "trained", "family": "hist", "condition": condition, "seed": seed,
        "validation_ap": float(average_precision_score(protocol["val_labels"], val)), "test_evaluated": False,
        "checkpoint_sha256": digest(run / "checkpoint.joblib"), "config_sha256": plan["config_sha256"],
        "protocol_sha256": digest(suite / "protocol.npz"), "source_sha256": digest(Path(__file__)),
        "implementation": "standard scikit-learn reference; custom project pairing features", "device": "cpu",
        "parameters": model.get_params(), "elapsed_seconds": time.time() - started}
    write_json(run / "summary.json", record)
    write_json(run / "history.json", {"iterations": int(model.n_iter_), "training_only": True, "early_stopping": False})
    (run / "resolved_config.yaml").write_text(yaml.safe_dump({**cfg, "reference": record}, sort_keys=False))
    (run / "links_report.txt").write_text(f"Feature protocol: {suite / 'protocol.json'}\nFamily plan: docs/rna_pairing_family_selection.md\nTest remains closed.\n")
    return record


def select_families(cfg: dict[str, Any]) -> dict[str, Any]:
    """Select strongest controls and genuine candidate, before any test predictions."""
    suite = suite_path(cfg)
    if (suite / "family_selection.json").exists():
        return json.loads((suite / "family_selection.json").read_text())
    candidates = []
    for condition in cfg["experiments"]["conditions"]:
        for family, hidden, dropout in [("hist", None, None)] + [("neural", h, d) for h in cfg["experiments"]["hidden_grid"] for d in cfg["experiments"]["dropout_grid"]]:
            records = []
            for seed in cfg["experiments"]["init_seeds"]:
                run = tree_path(cfg, condition, seed) if family == "hist" else trial_path(cfg, condition, hidden, dropout, seed)
                record = json.loads((run / "summary.json").read_text())
                if record["status"] != "trained" or record["test_evaluated"]:
                    raise ValueError("completed validation-only development required")
                records.append({"run": str(run.relative_to(ROOT)), "seed": seed, "validation_ap": record["validation_ap"], "checkpoint_sha256": record["checkpoint_sha256"]})
            candidates.append({"condition": condition, "family": family, "hidden": hidden, "dropout": dropout,
                "mean_validation_ap": float(np.mean([r["validation_ap"] for r in records])), "runs": records})
    key = lambda c: (-c["mean_validation_ap"], c["hidden"] or 0, c["dropout"] or 0, c["family"])
    selected = [sorted([r for r in candidates if r["condition"] == condition], key=key)[0] for condition in cfg["experiments"]["conditions"]]
    candidate = sorted([r for r in selected if r["condition"] in {"raw_seed", "excess_seed"}], key=key)[0]
    controls = [r["mean_validation_ap"] for r in selected if r["condition"] in {"unary", "decoy_seed"}]
    result = {"status": "locked", "selected_by": "mean validation AP only across equally searched families",
        "selected": selected, "candidate_condition": candidate["condition"], "search": candidates,
        "proceed_to_test": candidate["mean_validation_ap"] > max(controls) + cfg["experiments"]["min_validation_gain"],
        "test_features_constructed": False, "plan_sha256": digest(suite / "plan.json"),
        "family_plan_sha256": digest(ROOT / "docs/rna_pairing_family_selection.md"),
        "analysis_plan_sha256": digest(ROOT / "docs/rna_pairing_analysis_plan.md"), "code_sha256": digest(Path(__file__))}
    write_json(suite / "family_selection.json", result)
    # The original neural entry point also refuses further fitting after this guard exists.
    write_json(suite / "selection.json", {"status": "locked", "managed_by": "rna_pairing_families.py", "family_selection_sha256": digest(suite / "family_selection.json")})
    return result


def evaluate_families(cfg: dict[str, Any]) -> dict[str, Any]:
    """Evaluate frozen family choices and replay the actual serialized estimators."""
    suite = suite_path(cfg);selection = json.loads((suite / "family_selection.json").read_text())
    if selection["status"] != "locked" or not selection["proceed_to_test"]:
        raise ValueError("validation gate must pass before test access")
    check_plan(json.loads((suite / "plan.json").read_text()))
    if digest(Path(__file__)) != selection["code_sha256"] or digest(suite / "plan.json") != selection["plan_sha256"]:
        raise ValueError("locked implementation or source plan changed")
    if digest(ROOT / "docs/rna_pairing_family_selection.md") != selection["family_plan_sha256"] or digest(ROOT / "docs/rna_pairing_analysis_plan.md") != selection["analysis_plan_sha256"]:
        raise ValueError("locked analysis plan changed")
    selection_sha = digest(suite / "family_selection.json")
    protocol = dict(np.load(suite / "protocol.npz"));inputs = dict(np.load(suite / "inputs.npz"));features = dict(np.load(suite / "development_features.npz"))
    bank, _ = feature_bank(cfg, suite)
    observed, decoys = bank.features(protocol["test_pairs"])
    np.savez_compressed(suite / "test_features.npz", observed=observed, decoys=decoys)
    device = torch.device(cfg["training"]["device"])
    rows, predictions = [], {}
    for chosen in selection["selected"]:
        condition, family = chosen["condition"], chosen["family"]
        for saved in chosen["runs"]:
            run = ROOT / saved["run"];set_seed(saved["seed"])
            filename = "checkpoint.joblib" if family == "hist" else "checkpoint.pt"
            if digest(run / filename) != saved["checkpoint_sha256"]: raise ValueError("selected model changed")
            if family == "hist":
                model = joblib.load(run / filename)
                val_x = classifier_inputs(inputs["x"], protocol["val_pairs"], pairing_channels(features["val_observed"], features["val_decoys"], condition))
                test_x = classifier_inputs(inputs["x"], protocol["test_pairs"], pairing_channels(observed, decoys, condition))
                val, test = model.predict_proba(val_x)[:, 1], model.predict_proba(test_x)[:, 1]
                replay = joblib.load(run / filename).predict_proba(test_x)[:, 1]
            else:
                _, _, tensors, adjacency = load_development(cfg, condition, device)
                checkpoint = torch.load(run / filename, map_location=device, weights_only=False)
                model = PairingPredictor(inputs["x"].shape[1], chosen["hidden"], cfg["training"]["layers"], chosen["dropout"]).to(device)
                model.load_state_dict(checkpoint["state_dict"]);model.eval()
                channels = torch.as_tensor((pairing_channels(observed, decoys, condition) - checkpoint["mean"]) / checkpoint["std"], device=device)
                with torch.no_grad(): z = model.encode(tensors["x"], adjacency)
                val = score(model, z, protocol["val_pairs"], tensors["val_channels"], tensors["flags"], 16384)
                test = score(model, z, protocol["test_pairs"], channels, tensors["flags"], 16384)
                reloaded = PairingPredictor(inputs["x"].shape[1], chosen["hidden"], cfg["training"]["layers"], chosen["dropout"]).to(device)
                reloaded.load_state_dict(torch.load(run / filename, map_location=device, weights_only=False)["state_dict"]);reloaded.eval()
                with torch.no_grad(): rz = reloaded.encode(tensors["x"], adjacency)
                replay = score(reloaded, rz, protocol["test_pairs"], channels, tensors["flags"], 137)
            np.testing.assert_allclose(replay, test, rtol=2e-5, atol=2e-5)
            drift = validate_validation_ap(saved["validation_ap"], protocol["val_labels"], val)
            pred = {"validation": val, "test": test, "ranking_positive": np.empty(0), "ranking_negative": np.empty((0, 100))}
            path = run / "predictions.npz"
            if path.exists():
                old = dict(np.load(path))
                for k in pred: np.testing.assert_allclose(old[k], pred[k], rtol=2e-5, atol=2e-5)
                pred = old
            else: np.savez_compressed(path, **pred)
            metrics = prediction_metrics(protocol, pred)
            record = json.loads((run / "summary.json").read_text())
            record.update(status="completed", test_evaluated=True, metrics=metrics, predictions_sha256=digest(path), family_selection_sha256=selection_sha,
                          verification={"status": "passed", "checkpoint_replay": True, "validation_ap_check": drift})
            write_json(run / "summary.json", record)
            rows.append({"condition": condition, "family": family, "seed": saved["seed"], "ap": metrics["test"]["average_precision"], "auroc": metrics["test"]["auroc"]})
            predictions[(condition, saved["seed"])] = pred["test"]
    candidate = selection["candidate_condition"]
    contrasts = []
    for control in ["unary", "decoy_seed", "excess_seed" if candidate == "raw_seed" else "raw_seed"]:
        diffs = [next(r["ap"] for r in rows if r["condition"] == candidate and r["seed"] == seed) - next(r["ap"] for r in rows if r["condition"] == control and r["seed"] == seed) for seed in cfg["experiments"]["init_seeds"]]
        contrasts.append({"control": control, "paired_ap_changes": diffs, "mean": float(np.mean(diffs)), "sample_sd": float(np.std(diffs, ddof=1)), "positive_seeds": sum(v > 0 for v in diffs)})
    intervals = bootstrap_intervals(protocol, json.loads((suite / "sequence_bank.json").read_text()), cfg, predictions, candidate)
    positive = all(c["mean"] > 0 and c["positive_seeds"] == len(cfg["experiments"]["init_seeds"]) for c in contrasts if c["control"] in {"unary", "decoy_seed"}) and all(r["lower"] > 0 for r in intervals)
    aggregates = [{"condition": c, "family": next(r["family"] for r in rows if r["condition"] == c),
        "metrics": {k: {"mean": float(np.mean([r[k] for r in rows if r["condition"] == c])), "sample_sd": float(np.std([r[k] for r in rows if r["condition"] == c], ddof=1))} for k in ["ap", "auroc"]}} for c in cfg["experiments"]["conditions"]]
    report = {"status": "completed", "primary_finding": "positive_preliminary_evidence" if positive else "not_established", "candidate_condition": candidate,
        "selected_checkpoints": len(rows), "checkpoint_replays": len(rows),
        "development_fits": sum(len(c["runs"]) for c in selection["search"]), "selection_sha256": selection_sha,
        "aggregates": aggregates, "paired_contrasts": contrasts, "bootstrap_intervals": intervals, "per_seed": rows,
        "limits": ["internal follow-up on a previously studied corpus", "shared test partition; training-seed variation only",
                   "source evidence labels are not independent wet-lab certification", "query-head bootstrap does not capture all shared-tail/source correlations",
                   "seed matching and standard classifier algorithms have prior work; no global novelty or SOTA claim"]}
    write_json(suite / "family_verified_results.json", report)
    write_json(suite / "summary.json", {"status": "completed", "primary_finding": report["primary_finding"], "selected_checkpoints": len(rows), "checkpoint_replays": len(rows)})
    return report


def bootstrap_intervals(protocol: dict[str, np.ndarray], bank: dict[str, Any], cfg: dict[str, Any],
                        predictions: dict[tuple[str, int], np.ndarray], candidate: str) -> list[dict[str, Any]]:
    """Resample cold query-head clusters with each positive/negative block together."""
    suite = suite_path(cfg)
    source = ROOT / cfg["source_suite"]
    cluster = np.load(source / "inputs.npz", allow_pickle=False)["sequence_groups"]
    n = int(protocol["test_labels"].sum())
    positive, negative = protocol["test_pairs"][:n], protocol["test_pairs"][n:]
    np.testing.assert_array_equal(positive[:, 0], negative[:, 0])
    groups = cluster[positive[:, 0]]
    unique = np.unique(groups)
    indexes = [np.flatnonzero(groups == group) for group in unique]
    rng = np.random.default_rng(19001)
    changes = {control: [] for control in ["unary", "decoy_seed"]}
    for _ in range(1000):
        chosen = np.concatenate([indexes[i] for i in rng.integers(len(unique), size=len(unique))])
        sample = np.concatenate([chosen, chosen + n]);labels = protocol["test_labels"][sample]
        for control in changes:
            value = [average_precision_score(labels, predictions[(candidate, seed)][sample]) - average_precision_score(labels, predictions[(control, seed)][sample]) for seed in cfg["experiments"]["init_seeds"]]
            changes[control].append(float(np.mean(value)))
    return [{"control": c, "lower": float(np.quantile(v, .025)), "upper": float(np.quantile(v, .975)), "replicates": 1000,
             "query_head_clusters": len(unique), "seed": 19001, "interval": "descriptive percentile, not all graph dependence"} for c, v in changes.items()]


def queue(cfg: dict[str, Any], config_path: str) -> None:
    """Run the common bounded family search, then lock and evaluate once."""
    import fcntl
    suite = suite_path(cfg);lock = (suite / "family_queue.lock").open("a");fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    plan = json.loads((suite / "plan.json").read_text());check_plan(plan)
    receipt = {"test_features_exist": (suite / "test_features.npz").exists(), "source_plan_sha256": digest(suite / "plan.json"),
        "code_sha256": digest(Path(__file__)), "family_plan_sha256": digest(ROOT / "docs/rna_pairing_family_selection.md"),
        "analysis_plan_sha256": digest(ROOT / "docs/rna_pairing_analysis_plan.md")}
    if receipt["test_features_exist"]: raise ValueError("cannot expand development after test access")
    write_json(suite / "family_development_receipt.json", receipt)
    env = {**os.environ, "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4"}
    pending = [{"family": "neural", **j} for j in plan["jobs"]] + [{"family": "hist", "condition": c, "seed": s} for c in cfg["experiments"]["conditions"] for s in cfg["experiments"]["init_seeds"]]
    active, finished = [], []
    while pending or active:
        for a in active[:]:
            code = a["process"].poll()
            if code is None: continue
            a["handle"].close();finished.append({k: v for k, v in a.items() if k not in {"process", "handle"}} | {"exit_code": code});active.remove(a)
        free = [g for g in idle_gpus(cfg["execution"]["gpus"]) if g not in {a["gpu"] for a in active if a["gpu"] is not None}]
        cpu_slots = 2 - sum(a["gpu"] is None for a in active)
        ready = [j for j in pending if (j["family"] == "neural" and free) or (j["family"] == "hist" and cpu_slots > 0)]
        for j in ready:
            if j["family"] == "neural":
                if not free: continue
                gpu = free.pop(0)
                command = [sys.executable, "-u", "scripts/develop_rna_pairing.py", "--config", config_path, "--action", "pipeline", "--condition", j["condition"], "--hidden", str(j["hidden"]), "--dropout", str(j["dropout"]), "--init-seed", str(j["seed"])]
                name = trial_path(cfg, j["condition"], j["hidden"], j["dropout"], j["seed"]).name
            else:
                if cpu_slots <= 0: continue
                cpu_slots -= 1;gpu = None
                command = [sys.executable, "-u", "scripts/rna_pairing_families.py", "--config", config_path, "--action", "tree", "--condition", j["condition"], "--seed", str(j["seed"])]
                name = tree_path(cfg, j["condition"], j["seed"]).name
            handle = (suite / (name + ".log")).open("a")
            process = subprocess.Popen(command, cwd=ROOT, env={**env, "CUDA_VISIBLE_DEVICES": str(gpu) if gpu is not None else ""}, stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
            active.append({"job": j, "gpu": gpu, "pid": process.pid, "process": process, "handle": handle});pending.remove(j)
        write_json(suite / "family_queue_status.json", {"status": "developing", "active": [{k: v for k, v in a.items() if k not in {"process", "handle"}} for a in active], "pending": pending, "finished": finished, "test_evaluated": False})
        if active or pending: time.sleep(cfg["execution"]["poll_seconds"])
    if any(f["exit_code"] for f in finished):
        write_json(suite / "summary.json", {"status": "development_failed", "test_evaluated": False, "failed": [f for f in finished if f["exit_code"]]});raise SystemExit(1)
    chosen = select_families(cfg)
    if not chosen["proceed_to_test"]:
        write_json(suite / "summary.json", {"status": "development_stopped", "reason": "validation family gate failed", "test_evaluated": False});return
    free = idle_gpus(cfg["execution"]["gpus"])
    while not free: time.sleep(5);free = idle_gpus(cfg["execution"]["gpus"])
    with (suite / "family_evaluation.log").open("a") as log:
        result = subprocess.run([sys.executable, "-u", "scripts/rna_pairing_families.py", "--config", config_path, "--action", "evaluate"], cwd=ROOT,
                                env={**env, "CUDA_VISIBLE_DEVICES": str(free[0])}, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        write_json(suite / "summary.json", {"status": "evaluation_failed", "selection_locked": True, "exit_code": result.returncode});raise SystemExit(result.returncode)
    write_json(suite / "family_queue_status.json", {"status": "completed", "active": [], "pending": [], "finished": finished, "selection_locked": True})


def main() -> None:
    """Use separately hashed family-development decisions without modifying v1 sources."""
    parser = argparse.ArgumentParser();parser.add_argument("--config", required=True);parser.add_argument("--action", choices=["queue", "tree", "evaluate"], required=True)
    parser.add_argument("--condition");parser.add_argument("--seed", type=int);args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text());set_seed(cfg["seed"]);torch.set_num_threads(cfg["training"]["threads"])
    if args.action == "tree":
        if args.condition not in cfg["experiments"]["conditions"] or args.seed not in cfg["experiments"]["init_seeds"]:
            raise ValueError("reference trial outside frozen grid")
        tree_train(cfg, args.condition, args.seed)
    elif args.action == "queue": queue(cfg, args.config)
    else:
        if cfg["training"]["device"] == "cuda" and not torch.cuda.is_available(): raise RuntimeError("CUDA required")
        evaluate_families(cfg)
    print(json.dumps({"status": "completed", "action": args.action}))


if __name__ == "__main__": main()
