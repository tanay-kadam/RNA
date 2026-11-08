"""Rank native EPS two-hop candidates using a frozen training-only filter."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import sys

import numpy as np
import scipy.sparse as sp
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / ".leaderboard_deps"), str(ROOT / ".meeting_deps")]
from scripts.run_meeting_benchmark import digest, feature_matrix, load_inputs, training_graph, write_json
from scripts.run_leaderboard_variant import variant_slug
from src.models.author_linkpred import load_module
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def two_hop_candidates(n: int, edges: np.ndarray) -> np.ndarray:
    """Use native A squared minus observed edges, canonicalized for undirected graphs."""
    adjacency = sp.csr_matrix((np.ones(edges.shape[1], dtype=np.float32), (edges[0], edges[1])), shape=(n, n))
    adjacency.data.fill(1.)
    squared = sp.triu(adjacency @ adjacency, k=1).tocsr()
    squared -= squared.multiply(adjacency)
    squared.eliminate_zeros()
    row, col = squared.nonzero()
    return np.column_stack([row, col]).astype(np.int64)


def prepare(task: tuple[dict, str, str, int]) -> dict:
    """Load the selected native filter, score candidates, and freeze its proposals."""
    cfg, target, split, seed = task
    set_seed(seed)
    torch.set_num_threads(cfg["execution"]["threads"])
    spec = cfg["edge_proposals"]
    out = ROOT / spec["directory"] / f"{target}_{split}_seed{seed}"
    out.mkdir(parents=True, exist_ok=True)
    if (out / "manifest.json").exists():
        record = json.loads((out / "manifest.json").read_text())
        assert record["config"] == spec and digest(out / "proposals.npz") == record["proposals_sha256"]
        return record
    data, raw, mask = load_inputs(yaml.safe_load((ROOT / cfg["base_config"]).read_text()))
    filter_name = f"{cfg['run_name']}_{variant_slug(spec['filter_variant'])}_{target}_{split}_seed{seed}"
    file = ROOT / "results/runs" / filter_name / "summary.json"
    record = json.loads(file.read_text())
    assert record["status"] == "completed" and not record["smoke"]
    for path, expected in record["code_sha256"].items():
        assert digest(ROOT / path) == expected
    protocol = Path(record["protocol"])
    assert digest(protocol / "candidates.npz") == record["protocol_sha256"]
    p = dict(np.load(protocol / "candidates.npz"))
    p["metadata"] = json.loads((protocol / "protocol.json").read_text())
    features, feature_provenance = feature_matrix(raw, mask, data, p)
    graph, relations = training_graph(data, target, "target_only", p)
    assert not np.isin(graph, np.concatenate([p["val_nodes"], p["test_nodes"]])).any()
    edges = np.concatenate([graph.T, graph[:, ::-1].T], axis=1)
    factory_file = next(ROOT / name for name in record["code_sha256"] if name.endswith("/adapters.py"))
    factory = load_module("eps_filter_factory_" + digest(factory_file)[:12], factory_file)
    x, ei, nt = torch.as_tensor(features), torch.as_tensor(edges), torch.as_tensor(p["types"])
    et = torch.as_tensor(np.concatenate([relations, relations]))
    training = record.get("effective_training", record["training"])
    model = factory.make_adapter(ROOT, record["adapter"], len(x), x.shape[1], training, x, ei, nt)
    checkpoint = Path(record["checkpoint"])
    assert digest(checkpoint) == record["checkpoint_sha256"]
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True)["state_dict"])
    model.eval()
    pairs = two_hop_candidates(len(x), edges)
    LOG.info("%s/%s/seed%d scoring %d two-hop proposals", target, split, seed, len(pairs))
    scores = []
    with torch.no_grad():
        z = model.encode(x, ei, et, nt, None)
        for start in range(0, len(pairs), spec["scoring_batch_size"]):
            scores.append(model.score(z, torch.as_tensor(pairs[start:start + spec["scoring_batch_size"]]), 0).numpy())
    scores = np.concatenate(scores)
    assert np.isfinite(scores).all()
    order = np.lexsort((pairs[:, 1], pairs[:, 0], -scores))[:spec["maximum_proposals"]]
    selected = pairs[order]
    assert not np.isin(selected, np.concatenate([p["val_nodes"], p["test_nodes"]])).any()
    np.savez(out / "proposals.npz", pairs=selected, filter_scores=scores[order])
    result = {"status": "completed", "config": spec, "target": target, "split": split, "seed": seed,
        "protocol_sha256": record["protocol_sha256"], "filter_summary": str(file), "filter_summary_sha256": digest(file),
        "filter_checkpoint_sha256": record["checkpoint_sha256"], "filter_factory_sha256": digest(factory_file),
        "features": feature_provenance, "candidate_count": len(pairs),
        "candidate_pool_sha256": hashlib.sha256(pairs.tobytes()).hexdigest(),
        "training_graph_sha256": hashlib.sha256(graph.tobytes()).hexdigest(),
        "proposals_sha256": digest(out / "proposals.npz"), "builder_sha256": digest(Path(__file__)),
        "scientific_policy": "Only training structure and the selected training-only filter generate guesses. No validation/test labels filter or rank candidates. Guessed edges can coincide with held-out pairs and remain predictions, not observed interactions."}
    write_json(out / "manifest.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    out = ROOT / "results/runs" / cfg["run_name"] / "proposal_preparation"
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "preparation.log")
    tasks = [(cfg, *task) for task in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"])]
    results = []
    with ProcessPoolExecutor(max_workers=cfg["edge_proposals"]["workers"]) as pool:
        for result in pool.map(prepare, tasks):
            results.append(result)
            LOG.info("prepared %s/%s/seed%d", result["target"], result["split"], result["seed"])
            write_json(out / "summary.json", {"status": "running", "records": results})
    write_json(out / "summary.json", {"status": "completed", "records": results})
    (out / "links_report.txt").write_text("Pinned EPS two-hop candidate generation and selected native filter checkpoints.\n")


if __name__ == "__main__":
    main()
