"""Cache exact author SEAL subgraphs, excluding every queried target edge."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import itertools
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
import scipy.sparse as sp
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.run_meeting_benchmark import digest, load_inputs, write_json
from src.graph.joint import partition_pairs
from src.models.author_linkpred import load_module
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
_ADJ = None
_AUTHOR = None
_OPTIONS = None


def extract_one(pair: np.ndarray, adjacency: sp.csr_matrix, author: object, options: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Call native extraction and DRNL, checking removal in both orientations."""
    a, b = sorted(map(int, pair))
    if a == b:
        raise ValueError("SEAL queries must not be self pairs")
    nodes, graph, _, _, _ = author.k_hop_subgraph(a, b, options["num_hops"], adjacency,
                                                max_nodes_per_hop=options["max_nodes_per_hop"])
    assert graph[0, 1] == graph[1, 0] == 0
    labels = author.drnl_node_labeling(graph, 0, 1).numpy()
    assert (labels >= 0).all() and labels[0] == labels[1] == 1
    row, col, _ = sp.find(graph)
    assert not np.any(((row == 0) & (col == 1)) | ((row == 1) & (col == 0)))
    return np.asarray(nodes, dtype=np.int32), np.stack([row, col]).astype(np.int32), labels.astype(np.int32)


def initialize_worker(adjacency: sp.csr_matrix, options: dict) -> None:
    """Initialize CPU-only source and immutable graph independently per worker."""
    global _ADJ, _AUTHOR, _OPTIONS
    torch.set_num_threads(1)
    set_seed(0)
    _ADJ, _OPTIONS = adjacency, options
    _AUTHOR = load_module("leaderboard_seal_cache_utils", ROOT / "third_party/leaderboard/facebookresearch__SEAL_OGB/utils.py")


def extract_chunk(pairs: np.ndarray) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Keep process serialization bounded by the declared query chunk size."""
    return [extract_one(pair, _ADJ, _AUTHOR, _OPTIONS) for pair in pairs]


def build_cache(path: Path, pairs: np.ndarray, edges: np.ndarray, n: int, protocol_sha: str, options: dict) -> dict:
    """Prevent overlapping preparation controllers from publishing the same cache."""
    from filelock import FileLock
    path.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path / "preparation.lock")):
        return _build_cache(path, pairs, edges, n, protocol_sha, options)


def write_cache_archive(path: Path, arrays: dict[str, np.ndarray], compression_level: int) -> None:
    """Retain lossless NumPy arrays while bounding expensive zlib compression."""
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=compression_level, allowZip64=True) as archive:
        for name, array in arrays.items():
            with archive.open(name + ".npy", "w", force_zip64=True) as member:
                np.lib.format.write_array(member, array, allow_pickle=False)


def _build_cache(path: Path, pairs: np.ndarray, edges: np.ndarray, n: int, protocol_sha: str, options: dict) -> dict:
    """Write aligned flattened arrays and provenance using atomic publication."""
    source = ROOT / "third_party/leaderboard/facebookresearch__SEAL_OGB/utils.py"
    provenance = {"graph_sha256": hashlib.sha256(edges.tobytes()).hexdigest(), "protocol_sha256": protocol_sha,
                  "author_source_sha256": digest(source), "options": options, "queries": len(pairs), "nodes": n}
    if (path / "manifest.json").exists():
        previous = json.loads((path / "manifest.json").read_text())
        semantic_options = ["num_hops", "max_nodes_per_hop"]
        same_inputs = all(previous[k] == value for k, value in provenance.items() if k != "options")
        same_semantics = all(previous["options"][k] == options[k] for k in semantic_options)
        if same_inputs and same_semantics and digest(path / "cache.npz") == previous["cache_sha256"]:
            return previous
        raise RuntimeError(f"existing cache has mismatched provenance: {path}")
    path.mkdir(parents=True, exist_ok=True)
    row, col = np.concatenate([edges[:, 0], edges[:, 1]]), np.concatenate([edges[:, 1], edges[:, 0]])
    adjacency = sp.csr_matrix((np.ones(len(row), dtype=np.float32), (row, col)), shape=(n, n))
    chunk_size = options["chunk_size"]
    chunks = [pairs[start:start + chunk_size] for start in range(0, len(pairs), chunk_size)]
    node_list, edge_list, labels_list, node_sizes, edge_sizes = [], [], [], [], []
    started = time.time()
    with ProcessPoolExecutor(max_workers=options["workers"], mp_context=mp.get_context("spawn"), initializer=initialize_worker, initargs=(adjacency, options)) as pool:
        for index, records in enumerate(pool.map(extract_chunk, chunks, chunksize=1)):
            for nodes, graph, labels in records:
                node_list.append(nodes)
                edge_list.append(graph)
                labels_list.append(labels)
                node_sizes.append(len(nodes))
                edge_sizes.append(graph.shape[1])
            if index % 40 == 0:
                LOG.info("%s extracted %d/%d queries", path.name, len(node_sizes), len(pairs))
    temporary = path / "cache.inprogress.npz"
    if temporary.exists():
        temporary.rename(path / f"cache.interrupted.{time.time_ns()}.npz")
    arrays = dict(pair_codes=pairs[:, 0] * n + pairs[:, 1], nodes=np.concatenate(node_list),
                  edge_index=np.concatenate(edge_list, axis=1), labels=np.concatenate(labels_list),
                  node_offsets=np.concatenate([[0], np.cumsum(node_sizes)]), edge_offsets=np.concatenate([[0], np.cumsum(edge_sizes)]))
    write_cache_archive(temporary, arrays, options.get("compression_level", 1))
    temporary.replace(path / "cache.npz")
    result = {**provenance, "status": "completed", "cache_sha256": digest(path / "cache.npz"), "cache_bytes": (path / "cache.npz").stat().st_size,
              "elapsed_seconds": time.time() - started, "subgraph_nodes_total": sum(node_sizes), "subgraph_edges_total": sum(edge_sizes),
              "maximum_label": int(max(v.max() for v in labels_list)), "maximum_nodes": max(node_sizes)}
    write_json(path / "manifest.json", result)
    LOG.info("completed %s: %d queries, %.1f MiB", path, len(pairs), result["cache_bytes"] / 1024**2)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--target", choices=["rri", "ppi"])
    parser.add_argument("--split", choices=["random", "cold_node"])
    parser.add_argument("--seed", type=int)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(1)
    base = yaml.safe_load((ROOT / cfg["base_config"]).read_text())
    data, _, _ = load_inputs(base)
    suite = ROOT / "results/runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "cache_subgraphs.log")
    options = cfg["subgraphs"]
    reports = []
    for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"]):
        if (args.target and args.target != target) or (args.split and args.split != split) or (args.seed is not None and args.seed != seed):
            continue
        protocol = ROOT / cfg["previous_suite"] / "protocols" / f"{target}_{split}_seed{seed}"
        p = dict(np.load(protocol / "candidates.npz"))
        metadata = json.loads((protocol / "protocol.json").read_text())
        assert digest(protocol / "candidates.npz") == metadata["candidates_sha256"]
        queries = np.concatenate([p[key].reshape(-1, 2) for key in ["train_pairs", "val_pairs", "test_pairs", "uniform_pairs", "ranking_positive", "ranking_negative"]])
        queries = np.unique(np.sort(queries, axis=1), axis=0)
        if args.smoke:
            queries = queries[:32]
        path = ROOT / options["directory"] / f"{target}_{split}_seed{seed}{'_smoke' if args.smoke else ''}"
        reports.append(build_cache(path / "train_graph", queries, p["train_positive"], len(data["types"]), metadata["candidates_sha256"], options))
        if options["include_validation_input_cache"]:
            e = base["experiments"]
            part = partition_pairs(data[target], np.unique(data[target]), split, seed, e["train_frac"], e["val_frac"], e["cold_val_frac"], e["cold_test_frac"])
            expanded = np.concatenate([p["train_positive"], data[target][part.val]])
            assert not np.isin(expanded, p["test_nodes"]).any()
            reports.append(build_cache(path / "validation_input_graph", queries, expanded, len(data["types"]), metadata["candidates_sha256"], options))
        if args.smoke:
            break
    suffix = "_" + "_".join(str(v) for v in [args.target, args.split, args.seed] if v is not None) if args.target or args.split or args.seed is not None else ""
    write_json(suite / (("subgraph_smoke" if args.smoke else "subgraph_execution") + suffix + ".json"), {"status": "completed", "caches": reports})
    print(json.dumps({"status": "completed", "caches": len(reports), "smoke": args.smoke}))


if __name__ == "__main__":
    main()
