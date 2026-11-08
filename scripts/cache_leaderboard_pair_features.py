"""Cache native SIEG pair encodings on exact query-deleted SEAL subgraphs."""
from __future__ import annotations

import argparse
import ast
from collections import deque
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import math
import multiprocessing as mp
from pathlib import Path
import sys

import networkx as nx
import numpy as np
import torch
from torch_geometric.data import Data
from torch_geometric.utils import to_networkx
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.cache_leaderboard_subgraphs import write_cache_archive
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
_CACHE = None
_PREPROCESS = None


def count_shortest_paths(graph: nx.Graph, source: int, target: int) -> int:
    """Count exactly the paths enumerated by NetworkX without listing them."""
    distance, count = {source: 0}, {source: 1}
    queue = deque([source])
    while queue:
        node = queue.popleft()
        if target in distance and distance[node] >= distance[target]:
            break
        for neighbor in graph[node]:
            if neighbor not in distance:
                distance[neighbor] = distance[node] + 1
                count[neighbor] = 0
                queue.append(neighbor)
            if distance[neighbor] == distance[node] + 1:
                count[neighbor] += count[node]
    if target not in count:
        raise nx.NetworkXNoPath
    return count[target]


def load_preprocessor(source: Path) -> object:
    """Retain native formulas; replace path enumeration with an exact BFS count."""
    text = source.read_text().replace(
        "shortest_path_list = [p for p in nx.all_shortest_paths(G_undirected, src_idx, dst_idx)]",
        "shortest_path_list = range(count_shortest_paths(G_undirected, src_idx, dst_idx))")
    parsed = ast.parse(text, str(source))
    parsed.body = [node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name == "preprocess"]
    assert len(parsed.body) == 1
    parsed.body[0].decorator_list = []
    context = {"np": np, "torch": torch, "nx": nx, "Data": Data, "to_networkx": to_networkx,
               "cp": copy, "math": math, "count_shortest_paths": count_shortest_paths}
    exec(compile(parsed, str(source), "exec"), context)
    return context["preprocess"]


def process_chunk(bounds: tuple[int, int]) -> list[tuple]:
    """Read immutable fork-shared arrays; return small structural feature records."""
    result = []
    for index in range(*bounds):
        ns, ne = _CACHE["node_offsets"][index:index + 2]
        es, ee = _CACHE["edge_offsets"][index:index + 2]
        data = Data(x=torch.zeros((int(ne - ns), 1)),
                    edge_index=torch.as_tensor(_CACHE["edge_index"][:, es:ee].astype(np.int64)),
                    node_id=torch.as_tensor(_CACHE["nodes"][ns:ne].astype(np.int64)),
                    z=torch.as_tensor(_CACHE["labels"][ns:ne].astype(np.int64)), num_nodes=int(ne - ns))
        data = _PREPROCESS(data, None, use_len_spd=True, use_num_spd=True, use_cnb_jac=True, use_cnb_aa=True, use_cnb_ra=True)
        result.append(tuple(getattr(data, "pair_" + key)[0, 0, 1].item() for key in
                            ["len_shortest_path", "num_shortest_path", "undir_jac", "undir_aa", "undir_ra"]))
    return result


def main() -> None:
    global _CACHE, _PREPROCESS
    from filelock import FileLock
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(1)
    suite = ROOT / "results/runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "pair_features.log")
    source = ROOT / "third_party/leaderboard/anonymous20221001__SIEG_OGB/preprocess.py"
    _PREPROCESS = load_preprocessor(source)
    reports = []
    for folder in sorted((ROOT / cfg["subgraphs"]["directory"]).glob("*/train_graph")):
        if "_smoke" in str(folder):
            continue
        manifest = json.loads((folder / "manifest.json").read_text())
        output = folder / "pair_features.npz"
        with FileLock(str(folder / "pair_features.lock")):
            if output.exists():
                saved = json.loads(output.with_suffix(".json").read_text())
                assert saved["cache_sha256"] == manifest["cache_sha256"] and digest(output) == saved["pair_features_sha256"]
                reports.append(saved)
                continue
            assert digest(folder / "cache.npz") == manifest["cache_sha256"]
            _CACHE = dict(np.load(folder / "cache.npz"))
            for array in _CACHE.values():
                array.flags.writeable = False
            count = len(_CACHE["pair_codes"])
            chunks = [(start, min(start + 512, count)) for start in range(0, count, 512)]
            records = []
            LOG.info("starting native pair features %s: %d queries", folder.parent.name, count)
            with ProcessPoolExecutor(max_workers=cfg["subgraphs"]["workers"], mp_context=mp.get_context("fork")) as pool:
                for index, values in enumerate(pool.map(process_chunk, chunks)):
                    records.extend(values)
                    if index % 80 == 0:
                        LOG.info("%s pair features %d/%d", folder.parent.name, len(records), count)
            arrays = {"pair_codes": _CACHE["pair_codes"]}
            for index, name in enumerate(["len_shortest_path", "num_shortest_path", "undir_jac", "undir_aa", "undir_ra"]):
                arrays[name] = np.asarray([r[index] for r in records], dtype=np.int64 if index < 2 else np.float32)
            temporary = folder / "pair_features.inprogress.npz"
            write_cache_archive(temporary, arrays, 1)
            temporary.replace(output)
            report = {"status": "completed", "protocol": folder.parent.name, "cache_sha256": manifest["cache_sha256"],
                      "queries": count, "author_source_sha256": digest(source), "builder_sha256": digest(Path(__file__)),
                      "pair_features_sha256": digest(output), "path": str(output),
                      "adaptation": "Native preprocessing formulas; count shortest paths exactly with BFS rather than enumerating paths."}
            write_json(output.with_suffix(".json"), report)
            reports.append(report)
            LOG.info("completed native pair features %s", folder.parent.name)
            _CACHE = None
    write_json(suite / "pair_feature_execution.json", {"status": "completed", "protocols": reports})


if __name__ == "__main__":
    main()
