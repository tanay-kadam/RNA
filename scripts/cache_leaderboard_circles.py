"""Add native CFG circle encodings without mutating any existing SIEG cache."""
from __future__ import annotations

import argparse
import ast
from concurrent.futures import ProcessPoolExecutor
import itertools
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys

import networkx as nx
import numpy as np
import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
from scripts.cache_leaderboard_subgraphs import write_cache_archive
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
CACHE = None
NATIVE = None


def circle_chunk(bounds: tuple[int, int]) -> list[tuple[float, float]]:
    """Run released swing and cycle-basis formulas on exact deleted-query graphs."""
    values = []
    for index in range(*bounds):
        ns, ne = CACHE["node_offsets"][index:index+2]
        es, ee = CACHE["edge_offsets"][index:index+2]
        graph = nx.Graph()
        graph.add_nodes_from(range(int(ne-ns)))
        graph.add_edges_from(CACHE["edge_index"][:, es:ee].T.tolist())
        values.append((NATIVE["swing_m"](graph, 0, 1), NATIVE["bridge"](graph, 0, 1)))
    return values


def main() -> None:
    global CACHE, NATIVE
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / "results/runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "circle_features.log")
    source = ROOT / "third_party/leaderboard/jingsonglv__CFG/utils.py"
    tree = ast.parse(source.read_text())
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in {"swing_m", "bridge"}]
    NATIVE = dict(np=np, nx=nx, itertools=itertools)
    exec(compile(tree, str(source), "exec"), NATIVE)
    reports = []
    for target, split, seed in itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"]):
        folder = ROOT / cfg["subgraphs"]["directory"] / f"{target}_{split}_seed{seed}" / "train_graph"
        output = folder / "cfg_features.npz"
        if output.exists():
            report = json.loads(output.with_suffix(".json").read_text())
            assert digest(output) == report["pair_features_sha256"]
            reports.append(report)
            continue
        manifest = json.loads((folder / "manifest.json").read_text())
        assert digest(folder / "cache.npz") == manifest["cache_sha256"]
        base = json.loads((folder / "pair_features.json").read_text())
        assert digest(folder / "pair_features.npz") == base["pair_features_sha256"]
        CACHE = dict(np.load(folder / "cache.npz"))
        for array in CACHE.values():
            array.flags.writeable = False
        count = len(CACHE["pair_codes"])
        chunks = [(start, min(start+512, count)) for start in range(0, count, 512)]
        values = []
        LOG.info("starting circles %s: %d queries", folder.parent.name, count)
        with ProcessPoolExecutor(max_workers=cfg["subgraphs"]["workers"], mp_context=mp.get_context("fork")) as pool:
            for chunk in pool.map(circle_chunk, chunks):
                values.extend(chunk)
        arrays = dict(np.load(folder / "pair_features.npz"))
        arrays.update(undir_swing=np.asarray(values, dtype=np.float32)[:, 0], undir_bridge=np.asarray(values, dtype=np.float32)[:, 1])
        temporary = folder / "cfg_features.inprogress.npz"
        write_cache_archive(temporary, arrays, 1)
        temporary.replace(output)
        report = dict(status="completed", protocol=folder.parent.name, queries=count,
            cache_sha256=manifest["cache_sha256"], author_source_sha256=digest(source), builder_sha256=digest(Path(__file__)),
            pair_features_sha256=digest(output), path=str(output))
        write_json(output.with_suffix(".json"), report)
        reports.append(report)
        LOG.info("completed circles %s", folder.parent.name)
    write_json(suite / "circle_feature_execution.json", dict(status="completed", protocols=reports))


if __name__ == "__main__":
    main()
