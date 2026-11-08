"""Train one relation-aware checkpoint with all three link types held out."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

import numpy as np
from sklearn.metrics import roc_auc_score
import torch
from torch import nn
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.run_meeting_benchmark import TARGETS, digest, evaluate, feature_matrix, load_inputs, prepare_target, write_json
from src.models.meeting_linkpred import MeetingPredictor, normalized_adjacency
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def run(cfg: dict, name: str, seed: int, smoke: bool) -> dict:
    """Select one checkpoint by macro validation AUROC, then evaluate each task."""
    set_seed(seed)
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for the unified model")
    torch.set_num_threads(cfg["training"]["threads"])
    data, raw, mask = load_inputs(cfg)
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    protocols = {target: prepare_target(cfg, data, target, "random", seed, suite) for target in TARGETS}
    run_name = f"{cfg['run_name']}_multitask_random_{name}_seed{seed}" + ("_smoke" if smoke else "")
    out = ROOT / cfg["paths"]["results_dir"] / "runs" / run_name
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        previous = json.loads((out / "summary.json").read_text())
        if previous.get("status") == "completed" and previous["config"]["input_provenance"] == cfg["input_provenance"]:
            return previous
        raise RuntimeError(f"refusing to overwrite partial/failed unified run {out}")
    setup_logging("INFO", log_file=out / "train.log")
    started = time.time()
    torch.cuda.reset_peak_memory_stats()
    record = {"run_name": run_name, "model": name, "seed": seed, "smoke": smoke, "status": "running",
              "target": "multitask", "split": "random", "config": cfg, "command": sys.argv,
              "device": torch.cuda.get_device_name(0), "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
              "protocols": {k: {"path": str(v["path"]), "sha256": v["metadata"]["candidates_sha256"]} for k, v in protocols.items()},
              "selection": "macro validation AUROC across the three relation types",
              "comparison_scope": "Unified prediction feasibility; target-only/joint causal comparisons use the separate controlled suite.",
              "code_sha256": {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__), ROOT / "scripts/run_meeting_benchmark.py", ROOT / "src/models/meeting_linkpred.py"]}}
    (out / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    (out / "links_report.txt").write_text("\n".join(f"{k}: {p['metadata']['positive_counts']}" for k, p in protocols.items()) + "\n")
    write_json(out / "summary.json", record)
    try:
        train_edges = np.concatenate([protocols[k]["train_positive"] for k in TARGETS])
        relation = np.concatenate([np.full(len(protocols[k]["train_positive"]), TARGETS[k]) for k in TARGETS])
        fit_protocol = {"metadata": {"target": "multitask"}, "types": protocols["rri"]["types"], "train_positive": train_edges}
        x, feature_record = feature_matrix(raw, mask, data, fit_protocol)
        record["features"] = feature_record
        record["graph_sha256"] = hashlib.sha256(train_edges.tobytes() + relation.tobytes()).hexdigest()
        record["graph_pairs"] = len(train_edges)
        device = torch.device("cuda")
        x_tensor = torch.as_tensor(x, device=device)
        edge_index = torch.as_tensor(np.concatenate([train_edges.T, train_edges[:, ::-1].T], axis=1), device=device)
        edge_type = torch.as_tensor(np.concatenate([relation, relation]), device=device)
        node_type = torch.as_tensor(protocols["rri"]["types"], device=device)
        adjacency = normalized_adjacency(train_edges, len(x), device) if name == "gcn" else None
        t = cfg["training"]
        model = MeetingPredictor(name, len(x), x.shape[1], t["hidden_dim"], t["layers"], t["dropout"], 3, int(node_type.max()) + 1).to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=t["lr"])
        rng = np.random.default_rng(seed)
        maximum = 2 if smoke else t["epochs"]
        best, best_epoch, state, history = -1., -1, None, []

        def encode() -> torch.Tensor:
            return model.encode(x_tensor, edge_index, edge_type, node_type, adjacency)

        def scorer(z: torch.Tensor, target: str):
            def score(pairs: np.ndarray) -> np.ndarray:
                result = []
                with torch.no_grad():
                    for start in range(0, len(pairs), t["batch_size"]):
                        pt = torch.as_tensor(pairs[start:start + t["batch_size"]], device=device)
                        result.append(model.score(z, pt, TARGETS[target]).cpu().numpy())
                return np.concatenate(result) if result else np.array([], dtype=np.float32)
            return score

        for epoch in range(maximum):
            model.train()
            optimizer.zero_grad()
            z = encode()
            losses = []
            for target, protocol in protocols.items():
                cap = min(len(protocol["train_labels"]), 2048 if smoke else t["train_pairs_per_epoch"] // len(protocols))
                indexes = rng.choice(len(protocol["train_labels"]), cap, replace=False)
                pairs = torch.as_tensor(protocol["train_pairs"][indexes], device=device)
                labels = torch.as_tensor(protocol["train_labels"][indexes], device=device)
                losses.append(nn.functional.binary_cross_entropy_with_logits(model.score(z, pairs, TARGETS[target]), labels))
            loss = torch.stack(losses).mean()
            loss.backward()
            optimizer.step()
            model.eval()
            with torch.no_grad():
                val_z = encode()
            validation = {target: float(roc_auc_score(protocol["val_labels"], scorer(val_z, target)(protocol["val_pairs"]))) for target, protocol in protocols.items()}
            macro = float(np.mean(list(validation.values())))
            history.append({"epoch": epoch + 1, "loss": float(loss.detach()), "validation": validation, "macro_validation_auroc": macro})
            if macro > best:
                best, best_epoch = macro, epoch + 1
                state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
            if epoch == 0 or (epoch + 1) % 10 == 0:
                LOG.info("unified %s epoch=%d loss=%.5f macro_val_auroc=%.5f", name, epoch + 1, loss, macro)
            if not smoke and epoch + 1 >= t["min_epochs"] and epoch + 1 - best_epoch >= t["patience"]:
                break
        if state is None:
            raise RuntimeError("unified model did not produce a valid checkpoint")
        model.load_state_dict(state)
        torch.save({"state_dict": state, "best_epoch": best_epoch, "relations": TARGETS,
                    "selected_by": "macro validation AUROC", "protocols": record["protocols"]}, out / "checkpoint.pt")
        write_json(out / "history.json", {"epochs": history})
        model.eval()
        with torch.no_grad():
            z = encode()
        results = {}
        prediction_files = {}
        for target, protocol in protocols.items():
            task_dir = out / target
            task_dir.mkdir(exist_ok=True)
            results[target] = evaluate(scorer(z, target), protocol, task_dir)
            prediction_files[target] = {"path": str(task_dir / "predictions.npz"), "sha256": digest(task_dir / "predictions.npz")}
        record.update(status="completed", metrics=results,
            macro_test_auroc=float(np.mean([r["test_matched"]["auroc"] for r in results.values()])),
            model_selection={"best_epoch": best_epoch, "best_macro_validation_auroc": best, "stopped_epoch": len(history), "maximum_epochs": maximum},
            parameter_count=sum(p.numel() for p in model.parameters()), checkpoint=str(out / "checkpoint.pt"),
            predictions=prediction_files, elapsed_seconds=time.time() - started,
            peak_gpu_memory_mib=torch.cuda.max_memory_allocated() / (1024 ** 2))
        LOG.info("unified %s completed; macro test AUROC=%.5f", name, record["macro_test_auroc"])
    except Exception as exc:
        record.update(status="failed", error=str(exc), traceback=traceback.format_exc(), elapsed_seconds=time.time() - started)
        LOG.exception("unified run failed")
    finally:
        write_json(out / "summary.json", record)
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--model", required=True, choices=["gcn", "sage", "rgcn", "hgt"])
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    record = run(cfg, args.model, args.seed, args.smoke)
    print(json.dumps({"run_name": record["run_name"], "status": record["status"]}))
    if record["status"] != "completed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
