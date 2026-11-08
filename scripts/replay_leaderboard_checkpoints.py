"""Reload frozen adapters and compare checkpoint scores with saved predictions."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

import numpy as np
import torch
import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path[:0] = [str(ROOT), str(ROOT / ".leaderboard_deps"), str(ROOT / ".meeting_deps")]
from scripts.run_meeting_benchmark import TARGETS, digest, feature_matrix, load_inputs, training_graph, write_json
from src.graph.joint import partition_pairs
from src.models.author_linkpred import load_module
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def score_probe_batches(score, pairs: np.ndarray, batch_size: int, probes: int) -> tuple[np.ndarray, int]:
    """Replay the original candidate batches, retaining only requested probe scores."""
    if batch_size < 1 or probes < 1:
        raise ValueError("batch size and probe count must be positive")
    queries = pairs.reshape(-1, 2)
    wanted = min(len(queries), probes)
    values = []
    evaluated = 0
    for start in range(0, wanted, batch_size):
        batch = queries[start:start + batch_size]
        actual = np.asarray(score(batch)).reshape(-1)
        if len(actual) != len(batch):
            raise ValueError("checkpoint scorer returned the wrong number of scores")
        values.append(actual[:min(len(batch), wanted - start)])
        evaluated += len(batch)
    return np.concatenate(values) if values else np.empty(0), evaluated


def replay(record: dict, cfg: dict, data: dict, raw: np.ndarray, mask: np.ndarray, device: torch.device, probes: int) -> dict:
    """Reconstruct the saved inference stages without retraining or selecting tests."""
    set_seed(record["seed"])
    path = ROOT / "results/runs" / record["run_name"]
    for file, expected in record["code_sha256"].items():
        assert digest(ROOT / file) == expected
    factory_file = next(ROOT / file for file in record["code_sha256"] if file.endswith("/adapters.py"))
    factory = load_module("leaderboard_replay_" + digest(factory_file)[:12], factory_file)
    spec = copy.deepcopy(record["adapter"])
    p = dict(np.load(Path(record["protocol"]) / "candidates.npz"))
    p["metadata"] = json.loads((Path(record["protocol"]) / "protocol.json").read_text())
    assert digest(Path(record["protocol"]) / "candidates.npz") == record["protocol_sha256"]
    x, _ = feature_matrix(raw, mask, data, p)
    if "node2vec_features" in record:
        assert digest(Path(record["node2vec_features"]["path"])) == record["node2vec_features"]["sha256"]
        x = np.concatenate([x, np.load(record["node2vec_features"]["path"])], axis=1)
    graph, relations = training_graph(data, record["target"], "target_only", p)
    xt, nt = torch.as_tensor(x, device=device), torch.as_tensor(p["types"], device=device)
    edges = torch.as_tensor(np.concatenate([graph.T, graph[:, ::-1].T], axis=1), device=device)
    et = torch.as_tensor(np.concatenate([relations, relations]), device=device)
    runtime = {**spec, "task_relation": TARGETS[record["target"]]}
    runtime["experiment_seed"] = record["seed"]
    if spec["kind"] in {"author_anchor_sage", "author_cflp"}:
        runtime["training_pairs"] = p["train_pairs"]
    if spec["kind"] == "author_eps":
        file = Path(record["proposal_file"]["path"])
        assert digest(file) == record["proposal_file"]["sha256"]
        runtime["proposal_file"] = str(file)
    if spec["kind"] in {"author_pair_mlp", "author_gnnhe"}:
        runtime["known_pairs"] = np.concatenate([p[key].reshape(-1, 2) for key in
            ["train_pairs", "val_pairs", "test_pairs", "uniform_pairs", "ranking_positive", "ranking_negative"]])
    if spec["kind"] in {"author_seal", "author_s3grl"}:
        for name in ["cache_file", "test_cache_file", "pair_cache_file"]:
            if name in record:
                assert digest(Path(record[name]["path"])) == record[name]["sha256"]
                runtime[name] = record[name]["path"]
        runtime["training_pairs"] = p["train_pairs"]
    training = record.get("effective_training", {**record["training"], **spec.get("training_override", {})})
    model = factory.make_adapter(ROOT, runtime, len(x), x.shape[1], training, xt, edges, nt).to(device)
    assert digest(Path(record["checkpoint"])) == record["checkpoint_sha256"]
    saved = torch.load(record["checkpoint"], map_location=device, weights_only=True)
    model.load_state_dict(saved["state_dict"], strict=True)
    model.eval()
    pool = np.unique(data[record["target"]])
    warm = pool[~np.isin(pool, np.concatenate([p["val_nodes"], p["test_nodes"]]))]
    expected = dict(np.load(record["predictions"]))
    checks = []
    for stage in ["validation", "test"]:
        model.stage = stage
        if spec.get("global_attention"):
            model.active_nodes = torch.as_tensor(np.unique(np.concatenate([warm, p["val_nodes"]])) if stage == "validation" else pool, device=device)
        if stage == "test" and spec.get("validation_input"):
            e = yaml.safe_load((ROOT / cfg["base_config"]).read_text())["experiments"]
            part = partition_pairs(data[record["target"]], pool, record["split"], record["seed"], e["train_frac"], e["val_frac"], e["cold_val_frac"], e["cold_test_frac"])
            expanded = np.concatenate([graph, data[record["target"]][part.val]])
            assert hashlib.sha256(expanded.tobytes()).hexdigest() == record["test_graph_sha256"]
            assert not np.isin(expanded, p["test_nodes"]).any()
            edges = torch.as_tensor(np.concatenate([expanded.T, expanded[:, ::-1].T], axis=1), device=device)
            et = torch.full((edges.shape[1],), TARGETS[record["target"]], device=device)
        with torch.no_grad():
            z = model.encode(xt, edges, et, nt, None)
            groups = [("validation", "val_pairs")] if stage == "validation" else [("test_matched", "test_pairs"), ("test_uniform", "uniform_pairs"), ("ranking_positive", "ranking_positive"), ("ranking_negative", "ranking_negative")]
            for prediction_key, pair_key in groups:
                actual, evaluated = score_probe_batches(
                    lambda q: model.score(z, torch.as_tensor(q, device=device), TARGETS[record["target"]]).cpu().numpy(),
                    p[pair_key], training["evaluation_batch_size"], probes)
                reference = expected[prediction_key].reshape(-1)[:len(actual)]
                error = float(np.max(np.abs(actual - reference))) if len(actual) else 0.
                assert np.allclose(actual, reference, atol=2e-5, rtol=2e-5), (record["run_name"], prediction_key, error)
                checks.append({"prediction": prediction_key, "queries": len(actual), "evaluated_queries": evaluated,
                    "evaluation_batch_size": training["evaluation_batch_size"], "maximum_absolute_error": error})
    return {"run_name": record["run_name"], "variant": record["variant"], "status": "passed", "device": str(device),
            "checkpoint_sha256": record["checkpoint_sha256"], "summary_sha256": digest(path / "summary.json"), "checks": checks}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--probes", type=int, default=64)
    parser.add_argument("--variant")
    parser.add_argument("--run-name")
    parser.add_argument("--gpu-exceptions-only", action="store_true")
    parser.add_argument("--resume-verified", action="store_true")
    parser.add_argument("--output")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(4)
    suite = ROOT / "results/runs" / cfg["run_name"]
    report_path = ROOT / args.output if args.output else suite / f"checkpoint_replays_{args.device}.json"
    setup_logging("INFO", log_file=report_path.with_suffix(".log") if args.output else suite / f"replay_{args.device}.log")
    data, raw, mask = load_inputs(yaml.safe_load((ROOT / cfg["base_config"]).read_text()))
    reports = []
    verified = {}
    if args.resume_verified:
        for file in [suite / "checkpoint_replays_cpu.json", suite / "checkpoint_replays_cuda.json"]:
            if file.exists():
                for report in json.loads(file.read_text())["reports"]:
                    if report["status"] == "passed":
                        verified[report["run_name"]] = report
    for path in sorted(suite.parent.glob(cfg["run_name"] + "_*/summary.json")):
        r = json.loads(path.read_text())
        if r["status"] != "completed" or r["smoke"] or not r.get("checkpoint") or r["seed"] != 0:
            continue
        if (r["target"], r["split"]) not in {("rri", "random"), ("ppi", "cold_node")}:
            continue
        if args.variant and r["variant"] != args.variant:
            continue
        if args.run_name and r["run_name"] != args.run_name:
            continue
        if args.gpu_exceptions_only and r["variant"] not in {"MPLP", "LRGA + GCN", "SGC"}:
            continue
        if r["run_name"] in verified and verified[r["run_name"]].get("summary_sha256") == digest(path):
            reports.append(verified[r["run_name"]])
            continue
        if args.device == "cpu" and r["variant"] == "MPLP":
            reports.append({"run_name": r["run_name"], "variant": r["variant"], "status": "requires_gpu_replay", "reason": "Native random sketches differ across CPU and CUDA RNG backends."})
            continue
        try:
            if args.run_name:
                report = replay(r, cfg, data, raw, mask, torch.device(args.device), args.probes)
            else:
                isolated = report_path.parent / (report_path.stem + "_isolated")
                isolated.mkdir(parents=True, exist_ok=True)
                child_report = isolated / (r["run_name"] + ".json")
                command = [sys.executable, str(Path(__file__).resolve()), "--config", args.config,
                    "--device", args.device, "--probes", str(args.probes), "--run-name", r["run_name"],
                    "--output", str(child_report)]
                with child_report.with_suffix(".console.log").open("w") as log:
                    result = subprocess.run(command, cwd=ROOT, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT, check=False)
                child_records = json.loads(child_report.read_text())["reports"] if child_report.exists() else []
                if len(child_records) != 1 or child_records[0]["run_name"] != r["run_name"]:
                    raise RuntimeError(f"isolated replay exited {result.returncode} without its exact run report")
                report = child_records[0]
                if result.returncode and report["status"] == "passed":
                    raise RuntimeError(f"isolated replay exited {result.returncode} despite a passed report")
        except Exception:
            report = {"run_name": r["run_name"], "variant": r["variant"], "status": "failed", "traceback": traceback.format_exc()}
            LOG.exception("checkpoint replay failed: %s", r["run_name"])
        reports.append(report)
        write_json(report_path, {"status": "snapshot", "reports": reports})
        LOG.info("%s: %s", r["run_name"], report["status"])
    failed = any(r["status"] == "failed" for r in reports)
    write_json(report_path, {"status": "failed" if failed else "passed_for_completed_snapshot", "reports": reports})
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
