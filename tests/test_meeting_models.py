from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
import torch

from src.models.meeting_linkpred import MeetingPredictor, normalized_adjacency, structural_scores


@pytest.mark.parametrize("name", ["mlp", "matrix_factorization", "gcn", "sage", "rgcn", "hgt", "distmult", "complex", "rotate", "transe"])
def test_predictor_is_symmetric_and_has_finite_gradients(name: str) -> None:
    model = MeetingPredictor(name, 5, 8, 8, 2, 0., 3, 2)
    edges = np.array([[0, 1], [1, 2], [2, 3]])
    edge_index = torch.tensor(np.concatenate([edges.T, edges[:, ::-1].T], axis=1))
    relations = torch.tensor([0, 1, 2, 0, 1, 2])
    types = torch.tensor([0, 0, 0, 1, 1])
    z = model.encode(torch.ones(5, 8), edge_index, relations, types, normalized_adjacency(edges, 5, torch.device("cpu")))
    pairs = torch.tensor([[0, 2], [1, 4]])
    scores = model.score(z, pairs, 0)
    torch.testing.assert_close(scores, model.score(z, pairs.flip(1), 0))
    loss = torch.nn.functional.binary_cross_entropy_with_logits(scores, torch.tensor([1., 0.]))
    loss.backward()
    assert all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)


def test_exact_structural_scores_on_triangle_and_isolate() -> None:
    edges = np.array([[0, 1], [1, 2], [0, 2]])
    row = np.concatenate([edges[:, 0], edges[:, 1]])
    col = np.concatenate([edges[:, 1], edges[:, 0]])
    adj = sp.csr_matrix((np.ones(6), (row, col)), shape=(4, 4))
    result = structural_scores(adj, np.array([[0, 1], [0, 3]]))
    np.testing.assert_allclose(result["common_neighbor"], [1, 0])
    np.testing.assert_allclose(result["resource_allocation"], [.5, 0])
    np.testing.assert_allclose(result["adamic_adar"], [1 / np.log(2), 0])
    np.testing.assert_allclose(result["jaccard"], [1 / 3, 0])
