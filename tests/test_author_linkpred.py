from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import torch

from src.models.author_linkpred import AuthorNCN, AuthorSketch

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ["ncn", "buddy", "elph"])
def test_author_adapters_reverse_symmetry_and_gradients(name: str) -> None:
    repo = "NeuralCommonNeighbor" if name == "ncn" else "subgraph-sketching"
    root = ROOT
    if not (root / "third_party" / repo).exists():
        root = Path.cwd()
    if not (root / "third_party" / repo).exists():
        pytest.skip("pinned author repositories are optional remote dependencies")
    pytest.importorskip("torch_sparse")
    x = torch.randn(8, 6)
    edges = torch.tensor([[0, 1, 1, 2, 2, 3, 3, 4], [1, 0, 2, 1, 3, 2, 4, 3]])
    pairs = np.array([[0, 2], [1, 3], [0, 6], [2, 5]])
    if name == "ncn":
        model = AuthorNCN(root, 6, 8, 2, 0.)
    else:
        pytest.importorskip("datasketch")
        model = AuthorSketch(root, name, x, edges, pairs, 8, 0.,
            {"minhash_permutations": 16, "hll_p": 4, "precompute_batch_size": 16})
    model.eval()
    z = model.encode(x, edges, torch.zeros(edges.shape[1], dtype=torch.long), torch.zeros(8, dtype=torch.long), None)
    pt = torch.tensor(pairs)
    scores = model.score(z, pt, 0)
    torch.testing.assert_close(scores, model.score(z, pt.flip(1), 0))
    torch.nn.functional.binary_cross_entropy_with_logits(scores, torch.tensor([1., 1., 0., 0.])).backward()
    assert all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)
