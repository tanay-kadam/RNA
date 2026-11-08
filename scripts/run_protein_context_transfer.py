"""Prepare, train, and verify the locked protein-context transfer experiment."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
from typing import Any

import networkx as nx
import numpy as np
from sklearn.metrics import average_precision_score, f1_score, precision_recall_curve, roc_auc_score
import torch
from torch import nn
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.graph.joint import average_ranks
from src.graph.protein_context import build_transfer_protocol, exact_sequence_groups, induce_covered_graph
from src.models.protein_context import ContextTeacher, SequenceStudent, bernoulli_distillation, context_structure
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
TEACHERS = {"student_rna": "fusion_no_protein", "student_protein": "fusion_gate", "student_shuffled": "fusion_shuffled"}
CODE = ["scripts/run_protein_context_transfer.py", "scripts/queue_protein_context_transfer.py",
        "src/graph/protein_context.py", "src/models/protein_context.py", "src/graph/joint.py",
        "src/utils/seed.py", "docs/protein_context_contribution.md"]


def digest(path: Path) -> str:
    """Hash immutable source or artifact bytes."""
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_json(path: Path, value: dict[str, Any]) -> None:
    """Atomically publish finite JSON records."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def run_directory(cfg: dict[str, Any], split: str, seed: int, model: str, smoke: bool = False) -> Path:
    """Resolve a model's unique artifact directory."""
    suffix = "_smoke" if smoke else ""
    return ROOT / cfg["paths"]["results_dir"] / "runs" / f"{cfg['run_name']}_{split}_{model}_seed{seed}{suffix}"


def prepare(cfg: dict[str, Any], config_path: Path, suite: Path) -> None:
    """Freeze aligned covered inputs, protocols and the execution manifest once."""
    suite.mkdir(parents=True, exist_ok=True)
    if (suite / "plan.json").exists():
        plan = json.loads((suite / "plan.json").read_text())
        if plan["config_sha256"] != digest(config_path):
            raise RuntimeError("existing design/config mismatch; use a new run name")
        check_plan(plan)
        return
    setup_logging("INFO", log_file=suite / "prepare.log")
    f = ROOT / cfg["features"]["out_dir"]
    g = ROOT / cfg["paths"]["processed_dir"]
    rna_cov = json.loads((f / "feature_coverage.json").read_text())
    pro_cov = json.loads((f / "protein_feature_coverage.json").read_text())
    if rna_cov.get("rna_fm_used") is not True or pro_cov.get("esm2_used") is not True:
        raise RuntimeError("verified RNA-FM and ESM-2 required")
    if digest(f / "rna_features.npy") != rna_cov["rna_features_sha256"]:
        raise RuntimeError("RNA feature hash mismatch")
    if digest(f / "protein_features.npy") != pro_cov["features_sha256"]:
        raise RuntimeError("protein feature hash mismatch")
    if cfg["data"]["sequence_covered_only"] is not True:
        raise ValueError("this contribution requires the sequence-covered graph")
    original = dict(np.load(g / "graph.npz", allow_pickle=False))
    rmask, pmask = np.load(f / "rna_has_sequence.npy"), np.load(f / "protein_has_sequence.npy")
    data, original_ids = induce_covered_graph(original, rmask, pmask)
    nrna = int((data["types"] == 0).sum())
    if int(rmask.sum()) != rna_cov["encoded"] or int(pmask.sum()) != pro_cov["encoded"]:
        raise ValueError("mask coverage does not match provenance")
    data["rna_features"] = np.load(f / "rna_features.npy")[rmask]
    data["protein_features"] = np.load(f / "protein_features.npy")[pmask]
    if not all(np.isfinite(data[k]).all() for k in ["rna_features", "protein_features"]):
        raise ValueError("nonfinite encoder features")
    groups = exact_sequence_groups(json.loads((f / "resolved_sequences.json").read_text()), original_ids[:nrna], rna_cov["max_length"])
    np.savez_compressed(suite / "covered_inputs.npz", **data, original_ids=original_ids, sequence_groups=groups)
    with (g / "nodes.tsv").open() as handle:
        nodes = list(csv.DictReader(handle, delimiter="\t"))
    if len(nodes) != len(original["types"]):
        raise ValueError("node metadata length mismatch")
    with (suite / "node_mapping.tsv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["node_index", "original_index", "node_id", "name", "node_kind", "sequence_group"])
        for new, old in enumerate(original_ids):
            row = nodes[old]
            writer.writerow([new, old, row["node_id"], row["name"], row["node_kind"], groups[new] if new < nrna else ""])
    graph = nx.Graph()
    graph.add_nodes_from(range(len(original_ids)))
    for kind in ["rri", "rpi", "ppi"]:
        graph.add_edges_from(data[kind])
    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    graph_summary = {"nodes": len(original_ids), "rna_nodes": nrna, "protein_nodes": len(original_ids) - nrna,
        "edges": graph.number_of_edges(), "edges_by_relation": {key: len(data[key]) for key in ["rri", "rpi", "ppi"]},
        "components": len(components), "largest_component": len(components[0]), "isolates": nx.number_of_isolates(graph),
        "exact_sequence_groups": len(np.unique(groups)), "grouping_is_homology_disjoint": False}
    write_json(suite / "graph_summary.json", graph_summary)
    sources = [g / "graph.npz", g / "nodes.tsv", f / "rna_features.npy", f / "protein_features.npy",
        f / "rna_has_sequence.npy", f / "protein_has_sequence.npy", f / "resolved_sequences.json",
        f / "feature_coverage.json", f / "protein_feature_coverage.json"]
    plan: dict[str, Any] = {"run_name": cfg["run_name"], "status": "prepared", "config": cfg,
        "config_path": str(config_path.relative_to(ROOT)), "config_sha256": digest(config_path),
        "source_sha256": {str(p.relative_to(ROOT)): digest(p) for p in sources},
        "code_sha256": {p: digest(ROOT / p) for p in CODE}, "files_sha256": {}, "jobs": []}
    for split in cfg["experiments"]["splits"]:
        for seed in cfg["experiments"]["seeds"]:
            set_seed(seed)
            LOG.info("preparing %s seed=%d", split, seed)
            arrays, metadata = build_transfer_protocol(data, groups, cfg["experiments"], split, seed)
            folder = suite / "protocols" / f"{split}_seed{seed}"
            folder.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(folder / "protocol.npz", **arrays)
            metadata["protocol_sha256"] = digest(folder / "protocol.npz")
            metadata["sequence_groups_sha256"] = hashlib.sha256(groups.tobytes()).hexdigest()
            metadata["structure_sha256"] = {key: hashlib.sha256(arrays[key].tobytes()).hexdigest()
                                           for key in ["message_rri", "message_rpi", "message_ppi", "shuffled_rpi"]}
            write_json(folder / "protocol.json", metadata)
            for name in cfg["experiments"]["models"]:
                plan["jobs"].append({"split": split, "seed": seed, "model": name,
                                     "depends_on": TEACHERS.get(name), "run": str(run_directory(cfg, split, seed, name).relative_to(ROOT))})
    for path in [suite / "covered_inputs.npz", suite / "node_mapping.tsv", suite / "graph_summary.json",
                 *sorted((suite / "protocols").glob("*/*"))]:
        plan["files_sha256"][str(path.relative_to(ROOT))] = digest(path)
    (suite / "links_report.txt").write_text("Design: " + cfg["design_file"] + "\nInputs: covered_inputs.npz\nProtocols: protocols/\n")
    (suite / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    write_json(suite / "plan.json", plan)
    write_json(suite / "summary.json", {"status": "prepared", "jobs": len(plan["jobs"]), "graph": graph_summary})


def check_plan(plan: dict[str, Any]) -> None:
    """Reject changed configs, code and prepared input/protocol artifacts."""
    for path, expected in {**plan["code_sha256"], **plan["files_sha256"], plan["config_path"]: plan["config_sha256"]}.items():
        if digest(ROOT / path) != expected:
            raise RuntimeError(f"frozen experiment file changed: {path}")


def standardized_features(data: dict[str, np.ndarray], protocol: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Fit RNA scaling on warm IDs; append RNA subtype and keep domains separate."""
    raw = data["rna_features"]
    fit = protocol["warm_nodes"]
    mean, std = raw[fit].mean(0), raw[fit].std(0)
    std[std < 1e-6] = 1
    types = protocol["subtype_ids"][:len(raw)]
    # Reserve only RNA subtype columns; protein subtype labels never enter students.
    one_hot = np.eye(int(types.max()) + 1, dtype=np.float32)[types]
    rna = np.concatenate([(raw - mean) / std, one_hot], axis=1)
    protein = data["protein_features"]
    pmean, pstd = protein.mean(0), protein.std(0)
    pstd[pstd < 1e-6] = 1
    return rna.astype(np.float32), ((protein - pmean) / pstd).astype(np.float32), {
        "rna_scaler_fit_nodes": len(fit), "rna_scaler_fit_ids_sha256": hashlib.sha256(fit.tobytes()).hexdigest(),
        "protein_scaler_fit_nodes": len(protein), "encoders_frozen": True}


def make_model(name: str, rna_dim: int, protein_dim: int, cfg: dict[str, Any]) -> nn.Module:
    """Construct independent original model implementations for each condition."""
    t = cfg["training"]
    if name == "sequence_mlp" or name in TEACHERS:
        return SequenceStudent(rna_dim, t["hidden_dim"], t["dropout"])
    mode = {"rna_sage": "rna_sage", "joint_sage": "joint_sage", "fusion_mean": "mean"}.get(name, "gate")
    if name not in {"rna_sage", "joint_sage", "fusion_mean", "fusion_gate", "fusion_no_protein", "fusion_shuffled"}:
        raise ValueError(name)
    return ContextTeacher(rna_dim, protein_dim, t["hidden_dim"], t["layers"], t["dropout"], mode, name != "fusion_no_protein")


def encode_model(model: nn.Module, rna: torch.Tensor, protein: torch.Tensor, structure: Any) -> torch.Tensor:
    """Students cannot receive graph inputs through their encoding API."""
    return model.encode(rna) if isinstance(model, SequenceStudent) else model.encode(rna, protein, structure)[0]


def score_pairs(model: nn.Module, z: torch.Tensor, pairs: np.ndarray, batch: int) -> np.ndarray:
    """Score independent pair batches without changing inference context."""
    result = []
    with torch.no_grad():
        for start in range(0, len(pairs), batch):
            q = torch.as_tensor(pairs[start:start + batch], device=z.device)
            result.append(model.decoder(z, q).cpu().numpy())
    return np.concatenate(result) if result else np.empty(0, dtype=np.float32)


def train_one(cfg: dict[str, Any], plan: dict[str, Any], data: dict[str, np.ndarray],
              protocol: dict[str, np.ndarray], metadata: dict[str, Any], split: str,
              seed: int, name: str, smoke: bool) -> dict[str, Any]:
    """Train with validation AP only; no test scores are read or generated here."""
    run = run_directory(cfg, split, seed, name, smoke)
    if (run / "summary.json").exists():
        old = json.loads((run / "summary.json").read_text())
        if old.get("status") in {"trained", "completed"} and old.get("config_sha256") == plan["config_sha256"]:
            if not smoke and digest(run / "checkpoint.pt") != old["checkpoint_sha256"]:
                raise RuntimeError(f"existing checkpoint changed: {run}")
            return old
        raise RuntimeError(f"refusing to overwrite prior attempt: {run}")
    run.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run / "train.log")
    set_seed(seed)
    started = time.time()
    device = torch.device(cfg["training"]["device"])
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    rna, protein, feature_record = standardized_features(data, protocol)
    rt, pt = torch.as_tensor(rna, device=device), torch.as_tensor(protein, device=device)
    structure = context_structure(protocol, len(data["types"]), len(rna), device, name == "fusion_shuffled")
    model = make_model(name, rna.shape[1], protein.shape[1], cfg).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=cfg["training"]["lr"])
    record: dict[str, Any] = {"run_name": run.name, "status": "running", "model": name, "split": split,
        "seed": seed, "smoke": smoke, "features": feature_record, "protocol_sha256": metadata["protocol_sha256"],
        "config_sha256": plan["config_sha256"], "code_sha256": plan["code_sha256"], "command": sys.argv,
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu", "host": platform.node(),
        "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"), "torch": str(torch.__version__),
        "parameter_count": sum(p.numel() for p in model.parameters()), "teacher": TEACHERS.get(name),
        "implementation": "original repository plain-PyTorch implementation; AI-assisted; standard components credited in design"}
    (run / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    (run / "links_report.txt").write_text(f"Design: {cfg['design_file']}\nProtocol: {metadata['protocol_sha256']}\nTeacher: {TEACHERS.get(name)}\n")
    write_json(run / "summary.json", record)
    try:
        pairs, labels = protocol["train_pairs"], protocol["train_labels"]
        teacher_logits = None
        if name in TEACHERS:
            teacher_path = run_directory(cfg, split, seed, TEACHERS[name])
            teacher_record = json.loads((teacher_path / "summary.json").read_text())
            if teacher_record["status"] not in {"trained", "completed"} or teacher_record["protocol_sha256"] != metadata["protocol_sha256"]:
                raise RuntimeError("matching trained teacher is required")
            checkpoint = torch.load(teacher_path / "checkpoint.pt", map_location=device, weights_only=False)
            if digest(teacher_path / "checkpoint.pt") != teacher_record["checkpoint_sha256"]:
                raise RuntimeError("teacher checkpoint hash mismatch")
            teacher = make_model(TEACHERS[name], rna.shape[1], protein.shape[1], cfg).to(device)
            teacher.load_state_dict(checkpoint["state_dict"])
            teacher.eval()
            teacher_structure = context_structure(protocol, len(data["types"]), len(rna), device, name == "student_shuffled")
            with torch.no_grad():
                tz = encode_model(teacher, rt, pt, teacher_structure)
                teacher_logits = torch.as_tensor(score_pairs(teacher, tz, pairs, cfg["training"]["score_batch_size"]), device=device)
            record["teacher_checkpoint_sha256"] = teacher_record["checkpoint_sha256"]
            record["teacher_elapsed_seconds"] = teacher_record["elapsed_seconds"]
            del teacher, tz, teacher_structure
            # Teacher construction consumes RNG; reset so plain/distilled students share dropout draws.
            set_seed(seed + 10000)
        else:
            set_seed(seed + 10000)
        val_pairs, val_labels = protocol["val_pairs"], protocol["val_labels"]
        if smoke:
            k = cfg["smoke"]["validation_pairs_per_class"]
            idx = np.concatenate([np.flatnonzero(val_labels == label)[:k] for label in [1, 0]])
            val_pairs, val_labels = val_pairs[idx], val_labels[idx]
        settings = cfg["smoke"] if smoke else cfg["training"]
        rng = np.random.default_rng(seed + 800)
        history, best, best_epoch, state = [], -1., 0, None
        train_labels = torch.as_tensor(labels, device=device)
        for epoch in range(settings["epochs"]):
            model.train()
            indexes = rng.choice(len(pairs), min(settings["train_pairs_per_epoch"], len(pairs)), replace=False)
            indexes_t = torch.as_tensor(indexes, device=device)
            optimizer.zero_grad()
            z = encode_model(model, rt, pt, structure)
            logits = model.decoder(z, torch.as_tensor(pairs[indexes], device=device))
            supervised = nn.functional.binary_cross_entropy_with_logits(logits, train_labels[indexes_t])
            kd = bernoulli_distillation(logits, teacher_logits[indexes_t], cfg["distillation"]["temperature"]) if teacher_logits is not None else logits.new_zeros(())
            weight = cfg["distillation"]["weight"] if teacher_logits is not None else 0.
            loss = (1 - weight) * supervised + weight * kd
            if not torch.isfinite(loss):
                raise RuntimeError("nonfinite training loss")
            loss.backward()
            if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                raise RuntimeError("nonfinite gradient")
            optimizer.step()
            model.eval()
            with torch.no_grad():
                z = encode_model(model, rt, pt, structure)
            scores = score_pairs(model, z, val_pairs, cfg["training"]["score_batch_size"])
            ap = float(average_precision_score(val_labels, scores))
            history.append({"epoch": epoch + 1, "loss": float(loss.detach()), "supervised_loss": float(supervised.detach()),
                            "distillation_loss": float(kd.detach()), "validation_ap": ap})
            if ap > best:
                best, best_epoch = ap, epoch + 1
                state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
            if epoch == 0 or (epoch + 1) % 10 == 0:
                LOG.info("%s epoch=%d loss=%.5f val_AP=%.5f", run.name, epoch + 1, history[-1]["loss"], ap)
            if not smoke and epoch + 1 >= settings["min_epochs"] and epoch + 1 - best_epoch >= settings["patience"]:
                break
        if state is None:
            raise RuntimeError("no validation-selected checkpoint")
        checkpoint = {"state_dict": state, "model": name, "best_epoch": best_epoch, "selected_by": "validation AP",
            "protocol_sha256": metadata["protocol_sha256"], "config_sha256": plan["config_sha256"]}
        torch.save(checkpoint, run / "checkpoint.pt")
        write_json(run / "history.json", {"epochs": history})
        record.update(status="completed" if smoke else "trained", best_epoch=best_epoch, stopped_epoch=len(history),
            best_validation_ap=best, checkpoint_sha256=digest(run / "checkpoint.pt"),
            elapsed_seconds=time.time() - started, peak_gpu_memory_mib=torch.cuda.max_memory_allocated() / 1024 ** 2 if device.type == "cuda" else None)
    except Exception as exc:
        record.update(status="failed", error=str(exc), traceback=traceback.format_exc(), elapsed_seconds=time.time() - started)
        LOG.exception("training failed: %s", run.name)
    write_json(run / "summary.json", record)
    return record


def binary_metrics(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict[str, Any]:
    """Compute classification metrics without interpreting nonedges as confirmed negatives."""
    if len(np.unique(labels)) < 2:
        return {"status": "insufficient_classes", "pairs": len(labels)}
    return {"auroc": float(roc_auc_score(labels, scores)), "average_precision": float(average_precision_score(labels, scores)),
            "f1": float(f1_score(labels, scores >= threshold)), "positive": int(labels.sum()), "negative": int((1 - labels).sum())}


def prediction_metrics(protocol: dict[str, np.ndarray], predictions: dict[str, np.ndarray]) -> dict[str, Any]:
    """Select F1 threshold on validation only and use average tie rank."""
    precision, recall, thresholds = precision_recall_curve(protocol["val_labels"], predictions["validation"])
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    threshold = float(thresholds[int(np.argmax(f1))]) if len(thresholds) else 0.
    result = {"validation": binary_metrics(protocol["val_labels"], predictions["validation"], threshold),
              "test": binary_metrics(protocol["test_labels"], predictions["test"], threshold), "threshold": threshold}
    rp, rn = predictions["ranking_positive"], predictions["ranking_negative"]
    if len(rp):
        ranks = average_ranks(rp, rn)
        result["ranking"] = {"mrr": float((1 / ranks).mean()), "hits_at_10": float((ranks <= 10).mean()),
                             "queries": len(ranks), "negatives_per_query": rn.shape[1]}
    else:
        result["ranking"] = {"status": "no_retained_queries"}
    if len(protocol["test_nodes"]):
        cold_count = np.isin(protocol["test_pairs"], protocol["test_nodes"]).sum(axis=1)
        result["cold_strata"] = {name: binary_metrics(protocol["test_labels"][cold_count == count], predictions["test"][cold_count == count], threshold)
                                for name, count in [("cold_warm", 1), ("cold_cold", 2)]}
    return result


def audit_protocol(data: dict[str, np.ndarray], protocol: dict[str, np.ndarray]) -> None:
    """Verify role separation, candidate filtering, group split and shuffle degrees."""
    pairs = lambda x: {tuple(sorted(map(int, row))) for row in x}
    known = pairs(data["rri"])
    structure = pairs(protocol["message_rri"])
    sup = pairs(protocol["supervised_positive"])
    assert not structure & sup
    held = np.concatenate([protocol["val_nodes"], protocol["test_nodes"]])
    for key in ["train_pairs", "message_rri", "message_rpi", "message_ppi", "shuffled_rpi"]:
        assert not np.isin(protocol[key], held).any(), key
    assert not set(data["sequence_groups"][protocol["val_nodes"]]) & set(data["sequence_groups"][protocol["test_nodes"]])
    if len(held):
        assert not set(data["sequence_groups"][held]) & set(data["sequence_groups"][protocol["warm_nodes"]])
    negatives = []
    for key in ["train", "val", "test"]:
        labels = protocol[key + "_labels"]
        positive = pairs(protocol[key + "_pairs"][labels == 1])
        negative = pairs(protocol[key + "_pairs"][labels == 0])
        assert positive <= known and not negative & known
        if key != "train":
            assert not positive & (structure | sup)
        negatives.append(negative)
    assert all(not negatives[i] & negatives[j] for i in range(3) for j in range(i))
    assert not np.isin(protocol["val_pairs"], protocol["test_nodes"]).any()
    assert not np.isin(protocol["test_pairs"], protocol["val_nodes"]).any()
    for col in [0, 1]:
        np.testing.assert_array_equal(np.sort(protocol["message_rpi"][:, col]), np.sort(protocol["shuffled_rpi"][:, col]))
    assert len(pairs(protocol["shuffled_rpi"])) == len(protocol["shuffled_rpi"])
    assert not pairs(protocol["ranking_negative"].reshape(-1, 2)) & (known | set.union(*negatives))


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
        else:
            np.savez_compressed(run / "predictions.npz", **predictions)
        result = prediction_metrics(protocol, predictions)
        np.testing.assert_allclose(result["validation"]["average_precision"], record["best_validation_ap"], atol=1e-8)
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
            "query_batch_sizes": [7, 11, batch], "symmetric": True, "metric_recomputation": True},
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
    """Expose preparation, one per-GPU smoke/training pipeline, and final verification."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--action", required=True, choices=["prepare", "pipeline", "verify"])
    parser.add_argument("--split")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--model")
    args = parser.parse_args()
    config_path = (ROOT / args.config).resolve()
    cfg = yaml.safe_load(config_path.read_text())
    set_seed(int(cfg["seed"]))
    torch.set_num_threads(cfg["training"]["threads"])
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    if args.action == "prepare":
        prepare(cfg, config_path, suite)
    else:
        if cfg["training"]["device"] == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA required; no silent CPU fallback")
        plan = json.loads((suite / "plan.json").read_text())
        check_plan(plan)
        if args.action == "verify":
            verify_all(cfg, plan, suite)
        else:
            if args.split not in cfg["experiments"]["splits"] or args.seed not in cfg["experiments"]["seeds"] or args.model not in cfg["experiments"]["models"]:
                raise ValueError("job is not in the frozen matrix")
            data = dict(np.load(suite / "covered_inputs.npz", allow_pickle=False))
            folder = suite / "protocols" / f"{args.split}_seed{args.seed}"
            protocol = dict(np.load(folder / "protocol.npz", allow_pickle=False))
            metadata = json.loads((folder / "protocol.json").read_text())
            audit_protocol(data, protocol)
            for smoke in [True, False]:
                result = train_one(cfg, plan, data, protocol, metadata, args.split, args.seed, args.model, smoke)
                if result["status"] not in {"trained", "completed"}:
                    raise RuntimeError(f"{'smoke' if smoke else 'training'} failed; evidence preserved")
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
    print(json.dumps({"status": "completed", "action": args.action, "suite": str(suite)}))


if __name__ == "__main__":
    main()
