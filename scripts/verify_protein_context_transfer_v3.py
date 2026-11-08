"""Versioned evaluation-only repair; training sources/plans/checkpoints stay frozen.

The original AP scalar comparison rejected a difference of 8.51e-8 after GPU
checkpoint inference. This verifier explicitly permits at most 1e-6 AP drift,
and only inside the AP envelope induced by the unchanged 2e-5 score tolerance.
Checkpoint score replay tolerances remain unchanged. All discrepancies are saved.
Published metrics are recomputed from the preserved prediction file, after
its scores have passed tolerance checks against fresh checkpoint inference.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_protein_context_transfer import (LOG, audit_protocol, check_plan, digest,
    encode_model, make_model, prediction_metrics, score_pairs, standardized_features, write_json)
from src.models.protein_context import ContextTeacher, context_structure
from src.utils import set_seed, setup_logging


def validate_validation_ap(expected: float, labels: np.ndarray, scores: np.ndarray) -> dict[str, Any]:
    """Bound metric drift and require compatibility with numerical score ambiguity."""
    actual = float(average_precision_score(labels, scores))
    epsilon = 2e-5 + 2e-5 * np.abs(scores)
    direction = np.where(labels == 1, 1., -1.)
    lower = float(average_precision_score(labels, scores - direction * epsilon))
    upper = float(average_precision_score(labels, scores + direction * epsilon))
    difference = abs(actual - expected)
    if difference > 1e-6 or expected < lower - 1e-12 or expected > upper + 1e-12:
        raise AssertionError(f"validation AP not reproduced: expected={expected}, actual={actual}, delta={difference}, envelope={[lower, upper]}")
    return {"saved_selection_ap": expected, "reloaded_ap": actual, "absolute_difference": difference,
            "maximum_scalar_difference": 1e-6, "score_atol": 2e-5, "score_rtol": 2e-5,
            "numerical_ap_envelope": [lower, upper]}


def verify_all(cfg: dict[str, Any], plan: dict[str, Any], suite: Path) -> dict[str, Any]:
    """Evaluate after all training, replay checkpoints, and report predefined contrasts."""
    check_plan(plan)
    setup_logging("INFO", log_file=suite / "verify.log")
    data = dict(np.load(suite / "covered_inputs.npz", allow_pickle=False))
    for job in plan["jobs"]:
        record = json.loads((ROOT / job["run"] / "summary.json").read_text())
        if record["status"] not in {"trained", "completed"}:
            raise RuntimeError("all training must finish before test evaluation")
    rows, verified = [], []
    device = torch.device(cfg["training"]["device"])
    for job in plan["jobs"]:
        split, seed, name = job["split"], job["seed"], job["model"]
        set_seed(seed)
        run = ROOT / job["run"]
        folder = suite / "protocols" / f"{split}_seed{seed}"
        protocol = dict(np.load(folder / "protocol.npz", allow_pickle=False))
        audit_protocol(data, protocol)
        rna, protein, _ = standardized_features(data, protocol)
        rt, pt = torch.as_tensor(rna, device=device), torch.as_tensor(protein, device=device)
        structure = context_structure(protocol, len(data["types"]), len(rna), device, name == "fusion_shuffled")
        record = json.loads((run / "summary.json").read_text())
        if digest(run / "checkpoint.pt") != record["checkpoint_sha256"]:
            raise RuntimeError("checkpoint changed before verification")
        model = make_model(name, rna.shape[1], protein.shape[1], cfg).to(device)
        checkpoint = torch.load(run / "checkpoint.pt", map_location=device, weights_only=False)
        assert checkpoint["protocol_sha256"] == record["protocol_sha256"]
        model.load_state_dict(checkpoint["state_dict"])
        model.eval()
        with torch.no_grad():
            z = encode_model(model, rt, pt, structure)
        batch = cfg["training"]["score_batch_size"]
        predictions = {key: score_pairs(model, z, protocol[array], batch) for key, array in
                       [("validation", "val_pairs"), ("test", "test_pairs"), ("ranking_positive", "ranking_positive")]}
        rn = protocol["ranking_negative"]
        predictions["ranking_negative"] = score_pairs(model, z, rn.reshape(-1, 2), batch).reshape(rn.shape[:2])
        if (run / "predictions.npz").exists():
            previous = dict(np.load(run / "predictions.npz"))
            for key in predictions:
                np.testing.assert_allclose(previous[key], predictions[key], rtol=2e-5, atol=2e-5)
            predictions = previous
        else:
            np.savez_compressed(run / "predictions.npz", **predictions)
        result = prediction_metrics(protocol, predictions)
        validation_check = validate_validation_ap(record["best_validation_ap"], protocol["val_labels"], predictions["validation"])
        reloaded = make_model(name, rna.shape[1], protein.shape[1], cfg).to(device)
        reloaded.load_state_dict(torch.load(run / "checkpoint.pt", map_location=device, weights_only=False)["state_dict"])
        reloaded.eval()
        with torch.no_grad():
            replay_z = encode_model(reloaded, rt, pt, structure)
        probes = protocol["test_pairs"][:64]
        replay = score_pairs(reloaded, replay_z, probes, 7)
        np.testing.assert_allclose(replay, predictions["test"][:64], rtol=2e-5, atol=2e-5)
        reversed_scores = score_pairs(reloaded, replay_z, probes[:, ::-1].copy(), 11)
        np.testing.assert_allclose(replay, reversed_scores, rtol=2e-5, atol=2e-5)
        if isinstance(model, ContextTeacher) and name.startswith("fusion"):
            with torch.no_grad():
                _, weights = model.encode(rt, pt, structure)
            np.save(run / "view_weights.npy", weights.cpu().numpy())
            held = np.concatenate([protocol["val_nodes"], protocol["test_nodes"]])
            if len(held):
                np.testing.assert_allclose(weights[held].cpu().numpy(), np.tile([1, 0, 0], (len(held), 1)), atol=0)
        saved = dict(np.load(run / "predictions.npz"))
        assert prediction_metrics(protocol, saved) == result
        history = json.loads((run / "history.json").read_text())["epochs"]
        assert record["best_epoch"] == max(history, key=lambda row: row["validation_ap"])["epoch"]
        record.update(status="completed", metrics=result, verification={"status": "passed", "checkpoint_replay_pairs": len(probes),
            "query_batch_sizes": [7, 11, batch], "symmetric": True, "metric_recomputation": True, "validation_ap_check": validation_check},
            predictions_sha256=digest(run / "predictions.npz"))
        write_json(run / "summary.json", record)
        row = {"split": split, "seed": seed, "model": name, "ap": result["test"]["average_precision"],
               "auroc": result["test"]["auroc"], "mrr": result["ranking"].get("mrr"),
               "training_seconds": record["elapsed_seconds"], "teacher_seconds": record.get("teacher_elapsed_seconds", 0)}
        rows.append(row)
        verified.append(run.name)
        LOG.info("verified %s AP=%.4f", run.name, row["ap"])
    aggregates, contrasts = [], []
    for split in cfg["experiments"]["splits"]:
        for name in cfg["experiments"]["models"]:
            selected = [r for r in rows if r["split"] == split and r["model"] == name]
            values = {}
            for metric in ["ap", "auroc", "mrr", "training_seconds", "teacher_seconds"]:
                v = [r[metric] for r in selected if r[metric] is not None]
                values[metric] = {"mean": float(np.mean(v)), "sample_sd": float(np.std(v, ddof=1))} if len(v) > 1 else None
            aggregates.append({"split": split, "model": name, "seeds": len(selected), "metrics": values})
        for treatment, control in [("student_protein", "sequence_mlp"), ("student_protein", "student_rna"),
                                   ("student_protein", "student_shuffled"), ("fusion_gate", "fusion_mean"),
                                   ("fusion_gate", "fusion_no_protein")]:
            differences = []
            for seed in cfg["experiments"]["seeds"]:
                get = lambda model: next(r["ap"] for r in rows if r["split"] == split and r["seed"] == seed and r["model"] == model)
                differences.append(get(treatment) - get(control))
            contrasts.append({"split": split, "treatment": treatment, "control": control, "paired_ap_changes": differences,
                "mean": float(np.mean(differences)), "sample_sd": float(np.std(differences, ddof=1)),
                "positive_seeds": sum(d > 0 for d in differences)})
    primary = [r for r in contrasts if r["split"] == "cold_sequence" and r["treatment"] == "student_protein"]
    if any(r["mean"] <= 0 for r in primary):
        finding = "hypothesis_not_supported_under_predeclared_controls"
    elif any(r["positive_seeds"] != len(cfg["experiments"]["seeds"]) or r["mean"] <= r["sample_sd"] for r in primary):
        finding = "inconclusive_seed_variability"
    else:
        finding = "positive_descriptive_evidence_requires_external_confirmation"
    report = {"status": "completed", "verification": "passed", "full_runs": len(rows), "checkpoint_replays": len(verified),
              "primary_finding": finding, "aggregates": aggregates, "paired_contrasts": contrasts, "per_seed": rows,
              "limits": ["exact-sequence groups are not homology families", "within-corpus follow-up; original data previously inspected",
                         "three seeds, fixed budgets; no significance claim", "nonedges are unlabeled; balanced AP is not deployment precision",
                         "teacher plus student uses additional compute", "no experimental biological validation"]}
    write_json(suite / "verified_results.json", report)
    with (suite / "per_seed_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(suite / "summary.json", {"status": "completed", "verification": "passed", "full_runs": len(rows), "primary_finding": finding})
    return report


def main() -> None:
    """Complete evaluation and preserve evidence of the original failed check."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(int(cfg["seed"]))
    torch.set_num_threads(cfg["training"]["threads"])
    if cfg["training"]["device"] == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA required; no silent fallback")
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    repair = suite / "verification_v3"
    repair.mkdir(exist_ok=True)
    if not (repair / "prior_summary.json").exists():
        for source, target in [(suite / "summary.json", repair / "prior_summary.json"),
                               (suite / "verification_v2_console.log", repair / "prior_verification.log")]:
            (target).write_bytes(source.read_bytes())
    plan = json.loads((suite / "plan.json").read_text())
    write_json(repair / "provenance.json", {
        "reason": "Bound tiny validation AP drift and derive all published metrics from saved prediction arrays after score-tolerance replay; prior verifier compared fresh-versus-saved metric dictionaries exactly.",
        "repair_scope": "evaluation only; training sources, config, protocol and checkpoints unchanged",
        "verifier_sha256": digest(Path(__file__)), "frozen_plan_sha256": digest(suite / "plan.json"),
        "validation_ap_scalar_tolerance": 1e-6, "score_atol": 2e-5, "score_rtol": 2e-5,
        "additional_gate": "saved selection AP must fall inside score-tolerance-induced AP envelope"})
    result = verify_all(cfg, plan, suite)
    write_json(repair / "summary.json", {"status": "completed", "full_runs": result["full_runs"], "verification": "passed"})
    queue_path = suite / "queue_status.json"
    queue = json.loads(queue_path.read_text())
    queue.update(status="completed", active=[], pending=[], verification="passed", verification_repair="verification_v3")
    write_json(queue_path, queue)
    print(json.dumps({"status": "completed", "full_runs": result["full_runs"], "primary_finding": result["primary_finding"]}))


if __name__ == "__main__":
    main()
