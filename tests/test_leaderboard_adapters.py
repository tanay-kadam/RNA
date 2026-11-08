"""Verify author adapters keep declared dimensions and undirected score gradients."""
from pathlib import Path

import pytest
import numpy as np
import torch
import yaml

from src.models.leaderboard_variants import AuthorKGE, make_adapter, resolve_adapter

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())


def test_adapter_inheritance_preserves_dimension_and_source() -> None:
    child = resolve_adapter("PairRE (200dim)", CONFIG["adapters"])
    assert child["hidden_dim"] == 200
    assert child["constructor"]["double_relation_embedding"]
    assert child["source"].endswith("wikikg/model.py")
    assert "hidden_dim" not in CONFIG["adapters"]["PairRE"]


@pytest.mark.parametrize("name", [name for name in CONFIG["adapters"] if resolve_adapter(name, CONFIG["adapters"])["kind"] == "author_kge"])
def test_author_kge_dimension_symmetry_and_gradients(name: str) -> None:
    spec = resolve_adapter(name, CONFIG["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("author source bundle is on seeklab")
    dim = spec.get("hidden_dim", 64)
    model = AuthorKGE(ROOT, spec, 11, 3, dim, 8.)
    assert model.model.hidden_dim == dim
    pairs = torch.tensor([[1, 2], [3, 5], [7, 8]])
    score = model.score(None, pairs, 0)
    assert score.shape == (3,)
    assert torch.isfinite(score).all()
    assert torch.allclose(score, model.score(None, pairs.flip(1), 0))
    score.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())


@pytest.mark.parametrize("name", [name for name in CONFIG["adapters"] if resolve_adapter(name, CONFIG["adapters"])["kind"] in {"author_pyg", "author_dgl", "author_mplp", "author_pair_mlp", "author_deepergcn", "author_nodepiece", "author_nodepiece_plus", "author_mad", "author_gnnhe", "author_distance_sage", "author_dea", "author_augmented_lrga", "author_surel"}])
def test_author_graph_models_forward_backward_and_symmetry(name: str) -> None:
    spec = resolve_adapter(name, CONFIG["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("author source bundle is on seeklab")
    torch.set_num_threads(4)
    n = 40
    x = torch.randn(n, 20)
    edge = torch.stack([torch.arange(n - 1), torch.arange(1, n)])
    edge = torch.cat([edge, edge.flip(0)], dim=1)
    nt = torch.zeros(n, dtype=torch.long)
    spec = dict(spec)
    spec["task_relation"] = 2
    spec["known_pairs"] = np.array([[1, 4], [3, 9], [7, 8]])
    model = make_adapter(ROOT, spec, n, x.shape[1], CONFIG["training"], x, edge, nt)
    model.eval()
    z = model.encode(x, edge, torch.zeros(edge.shape[1], dtype=torch.long), nt, None)
    queries = torch.tensor([[1, 4], [3, 9], [7, 8]])
    score = model.score(z, queries, 0)
    assert torch.isfinite(score).all()
    assert torch.allclose(score, model.score(z, queries.flip(1), 0), atol=1e-6)
    score.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())


@pytest.mark.parametrize("name", [name for name in CONFIG["adapters"] if resolve_adapter(name, CONFIG["adapters"])["kind"] == "author_kbc"])
def test_native_kbc_scores_auxiliary_objective_and_gradients(name: str) -> None:
    spec = resolve_adapter(name, CONFIG["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("author source bundle is on seeklab")
    torch.set_num_threads(4)
    x = torch.randn(40, 20)
    edges = torch.tensor([[1, 2, 3], [2, 3, 4]])
    model = make_adapter(ROOT, spec, 40, 20, CONFIG["training"], x, edges, torch.zeros(40, dtype=torch.long))
    query = torch.tensor([[1, 2], [3, 7], [5, 6]])
    score = model.score(x, query, 0)
    assert torch.isfinite(score).all()
    assert torch.allclose(score, model.score(x, query.flip(1), 0))
    loss = torch.nn.functional.binary_cross_entropy_with_logits(score, torch.ones(3)) + model.auxiliary_loss(query, 0)
    assert torch.isfinite(loss)
    loss.backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())





