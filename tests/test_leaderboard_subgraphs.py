"""Native enclosing subgraphs must never retain a queried training edge."""
from pathlib import Path

import numpy as np
import pytest
import scipy.sparse as sp
import torch
import yaml

from scripts.cache_leaderboard_subgraphs import extract_one, write_cache_archive
from src.models.author_linkpred import load_module
from src.models.leaderboard_variants import AuthorSEAL
from src.models.leaderboard_variants import resolve_adapter
from scripts.cache_leaderboard_pair_features import load_preprocessor

ROOT = Path(__file__).resolve().parents[1]


def test_cache_compression_preserves_graph_arrays(tmp_path: Path) -> None:
    arrays = {"edge_index": np.array([[0, 2, 3], [2, 3, 0]], dtype=np.int32), "empty": np.empty((2, 0), dtype=np.int32)}
    for level in [1, 6]:
        file = tmp_path / f"level{level}.npz"
        write_cache_archive(file, arrays, level)
        with np.load(file) as saved:
            assert set(saved.files) == set(arrays)
            for name, expected in arrays.items():
                assert saved[name].dtype == expected.dtype
                assert np.array_equal(saved[name], expected)


def test_native_seal_query_removal_labels_and_undirected_identity() -> None:
    source = ROOT / "third_party/leaderboard/facebookresearch__SEAL_OGB/utils.py"
    if not source.exists():
        pytest.skip("author source bundle is on seeklab")
    author = load_module("test_native_seal_utils", source)
    row = np.array([0, 1, 0, 2, 1, 2, 2, 3])
    col = np.array([1, 0, 2, 0, 2, 1, 3, 2])
    adj = sp.csr_matrix((np.ones(len(row)), (row, col)), shape=(4, 4))
    options = {"num_hops": 1, "max_nodes_per_hop": None}
    nodes, edges, labels = extract_one(np.array([0, 1]), adj, author, options)
    assert nodes[:2].tolist() == [0, 1]
    assert labels[:2].tolist() == [1, 1]
    assert not np.any(((edges[0] == 0) & (edges[1] == 1)) | ((edges[0] == 1) & (edges[1] == 0)))
    reverse = extract_one(np.array([1, 0]), adj, author, options)
    assert all(np.array_equal(a, b) for a, b in zip((nodes, edges, labels), reverse))


@pytest.mark.parametrize("features", [True, False])
def test_native_seal_cached_forward_symmetry_and_gradients(tmp_path: Path, features: bool) -> None:
    source = ROOT / "third_party/leaderboard/facebookresearch__SEAL_OGB/utils.py"
    if not source.exists():
        pytest.skip("author source bundle is on seeklab")
    torch.set_num_threads(4)
    author = load_module("test_native_seal_utils", source)
    pairs = np.array([[0, 1], [0, 2], [1, 3], [2, 3]])
    row, col = np.array([0, 1, 0, 2, 1, 2, 2, 3]), np.array([1, 0, 2, 0, 2, 1, 3, 2])
    adj = sp.csr_matrix((np.ones(len(row)), (row, col)), shape=(4, 4))
    graphs = [extract_one(p, adj, author, {"num_hops": 1, "max_nodes_per_hop": None}) for p in pairs]
    cache = tmp_path / "cache.npz"
    np.savez(cache, pair_codes=pairs[:, 0] * 4 + pairs[:, 1], nodes=np.concatenate([g[0] for g in graphs]),
             edge_index=np.concatenate([g[1] for g in graphs], axis=1), labels=np.concatenate([g[2] for g in graphs]),
             node_offsets=np.concatenate([[0], np.cumsum([len(g[0]) for g in graphs])]),
             edge_offsets=np.concatenate([[0], np.cumsum([g[1].shape[1] for g in graphs])]))
    spec = {"source": "facebookresearch__SEAL_OGB/models.py", "use_features": features, "cache_file": str(cache), "training_pairs": pairs}
    model = AuthorSEAL(ROOT, spec, 4, 8, 16)
    model.eval()
    x = torch.randn(4, 8)
    query = torch.as_tensor(pairs)
    scores = model.score(x, query, 0)
    assert scores.shape == (4,) and torch.isfinite(scores).all()
    assert torch.allclose(scores, model.score(x, query.flip(1), 0))
    scores.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())


@pytest.mark.parametrize("name", ["NGNN + SEAL", "SIEG", "SIEG(SPG)", "SIEG w/o NF", "TopoLink", "CFG", "CFG [v1 swing]"])
def test_structural_author_models_keep_scores_and_gradients(tmp_path: Path, name: str) -> None:
    from torch_geometric.data import Data
    cfg = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())
    spec = resolve_adapter(name, cfg["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("native author source bundle is on seeklab")
    torch.set_num_threads(4)
    author = load_module("test_native_seal_utils", ROOT / "third_party/leaderboard/facebookresearch__SEAL_OGB/utils.py")
    pairs = np.array([[0, 1], [0, 2], [1, 3], [2, 3]])
    row, col = np.array([0, 1, 0, 2, 1, 2, 2, 3]), np.array([1, 0, 2, 0, 2, 1, 3, 2])
    adj = sp.csr_matrix((np.ones(len(row)), (row, col)), shape=(4, 4))
    graphs = [extract_one(p, adj, author, {"num_hops": 1, "max_nodes_per_hop": None}) for p in pairs]
    cache = tmp_path / "cache.npz"
    np.savez(cache, pair_codes=pairs[:, 0] * 4 + pairs[:, 1], nodes=np.concatenate([g[0] for g in graphs]),
             edge_index=np.concatenate([g[1] for g in graphs], axis=1), labels=np.concatenate([g[2] for g in graphs]),
             node_offsets=np.concatenate([[0], np.cumsum([len(g[0]) for g in graphs])]),
             edge_offsets=np.concatenate([[0], np.cumsum([g[1].shape[1] for g in graphs])]))
    spec.update(cache_file=str(cache), training_pairs=pairs)
    if spec.get("architecture") == "sieg":
        preprocess = load_preprocessor(ROOT / "third_party/leaderboard/anonymous20221001__SIEG_OGB/preprocess.py")
        records = [preprocess(Data(x=torch.zeros(len(nodes), 8), node_id=torch.as_tensor(nodes.astype(np.int64)),
                                  edge_index=torch.as_tensor(edges.astype(np.int64)), z=torch.as_tensor(labels.astype(np.int64))),
                              None, use_len_spd=True, use_num_spd=True, use_cnb_jac=True, use_cnb_aa=True, use_cnb_ra=True)
                   for nodes, edges, labels in graphs]
        arrays = {"pair_codes": pairs[:, 0] * 4 + pairs[:, 1]}
        for key in ["len_shortest_path", "num_shortest_path", "undir_jac", "undir_aa", "undir_ra"]:
            arrays[key] = np.array([record["pair_" + key][0, 0, 1].item() for record in records])
        file = tmp_path / "pairs.npz"
        if "circle_feature" in spec:
            import scripts.cache_leaderboard_circles as circles
            import ast, itertools, networkx as nx
            source = ROOT / "third_party/leaderboard/jingsonglv__CFG/utils.py"
            tree = ast.parse(source.read_text())
            tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in {"swing_m", "bridge"}]
            context = dict(nx=nx, np=np, itertools=itertools)
            exec(compile(tree, str(source), "exec"), context)
            for key, function in [("undir_swing", "swing_m"), ("undir_bridge", "bridge")]:
                values = []
                for nodes, edges, labels in graphs:
                    graph = nx.Graph()
                    graph.add_nodes_from(range(len(nodes)))
                    graph.add_edges_from(edges.T.tolist())
                    values.append(context[function](graph, 0, 1))
                arrays[key] = np.asarray(values)
        np.savez(file, **arrays)
        spec["pair_cache_file"] = str(file)
    model = AuthorSEAL(ROOT, spec, 4, 8, 16)
    model.eval()
    x, query = torch.randn(4, 8), torch.as_tensor(pairs)
    scores = model.score(x, query, 0)
    assert scores.shape == (4,) and torch.isfinite(scores).all()
    assert torch.allclose(scores, model.score(x, query.flip(1), 0), atol=1e-6)
    scores.sum().backward()
    assert any(p.grad is not None and torch.isfinite(p.grad).all() and p.grad.abs().sum() > 0 for p in model.parameters())


def test_posplus_block_diffusion_matches_native_preprocessing_and_scores(tmp_path: Path) -> None:
    from src.models.leaderboard_variants import AuthorS3GRL
    from torch_geometric.data import Batch
    cfg = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())
    spec = resolve_adapter("S3GRL (PoS Plus)", cfg["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("native author source bundle is on seeklab")
    torch.set_num_threads(4)
    author = load_module("test_posplus_seal_utils", ROOT / "third_party/leaderboard/facebookresearch__SEAL_OGB/utils.py")
    pairs = np.array([[0, 1], [0, 2], [1, 3], [2, 3]])
    row, col = np.array([0, 1, 0, 2, 1, 2, 2, 3]), np.array([1, 0, 2, 0, 2, 1, 3, 2])
    adjacency = sp.csr_matrix((np.ones(len(row)), (row, col)), shape=(4, 4))
    graphs = [extract_one(p, adjacency, author, {"num_hops": 1, "max_nodes_per_hop": None}) for p in pairs]
    cache = tmp_path / "cache.npz"
    np.savez(cache, pair_codes=pairs[:, 0] * 4 + pairs[:, 1], nodes=np.concatenate([g[0] for g in graphs]),
             edge_index=np.concatenate([g[1] for g in graphs], axis=1), labels=np.concatenate([g[2] for g in graphs]),
             node_offsets=np.concatenate([[0], np.cumsum([len(g[0]) for g in graphs])]),
             edge_offsets=np.concatenate([[0], np.cumsum([g[1].shape[1] for g in graphs])]))
    spec["cache_file"] = str(cache)
    model = AuthorS3GRL(ROOT, spec, 4, 8, 16)
    model.eval()
    native = load_module("test_posplus_native_prep", ROOT / "third_party/leaderboard" / spec["preprocessing_source"],
        {"from utils import k_hop_subgraph, neighbors": "", "from utils import py_g_drnl_node_labeling": ""})
    def subgraph(src, dst, *args, node_features=None, **kwargs):
        nodes, edges, labels = extract_one(np.array([src, dst]), adjacency, author,
                                           {"num_hops": 1, "max_nodes_per_hop": None})
        local = sp.csr_matrix((np.ones(edges.shape[1]), (edges[0], edges[1])), shape=(len(nodes), len(nodes)))
        return nodes, local, None, node_features[nodes]
    native.k_hop_subgraph = subgraph
    native.neighbors = lambda nodes, matrix: set(matrix[list(nodes)].indices)
    x, query = torch.randn(4, 8), torch.as_tensor(pairs)
    records = native.OptimizedSignOperations.get_PoS_Plus_prepped_ds(query.T, 1, adjacency, 1, None, False, None,
        x, 1, {"sign_k": 2, "k_node_set_strategy": "union"}, None)
    batch = Batch.from_data_list(records)
    expected = model.model([batch.x, batch.x1, batch.x2], [batch.batch] * 3).reshape(-1)
    actual = model.score(x, query, 0)
    assert torch.allclose(actual, expected, atol=1e-6, rtol=1e-5)
    assert torch.allclose(actual, model.score(x, query.flip(1), 0), atol=1e-6)
    actual.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())
