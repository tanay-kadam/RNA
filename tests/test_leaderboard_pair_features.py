"""Verify exact native shortest-path and heuristic preprocessing semantics."""
from pathlib import Path

import networkx as nx
import numpy as np
import pytest
import torch
from torch_geometric.data import Data

from scripts.cache_leaderboard_pair_features import count_shortest_paths, load_preprocessor

ROOT = Path(__file__).resolve().parents[1]


def test_path_count_matches_explicit_networkx_enumeration() -> None:
    graph = nx.grid_2d_graph(5, 5)
    assert count_shortest_paths(graph, (0, 0), (4, 4)) == len(list(nx.all_shortest_paths(graph, (0, 0), (4, 4)))) == 70
    graph.add_node((7, 7))
    with pytest.raises(nx.NetworkXNoPath):
        count_shortest_paths(graph, (0, 0), (7, 7))


def test_native_pair_features_use_query_deleted_topology() -> None:
    source = ROOT / "third_party/leaderboard/anonymous20221001__SIEG_OGB/preprocess.py"
    if not source.exists():
        pytest.skip("native source bundle is on seeklab")
    edge = torch.tensor([[0, 2, 1, 2, 0, 3, 1, 3], [2, 0, 2, 1, 3, 0, 3, 1]])
    data = Data(x=torch.zeros(4, 1), node_id=torch.arange(4), z=torch.tensor([1, 1, 2, 2]), edge_index=edge)
    actual = load_preprocessor(source)(data, None, use_len_spd=True, use_num_spd=True, use_cnb_jac=True, use_cnb_aa=True, use_cnb_ra=True)
    assert actual.pair_len_shortest_path[0, 0, 1] == 2
    assert actual.pair_num_shortest_path[0, 0, 1] == 2
    assert actual.pair_undir_jac[0, 0, 1] == 1
    assert np.isclose(actual.pair_undir_aa[0, 0, 1], 2 / np.log(2))
    assert actual.pair_undir_ra[0, 0, 1] == 1
    assert actual.pair_len_shortest_path[0].diagonal().sum() == 0
