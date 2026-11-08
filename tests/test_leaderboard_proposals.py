"""Native EPS guesses preserve training-only candidate structure and augmentation."""
from pathlib import Path

import numpy as np
import pytest
import torch
import yaml

from scripts.cache_leaderboard_proposals import two_hop_candidates
from src.models.leaderboard_variants import AuthorEPS, resolve_adapter
from scripts.run_leaderboard_eps import native_heuristic

ROOT = Path(__file__).resolve().parents[1]


def test_two_hop_proposals_exclude_observed_edges_self_pairs_and_cold_nodes() -> None:
    edge = np.array([[0, 1, 1, 2, 2, 3], [1, 0, 2, 1, 3, 2]])
    candidates = two_hop_candidates(6, edge)
    assert candidates.tolist() == [[0, 2], [1, 3]]
    assert not np.isin(candidates, [4, 5]).any()
    assert (candidates[:, 0] < candidates[:, 1]).all()


def test_eps_native_graph_construction_scores_and_gradients(tmp_path: Path) -> None:
    cfg = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())
    spec = resolve_adapter("GraphSAGE+Edge Proposal Set", cfg["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("native author sources are on seeklab")
    file = tmp_path / "proposals.npz"
    np.savez(file, pairs=np.array([[0, 2], [1, 3]]))
    spec.update(proposal_file=str(file), proposal_count=2)
    model = AuthorEPS(ROOT, spec, 6, 8, 16)
    x = torch.randn(6, 8)
    edge = torch.tensor([[0, 1, 1, 2, 2, 3], [1, 0, 2, 1, 3, 2]])
    model.eval()
    z = model.encode(x, edge, torch.zeros(6, dtype=torch.long), torch.zeros(6, dtype=torch.long), None)
    edges = set(map(tuple, model.augmented_edges.T.tolist()))
    assert edges == set(map(tuple, edge.T.tolist())) | {(0, 2), (2, 0), (1, 3), (3, 1)}
    query = torch.tensor([[0, 3], [4, 5]])
    actual = model.score(z, query, 0)
    assert torch.isfinite(actual).all()
    assert torch.allclose(actual, model.score(z, query.flip(1), 0))
    actual.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())


@pytest.mark.parametrize("source,name", [("train_and_eval.py", "resource_allocation"), ("adamic_utils.py", "AA")])
def test_eps_native_heuristics_match_definition_with_isolated_nodes(source: str, name: str) -> None:
    import scipy.sparse as sp
    file = ROOT / "third_party/leaderboard/CUAI__Edge-Proposal-Sets" / source
    if not file.exists():
        pytest.skip("native author sources are on seeklab")
    function = native_heuristic(file, name)
    edge = np.array([[0, 1, 1, 2, 2, 3], [1, 0, 2, 1, 3, 2]])
    graph = sp.csr_matrix((np.ones(edge.shape[1]), (edge[0], edge[1])), shape=(6, 6))
    query = torch.tensor([[0, 2], [1, 3], [4, 5]])
    with np.errstate(divide="ignore", invalid="ignore"):
        result = function(graph, query.T) if name == "AA" else function(graph, query)
    actual = result[0].numpy() if isinstance(result, tuple) else result.numpy()
    expected = .5 if name == "resource_allocation" else 1 / np.log(2)
    assert np.allclose(actual, [expected, expected, 0.])
