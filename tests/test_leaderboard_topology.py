"""Audit native factorization, cold identities, and training-only anchor inputs."""
from pathlib import Path

import numpy as np
import pytest
import torch
import yaml

from src.models.leaderboard_variants import author_module, make_adapter, nodepiece_tokens, resolve_adapter, structural_node_features
from src.utils import set_seed

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())


def example(name: str) -> tuple[object, dict, torch.Tensor, torch.Tensor, torch.Tensor]:
    spec = resolve_adapter(name, CONFIG["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("native author source bundle is on seeklab")
    set_seed(31)
    torch.set_num_threads(4)
    x = torch.randn(20, 12)
    edge = torch.stack([torch.arange(17), torch.arange(1, 18)])
    edge = torch.cat([edge, edge.flip(0)], dim=1)
    types = torch.arange(20) % 5
    spec.update(task_relation=2, known_pairs=np.array([[0, 2], [3, 9], [12, 15]]))
    return make_adapter(ROOT, spec, 20, 12, CONFIG["training"], x, edge, types), spec, x, edge, types


def test_nodepiece_anchors_and_coarse_relations_exclude_heldout_ids() -> None:
    model, spec, x, edges, _ = example("NodePiece + AutoSF")
    tokens = nodepiece_tokens(ROOT, spec, len(x), edges.numpy())
    assert not set(tokens.anchor_ids) & {18, 19}
    assert set(model.model.unique_1hop_relations.flatten().tolist()) <= {2, 5, 6}
    for node in [18, 19]:
        assert set(tokens.vocab[node]["ancs"]) == {-99}
    assert {"model.hashes", "model.distances", "model.unique_1hop_relations"} <= set(model.state_dict())


@pytest.mark.parametrize("name", ["GCN (node embedding)", "GCN+HeuristicEncoding"])
def test_factored_gnnhe_matches_entire_native_forward(name: str) -> None:
    model, spec, x, edges, types = example(name)
    model.eval()
    z = model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    queries = torch.as_tensor(spec["known_pairs"])
    native_queries = queries
    if model.use_he:
        indexes = torch.searchsorted(model.pair_codes, queries[:, 0] * len(x) + queries[:, 1])
        native_queries = torch.cat([queries, model.heuristics[indexes]], dim=1)
    native = model.model(model.graph, native_queries).reshape(-1)
    adapted = model.score(z, queries, 2).sigmoid()
    assert torch.allclose(native, adapted, atol=1e-7, rtol=1e-6)


def test_distance_attributes_match_author_formula_and_cold_gradients() -> None:
    import networkx as nx
    model, spec, x, edges, types = example("GraphSAGE + Edge Attr")
    assert not np.isin(model.anchor_ids.numpy(), [18, 19]).any()
    graph = nx.Graph()
    graph.add_nodes_from(range(len(x)))
    graph.add_edges_from(edges.t().tolist())
    native = author_module(ROOT, spec["feature_source"])
    spd = torch.as_tensor(native.get_spd_matrix(graph, model.anchor_ids.numpy(), max_spd=5))
    direct = spd[edges].mean(0)[:, model.anchor_subsets].mean(2)
    minimum, maximum = direct.min(0, keepdim=True).values, direct.max(0, keepdim=True).values
    direct = (direct - minimum) / (maximum - minimum + 1e-6)
    assert torch.allclose(model.edge_attributes, direct, atol=2e-6, rtol=1e-5)
    model.train()
    z = model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    model.score(z, torch.tensor([[0, 2], [3, 9]]), 2).sum().backward()
    assert model.node_embedding.weight.grad[18:].abs().sum() == 0


def test_mad_random_supports_do_not_train_cold_identity_parameters() -> None:
    model, _, x, edges, types = example("MAD Learning")
    model.active_nodes = torch.arange(18)
    model.train()
    model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    model.score(x, torch.tensor([[0, 2], [3, 9]]), 2).sum().backward()
    assert model.model.pos.grad[:, 18:].abs().sum() == 0
    assert model.model.field.grad[:, 18:].abs().sum() == 0
    model.eval()
    model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    for head in range(model.spec["heads"]):
        pos = model.model.pos[head, :18]
        native = (pos[:, None] - pos[None, :]).norm(dim=-1).topk(9, largest=False).indices[:, 1:]
        assert torch.equal(model.model.nearest_cache[head, :18], native)


def test_dea_sparse_features_match_dense_native_formulas() -> None:
    import networkx as nx
    edges = np.array([[0, 1, 1, 2, 3, 4], [1, 0, 2, 1, 4, 3]])
    actual = structural_node_features(6, edges, 5, 3, 4, 0)
    graph = nx.Graph()
    graph.add_nodes_from(range(6))
    graph.add_edges_from(edges.T)
    close = nx.closeness_centrality(graph)
    assert np.allclose(actual[:, 3], [close[i] for i in range(6)])
    adjacency = nx.to_numpy_array(graph)
    transition = adjacency / np.maximum(adjacency.sum(1, keepdims=True), 1)
    powers = [np.eye(6)]
    for _ in range(4):
        powers.append(powers[-1] @ transition)
    native_landing = np.stack(powers, axis=2).mean(axis=0)
    assert np.allclose(actual[:, -5:], native_landing)
    histogram = np.zeros((6, 4))
    for anchor in range(5):
        for node, distance in nx.single_source_shortest_path_length(graph, anchor).items():
            histogram[node, min(distance, 3)] += .2
    assert np.allclose(actual[:, 4:8], histogram)


def test_factored_dea_matches_native_forward_and_cold_gradients() -> None:
    model, spec, x, edges, types = example("DEA + JKNet")
    model.eval()
    queries = torch.as_tensor(spec["known_pairs"])
    native = model.model(model.structural_features, edges, queries.T)
    z = model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    assert torch.allclose(model.score(z, queries, 2), native, atol=1e-7)
    native.sum().backward()
    assert model.model.emb.weight.grad[18:].abs().sum() == 0


def test_augmented_lrga_matches_released_column_and_embedding_policy() -> None:
    model, _, x, edges, types = example("LRGA+GCN(Node2Vec+Augment)")
    assert torch.equal(model.augmentation[:, 2], model.augmentation[:, 3])
    assert torch.equal(model.augmentation[:, 2], model.augmentation[:, 4])
    model.active_nodes = torch.arange(18)
    model.eval()
    z = model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    score = model.score(z, torch.tensor([[0, 2], [3, 9]]), 2)
    score.sum().backward()
    assert torch.isfinite(score).all()
    assert model.native_embedding.embedding.weight.grad[18:].abs().sum() == 0


@pytest.mark.parametrize("name", ["SUREL", "SUREL+"])
def test_native_walk_encodings_keep_cold_nodes_absorbing_and_reproducible(name: str) -> None:
    from src.models.leaderboard_variants import native_walk_tokens
    model, spec, x, edges, types = example(name)
    again = native_walk_tokens(ROOT, spec, len(x), edges.numpy())
    assert again["fingerprint"] == model.tokens["fingerprint"]
    if spec["plus"]:
        matrix = model.tokens["matrix"]
        for node in [18, 19]:
            row = matrix.getrow(node)
            assert row.indices.tolist() == [node]
            assert np.array_equal(model.tokens["encoding"][row.data[0]], np.ones(spec["steps"]))
    else:
        for node in [18, 19]:
            assert np.all(model.tokens["walks"][node] == node)
            assert model.tokens["keys"][node].tolist() == [node]
            assert np.array_equal(model.tokens["counts"][node], np.full((1, spec["steps"]), spec["walks"]))
    model.eval()
    query = torch.tensor([[0, 2], [0, 5], [18, 19], [1, 18]])
    actual = model.score(x, query, 2)
    assert torch.isfinite(actual).all()
    assert torch.allclose(actual, model.score(x, query.flip(1), 2), atol=1e-6)


def test_published_autoblm_blocks_match_native_scoring() -> None:
    model, spec, x, edges, types = example("AutoBLM-KGBench")
    model.eval()
    query = torch.tensor([[0, 2], [3, 9]])
    h, t = model.entities.weight[query[:, 0]], model.entities.weight[query[:, 1]]
    r = model.relations.weight[2].expand_as(h)
    hc, tc, rc = h.chunk(4, dim=-1), t.chunk(4, dim=-1), r.chunk(4, dim=-1)
    forward = (hc[0] * rc[0] * tc[0] + hc[1] * rc[1] * tc[1] + hc[2] * rc[2] * tc[3] + hc[3] * rc[3] * tc[2]).sum(-1)
    reverse = (tc[0] * rc[0] * hc[0] + tc[1] * rc[1] * hc[1] + tc[2] * rc[2] * hc[3] + tc[3] * rc[3] * hc[2]).sum(-1)
    z = model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    actual = model.score(z, query, 2)
    assert torch.allclose(actual, .5 * (forward + reverse), atol=1e-6, rtol=1e-5)
    actual.sum().backward()
    assert model.entities.weight.grad[18:].abs().sum() == 0


def test_stargraph_cold_ids_have_only_padding_anchors() -> None:
    model, _, x, edges, types = example("StarGraph + TripleRE")
    padding = model.model.anchor_embedding.num_embeddings - 1
    assert (model.model.hashes[18:] == padding).all()
    model.eval()
    query = torch.tensor([[0, 2], [18, 19], [1, 18]])
    actual = model.score(x, query, 2)
    assert torch.isfinite(actual).all()
    assert torch.allclose(actual, model.score(x, query.flip(1), 2), atol=1e-6)
    actual.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())


def test_astar_native_frontier_cold_nodes_and_gradients() -> None:
    model, _, x, edges, types = example("A*Net")
    model.eval()
    model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), types, None)
    query = torch.tensor([[0, 2], [0, 5], [18, 19], [1, 18]])
    actual = model.score(x, query, 2)
    expected = model.model(model.graph, query[:, :1], query[:, 1:], torch.full_like(query[:, :1], 2)).reshape(-1)
    assert torch.allclose(actual, expected, atol=1e-6, rtol=1e-5)
    assert torch.isfinite(actual).all()
    assert torch.allclose(actual, model.score(x, query.flip(1), 2), atol=1e-6)
    actual.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())
