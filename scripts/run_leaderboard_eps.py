"""Evaluate native RA/AA with validation-selected training-only edge proposals."""
from __future__ import annotations

import argparse
import ast
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np
import scipy.sparse as sp
from sklearn.metrics import roc_auc_score
import torch
from torch.utils.data import DataLoader
from tqdm import tqdm
import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path[:0] = [str(ROOT), str(ROOT / ".leaderboard_deps"), str(ROOT / ".meeting_deps")]
from scripts.run_meeting_benchmark import digest, evaluate, write_json
from scripts.run_leaderboard_variant import variant_slug
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def native_heuristic(source: Path, name: str) -> object:
    """Load the original formula with explicit NumPy indexing for current SciPy."""
    text = source.read_text().replace("src, dst = link_index[0, idx], link_index[1, idx]",
        "src, dst = link_index[0, idx].numpy(), link_index[1, idx].numpy()")
    text = text.replace("src, dst = edge_index[0, ind], edge_index[1, ind]",
        "src, dst = edge_index[0, ind].numpy(), edge_index[1, ind].numpy()")
    tree = ast.parse(text)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    context = {"torch": torch, "np": np, "ssp": sp, "DataLoader": DataLoader,
               "tqdm": lambda iterable: iterable}
    exec(compile(tree, str(source), "exec"), context)
    return context[name]


def run_one(cfg: dict, name: str, target: str, split: str, seed: int, smoke: bool) -> dict:
    """Keep every proposal trial and select the first best validation AUROC."""
    set_seed(seed)
    spec = cfg["proposal_heuristics"][name]
    out = ROOT / "results/runs" / f"{cfg['run_name']}_{variant_slug(name)}_{target}_{split}_seed{seed}{'_smoke' if smoke else ''}"
    if (out / "summary.json").exists():
        prior = json.loads((out / "summary.json").read_text())
        if prior["status"] == "completed" and prior["adapter"] == spec:
            return prior
        raise RuntimeError("refusing to overwrite a previous EPS attempt")
    out.mkdir(parents=True, exist_ok=True)
    protocol = ROOT / cfg["previous_suite"] / "protocols" / f"{target}_{split}_seed{seed}"
    metadata = json.loads((protocol / "protocol.json").read_text())
    assert digest(protocol / "candidates.npz") == metadata["candidates_sha256"]
    p = dict(np.load(protocol / "candidates.npz"))
    p["metadata"] = metadata
    directory = ROOT / cfg["edge_proposals"]["directory"] / f"{target}_{split}_seed{seed}"
    manifest = json.loads((directory / "manifest.json").read_text())
    assert manifest["protocol_sha256"] == metadata["candidates_sha256"]
    file = directory / "proposals.npz"
    assert digest(file) == manifest["proposals_sha256"]
    proposals = np.load(file)["pairs"]
    source = ROOT / "third_party/leaderboard" / spec["source"]
    record = {"run_name": out.name, "variant": name, "model": name, "target": target, "split": split, "seed": seed,
        "smoke": smoke, "status": "running", "adapter": spec, "training": spec, "device": "cpu-native-heuristic",
        "protocol": str(protocol), "protocol_sha256": metadata["candidates_sha256"], "official_ogb_reproduction": False,
        "proposal_file": {"path": str(file), "sha256": manifest["proposals_sha256"]},
        "code_sha256": {str(f.relative_to(ROOT)): digest(f) for f in [Path(__file__), source]},
        "author_commit": subprocess.check_output(["git", "-C", str(source.parent), "rev-parse", "HEAD"], text=True).strip(),
        "implementation": "Native EPS heuristic formula on a validation-selected set of predicted training-graph edges; no proposal is a supervised positive label"}
    write_json(out / "summary.json", record)
    (out / "resolved_config.yaml").write_text(yaml.safe_dump({"suite": cfg, "variant": spec}, sort_keys=False))
    (out / "links_report.txt").write_text(f"Native formula: {source}\nProposal manifest: {directory / 'manifest.json'}\n")
    started = time.time()
    try:
        function = native_heuristic(source, spec["function"])
        n = len(p["types"])
        train = p["train_positive"]
        assert not np.isin(train, np.concatenate([p["val_nodes"], p["test_nodes"]])).any()
        trials, selected, best = [], None, -1.
        counts = spec["proposal_counts"][:2] if smoke else spec["proposal_counts"]
        def adjacency(count):
            edges = np.concatenate([train, proposals[:count]])
            assert not np.isin(edges, np.concatenate([p["val_nodes"], p["test_nodes"]])).any()
            directed = np.concatenate([edges, edges[:, ::-1]])
            result = sp.csr_matrix((np.ones(len(directed), dtype=np.float32), (directed[:, 0], directed[:, 1])), shape=(n, n))
            result.data.fill(1.)
            return result
        def scorer(graph):
            def score(queries):
                tensor = torch.as_tensor(queries.copy())
                with np.errstate(divide="ignore", invalid="ignore"):
                    result = function(graph, tensor.T) if spec["function"] == "AA" else function(graph, tensor)
                return (result[0] if isinstance(result, tuple) else result).numpy()
            return score
        for count in counts:
            graph = adjacency(count)
            val = float(roc_auc_score(p["val_labels"], scorer(graph)(p["val_pairs"])))
            trials.append({"proposal_count": min(count, len(proposals)), "validation_auroc": val})
            if val > best:
                best, selected = val, min(count, len(proposals))
        graph = adjacency(selected)
        metrics = evaluate(scorer(graph), p, out)
        np.savez(out / "proposal_checkpoint.npz", pairs=proposals[:selected], selected_count=selected)
        write_json(out / "proposal_trials.json", {"trials": trials})
        (out / "train.log").write_text("\n".join(f"proposals={v['proposal_count']} validation_auroc={v['validation_auroc']:.8f}" for v in trials) + "\nCOMPLETED\n")
        record.update(status="completed", metrics=metrics, elapsed_seconds=time.time()-started,
            proposal_checkpoint=str(out / "proposal_checkpoint.npz"), proposal_checkpoint_sha256=digest(out / "proposal_checkpoint.npz"),
            proposal_trials_sha256=digest(out / "proposal_trials.json"),
            model_selection={"selected_proposal_count": selected, "best_validation_auroc": best},
            predictions=str(out / "predictions.npz"), predictions_sha256=digest(out / "predictions.npz"))
    except Exception as exc:
        record.update(status="failed", error=str(exc), traceback=traceback.format_exc())
        (out / "train.log").write_text(record["traceback"])
        LOG.exception("EPS heuristic failed: %s", out.name)
    write_json(out / "summary.json", record)
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["execution"]["threads"])
    setup_logging("INFO", log_file=ROOT / "results/runs" / cfg["run_name"] / "eps_heuristic_execution.log")
    for name in cfg["proposal_heuristics"]:
        for target, split in [("rri", "random"), ("ppi", "cold_node")]:
            assert run_one(cfg, name, target, split, 0, True)["status"] == "completed", "EPS smoke failed"
        for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"]):
            result = run_one(cfg, name, target, split, seed, False)
            LOG.info("%s %s/%s/seed%d: %s", name, target, split, seed, result["status"])
            if result["status"] != "completed":
                raise SystemExit(1)


if __name__ == "__main__":
    main()
