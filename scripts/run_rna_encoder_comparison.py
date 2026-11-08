"""Compare frozen RNA encoders using the saved cold-node pairing protocol."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_rna_cold_training as cold
from scripts.queue_protein_context_transfer_v2 import idle_gpus
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, disk_precheck, write_json

LOG = get_logger(__name__)


def suite_path(cfg: dict[str, Any]) -> Path:
    """Resolve the versioned comparison directory."""
    return ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]


def child_config(cfg: dict[str, Any], encoder: str, treatment: str) -> dict[str, Any]:
    """Give every representation its own compatible immutable trial tree."""
    return {**cfg, "run_name": f"{cfg['run_name']}/{encoder}_{treatment}"}


def trial_job(cfg: dict[str, Any], partition: int, seed: int) -> dict[str, Any]:
    """Keep the downstream recipe fixed before inspecting new results."""
    return {"partition": partition, "seed": seed, "condition": "raw_seed",
            "labels": "expanded", "recipe": "masked", "hidden": cfg["training"]["hidden"]}


def align_rows(shards: list[tuple[np.ndarray, np.ndarray]], size: int) -> np.ndarray:
    """Reject missing, duplicate, out-of-range and nonfinite embedding rows."""
    ids = np.concatenate([row_ids for row_ids, _ in shards])
    if ids.ndim != 1 or not np.issubdtype(ids.dtype, np.integer):
        raise ValueError("row IDs must be integers")
    if not np.array_equal(np.sort(ids), np.arange(size)):
        raise ValueError("embedding rows are missing, duplicate or out of range")
    values = np.concatenate([x for _, x in shards])
    if values.ndim != 2 or len(values) != size or not np.isfinite(values).all():
        raise ValueError("invalid embedding matrix")
    aligned = np.empty_like(values)
    aligned[ids] = values
    return aligned


def replace_encoder(original: np.ndarray, embeddings: np.ndarray, warm: np.ndarray,
                    old_dim: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit only warm-node statistics and preserve all non-encoder columns."""
    if len(original) != len(embeddings) or not len(warm) or old_dim > original.shape[1]:
        raise ValueError("invalid feature alignment or normalization cohort")
    mean, std = embeddings[warm].mean(0), embeddings[warm].std(0)
    std[std < 1e-6] = 1
    x = np.concatenate([(embeddings - mean) / std, original[:, old_dim:]], axis=1).astype(np.float32)
    if not np.isfinite(x).all():
        raise ValueError("nonfinite normalized features")
    return x, mean, std


def prepare(cfg: dict[str, Any], config_path: Path) -> dict[str, Any]:
    """Verify extraction receipts and reuse exact saved graph/candidate protocols."""
    suite = suite_path(cfg)
    suite.mkdir(parents=True, exist_ok=True)
    if (suite / "plan.json").exists():
        plan = json.loads((suite / "plan.json").read_text())
        cold.check_plan(plan)
        return plan
    disk_precheck(ROOT, cfg["execution"]["min_disk_free_gb"])
    source = ROOT / cfg["source_run"]
    source_plan = json.loads((source / "plan.json").read_text())
    cold.check_plan(source_plan)
    coverage = json.loads((ROOT / cfg["coverage_file"]).read_text())
    if coverage.get("rna_fm_used") is not True:
        raise RuntimeError("verified RNA-FM coverage prerequisite failed")
    data = dict(np.load(ROOT / cfg["covered_inputs"]))
    old_dim = data["rna_features"].shape[1]
    sequences_path = ROOT / cfg["extraction_run"] / "sequences.json"
    sequences = json.loads(sequences_path.read_text())
    nodes = np.array([row["node"] for row in sequences])
    np.testing.assert_array_equal(nodes, data["original_ids"][:len(nodes)])
    if len(nodes) != coverage["encoded"]:
        raise ValueError("encoder cohort differs from covered RNA graph")
    files = {str(p.relative_to(ROOT)): digest(p) for p in
             [source / "plan.json", ROOT / cfg["covered_inputs"], ROOT / cfg["coverage_file"], sequences_path]}
    pretrained = {name: {"path": path, "sha256": digest(ROOT / path)}
                  for name, path in cfg["pretrained_checkpoints"].items()}
    if pretrained["rna_fm"]["sha256"] != coverage["checkpoint_sha256"]:
        raise ValueError("RNA-FM pretrained weights differ from covered baseline")
    rinalmo_receipt = json.loads((ROOT / cfg["pretrained_checkpoints"]["rinalmo"]).with_suffix(".pt.receipt.json").read_text())
    if pretrained["rinalmo"]["sha256"] != rinalmo_receipt["sha256"]:
        raise ValueError("RiNALMo pretrained weights differ from download receipt")
    code = {**source_plan["code_sha256"], **{p: digest(ROOT / p) for p in
            ["scripts/run_rna_encoder_comparison.py", "scripts/extract_rinalmo_compatible.py",
             "scripts/repair_rinalmo_extraction.py", "scripts/report_rna_encoder_comparison.py", cfg["design_file"]]}}
    code["src/models/rna_representations.py"] = digest(ROOT / "src/models/rna_representations.py")
    jobs = []
    representations = []
    for encoder, count in cfg["encoders"].items():
        shards = {treatment: [] for treatment in cfg["treatments"]}
        for shard in range(count):
            folder = ROOT / cfg["embeddings_dir"] / encoder / f"shard{shard}"
            record = json.loads((folder / "complete.json").read_text())
            if record["status"] != "completed" or record["identity"]["sequence_sha256"] != digest(sequences_path):
                raise ValueError(f"incomplete or misaligned extraction: {folder}")
            if record["identity"]["config_sha256"] != digest(ROOT / cfg["extraction_config"]):
                raise ValueError("extraction config drift")
            if record["identity"]["code_sha256"] != code["src/models/rna_representations.py"]:
                raise ValueError("extraction adapter source drift")
            if encoder == "rinalmo" and record["metadata"].get("padding_adapter_sha256") != digest(ROOT / "scripts/extract_rinalmo_compatible.py"):
                raise ValueError("RiNALMo adapter provenance missing")
            for name, expected in record["sha256"].items():
                if digest(folder / name) != expected:
                    raise ValueError(f"embedding checksum mismatch: {folder / name}")
            ids = np.load(folder / "row_ids.npy")
            if len(ids) != record["rows"]:
                raise ValueError("extraction row receipt mismatch")
            for treatment in cfg["treatments"]:
                shards[treatment].append((ids, np.load(folder / f"{treatment}.npy")))
            for name in ["complete.json", "row_ids.npy", *[f"{t}.npy" for t in cfg["treatments"]]]:
                files[str((folder / name).relative_to(ROOT))] = digest(folder / name)
        for treatment in cfg["treatments"]:
            embeddings = align_rows(shards[treatment], len(nodes))
            ccfg = child_config(cfg, encoder, treatment)
            child = suite_path(ccfg)
            development = [trial_job(cfg, p, s) for p in cfg["partitions"] for s in cfg["init_seeds"]]
            child_files = dict(files)
            for partition in cfg["partitions"]:
                src = source / "partitions" / str(partition)
                dst = child / "partitions" / str(partition)
                dst.mkdir(parents=True, exist_ok=True)
                protocol = dict(np.load(src / "protocol.npz"))
                checked = {**protocol, "train_pairs": protocol["expanded_train_pairs"],
                           "train_labels": protocol["expanded_train_labels"]}
                cold.audit_protocol(data, checked)
                inputs = dict(np.load(src / "inputs.npz"))
                x, mean, std = replace_encoder(inputs["x"], embeddings, protocol["warm_nodes"], old_dim)
                delta = float(np.max(np.abs(x - inputs["x"]))) if x.shape == inputs["x"].shape else None
                np.savez_compressed(dst / "inputs.npz", x=x, mature_flags=inputs["mature_flags"])
                np.savez_compressed(dst / "encoder_normalization.npz", mean=mean, std=std, warm_nodes=protocol["warm_nodes"])
                for name in ["protocol.npz", "development_features.npz", "protocol.json"]:
                    shutil.copyfile(src / name, dst / name)
                write_json(dst / "representation.json", {"encoder": encoder, "treatment": treatment,
                           "dim": embeddings.shape[1], "rows": len(embeddings),
                           "historical_input_max_abs_difference": delta, "normalization": "warm training nodes only"})
                for path in dst.iterdir():
                    child_files[str(path.relative_to(ROOT))] = digest(path)
                files[str((src / "test_features.npz").relative_to(ROOT))] = digest(src / "test_features.npz")
            plan = {"config_path": str(config_path.relative_to(ROOT)), "config_sha256": digest(config_path),
                    "config": ccfg, "development_jobs": development, "code_sha256": code, "files_sha256": child_files}
            write_json(child / "plan.json", plan)
            (child / "resolved_config.yaml").write_text(yaml.safe_dump(ccfg, sort_keys=False))
            representations.append({"encoder": encoder, "treatment": treatment, "dim": embeddings.shape[1]})
            jobs.extend({"encoder": encoder, "treatment": treatment, "trial": j} for j in development)
            files.update(child_files)
            files[str((child / "plan.json").relative_to(ROOT))] = digest(child / "plan.json")
    plan = {"config_path": str(config_path.relative_to(ROOT)), "config_sha256": digest(config_path),
            "config": cfg, "code_sha256": code, "files_sha256": files, "jobs": jobs,
            "representations": representations, "source_plan_sha256": digest(source / "plan.json")}
    plan["pretrained_checkpoints"] = pretrained
    plan["environment"] = {"python": sys.version, "torch": torch.__version__,
                           "numpy": np.__version__, "cuda": torch.version.cuda}
    write_json(suite / "plan.json", plan)
    write_json(suite / "summary.json", {"status": "prepared", "fits": len(jobs), "test_evaluated": False})
    (suite / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    (suite / "links_report.txt").write_text(f"Design: {cfg['design_file']}\n54 matched exploratory internal fits.\n")
    return plan


def train_one(cfg: dict[str, Any], item: dict[str, Any]) -> None:
    """Use the established smoke/full trainer without changing historical source."""
    ccfg = child_config(cfg, item["encoder"], item["treatment"])
    job = item["trial"]
    for smoke in [True, False]:
        try:
            record = cold.train(ccfg, job, smoke)
            checkpoint = torch.load(cold.job_path(ccfg, job, smoke) / "checkpoint.pt", map_location="cpu", weights_only=False)
            record["parameters"] = sum(t.numel() for t in checkpoint["state_dict"].values())
            record["encoder"] = item["encoder"]
            record["treatment"] = item["treatment"]
            write_json(cold.job_path(ccfg, job, smoke) / "summary.json", record)
        except Exception:
            folder = cold.job_path(ccfg, job, smoke)
            folder.mkdir(parents=True, exist_ok=True)
            write_json(folder / "failure.json", {"status": "failed", "traceback": traceback.format_exc()})
            raise


def evaluate(cfg: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    """Lock every validation-selected checkpoint before replaying test predictions."""
    suite = suite_path(cfg)
    selection_path = suite / "selection.json"
    if not selection_path.exists():
        records = []
        for item in plan["jobs"]:
            ccfg = child_config(cfg, item["encoder"], item["treatment"])
            folder = cold.job_path(ccfg, item["trial"])
            record = json.loads((folder / "summary.json").read_text())
            if record["status"] != "trained" or record["test_evaluated"]:
                raise ValueError("all fits must finish without test scoring before checkpoint lock")
            if digest(folder / "checkpoint.pt") != record["checkpoint_sha256"]:
                raise ValueError("checkpoint drift before selection lock")
            records.append({**item, "checkpoint_sha256": record["checkpoint_sha256"],
                            "validation_ap": record["validation_ap"]})
        write_json(selection_path, {"status": "locked", "selection": "per-fit validation AP only; no encoder filtering",
                                   "plan_sha256": digest(suite / "plan.json"), "checkpoints": records})
    selection = json.loads(selection_path.read_text())
    if selection["plan_sha256"] != digest(suite / "plan.json"):
        raise ValueError("selection manifest drift")
    predictions = {}
    rows = []
    source = ROOT / cfg["source_run"]
    for item in selection["checkpoints"]:
        ccfg = child_config(cfg, item["encoder"], item["treatment"])
        job = item["trial"]
        if digest(cold.job_path(ccfg, job) / "checkpoint.pt") != item["checkpoint_sha256"]:
            raise ValueError("selected checkpoint changed")
        with np.load(source / "partitions" / str(job["partition"]) / "test_features.npz") as f:
            scores, row = cold.replay_job(ccfg, job, f["observed"], f["decoys"])
        predictions[(item["encoder"], item["treatment"], job["partition"], job["seed"])] = scores
        rows.append({**row, "encoder": item["encoder"], "treatment": item["treatment"]})
        LOG.info("Replayed %s %s p%d s%d AP=%.6f", item["encoder"], item["treatment"], job["partition"], job["seed"], row["ap"])
    data = dict(np.load(ROOT / cfg["covered_inputs"]))
    metrics, contrasts, pooling_contrasts = [], [], []
    historical = json.loads((source / "verified_results.json").read_text())
    baseline_reproduction = []
    for partition in cfg["partitions"]:
        p = dict(np.load(source / "partitions" / str(partition) / "protocol.npz"))
        n = int(p["test_labels"].sum())
        groups = data["sequence_groups"][p["test_pairs"][:n, 0]]
        for treatment in cfg["treatments"]:
            baseline = [predictions[("rna_fm", treatment, partition, s)] for s in cfg["init_seeds"]]
            for encoder in cfg["encoders"]:
                selected = [r for r in rows if (r["encoder"], r["treatment"], r["partition"]) == (encoder, treatment, partition)]
                metrics.append({"encoder": encoder, "treatment": treatment, "partition": partition,
                                "ap_mean": float(np.mean([r["ap"] for r in selected])),
                                "ap_sample_sd": float(np.std([r["ap"] for r in selected], ddof=1)),
                                "auroc_mean": float(np.mean([r["auroc"] for r in selected]))})
                if encoder != "rna_fm":
                    candidate = [predictions[(encoder, treatment, partition, s)] for s in cfg["init_seeds"]]
                    changes = [float(average_precision_score(p["test_labels"], a) - average_precision_score(p["test_labels"], b)) for a, b in zip(candidate, baseline)]
                    contrasts.append({"encoder": encoder, "treatment": treatment, "partition": partition,
                                      "paired_ap_changes": changes, "mean": float(np.mean(changes)),
                                      "positive_seeds": sum(v > 0 for v in changes),
                                      "bootstrap": cold.bootstrap(p["test_labels"], groups, candidate, baseline,
                                          cfg["evaluation"]["bootstrap_replicates"], cfg["evaluation"]["bootstrap_seed"])})
        for seed in cfg["init_seeds"]:
            old = next(r for r in historical["per_seed"] if all(r[k] == trial_job(cfg, partition, seed)[k] for k in ["partition", "seed", "condition", "labels", "recipe", "hidden"]))
            new = next(r for r in rows if (r["encoder"], r["treatment"], r["partition"], r["seed"]) == ("rna_fm", "prefix", partition, seed))
            baseline_reproduction.append({"partition": partition, "seed": seed, "historical_ap": old["ap"], "new_ap": new["ap"], "change": new["ap"] - old["ap"]})
        if {"prefix", "windows"}.issubset(cfg["treatments"]):
            for encoder in cfg["encoders"]:
                candidate = [predictions[(encoder, "windows", partition, s)] for s in cfg["init_seeds"]]
                control = [predictions[(encoder, "prefix", partition, s)] for s in cfg["init_seeds"]]
                changes = [float(average_precision_score(p["test_labels"], a) - average_precision_score(p["test_labels"], b)) for a, b in zip(candidate, control)]
                pooling_contrasts.append({"encoder": encoder, "partition": partition, "mean": float(np.mean(changes)),
                    "paired_ap_changes": changes, "positive_seeds": sum(v > 0 for v in changes),
                    "bootstrap": cold.bootstrap(p["test_labels"], groups, candidate, control,
                        cfg["evaluation"]["bootstrap_replicates"], cfg["evaluation"]["bootstrap_seed"])})
    result = {"status": "completed", "checkpoint_replays": len(rows), "per_seed": rows,
              "partition_metrics": metrics, "paired_contrasts": contrasts,
              "pooling_contrasts": pooling_contrasts,
              "historical_baseline_reproduction": baseline_reproduction,
              "selection_sha256": digest(selection_path),
              "limits": ["exploratory internal comparison on previously inspected corpus",
                         "sampled unlabeled candidates are not established biological negatives",
                         "prefix sequence clusters do not establish full-sequence homology separation",
                         "different pretrained model sizes, corpora and projection parameter counts"]}
    write_json(suite / "verified_results.json", result)
    write_json(suite / "summary.json", {"status": "evaluated", "fits": len(rows), "smokes": len(rows),
               "checkpoint_replays": len(rows), "test_evaluated": True,
               "results_sha256": digest(suite / "verified_results.json")})
    return result


def queue(cfg: dict[str, Any], config_path: str) -> None:
    """Reserve idle devices and finish every independent smoke/full pipeline."""
    import fcntl
    suite = suite_path(cfg)
    suite.mkdir(parents=True, exist_ok=True)
    lock = (suite / "controller.lock").open("a")
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    plan = prepare(cfg, ROOT / config_path)
    if (suite / "verified_results.json").exists():
        cold.check_plan(plan)
        subprocess.run([sys.executable, "-u", "scripts/report_rna_encoder_comparison.py", "--config", config_path], cwd=ROOT, check=True)
        return
    pending = []
    for item in plan["jobs"]:
        folder = cold.job_path(child_config(cfg, item["encoder"], item["treatment"]), item["trial"])
        if not (folder / "summary.json").exists() or json.loads((folder / "summary.json").read_text())["status"] not in {"trained", "completed"}:
            pending.append(item)
    active, finished = [], []
    while pending or active:
        for item in active[:]:
            code = item["process"].poll()
            if code is not None:
                item["handle"].close()
                finished.append({k: v for k, v in item.items() if k not in {"process", "handle"}} | {"exit_code": code})
                active.remove(item)
        free = [g for g in idle_gpus(cfg["execution"]["gpus"]) if g not in {a["gpu"] for a in active}]
        for gpu, item in zip(free, pending[:]):
            disk_precheck(ROOT, cfg["execution"]["min_disk_free_gb"])
            name = f"{item['encoder']}_{item['treatment']}_p{item['trial']['partition']}_s{item['trial']['seed']}"
            handle = (suite / f"{name}.log").open("a")
            command = ["timeout", "--signal=TERM", "--kill-after=30s", f"{cfg['execution']['job_timeout_seconds']}s",
                       sys.executable, "-u", "scripts/run_rna_encoder_comparison.py", "--config", config_path,
                       "--action", "train", "--job", json.dumps(item)]
            env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu), "OMP_NUM_THREADS": str(cfg["training"]["threads"]),
                   "MKL_NUM_THREADS": str(cfg["training"]["threads"])}
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                       stdout=handle, stderr=subprocess.STDOUT)
            active.append({"job": item, "gpu": gpu, "pid": process.pid, "command": command, "process": process, "handle": handle})
            pending.remove(item)
        write_json(suite / "queue_status.json", {"pending": len(pending), "active": [{k: v for k, v in a.items() if k not in {"process", "handle"}} for a in active], "finished": finished})
        LOG.info("Fits: pending=%d active=%d finished=%s", len(pending), len(active), dict(Counter(r["exit_code"] for r in finished)))
        if active or pending:
            time.sleep(cfg["execution"]["poll_seconds"])
    if any(item["exit_code"] for item in finished):
        raise RuntimeError("training failed; preserved logs and queue receipts")
    cold.check_plan(plan)
    while not idle_gpus(cfg["execution"]["gpus"]):
        time.sleep(cfg["execution"]["poll_seconds"])
    gpu = idle_gpus(cfg["execution"]["gpus"])[0]
    command = [sys.executable, "-u", "scripts/run_rna_encoder_comparison.py", "--config", config_path, "--action", "evaluate"]
    with (suite / "evaluation.log").open("a") as handle:
        subprocess.run(command, cwd=ROOT, env={**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu)},
                       stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT, check=True)
    with (suite / "report.log").open("a") as handle:
        subprocess.run([sys.executable, "-u", "scripts/report_rna_encoder_comparison.py", "--config", config_path],
                       cwd=ROOT, stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT, check=True)


def main() -> None:
    """Execute only frozen, configuration-defined comparisons."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--action", choices=["prepare", "train", "queue", "evaluate"], required=True)
    parser.add_argument("--job")
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["training"]["threads"])
    suite = suite_path(cfg)
    suite.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=suite / f"{args.action}.log")
    try:
        if args.action == "train":
            train_one(cfg, json.loads(args.job))
        elif args.action == "queue":
            queue(cfg, args.config)
        elif args.action == "prepare":
            prepare(cfg, ROOT / args.config)
        else:
            plan = json.loads((suite / "plan.json").read_text())
            cold.check_plan(plan)
            evaluate(cfg, plan)
    except Exception:
        write_json(suite / f"failure_{args.action}_{time.time_ns()}.json", {"traceback": traceback.format_exc()})
        raise
    print(json.dumps({"status": "completed", "action": args.action}))


if __name__ == "__main__":
    main()
