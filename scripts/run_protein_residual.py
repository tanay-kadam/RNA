"""Locked preparation, training and evaluation for null-regularized protein context."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score
import torch
import torch.nn.functional as F
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_protein_context_transfer import (audit_protocol, check_plan, digest, encode_model, make_model,
    prediction_metrics, score_pairs, standardized_features, write_json)
from scripts.verify_protein_context_transfer_v3 import validate_validation_ap
from src.graph.protein_context import build_transfer_protocol
from src.models.protein_context import context_structure
from src.models.protein_residual import (ProteinPaths, ProteinResidual, context_inputs,
    degree_preserving_shuffle, read_cdhit_clusters)
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
BASELINES = {"rna_sage", "joint_sage", "fusion_gate"}
CODE = ["scripts/run_protein_residual.py", "scripts/queue_protein_residual.py", "src/models/protein_residual.py",
        "src/models/protein_context.py", "src/graph/protein_context.py", "src/graph/joint.py",
        "scripts/run_protein_context_transfer.py", "scripts/verify_protein_context_transfer_v3.py",
        "docs/protein_residual_experiment_plan.md", "docs/protein_context_novelty_brief.md"]


def suite_path(cfg: dict[str, Any]) -> Path:
    """Resolve the isolated suite directory."""
    return ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]


def run_path(cfg: dict[str, Any], regime: str, seed: int, model: str, smoke: bool = False) -> Path:
    """Use separate immutable model and smoke directories."""
    suffix = "_smoke" if smoke else ""
    return suite_path(cfg).parent / f"{cfg['run_name']}_{regime}_{model}_seed{seed}{suffix}"


def prepare_common(cfg: dict[str, Any], config: Path) -> None:
    """Freeze verified covered inputs and representative sequence clusters."""
    suite = suite_path(cfg)
    suite.mkdir(parents=True, exist_ok=True)
    if (suite / "plan.json").exists():
        validate_plan(cfg)
        return
    setup_logging("INFO", log_file=suite / "prepare.log")
    source = ROOT / cfg["source_suite"]
    source_plan = json.loads((source / "plan.json").read_text())
    check_plan(source_plan)
    features = ROOT / cfg["features"]["out_dir"]
    coverage = json.loads((features / "feature_coverage.json").read_text())
    if coverage.get("rna_fm_used") is not True:
        raise ValueError("genuine RNA-FM features required")
    data = dict(np.load(source / "covered_inputs.npz", allow_pickle=False))
    nrna = len(data["rna_features"])
    resolved = json.loads((features / "resolved_sequences.json").read_text())
    fasta = suite / "encoder_inputs.fa"
    with fasta.open("w") as handle:
        for i, old in enumerate(data["original_ids"][:nrna]):
            sequence = "".join(resolved[str(int(old))]["sequence"].upper().split()).replace("U", "T")[:cfg["clustering"]["max_length"]]
            handle.write(f">rna_{i}\n{sequence}\n")
    c = cfg["clustering"]
    command = [str(ROOT / c["binary"]), "-i", str(fasta), "-o", str(suite / "clusters"), "-c", str(c["identity"]),
        "-aS", str(c["coverage"]), "-aL", str(c["coverage"]), "-n", str(c["word_length"]), "-T", str(c["threads"]),
        "-M", "16000", "-d", "0", "-r", "0", "-g", "1"]
    with (suite / "clustering.log").open("w") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    groups = read_cdhit_clusters(suite / "clusters.clstr", nrna, data["sequence_groups"])
    data["sequence_groups"] = groups.astype(str)
    np.savez_compressed(suite / "inputs.npz", **data)
    write_json(suite / "cluster_summary.json", {"sequences": nrna, "clusters": len(np.unique(groups)),
        "largest_cluster": int(np.bincount(groups).max()), "command": command, "not_guaranteed_homology_disjoint": True,
        "binary_sha256": digest(ROOT / c["binary"]), "source_commit": subprocess.check_output(
            ["git", "-C", str(ROOT / c["source_dir"]), "rev-parse", "HEAD"], text=True).strip()})
    plan = {"config": cfg, "config_path": str(config.relative_to(ROOT)), "config_sha256": digest(config),
        "code_sha256": {p: digest(ROOT / p) for p in CODE},
        "files_sha256": {str(p.relative_to(ROOT)): digest(p) for p in [suite / "inputs.npz", suite / "clusters.clstr", suite / "cluster_summary.json"]},
        "source_plan_sha256": digest(source / "plan.json"), "jobs": []}
    for seed in cfg["experiments"]["seeds"]:
        for regime in cfg["experiments"]["regimes"]:
            for model in cfg["experiments"]["models"]:
                plan["jobs"].append({"seed": seed, "regime": regime, "model": model,
                    "run": str(run_path(cfg, regime, seed, model).relative_to(ROOT)),
                    "depends_on": None if model in BASELINES else "rna_sage"})
    write_json(suite / "plan.json", plan)
    write_json(suite / "summary.json", {"status": "prepared_common", "full_runs": len(plan["jobs"])})
    (suite / "links_report.txt").write_text(f"Design: {cfg['design_file']}\nSource: {cfg['source_suite']}\n")


def validate_plan(cfg: dict[str, Any]) -> dict[str, Any]:
    """Check frozen common config, source files and input artifacts."""
    plan = json.loads((suite_path(cfg) / "plan.json").read_text())
    check_plan(plan)
    return plan


def inference_protocol(protocol: dict[str, np.ndarray], data: dict[str, np.ndarray], regime: str, phase: str) -> dict[str, np.ndarray]:
    """Allow only the declared query group's protein partners at inference."""
    result = dict(protocol)
    if regime == "known_partners" and phase != "train":
        other = protocol["test_nodes"] if phase == "val" else protocol["val_nodes"]
        result["message_rpi"] = data["rpi"][~np.isin(data["rpi"], other).any(axis=1)]
    result["shuffled_rpi"] = result["message_rpi"]
    return result


def prepare_seed(cfg: dict[str, Any], seed: int) -> None:
    """Cache fixed paired candidates and independent train/val/test null ensembles."""
    set_seed(seed)
    suite = suite_path(cfg)
    folder = suite / f"seed{seed}"
    folder.mkdir(exist_ok=True)
    setup_logging("INFO", log_file=folder / "prepare.log")
    if (folder / "prepared.json").exists():
        load_seed(cfg, seed)
        return
    data = dict(np.load(suite / "inputs.npz", allow_pickle=False))
    protocol, metadata = build_transfer_protocol(data, data["sequence_groups"], cfg["experiments"], "cold_sequence", seed)
    audit_protocol(data, protocol)
    np.savez_compressed(folder / "protocol.npz", **protocol)
    nrna, npro = len(data["rna_features"]), len(data["protein_features"])
    cache = {}
    null_hashes = []
    for phase in ["train", "val", "test"]:
        pairs = protocol[phase + "_pairs"]
        if phase == "test":
            pairs = np.concatenate([pairs, protocol["ranking_positive"], protocol["ranking_negative"].reshape(-1, 2)])
        p = inference_protocol(protocol, data, "known_partners", phase)
        bridges = p["message_rpi"]
        LOG.info("seed=%d phase=%s queries=%d bridges=%d", seed, phase, len(pairs), len(bridges))
        raw, available = ProteinPaths(bridges, data["ppi"], nrna, npro).features(pairs, cfg["null_model"]["feature_batch_size"])
        nulls, hashes = [], []
        control = None
        for index in range(cfg["null_model"]["samples"] + 1):
            shuffled = degree_preserving_shuffle(bridges, seed + {"train": 1000, "val": 2000, "test": 3000}[phase] + index,
                                                  cfg["experiments"]["bridge_swap_multiplier"])
            for col in [0, 1]:
                np.testing.assert_array_equal(np.sort(bridges[:, col]), np.sort(shuffled[:, col]))
            values, availability = ProteinPaths(shuffled, data["ppi"], nrna, npro).features(pairs, cfg["null_model"]["feature_batch_size"])
            np.testing.assert_array_equal(availability, available)
            if index == 0:
                control = values
            else:
                nulls.append(values)
            hashes.append({"sha256": __import__("hashlib").sha256(shuffled.tobytes()).hexdigest(),
                "changed_pair_fraction": 1 - len(set(map(tuple, bridges)) & set(map(tuple, shuffled))) / max(1, len(bridges))})
        nulls = np.stack(nulls)
        actual, controls = context_inputs(raw, nulls, cfg["null_model"]["sd_floor"], cfg["null_model"]["clip"])
        shuffled_actual, _ = context_inputs(control, nulls, cfg["null_model"]["sd_floor"], cfg["null_model"]["clip"])
        cache.update({phase + "_context": actual, phase + "_null": controls, phase + "_raw": raw,
                      phase + "_shuffled": shuffled_actual, phase + "_available": available})
        null_hashes.append({"phase": phase, "graphs": hashes})
    np.savez_compressed(folder / "context.npz", **cache)
    metadata.update(protocol_sha256=digest(folder / "protocol.npz"), null_ensembles=null_hashes,
        context_sha256=digest(folder / "context.npz"), grouping="CD-HIT-EST representative sequence clusters; not guaranteed homology-disjoint")
    write_json(folder / "protocol.json", metadata)
    write_json(folder / "prepared.json", {"status": "completed", "files": {p.name: digest(p) for p in
        [folder / "protocol.npz", folder / "context.npz", folder / "protocol.json"]}})


def load_seed(cfg: dict[str, Any], seed: int) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], dict[str, Any]]:
    """Reject changed protocol/cache artifacts before training or replay."""
    folder = suite_path(cfg) / f"seed{seed}"
    receipt = json.loads((folder / "prepared.json").read_text())
    for path, sha in receipt["files"].items():
        if digest(folder / path) != sha:
            raise ValueError(f"changed seed artifact: {path}")
    return dict(np.load(folder / "protocol.npz", allow_pickle=False)), dict(np.load(folder / "context.npz", allow_pickle=False)), json.loads((folder / "protocol.json").read_text())


def query_pairs(protocol: dict[str, np.ndarray], phase: str) -> np.ndarray:
    """Keep the cached classification/ranking order explicit."""
    if phase != "test":
        return protocol[phase + "_pairs"]
    return np.concatenate([protocol["test_pairs"], protocol["ranking_positive"], protocol["ranking_negative"].reshape(-1, 2)])


def residual_context(cache: dict[str, np.ndarray], phase: str, model: str, regime: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Use identical input width for raw/normalized residual ablations."""
    actual = cache[phase + "_shuffled"] if model == "shuffled_residual" else cache[phase + "_context"]
    nulls, available = cache[phase + "_null"], cache[phase + "_available"]
    if model == "raw_residual":
        actual = np.pad(cache[phase + "_raw"], ((0, 0), (0, 9)))
        nulls = np.pad(nulls[:, :, :3], ((0, 0), (0, 0), (0, 9)))
    if regime == "isolated" and phase != "train":
        actual, nulls, available = np.zeros_like(actual), np.zeros_like(nulls), np.zeros_like(available)
    return actual, nulls, available


def pair_representation(model: Any, z: torch.Tensor, pairs: np.ndarray, batch: int) -> tuple[np.ndarray, np.ndarray]:
    """Extract detached symmetric baseline pair representations and logits."""
    logits = score_pairs(model, z, pairs, batch)
    outputs = []
    with torch.no_grad():
        for start in range(0, len(pairs), batch):
            q = torch.as_tensor(pairs[start:start + batch], device=z.device)
            a, b = z[q[:, 0]], z[q[:, 1]]
            outputs.append(torch.cat([a * b, (a - b).abs()], dim=1).cpu().numpy())
    rep = np.concatenate(outputs) if outputs else np.empty((0, z.shape[1] * 2))
    return np.concatenate([rep, logits[:, None]], axis=1).astype(np.float32), logits


def train(cfg: dict[str, Any], regime: str, seed: int, name: str, smoke: bool) -> dict[str, Any]:
    """Select only by validation AP, without generating test predictions."""
    plan = validate_plan(cfg)
    run = run_path(cfg, regime, seed, name, smoke)
    if (run / "summary.json").exists():
        old = json.loads((run / "summary.json").read_text())
        if old["status"] in {"trained", "completed"} and old["config_sha256"] == plan["config_sha256"]:
            return old
        raise RuntimeError("existing attempt retained; choose a new run name")
    run.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run / "train.log")
    set_seed(seed)
    started = time.time()
    device = torch.device(cfg["training"]["device"])
    torch.cuda.reset_peak_memory_stats() if device.type == "cuda" else None
    data = dict(np.load(suite_path(cfg) / "inputs.npz", allow_pickle=False))
    protocol, cache, metadata = load_seed(cfg, seed)
    rna, protein, features = standardized_features(data, protocol)
    rt, pt = torch.as_tensor(rna, device=device), torch.as_tensor(protein, device=device)
    structures = {phase: context_structure(inference_protocol(protocol, data, regime, phase), len(data["types"]), len(rna), device)
                  for phase in ["train", "val"]}
    record: dict[str, Any] = {"run_name": run.name, "status": "running", "model": name, "regime": regime, "seed": seed,
        "smoke": smoke, "config_sha256": plan["config_sha256"], "code_sha256": plan["code_sha256"],
        "protocol_sha256": metadata["protocol_sha256"], "context_sha256": metadata["context_sha256"], "features": features,
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu", "gpu": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "command": sys.argv, "host": platform.node(), "torch": str(torch.__version__), "stage": "baseline" if name in BASELINES else "residual"}
    write_json(run / "summary.json", record)
    (run / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    (run / "links_report.txt").write_text(f"Design: {cfg['design_file']}\nProtocol: {metadata['protocol_sha256']}\nContext: {metadata['context_sha256']}\n")
    try:
        pairs = {phase: query_pairs(protocol, phase) for phase in ["train", "val"]}
        base_model, reps, logits = None, {}, {}
        if name in BASELINES:
            model = make_model(name, rna.shape[1], protein.shape[1], cfg).to(device)
        else:
            base_run = run_path(cfg, regime, seed, "rna_sage")
            baseline = json.loads((base_run / "summary.json").read_text())
            if baseline["status"] not in {"trained", "completed"} or digest(base_run / "checkpoint.pt") != baseline["checkpoint_sha256"]:
                raise ValueError("matching trained RNA-only baseline required")
            record["baseline_checkpoint_sha256"] = baseline["checkpoint_sha256"]
            record["baseline_seconds"] = baseline["elapsed_seconds"]
            base_model = make_model("rna_sage", rna.shape[1], protein.shape[1], cfg).to(device)
            base_model.load_state_dict(torch.load(base_run / "checkpoint.pt", map_location=device, weights_only=False)["state_dict"])
            base_model.eval()
            with torch.no_grad():
                z = encode_model(base_model, rt, pt, structures["train"])
                for phase in pairs:
                    rep, logit = pair_representation(base_model, z, pairs[phase], cfg["training"]["score_batch_size"])
                    reps[phase], logits[phase] = torch.as_tensor(rep, device=device), torch.as_tensor(logit, device=device)
            set_seed(seed)
            model = ProteinResidual(reps["train"].shape[1], 12, cfg["training"]["hidden_dim"], cfg["training"]["dropout"], name == "path_linear").to(device)
        contexts = {phase: tuple(torch.as_tensor(v, device=device) for v in residual_context(cache, phase, name, regime)) for phase in pairs}
        optimizer = torch.optim.Adam(model.parameters(), lr=cfg["training"]["lr"])
        set_seed(seed + 10000)
        rng = np.random.default_rng(seed + 800)
        settings = cfg["smoke"] if smoke else cfg["training"]
        validation = np.arange(len(pairs["val"]))
        if smoke:
            validation = np.concatenate([np.flatnonzero(protocol["val_labels"] == label)[:settings["validation_pairs_per_class"]] for label in [1, 0]])
        labels = torch.as_tensor(protocol["train_labels"], device=device)
        history, best, best_epoch, state = [], -1., 0, None
        for epoch in range(settings["epochs"]):
            model.train()
            ids = rng.choice(len(pairs["train"]), min(settings["train_pairs_per_epoch"], len(pairs["train"])), replace=False)
            indexes = torch.as_tensor(ids, device=device)
            optimizer.zero_grad()
            if name in BASELINES:
                z = encode_model(model, rt, pt, structures["train"])
                output = model.decoder(z, torch.as_tensor(pairs["train"][ids], device=device))
                penalty = output.new_zeros(())
            else:
                context, null, available = contexts["train"]
                output = model(logits["train"][indexes], reps["train"][indexes], context[indexes], available[indexes])
                null_id = epoch % len(null)
                penalty = model.correction(reps["train"][indexes], null[null_id, indexes], available[indexes]).square().mean()
            supervised = F.binary_cross_entropy_with_logits(output, labels[indexes])
            weight = cfg["null_model"]["penalty"] if name in {"null_regularized", "shuffled_residual"} else 0.
            loss = supervised + weight * penalty
            loss.backward()
            if not torch.isfinite(loss) or any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                raise ValueError("nonfinite loss/gradient")
            optimizer.step()
            model.eval()
            with torch.no_grad():
                if name in BASELINES:
                    vz = encode_model(model, rt, pt, structures["val"])
                    scores = score_pairs(model, vz, pairs["val"][validation], cfg["training"]["score_batch_size"])
                else:
                    context, _, available = contexts["val"]
                    scores = model(logits["val"][validation], reps["val"][validation], context[validation], available[validation]).cpu().numpy()
            ap = float(average_precision_score(protocol["val_labels"][validation], scores))
            history.append({"epoch": epoch + 1, "loss": float(loss.detach()), "supervised": float(supervised.detach()),
                            "null_penalty": float(penalty.detach()), "validation_ap": ap})
            if ap > best:
                best, best_epoch = ap, epoch + 1
                state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
            if epoch == 0 or (epoch + 1) % 10 == 0:
                LOG.info("%s epoch=%d loss=%.5f valAP=%.5f", run.name, epoch + 1, history[-1]["loss"], ap)
            if not smoke and epoch + 1 >= settings["min_epochs"] and epoch + 1 - best_epoch >= settings["patience"]:
                break
        if state is None:
            raise ValueError("no selected checkpoint")
        torch.save({"state_dict": state, "model": name, "selected_by": "validation AP", "best_epoch": best_epoch,
                    "protocol_sha256": metadata["protocol_sha256"]}, run / "checkpoint.pt")
        write_json(run / "history.json", {"epochs": history})
        record.update(status="completed" if smoke else "trained", best_epoch=best_epoch, stopped_epoch=len(history), best_validation_ap=best,
            parameter_count=sum(p.numel() for p in model.parameters()), checkpoint_sha256=digest(run / "checkpoint.pt"),
            elapsed_seconds=time.time() - started, peak_memory_mib=torch.cuda.max_memory_allocated() / 1024 ** 2 if device.type == "cuda" else None)
    except Exception as exc:
        record.update(status="failed", error=str(exc), traceback=traceback.format_exc(), elapsed_seconds=time.time() - started)
        LOG.exception("run failed: %s", run.name)
    write_json(run / "summary.json", record)
    return record


def score_run(cfg: dict[str, Any], regime: str, seed: int, name: str) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Reload the actual selected checkpoint and return saved-order decomposed scores."""
    set_seed(seed)
    device = torch.device(cfg["training"]["device"])
    data = dict(np.load(suite_path(cfg) / "inputs.npz", allow_pickle=False))
    protocol, cache, metadata = load_seed(cfg, seed)
    rna, protein, _ = standardized_features(data, protocol)
    rt, pt = torch.as_tensor(rna, device=device), torch.as_tensor(protein, device=device)
    run = run_path(cfg, regime, seed, name)
    record = json.loads((run / "summary.json").read_text())
    if digest(run / "checkpoint.pt") != record["checkpoint_sha256"]:
        raise ValueError("checkpoint changed")
    base_name = name if name in BASELINES else "rna_sage"
    base = make_model(base_name, rna.shape[1], protein.shape[1], cfg).to(device)
    checkpoint_path = run / "checkpoint.pt" if name in BASELINES else run_path(cfg, regime, seed, "rna_sage") / "checkpoint.pt"
    if name not in BASELINES and digest(checkpoint_path) != record["baseline_checkpoint_sha256"]:
        raise ValueError("frozen baseline changed")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    base.load_state_dict(checkpoint["state_dict"])
    base.eval()
    residual = None
    if name not in BASELINES:
        residual = ProteinResidual(2 * cfg["training"]["hidden_dim"] + 1, 12, cfg["training"]["hidden_dim"], cfg["training"]["dropout"], name == "path_linear").to(device)
        residual.load_state_dict(torch.load(run / "checkpoint.pt", map_location=device, weights_only=False)["state_dict"])
        residual.eval()
    predictions = {}
    for phase in ["val", "test"]:
        p = inference_protocol(protocol, data, regime, phase)
        structure = context_structure(p, len(data["types"]), len(rna), device)
        pairs = query_pairs(protocol, phase)
        with torch.no_grad():
            z = encode_model(base, rt, pt, structure)
            rep, b = pair_representation(base, z, pairs, cfg["training"]["score_batch_size"])
            delta = np.zeros_like(b)
            if residual is not None:
                context, _, available = residual_context(cache, phase, name, regime)
                for start in range(0, len(pairs), cfg["training"]["score_batch_size"]):
                    end = start + cfg["training"]["score_batch_size"]
                    delta[start:end] = residual.correction(torch.as_tensor(rep[start:end], device=device),
                        torch.as_tensor(context[start:end], device=device), torch.as_tensor(available[start:end], device=device)).cpu().numpy()
                if regime == "isolated":
                    np.testing.assert_array_equal(delta, 0)
            total = b + delta
        if phase == "val":
            predictions["validation"] = total
        else:
            ntest, nq = len(protocol["test_pairs"]), len(protocol["ranking_positive"])
            predictions.update(test=total[:ntest], ranking_positive=total[ntest:ntest + nq],
                ranking_negative=total[ntest + nq:].reshape(protocol["ranking_negative"].shape[:2]),
                test_baseline=b[:ntest], test_correction=delta[:ntest])
    return predictions, record


def verify(cfg: dict[str, Any]) -> dict[str, Any]:
    """Score only after training finishes; replay all checkpoints and classify contrasts."""
    plan = validate_plan(cfg)
    suite = suite_path(cfg)
    setup_logging("INFO", log_file=suite / "verify.log")
    for job in plan["jobs"]:
        assert json.loads((ROOT / job["run"] / "summary.json").read_text())["status"] in {"trained", "completed"}
    rows = []
    for job in plan["jobs"]:
        regime, seed, name = job["regime"], job["seed"], job["model"]
        protocol, cache, _ = load_seed(cfg, seed)
        predictions, record = score_run(cfg, regime, seed, name)
        path = ROOT / job["run"] / "predictions.npz"
        if path.exists():
            old = dict(np.load(path))
            for key in predictions:
                np.testing.assert_allclose(old[key], predictions[key], rtol=2e-5, atol=2e-5)
            predictions = old
        else:
            np.savez_compressed(path, **predictions)
        result = prediction_metrics(protocol, predictions)
        drift = validate_validation_ap(record["best_validation_ap"], protocol["val_labels"], predictions["validation"])
        replay, _ = score_run(cfg, regime, seed, name)
        for key in predictions:
            np.testing.assert_allclose(replay[key], predictions[key], rtol=2e-5, atol=2e-5)
        history = json.loads((path.parent / "history.json").read_text())["epochs"]
        assert record["best_epoch"] == max(history, key=lambda h: h["validation_ap"])["epoch"]
        available = residual_context(cache, "test", name, regime)[2][:len(protocol["test_pairs"])] > 0
        record.update(status="completed", metrics=result, predictions_sha256=digest(path),
            verification={"status": "passed", "all_prediction_scores_replayed": True, "validation_ap_check": drift},
            test_context_available_fraction=float(available.mean()))
        write_json(path.parent / "summary.json", record)
        rows.append({"regime": regime, "seed": seed, "model": name, "ap": result["test"]["average_precision"],
            "auroc": result["test"]["auroc"], "mrr": result["ranking"].get("mrr"), "context_fraction": float(available.mean()),
            "elapsed_seconds": record["elapsed_seconds"], "baseline_seconds": record.get("baseline_seconds", 0)})
        LOG.info("verified %s AP=%.5f", path.parent.name, rows[-1]["ap"])
    aggregates, contrasts = [], []
    for regime in cfg["experiments"]["regimes"]:
        for name in cfg["experiments"]["models"]:
            subset = [r for r in rows if r["regime"] == regime and r["model"] == name]
            aggregates.append({"regime": regime, "model": name, "metrics": {key: {"mean": float(np.mean([r[key] for r in subset])),
                "sample_sd": float(np.std([r[key] for r in subset], ddof=1))} for key in ["ap", "auroc", "mrr", "context_fraction"] if all(r[key] is not None for r in subset)}})
        for treatment, control in [("null_regularized", "null_features"), ("null_regularized", "shuffled_residual"),
                                   ("null_features", "raw_residual"), ("null_regularized", "rna_sage"),
                                   ("null_regularized", "joint_sage"), ("null_regularized", "path_linear")]:
            differences = []
            for seed in cfg["experiments"]["seeds"]:
                get = lambda model: next(r["ap"] for r in rows if r["regime"] == regime and r["seed"] == seed and r["model"] == model)
                differences.append(get(treatment) - get(control))
            contrasts.append({"regime": regime, "treatment": treatment, "control": control, "paired_ap": differences,
                              "mean": float(np.mean(differences)), "sample_sd": float(np.std(differences, ddof=1)),
                              "positive_seeds": sum(v > 0 for v in differences)})
    primary = [r for r in contrasts if r["regime"] == "known_partners" and r["control"] in {"null_features", "shuffled_residual"}]
    finding = "not_supported" if any(r["mean"] <= 0 for r in primary) else "inconclusive" if any(
        r["positive_seeds"] < len(cfg["experiments"]["seeds"]) or r["mean"] <= r["sample_sd"] for r in primary) else "positive_preliminary_evidence"
    report = {"status": "completed", "verification": "passed", "full_runs": len(rows), "checkpoint_replays": len(rows),
              "primary_finding": finding, "aggregates": aggregates, "paired_contrasts": contrasts, "per_seed": rows,
              "limits": ["within-corpus adaptive follow-up", "representative clusters do not guarantee homology independence",
                         "known-partner and isolated scenarios are different information regimes", "no causal or biological validation claim",
                         "fixed budget; three seeds; no significance or global novelty claim"]}
    write_json(suite / "verified_results.json", report)
    with (suite / "per_seed_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(suite / "summary.json", {"status": "completed", "full_runs": len(rows), "verification": "passed", "primary_finding": finding})
    return report


def main() -> None:
    """Expose independently restartable, evidence-preserving experiment phases."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--action", choices=["prepare", "cache", "pipeline", "verify"], required=True)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--regime")
    parser.add_argument("--model")
    args = parser.parse_args()
    path = (ROOT / args.config).resolve()
    cfg = yaml.safe_load(path.read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["training"]["threads"])
    if args.action == "prepare":
        prepare_common(cfg, path)
    elif args.action == "cache":
        validate_plan(cfg)
        prepare_seed(cfg, args.seed)
    else:
        if cfg["training"]["device"] == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA required; no silent CPU fallback")
        if args.action == "verify":
            verify(cfg)
        else:
            if args.seed not in cfg["experiments"]["seeds"] or args.regime not in cfg["experiments"]["regimes"] or args.model not in cfg["experiments"]["models"]:
                raise ValueError("job outside frozen plan")
            for smoke in [True, False]:
                record = train(cfg, args.regime, args.seed, args.model, smoke)
                if record["status"] not in {"trained", "completed"}:
                    raise RuntimeError("failed attempt preserved")
                torch.cuda.empty_cache() if torch.cuda.is_available() else None
    print(json.dumps({"status": "completed", "action": args.action}))


if __name__ == "__main__":
    main()
