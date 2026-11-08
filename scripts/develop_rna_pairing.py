"""Validation-led pairing development with a locked final-test selection manifest."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch
import torch.nn.functional as F
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_protein_context_transfer import audit_protocol, check_plan, digest, prediction_metrics, write_json
from scripts.verify_protein_context_transfer_v3 import validate_validation_ap
from src.graph.protein_context import build_transfer_protocol
from src.models.protein_context import mean_adjacency
from src.models.rna_pairing import (PairingPredictor, SeedEvidence, mature_references,
    normalize_sequence, pairing_channels, reference_text, unary_composition)
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
CODE = ["scripts/develop_rna_pairing.py", "scripts/queue_rna_pairing.py", "src/models/rna_pairing.py",
        "src/models/protein_context.py", "src/graph/protein_context.py", "src/graph/joint.py",
        "docs/rna_pairing_development_plan.md"]


def suite_path(cfg: dict[str, Any]) -> Path:
    """Resolve this independent development suite."""
    return ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]


def trial_path(cfg: dict[str, Any], condition: str, hidden: int, dropout: float,
               seed: int, smoke: bool = False) -> Path:
    """Resolve immutable trials, including all search conditions and initializations."""
    suffix = "_smoke" if smoke else ""
    return suite_path(cfg).parent / f"{cfg['run_name']}_{condition}_h{hidden}_d{round(dropout*100)}_seed{seed}{suffix}"


def cohort_pairs(cfg: dict[str, Any], data: dict[str, np.ndarray]) -> set[tuple[int, int]]:
    """Use evidence labels fixed before model fitting; exclude prediction-only positives."""
    with (ROOT / cfg["features"]["original_nodes"]).open() as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    ids = {rows[int(old)]["node_id"]: new for new, old in enumerate(data["original_ids"])}
    allowed = set(cfg["experiments"]["primary_evidence"])
    result = set()
    with (ROOT / cfg["features"]["original_edges"]).open() as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            if row["edge_kind"] == "rna_rna" and row["node_a"] in ids and row["node_b"] in ids and row["relation_id"].split("__")[-1] in allowed:
                result.add(tuple(sorted((ids[row["node_a"]], ids[row["node_b"]]))))
    return result


def filter_primary_pairs(protocol: dict[str, np.ndarray], cohort: set[tuple[int, int]]) -> dict[str, np.ndarray]:
    """Retain each selected positive together with its original matched negative."""
    result = dict(protocol)
    for phase in ["train", "val", "test"]:
        labels, pairs = protocol[phase + "_labels"], protocol[phase + "_pairs"]
        n = int(labels.sum())
        if len(labels) != 2 * n or not (np.all(labels[:n] == 1) and np.all(labels[n:] == 0)):
            raise ValueError("expected aligned positive/negative candidate halves")
        keep = np.array([i for i, pair in enumerate(pairs[:n]) if tuple(sorted(map(int, pair))) in cohort], dtype=int)
        if not len(keep):
            raise ValueError("empty primary-evidence classification cohort")
        indexes = np.concatenate([keep, keep + n])
        result[phase + "_pairs"], result[phase + "_labels"] = pairs[indexes], labels[indexes]
    # Ranking is not used for model selection or the primary AP claim in this study.
    result["ranking_positive"] = np.empty((0, 2), dtype=np.int64)
    result["ranking_negative"] = np.empty((0, 100, 2), dtype=np.int64)
    return result


def feature_bank(cfg: dict[str, Any], suite: Path) -> tuple[SeedEvidence, dict[str, Any]]:
    """Reload frozen full sequences and reference-linked arms, independent of labels."""
    saved = json.loads((suite / "sequence_bank.json").read_text())
    return SeedEvidence(saved["sequences"], saved["arms"], cfg["features"]["prefix_length"], cfg["features"]["decoys"], cfg["seed"] + 17), saved


def prepare(cfg: dict[str, Any], config_path: Path) -> None:
    """Freeze the new split and development features; keep test features uncomputed."""
    suite = suite_path(cfg)
    suite.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=suite / "prepare.log")
    if (suite / "plan.json").exists():
        check_plan(json.loads((suite / "plan.json").read_text()))
        return
    source = ROOT / cfg["source_suite"]
    source_plan = json.loads((source / "plan.json").read_text())
    check_plan(source_plan)
    source_input = source / "inputs.npz"
    data = dict(np.load(source_input, allow_pickle=False))
    cov = json.loads((ROOT / cfg["features"]["out_dir"] / "feature_coverage.json").read_text())
    if cov.get("rna_fm_used") is not True:
        raise ValueError("genuine RNA-FM prerequisite failed")
    with (ROOT / cfg["features"]["original_nodes"]).open() as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    resolved = json.loads((ROOT / cfg["features"]["out_dir"] / "resolved_sequences.json").read_text())
    nrna = len(data["rna_features"])
    sequences = [normalize_sequence(resolved[str(int(i))]["sequence"]) for i in data["original_ids"][:nrna]]
    raw_fasta, raw_gff = ROOT / cfg["features"]["mature_fasta"], ROOT / cfg["features"]["human_gff"]
    fasta, gff = reference_text(raw_fasta), reference_text(raw_gff)
    mapping, mapping_stats = mature_references(fasta, gff, cfg["features"]["organism_prefix"])
    arms = [mapping.get(rows[int(i)]["node_id"], []) for i in data["original_ids"][:nrna]]
    write_json(suite / "sequence_bank.json", {"sequences": sequences, "arms": arms})
    unary = unary_composition(sequences, arms)
    protocol, metadata = build_transfer_protocol(data, data["sequence_groups"], cfg["experiments"], "cold_sequence", cfg["experiments"]["partition_seed"])
    cohort = cohort_pairs(cfg, data)
    protocol = filter_primary_pairs(protocol, cohort)
    audit_protocol(data, protocol)
    np.savez_compressed(suite / "protocol.npz", **protocol)
    fit = protocol["warm_nodes"]
    raw = np.concatenate([data["rna_features"], unary], axis=1)
    mean, std = raw[fit].mean(0), raw[fit].std(0)
    std[std < 1e-6] = 1.
    _, types = np.unique(data["subtypes"][:nrna], return_inverse=True)
    x = np.concatenate([(raw - mean) / std, np.eye(types.max() + 1)[types]], axis=1).astype(np.float32)
    np.savez_compressed(suite / "inputs.npz", x=x, mature_flags=np.array([bool(a) for a in arms], dtype=np.float32))
    bank = SeedEvidence(sequences, arms, cfg["features"]["prefix_length"], cfg["features"]["decoys"], cfg["seed"] + 17)
    features = {}
    for phase in ["train", "val"]:
        LOG.info("computing %s pairing features for %d pairs", phase, len(protocol[phase + "_pairs"]))
        observed, decoys = bank.features(protocol[phase + "_pairs"])
        features[phase + "_observed"], features[phase + "_decoys"] = observed, decoys
    np.savez_compressed(suite / "development_features.npz", **features)
    metadata.update(protocol_sha256=digest(suite / "protocol.npz"), primary_source_pairs=len(cohort),
        retained_primary_pairs={phase: int(protocol[phase + "_labels"].sum()) for phase in ["train", "val", "test"]},
        reference_mapping=mapping_stats, mapped_rna_nodes=sum(bool(a) for a in arms),
        raw_reference_sha256={str(raw_fasta.relative_to(ROOT)): digest(raw_fasta), str(raw_gff.relative_to(ROOT)): digest(raw_gff)},
        decoded_fasta_sha256=hashlib.sha256(fasta.encode()).hexdigest(), decoded_gff_sha256=hashlib.sha256(gff.encode()).hexdigest(),
        test_features_constructed=False, limitation="internal split on previously studied corpus; no external confirmation")
    write_json(suite / "protocol.json", metadata)
    files = [suite / name for name in ["inputs.npz", "protocol.npz", "protocol.json", "sequence_bank.json", "development_features.npz"]]
    plan = {"config": cfg, "config_path": str(config_path.relative_to(ROOT)), "config_sha256": digest(config_path),
        "code_sha256": {p: digest(ROOT / p) for p in CODE}, "files_sha256": {str(p.relative_to(ROOT)): digest(p) for p in files},
        "jobs": [{"condition": c, "hidden": h, "dropout": d, "seed": s} for c in cfg["experiments"]["conditions"]
                 for h in cfg["experiments"]["hidden_grid"] for d in cfg["experiments"]["dropout_grid"] for s in cfg["experiments"]["init_seeds"]]}
    write_json(suite / "plan.json", plan)
    write_json(suite / "summary.json", {"status": "development_prepared", "test_evaluated": False})
    (suite / "links_report.txt").write_text(f"Design: {cfg['design_file']}\nProtocol: protocol.json\nTest remains sealed.\n")


def diagnose(cfg: dict[str, Any]) -> dict[str, Any]:
    """Screen train/validation only; this is development, not a reported test gain."""
    suite = suite_path(cfg)
    check_plan(json.loads((suite / "plan.json").read_text()))
    protocol = dict(np.load(suite / "protocol.npz"))
    data = dict(np.load(suite / "inputs.npz"))
    features = dict(np.load(suite / "development_features.npz"))
    rows = []
    for family in ["logistic", "hist_gradient_boosting"]:
        for condition in cfg["experiments"]["conditions"]:
            arrays = {}
            for phase in ["train", "val"]:
                a, b = data["x"][protocol[phase + "_pairs"]].transpose(1, 0, 2)
                c = pairing_channels(features[phase + "_observed"], features[phase + "_decoys"], condition)
                arrays[phase] = np.concatenate([a * b, np.abs(a - b), c], axis=1)
            model = make_pipeline(StandardScaler(), LogisticRegression(C=.1, max_iter=1000, random_state=cfg["seed"])) if family == "logistic" else HistGradientBoostingClassifier(
                max_iter=150, max_leaf_nodes=7, l2_regularization=1., early_stopping=False, random_state=cfg["seed"])
            model.fit(arrays["train"], protocol["train_labels"])
            scores = model.predict_proba(arrays["val"])[:, 1]
            rows.append({"family": family, "condition": condition, "validation_ap": float(average_precision_score(protocol["val_labels"], scores)),
                         "validation_auroc": float(roc_auc_score(protocol["val_labels"], scores))})
            LOG.info("diagnostic %s %s validation_AP=%.5f", family, condition, rows[-1]["validation_ap"])
    positive = []
    for family in ["logistic", "hist_gradient_boosting"]:
        value = {row["condition"]: row["validation_ap"] for row in rows if row["family"] == family}
        positive.append(max(value["excess_seed"], value["raw_seed"]) > max(value["unary"], value["decoy_seed"]) + cfg["experiments"]["min_validation_gain"])
    result = {"status": "completed", "rows": rows, "proceed_to_neural_development": any(positive),
              "test_evaluated": False, "screen_rule": "a genuine pairing variant exceeds both unary and decoy by >0.01 validation AP in a declared diagnostic family"}
    write_json(suite / "diagnostic.json", result)
    return result


def load_development(cfg: dict[str, Any], condition: str, device: torch.device) -> tuple[dict[str, Any], dict[str, np.ndarray], dict[str, torch.Tensor], torch.Tensor]:
    """Expose only development features to the optimizer; scale channels on training pairs."""
    suite = suite_path(cfg)
    protocol = dict(np.load(suite / "protocol.npz"))
    inputs = dict(np.load(suite / "inputs.npz"))
    features = dict(np.load(suite / "development_features.npz"))
    channels = {phase: pairing_channels(features[phase + "_observed"], features[phase + "_decoys"], condition) for phase in ["train", "val"]}
    mean, std = channels["train"].mean(0), channels["train"].std(0)
    std[std < 1e-6] = 1
    tensors = {"x": torch.as_tensor(inputs["x"], device=device), "flags": torch.as_tensor(inputs["mature_flags"], device=device)}
    tensors.update({phase + "_channels": torch.as_tensor((values - mean) / std, device=device) for phase, values in channels.items()})
    adjacency = mean_adjacency(protocol["message_rri"], len(inputs["x"]), device)
    return {"mean": mean, "std": std, "protocol": protocol}, inputs, tensors, adjacency


def score(model: PairingPredictor, z: torch.Tensor, pairs: np.ndarray, channels: torch.Tensor,
          flags: torch.Tensor, batch: int) -> np.ndarray:
    """Score query batches independently with explicit aligned evidence rows."""
    values = []
    with torch.no_grad():
        for start in range(0, len(pairs), batch):
            p = torch.as_tensor(pairs[start:start + batch], device=z.device)
            values.append(model.score(z, p, channels[start:start + batch], flags).cpu().numpy())
    return np.concatenate(values)


def train(cfg: dict[str, Any], condition: str, hidden: int, dropout: float, seed: int, smoke: bool) -> dict[str, Any]:
    """Run one immutable validation-selected trial without test inference."""
    suite = suite_path(cfg)
    if (suite / "selection.json").exists():
        raise RuntimeError("selection is locked; further development requires a new study")
    plan = json.loads((suite / "plan.json").read_text())
    check_plan(plan)
    run = trial_path(cfg, condition, hidden, dropout, seed, smoke)
    if (run / "summary.json").exists():
        old = json.loads((run / "summary.json").read_text())
        if old["status"] in {"trained", "completed"} and old["config_sha256"] == plan["config_sha256"]:
            return old
        raise RuntimeError("prior attempt retained; refusing overwrite")
    run.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run / "train.log")
    set_seed(seed)
    started = time.time()
    device = torch.device(cfg["training"]["device"])
    info, inputs, tensors, adjacency = load_development(cfg, condition, device)
    protocol = info["protocol"]
    model = PairingPredictor(inputs["x"].shape[1], hidden, cfg["training"]["layers"], dropout).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=cfg["training"]["lr"])
    record = {"status": "running", "condition": condition, "hidden": hidden, "dropout": dropout, "seed": seed, "smoke": smoke,
        "config_sha256": plan["config_sha256"], "protocol_sha256": digest(suite / "protocol.npz"), "code_sha256": plan["code_sha256"],
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu", "gpu": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "command": sys.argv, "test_evaluated": False}
    write_json(run / "summary.json", record)
    (run / "resolved_config.yaml").write_text(yaml.safe_dump({**cfg, "trial": record}, sort_keys=False))
    (run / "links_report.txt").write_text(f"Protocol: {suite / 'protocol.json'}\nDesign: {cfg['design_file']}\nNo test evaluation during development.\n")
    settings = cfg["smoke"] if smoke else cfg["training"]
    rng = np.random.default_rng(seed + 800)
    validation = np.arange(len(protocol["val_pairs"]))
    if smoke:
        validation = np.concatenate([np.flatnonzero(protocol["val_labels"] == label)[:settings["validation_pairs_per_class"]] for label in [1, 0]])
    history, best, best_epoch, state = [], -1., 0, None
    set_seed(seed + 10000)
    for epoch in range(settings["epochs"]):
        model.train()
        ids = rng.choice(len(protocol["train_pairs"]), min(len(protocol["train_pairs"]), settings["train_pairs_per_epoch"]), replace=False)
        optimizer.zero_grad()
        z = model.encode(tensors["x"], adjacency)
        output = model.score(z, torch.as_tensor(protocol["train_pairs"][ids], device=device), tensors["train_channels"][ids], tensors["flags"])
        loss = F.binary_cross_entropy_with_logits(output, torch.as_tensor(protocol["train_labels"][ids], device=device))
        if not torch.isfinite(loss):
            raise ValueError("nonfinite loss")
        loss.backward()
        if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
            raise ValueError("nonfinite gradient")
        optimizer.step()
        model.eval()
        with torch.no_grad():
            z = model.encode(tensors["x"], adjacency)
        scores = score(model, z, protocol["val_pairs"][validation], tensors["val_channels"][validation], tensors["flags"], cfg["training"]["score_batch_size"])
        ap = float(average_precision_score(protocol["val_labels"][validation], scores))
        history.append({"epoch": epoch + 1, "loss": float(loss.detach()), "validation_ap": ap})
        if ap > best:
            best, best_epoch = ap, epoch + 1
            state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        if epoch == 0 or (epoch + 1) % 25 == 0:
            LOG.info("%s epoch=%d valAP=%.5f", run.name, epoch + 1, ap)
        if not smoke and epoch + 1 >= settings["min_epochs"] and epoch + 1 - best_epoch >= settings["patience"]:
            break
    if state is None:
        raise RuntimeError("no validation-selected checkpoint")
    torch.save({"state_dict": state, "mean": info["mean"], "std": info["std"], "selected_by": "validation AP",
                "protocol_sha256": record["protocol_sha256"], "best_epoch": best_epoch}, run / "checkpoint.pt")
    write_json(run / "history.json", {"epochs": history})
    record.update(status="completed" if smoke else "trained", best_epoch=best_epoch, stopped_epoch=len(history),
        validation_ap=best, elapsed_seconds=time.time() - started, checkpoint_sha256=digest(run / "checkpoint.pt"),
        parameter_count=sum(p.numel() for p in model.parameters()))
    write_json(run / "summary.json", record)
    return record


def select(cfg: dict[str, Any]) -> dict[str, Any]:
    """Lock validation-only search choices before constructing any final-test features."""
    suite = suite_path(cfg)
    if (suite / "selection.json").exists():
        return json.loads((suite / "selection.json").read_text())
    plan = json.loads((suite / "plan.json").read_text())
    check_plan(plan)
    selected, search = [], []
    for condition in cfg["experiments"]["conditions"]:
        candidates = []
        for hidden in cfg["experiments"]["hidden_grid"]:
            for dropout in cfg["experiments"]["dropout_grid"]:
                records = []
                for seed in cfg["experiments"]["init_seeds"]:
                    run = trial_path(cfg, condition, hidden, dropout, seed)
                    r = json.loads((run / "summary.json").read_text())
                    if r["status"] != "trained" or r["test_evaluated"]:
                        raise ValueError("all development trials must complete without test evaluation")
                    records.append({"run": str(run.relative_to(ROOT)), "seed": seed, "validation_ap": r["validation_ap"], "checkpoint_sha256": r["checkpoint_sha256"]})
                candidates.append({"condition": condition, "hidden": hidden, "dropout": dropout,
                    "mean_validation_ap": float(np.mean([r["validation_ap"] for r in records])), "runs": records})
        search.extend(candidates)
        selected.append(sorted(candidates, key=lambda r: (-r["mean_validation_ap"], r["hidden"], r["dropout"]))[0])
    candidate = sorted([r for r in selected if r["condition"] in {"raw_seed", "excess_seed"}], key=lambda r: (-r["mean_validation_ap"], r["condition"]))[0]
    controls = [r["mean_validation_ap"] for r in selected if r["condition"] in {"unary", "decoy_seed"}]
    result = {"status": "locked", "selected_by": "mean validation AP only", "test_features_constructed": False,
        "candidate_condition": candidate["condition"], "proceed_to_test": candidate["mean_validation_ap"] > max(controls) + cfg["experiments"]["min_validation_gain"],
        "config_sha256": plan["config_sha256"], "selected": selected, "all_search_configurations": search}
    write_json(suite / "selection.json", result)
    return result


def evaluate(cfg: dict[str, Any]) -> dict[str, Any]:
    """Evaluate selected configurations once, with complete checkpoint and metric replay."""
    suite = suite_path(cfg)
    plan = json.loads((suite / "plan.json").read_text());check_plan(plan)
    selection = json.loads((suite / "selection.json").read_text())
    if selection["status"] != "locked" or not selection.get("proceed_to_test"):
        raise ValueError("locked validation selection required")
    selection_sha = digest(suite / "selection.json")
    protocol = dict(np.load(suite / "protocol.npz"))
    bank, _ = feature_bank(cfg, suite)
    observed, decoys = bank.features(protocol["test_pairs"])
    np.savez_compressed(suite / "test_features.npz", observed=observed, decoys=decoys)
    device = torch.device(cfg["training"]["device"])
    rows = []
    for chosen in selection["selected"]:
        condition, hidden, dropout = chosen["condition"], chosen["hidden"], chosen["dropout"]
        for saved in chosen["runs"]:
            run = ROOT / saved["run"]
            if digest(run / "checkpoint.pt") != saved["checkpoint_sha256"]:
                raise ValueError("selected checkpoint changed")
            set_seed(saved["seed"])
            info, inputs, tensors, adjacency = load_development(cfg, condition, device)
            checkpoint = torch.load(run / "checkpoint.pt", map_location=device, weights_only=False)
            model = PairingPredictor(inputs["x"].shape[1], hidden, cfg["training"]["layers"], dropout).to(device)
            model.load_state_dict(checkpoint["state_dict"]);model.eval()
            values = (pairing_channels(observed, decoys, condition) - checkpoint["mean"]) / checkpoint["std"]
            channels = torch.as_tensor(values, device=device)
            with torch.no_grad():
                z = model.encode(tensors["x"], adjacency)
            val_scores = score(model, z, protocol["val_pairs"], tensors["val_channels"], tensors["flags"], cfg["training"]["score_batch_size"])
            test_scores = score(model, z, protocol["test_pairs"], channels, tensors["flags"], cfg["training"]["score_batch_size"])
            drift = validate_validation_ap(saved["validation_ap"], protocol["val_labels"], val_scores)
            pred = {"validation": val_scores, "test": test_scores, "ranking_positive": np.empty(0), "ranking_negative": np.empty((0, 100))}
            path = run / "predictions.npz"
            if path.exists():
                previous = dict(np.load(path))
                for key in pred: np.testing.assert_allclose(previous[key], pred[key], rtol=2e-5, atol=2e-5)
                pred = previous
            else:
                np.savez_compressed(path, **pred)
            result = prediction_metrics(protocol, pred)
            replay = PairingPredictor(inputs["x"].shape[1], hidden, cfg["training"]["layers"], dropout).to(device)
            replay.load_state_dict(torch.load(run / "checkpoint.pt", map_location=device, weights_only=False)["state_dict"]);replay.eval()
            with torch.no_grad(): rz = replay.encode(tensors["x"], adjacency)
            for key, pairs, c in [("validation", protocol["val_pairs"], tensors["val_channels"]), ("test", protocol["test_pairs"], channels)]:
                scores = score(replay, rz, pairs, c, tensors["flags"], 137)
                np.testing.assert_allclose(scores, pred[key], rtol=2e-5, atol=2e-5)
            record = json.loads((run / "summary.json").read_text())
            record.update(status="completed", test_evaluated=True, metrics=result, selection_sha256=selection_sha,
                predictions_sha256=digest(path), verification={"status": "passed", "validation_ap_check": drift, "full_score_replay": True})
            write_json(run / "summary.json", record)
            rows.append({"condition": condition, "seed": saved["seed"], "hidden": hidden, "dropout": dropout,
                "ap": result["test"]["average_precision"], "auroc": result["test"]["auroc"], "validation_ap": saved["validation_ap"]})
    aggregates = [{"condition": c, "metrics": {key: {"mean": float(np.mean([r[key] for r in rows if r["condition"] == c])),
        "sample_sd": float(np.std([r[key] for r in rows if r["condition"] == c], ddof=1))} for key in ["ap", "auroc"]}} for c in cfg["experiments"]["conditions"]]
    contrasts = []
    candidate = selection["candidate_condition"]
    for control in ["unary", "decoy_seed", "excess_seed" if candidate == "raw_seed" else "raw_seed"]:
        changes = []
        for seed in cfg["experiments"]["init_seeds"]:
            get = lambda c: next(r["ap"] for r in rows if r["condition"] == c and r["seed"] == seed)
            changes.append(get(candidate) - get(control))
        contrasts.append({"candidate": candidate, "control": control, "paired_ap_changes": changes, "mean": float(np.mean(changes)),
            "sample_sd": float(np.std(changes, ddof=1)), "positive_seeds": sum(v > 0 for v in changes)})
    primary = [r for r in contrasts if r["control"] in {"unary", "decoy_seed"}]
    finding = "positive_preliminary_evidence" if all(r["mean"] > r["sample_sd"] and r["positive_seeds"] == len(cfg["experiments"]["init_seeds"]) for r in primary) else "not_established"
    report = {"status": "completed", "primary_finding": finding, "search_trials": len(plan["jobs"]), "selected_checkpoints": len(rows),
        "checkpoint_replays": len(rows), "candidate_condition": candidate, "selection_sha256": selection_sha, "aggregates": aggregates, "paired_contrasts": contrasts, "per_seed": rows,
        "limits": ["shared internal test partition; training-seed variation only", "source evidence categories are not independent experimental certification",
                   "previous corpus exposure; no external confirmation", "nonedges are unlabeled", "seed biology and sequence fusion have prior work; no global priority claim"]}
    write_json(suite / "verified_results.json", report)
    write_json(suite / "summary.json", {"status": "completed", "primary_finding": finding, "selected_checkpoints": len(rows)})
    return report


def main() -> None:
    """Expose explicit development/selection/test stages without automatic test peeking."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--action", choices=["prepare", "diagnose", "pipeline", "select", "evaluate"], required=True)
    parser.add_argument("--condition");parser.add_argument("--hidden", type=int);parser.add_argument("--dropout", type=float);parser.add_argument("--init-seed", type=int)
    args = parser.parse_args();path = (ROOT / args.config).resolve();cfg = yaml.safe_load(path.read_text())
    set_seed(cfg["seed"]);torch.set_num_threads(cfg["training"]["threads"])
    if args.action == "prepare": prepare(cfg, path)
    elif args.action == "diagnose": diagnose(cfg)
    elif args.action == "select": select(cfg)
    else:
        if cfg["training"]["device"] == "cuda" and not torch.cuda.is_available(): raise RuntimeError("CUDA required")
        if args.action == "evaluate": evaluate(cfg)
        else:
            if args.condition not in cfg["experiments"]["conditions"] or args.hidden not in cfg["experiments"]["hidden_grid"] or args.dropout not in cfg["experiments"]["dropout_grid"] or args.init_seed not in cfg["experiments"]["init_seeds"]:
                raise ValueError("trial outside frozen grid")
            for smoke in [True, False]:
                try:
                    train(cfg, args.condition, args.hidden, args.dropout, args.init_seed, smoke)
                except Exception as exc:
                    run = trial_path(cfg, args.condition, args.hidden, args.dropout, args.init_seed, smoke)
                    if (run / "summary.json").exists():
                        record = json.loads((run / "summary.json").read_text())
                        record.update(status="failed", error=str(exc), traceback=traceback.format_exc())
                        write_json(run / "summary.json", record)
                    raise
                if torch.cuda.is_available(): torch.cuda.empty_cache()
    print(json.dumps({"status": "completed", "action": args.action}))


if __name__ == "__main__": main()
