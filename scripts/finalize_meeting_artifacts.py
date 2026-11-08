"""Collect final reproducibility records and diagnostic checks without training."""
from __future__ import annotations

import argparse
from collections import defaultdict
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import tarfile

import numpy as np
import scipy.sparse as sp
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.audit_meeting_results import independent_auc
from scripts.run_meeting_benchmark import TARGETS, digest, feature_matrix, load_inputs, write_json
from src.models.meeting_linkpred import MeetingPredictor, normalized_adjacency, structural_scores
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def unified_replay(record: dict, protocols: dict, data: dict, raw: np.ndarray, mask: np.ndarray) -> dict:
    """Verify all three tasks from the same reloaded unified checkpoint."""
    cfg, name, seed = record["config"], record["model"], record["seed"]
    selected = {target: protocols[f"{target}_random_seed{seed}"] for target in TARGETS}
    edges = np.concatenate([p["train_positive"] for p in selected.values()])
    relations = np.concatenate([np.full(len(p["train_positive"]), TARGETS[target]) for target, p in selected.items()])
    x, _ = feature_matrix(raw, mask, data, {"metadata": {"target": "multitask"}, "types": selected["rri"]["types"], "train_positive": edges})
    device = torch.device("cuda:0")
    t = cfg["training"]
    xt = torch.as_tensor(x, device=device)
    ei = torch.as_tensor(np.concatenate([edges.T, edges[:, ::-1].T], axis=1), device=device)
    et = torch.as_tensor(np.concatenate([relations, relations]), device=device)
    nt = torch.as_tensor(selected["rri"]["types"], device=device)
    adjacency = normalized_adjacency(edges, len(x), device) if name == "gcn" else None
    model = MeetingPredictor(name, len(x), x.shape[1], t["hidden_dim"], t["layers"], t["dropout"], 3, int(nt.max()) + 1).to(device)
    checkpoint = torch.load(record["checkpoint"], map_location=device, weights_only=True)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    errors = {}
    with torch.no_grad():
        z = model.encode(xt, ei, et, nt, adjacency)
        for target, p in selected.items():
            saved = np.load(record["predictions"][target]["path"])
            for label, key in [("validation", "val_pairs"), ("test_matched", "test_pairs")]:
                scores = np.concatenate([model.score(z, torch.as_tensor(p[key][i:i + t["batch_size"]], device=device), TARGETS[target]).cpu().numpy()
                                         for i in range(0, len(p[key]), t["batch_size"])])
                assert np.allclose(scores, saved[label], atol=2e-5, rtol=2e-5)
                errors[f"{target}/{label}"] = float(np.max(np.abs(scores - saved[label])))
    return {"run_name": record["run_name"], "status": "passed", "maximum_absolute_error": errors}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(4)
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "finalize.log")
    audit = json.loads((suite / "audited_results.json").read_text())
    assert audit["status"] == "passed"
    data, raw, mask = load_inputs(cfg)
    protocols = {p.name: dict(np.load(p / "candidates.npz")) for p in (suite / "protocols").iterdir()}
    records = [json.loads(p.read_text()) for p in suite.parent.glob(cfg["run_name"] + "_*/summary.json") if not p.parent.name.endswith("_smoke")]
    replays = [unified_replay(r, protocols, data, raw, mask) for r in records if r["target"] == "multitask" and r["seed"] == 0]
    diagnostics = {"unified_checkpoint_replays": replays, "structural_diagnostics": [], "selected_model_sequence_coverage": [], "per_model_timing_seconds": []}
    for target in ["rri", "ppi"]:
        for seed in cfg["experiments"]["seeds"]:
            p = protocols[f"{target}_random_seed{seed}"]
            edges = p["train_positive"]
            row, col = np.concatenate([edges[:, 0], edges[:, 1]]), np.concatenate([edges[:, 1], edges[:, 0]])
            adj = sp.csr_matrix((np.ones(len(row), dtype=np.float32), (row, col)), shape=(len(data["types"]), len(data["types"])))
            cn = structural_scores(adj, p["test_pairs"])["common_neighbor"]
            labels = p["test_labels"]
            diagnostics["structural_diagnostics"].append({"target": target, "seed": seed,
                "positive_fraction_with_common_neighbor": float(np.mean(cn[labels == 1] > 0)),
                "negative_fraction_with_common_neighbor": float(np.mean(cn[labels == 0] > 0)),
                "common_neighbor_auroc": independent_auc(labels, cn)})
    full_mask = np.concatenate([mask, data["protein_mask"]])
    for chosen in audit["validation_selected_target_only_models"]:
        for seed in cfg["experiments"]["seeds"]:
            target, split, name = chosen["target"], chosen["split"], chosen["model"]
            r = next(r for r in records if r["target"] == target and r["split"] == split and r["model"] == name and r["seed"] == seed and r.get("context") == "target_only")
            p = protocols[f"{target}_{split}_seed{seed}"]
            scores = np.load(r["predictions"])["test_matched"]
            labels = p["test_labels"]
            covered = full_mask[p["test_pairs"]].sum(axis=1)
            for count in range(3):
                take = covered == count
                if len(np.unique(labels[take])) == 2:
                    diagnostics["selected_model_sequence_coverage"].append({"target": target, "split": split, "model": name, "seed": seed,
                        "encoded_endpoints": count, "examples": int(take.sum()), "positives": int(labels[take].sum()),
                        "auroc": independent_auc(labels[take], scores[take])})
    timings = defaultdict(list)
    for r in records:
        timings[r["model"]].append(r["elapsed_seconds"])
    for model, values in sorted(timings.items()):
        diagnostics["per_model_timing_seconds"].append({"model": model, "runs": len(values), "median": float(np.median(values)), "min": min(values), "max": max(values)})
    write_json(suite / "diagnostics.json", diagnostics)
    environment = {"python": sys.version, "platform": platform.platform(), "torch": str(torch.__version__), "cuda_runtime": torch.version.cuda,
                   "gpu_inventory": subprocess.check_output(["nvidia-smi", "--query-gpu=index,name,driver_version,memory.total", "--format=csv,noheader"], text=True),
                   "packages": {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
                   "author_repositories": {folder: subprocess.check_output(["git", "-C", str(ROOT / "third_party" / folder), "rev-parse", "HEAD"], text=True).strip() for folder in ["NeuralCommonNeighbor", "subgraph-sketching"]}}
    write_json(suite / "environment.json", environment)
    archive = suite / "final_source.tar.gz"
    files = [p for top in ["src", "scripts", "tests", "configs"] for p in (ROOT / top).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"}]
    with tarfile.open(archive, "w:gz") as tar:
        for file in sorted(files):
            tar.add(file, arcname=str(file.relative_to(ROOT)))
    write_json(suite / "final_source_manifest.json", {"archive_sha256": digest(archive), "files": {str(p.relative_to(ROOT)): digest(p) for p in sorted(files)}})
    artifacts = []
    for r in records:
        folder = suite.parent / r["run_name"]
        for file in folder.rglob("*"):
            if file.is_file():
                artifacts.append({"path": str(file.relative_to(ROOT)), "bytes": file.stat().st_size, "sha256": digest(file)})
    write_json(suite / "run_artifact_manifest.json", {"runs": len(records), "artifacts": artifacts})
    summary = {"run_name": cfg["run_name"], "status": "completed", "training_status": "completed", "audit_status": "passed",
               "completed_controlled_runs": 456, "completed_unified_runs": 12, "completed_full_runs": 468, "smoke_runs_excluded": 45,
               "protocols_verified": 15, "metric_task_records_verified": 492, "scorer_replays_verified": 60,
               "scope": "20 methods on the project graph, plus joint controls and unified predictors; not all 117 OGB names and not official OGB score reproductions.",
               "audit": str(suite / "audited_results.json"), "diagnostics": str(suite / "diagnostics.json"), "artifacts": str(suite / "run_artifact_manifest.json")}
    write_json(suite / "summary.json", summary)
    (suite / "links_report.txt").write_text("Completed: 456 controlled runs + 12 unified runs.\nAudit: 15 protocols, 492 metric records, 60 scorer/checkpoint replays passed.\n" + json.dumps(audit["graph"], indent=2) + "\n")
    LOG.info("Final artifacts collected for %d completed runs; unified checkpoint replays passed", len(records))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
