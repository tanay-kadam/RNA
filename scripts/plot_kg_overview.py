"""Draw a slide-ready overview of the RNA-RNA knowledge graph."""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils.seed import set_seed

GRAPH_DIR = REPO_ROOT / "data" / "processed" / "rna_interactions"
OUT_PATH = REPO_ROOT / "docs" / "figures" / "rna_knowledge_graph.png"

TYPE_COLOR = {
    "lncRNA": "#1c3d52",
    "miRNA": "#067647",
    "circRNA": "#8a6a2a",
    "ncRNA": "#6b6460",
    "snRNA": "#3d6b8a",
    "snoRNA": "#a3532c",
}
BG = "#f4f0e8"
EDGE = (0.11, 0.24, 0.32, 0.035)
SEED = 7


def _load_graph() -> tuple[nx.Graph, dict[str, str]]:
    nodes = pd.read_csv(GRAPH_DIR / "nodes.tsv", sep="\t")
    edges = pd.read_csv(GRAPH_DIR / "edges.tsv", sep="\t", usecols=["node_a", "node_b"])
    graph = nx.from_pandas_edgelist(edges, "node_a", "node_b")
    ids = nodes["node_id"].astype(str)
    graph.add_nodes_from(ids)
    type_map = dict(zip(ids, nodes["rna_type"].astype(str)))
    return graph, type_map


def _community_centers(giant: nx.Graph, comms: list[set[str]]) -> dict[int, np.ndarray]:
    node_to_c = {n: i for i, comm in enumerate(comms) for n in comm}
    clustered = nx.Graph()
    clustered.add_nodes_from(range(len(comms)))
    for u, v in giant.edges():
        cu, cv = node_to_c[u], node_to_c[v]
        if cu == cv:
            continue
        if clustered.has_edge(cu, cv):
            clustered[cu][cv]["weight"] += 1
        else:
            clustered.add_edge(cu, cv, weight=1)
    raw = nx.spring_layout(
        clustered,
        seed=SEED,
        iterations=90,
        weight="weight",
        k=1.15 / max(np.sqrt(len(comms)), 1.0),
    )
    arr = np.array(list(raw.values()), dtype=float)
    mean = arr.mean(axis=0)
    return {i: mean + 0.68 * (np.array(p, dtype=float) - mean) for i, p in raw.items()}


def _layout_community(
    sub: nx.Graph, radius: float, seed: int, rng: np.random.Generator
) -> dict[str, np.ndarray]:
    n = sub.number_of_nodes()
    if n <= 120:
        local = nx.spring_layout(sub, seed=seed, iterations=40)
        pts = np.array(list(local.values()), dtype=float)
        scale = radius / max(np.max(np.linalg.norm(pts, axis=1)), 1e-6)
        return {node: np.array(xy, dtype=float) * scale for node, xy in local.items()}
    local: dict[str, np.ndarray] = {}
    for node in sub.nodes():
        ang = float(rng.random()) * 2.0 * np.pi
        rad = radius * np.sqrt(float(rng.random()))
        local[node] = np.array([np.cos(ang) * rad, np.sin(ang) * rad])
    return local


def _layout(graph: nx.Graph) -> dict[str, np.ndarray]:
    components = list(nx.connected_components(graph))
    giant_set = max(components, key=len)
    giant = graph.subgraph(giant_set)
    print(f"Louvain clustering on giant component ({giant.number_of_nodes()} nodes)...", flush=True)
    comms = [set(c) for c in nx.community.louvain_communities(giant, seed=SEED)]
    print(f"{len(comms)} communities", flush=True)
    centers = _community_centers(giant, comms)
    rng = np.random.default_rng(SEED)
    n_giant = giant.number_of_nodes()
    pos: dict[str, np.ndarray] = {}
    for i, comm in enumerate(comms):
        radius = 0.07 + 0.28 * np.sqrt(len(comm) / n_giant)
        local = _layout_community(giant.subgraph(comm), radius, seed=i, rng=rng)
        center = centers[i]
        for node, xy in local.items():
            pos[node] = center + xy

    xy = np.array(list(pos.values()))
    center = xy.mean(axis=0)
    span = float(np.max(xy.max(axis=0) - xy.min(axis=0)))
    rim = span * 0.72
    islands = [c for c in components if c != giant_set]
    print(f"Placing {len(islands)} small islands...", flush=True)
    for i, comp in enumerate(islands):
        ang = 2.0 * np.pi * i / max(len(islands), 1)
        rr = rim * (1.08 + 0.10 * float(rng.random()))
        base = center + rr * np.array([np.cos(ang), np.sin(ang)])
        sub = graph.subgraph(comp)
        if len(comp) == 1:
            pos[next(iter(comp))] = base
            continue
        local = nx.spring_layout(sub, seed=i, iterations=20)
        scale = 0.014 * span * np.sqrt(len(comp))
        for node, xy_local in local.items():
            pos[node] = base + np.array(xy_local, dtype=float) * scale
    return pos


def draw() -> Path:
    print("Loading graph...", flush=True)
    graph, type_map = _load_graph()
    pos = _layout(graph)
    nodes = [n for n in graph.nodes if n in pos]
    index = {n: i for i, n in enumerate(nodes)}
    coords = np.array([pos[n] for n in nodes], dtype=float)
    edge_idx = np.array(
        [[index[u], index[v]] for u, v in graph.edges if u in index and v in index],
        dtype=int,
    )
    segs = coords[edge_idx]
    colors = [TYPE_COLOR.get(type_map.get(n, ""), "#888888") for n in nodes]
    degrees = np.array([graph.degree(n) for n in nodes], dtype=float)
    sizes = 4.5 + 32.0 * np.sqrt(degrees) / np.sqrt(max(float(degrees.max()), 1.0))

    print(f"Drawing {len(nodes)} nodes, {len(segs)} edges...", flush=True)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10.4, 8.6), facecolor=BG)
    ax.set_facecolor(BG)
    lines = LineCollection(segs, linewidths=0.14, colors=[EDGE], zorder=1)
    lines.set_rasterized(True)
    ax.add_collection(lines)
    ax.scatter(
        coords[:, 0],
        coords[:, 1],
        c=colors,
        s=sizes,
        linewidths=0,
        alpha=0.88,
        zorder=2,
        rasterized=True,
    )
    ax.set_aspect("equal")
    ax.axis("off")
    handles = [
        Line2D(
            [0],
            [0],
            marker="o",
            color=BG,
            markerfacecolor=TYPE_COLOR[name],
            markersize=8,
            label=name,
        )
        for name in ("lncRNA", "miRNA", "circRNA", "ncRNA", "snRNA", "snoRNA")
    ]
    ax.legend(
        handles=handles,
        loc="lower left",
        frameon=False,
        fontsize=9,
        title="RNA type",
        title_fontsize=9,
        labelcolor="#161513",
    )
    fig.tight_layout(pad=0.15)
    fig.savefig(OUT_PATH, dpi=170, facecolor=BG, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {OUT_PATH}", flush=True)
    return OUT_PATH


def main() -> None:
    set_seed(SEED)
    draw()


if __name__ == "__main__":
    main()
