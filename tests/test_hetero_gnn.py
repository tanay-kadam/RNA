"""Tests for the pure-PyTorch heterogeneous GNN encoders and decoders."""
from __future__ import annotations

import torch

from src.models.hetero_gnn import (
    HeteroLinkPredictor,
    KGDecoder,
    NoSequenceEmbedding,
    SequenceFeatureBlock,
    scatter_mean,
    scatter_softmax,
)


def _toy():
    Nr, Nd = 5, 3
    n = Nr + Nd
    x = {"rna": torch.randn(Nr, 640), "disease": torch.randn(Nd, 768)}
    tidx = {"rna": torch.arange(0, Nr), "disease": torch.arange(Nr, n)}
    node_type = torch.tensor([0] * Nr + [1] * Nd)
    ei = torch.tensor([[0, 1, 2, 0, 3], [1, 2, 3, 5, 6]])
    ei = torch.cat([ei, ei.flip(0)], dim=1)
    et = torch.tensor([1, 1, 0, 6, 6])
    et = torch.cat([et, et])
    return x, tidx, node_type, ei, et, n


def test_scatter_mean():
    src = torch.tensor([[1.0], [3.0], [5.0]])
    idx = torch.tensor([0, 0, 1])
    out = scatter_mean(src, idx, 2)
    assert torch.allclose(out, torch.tensor([[2.0], [5.0]]))


def test_scatter_softmax_normalizes_per_dst():
    scores = torch.tensor([[1.0], [1.0], [2.0]])
    idx = torch.tensor([0, 0, 1])
    a = scatter_softmax(scores, idx, 2)
    assert torch.allclose(a[:2].sum(), torch.tensor(1.0), atol=1e-5)
    assert torch.allclose(a[2].sum(), torch.tensor(1.0), atol=1e-5)


def test_all_models_forward_backward():
    x, tidx, ntype, ei, et, n = _toy()
    rel_emb = torch.randn(8, 768)
    for model in ["rgcn", "sage", "hgt"]:
        m = HeteroLinkPredictor(
            {"rna": 640, "disease": 768}, hidden_dim=16, num_layers=2,
            num_relations=8, num_node_types=2, model=model, decoder="distmult",
            rel_dim=768, heads=4,
        )
        z = m.encode(x, tidx, ei, et, ntype, n)
        assert z.shape == (n, 16)
        u = torch.tensor([0, 1]); v = torch.tensor([1, 5]); r = torch.tensor([1, 6])
        s = m.score(z, u, v, r, rel_emb)
        assert s.shape == (2,)
        s.sum().backward()  # gradients flow


def test_decoder_modes():
    zu = torch.randn(4, 16); zv = torch.randn(4, 16)
    rel = torch.tensor([0, 1, 2, 3]); rel_emb = torch.randn(8, 768)
    for mode in ["dot", "distmult", "bilinear", "mlp"]:
        dec = KGDecoder(16, 8, rel_dim=768, mode=mode)
        out = dec(zu, zv, rel, rel_emb)
        assert out.shape == (4,)


def test_num_layers_zero_is_feature_only():
    x, tidx, ntype, ei, et, n = _toy()
    m = HeteroLinkPredictor(
        {"rna": 640, "disease": 768}, hidden_dim=16, num_layers=0,
        num_relations=8, num_node_types=2, model="rgcn", decoder="dot",
    )
    z = m.encode(x, tidx, ei, et, ntype, n)
    assert z.shape == (n, 16)


def test_no_sequence_embedding_shares_vector_per_subtype():
    emb = NoSequenceEmbedding(num_types=3, dim=8)
    subtype_id = torch.tensor([0, 1, 0, 2])
    out = emb(subtype_id)
    assert out.shape == (4, 8)
    assert torch.equal(out[0], out[2])  # same subtype -> same learned vector
    assert not torch.equal(out[0], out[1])


def test_sequence_feature_block_output_width_and_passthrough():
    block = SequenceFeatureBlock(num_subtypes=4, seq_dim=6)
    seq_features = torch.randn(5, 6)
    has_sequence = torch.tensor([1.0, 0.0, 1.0, 0.0, 1.0])
    subtype_id = torch.tensor([0, 0, 1, 1, 2])

    out = block(seq_features, has_sequence, subtype_id)

    assert out.shape == (5, 6 + 1)
    has_seq_rows = has_sequence.bool()
    assert torch.equal(out[has_seq_rows, :-1], seq_features[has_seq_rows])
    assert torch.equal(out[:, -1], has_sequence)
    # no-sequence rows get the learned fallback for their subtype, not the
    # (zeroed) real feature row.
    fallback = block.no_seq_embedding(subtype_id)
    no_seq_rows = ~has_seq_rows
    assert torch.equal(out[no_seq_rows, :-1], fallback[no_seq_rows])


def test_sequence_feature_block_gradients_flow_to_no_seq_embedding():
    block = SequenceFeatureBlock(num_subtypes=3, seq_dim=4)
    seq_features = torch.zeros(3, 4)  # zero rows, as real no-sequence rows are
    has_sequence = torch.tensor([0.0, 0.0, 1.0])
    subtype_id = torch.tensor([0, 1, 2])

    out = block(seq_features, has_sequence, subtype_id)
    out.sum().backward()

    grad = block.no_seq_embedding.embedding.weight.grad
    assert grad is not None
    assert not torch.allclose(grad[0], torch.zeros_like(grad[0]))
    assert not torch.allclose(grad[1], torch.zeros_like(grad[1]))
    # subtype 2 was never used as a fallback (its node had a real sequence).
    assert torch.allclose(grad[2], torch.zeros_like(grad[2]))


def test_hetero_encoder_uses_sequence_feature_block_when_configured():
    Nr, Nd = 4, 2
    n = Nr + Nd
    seq_dim = 8
    x = {"rna": torch.randn(Nr, seq_dim), "disease": torch.randn(Nd, 768)}
    tidx = {"rna": torch.arange(0, Nr), "disease": torch.arange(Nr, n)}
    node_type = torch.tensor([0, 0, 0, 0, 1, 1])
    ei = torch.tensor([[0, 1, 2], [1, 2, 3]])
    ei = torch.cat([ei, ei.flip(0)], dim=1)
    et = torch.cat([torch.tensor([0, 0, 0])] * 2)
    rna_has_sequence = torch.tensor([1.0, 0.0, 1.0, 0.0])
    rna_subtype_id = torch.tensor([0, 1, 0, 2])

    m = HeteroLinkPredictor(
        {"rna": seq_dim + 1, "disease": 768}, hidden_dim=16, num_layers=1,
        num_relations=1, num_node_types=2, model="rgcn", decoder="dot",
        rna_num_subtypes=3,
    )
    z = m.encode(x, tidx, ei, et, node_type, n, rna_has_sequence, rna_subtype_id)
    assert z.shape == (n, 16)

    u = torch.tensor([0, 1]); v = torch.tensor([2, 3])
    s = m.score(z, u, v, torch.tensor([0, 0]))
    s.sum().backward()

    grad = m.encoder.seq_feature_block.no_seq_embedding.embedding.weight.grad
    assert grad is not None
    assert grad.abs().sum() > 0


def test_end_to_end_smoke_no_sequence_embedding_trains():
    """Fast synthetic forward+backward+optimizer-step smoke check.

    Verifies the whole has_sequence/subtype_id path is wired correctly end to
    end: loss changes after a few steps and the learned no-sequence embedding
    receives non-zero gradients.
    """
    torch.manual_seed(0)
    Nr = 6
    n = Nr
    seq_dim = 5
    x = {"rna": torch.randn(Nr, seq_dim)}
    tidx = {"rna": torch.arange(Nr)}
    node_type = torch.zeros(Nr, dtype=torch.long)
    ei = torch.tensor([[0, 1, 2, 3], [1, 2, 3, 4]])
    ei = torch.cat([ei, ei.flip(0)], dim=1)
    et = torch.zeros(ei.shape[1], dtype=torch.long)
    has_sequence = torch.tensor([1.0, 0.0, 1.0, 0.0, 1.0, 0.0])
    subtype_id = torch.tensor([0, 0, 1, 1, 1, 0])
    x["rna"][~has_sequence.bool()] = 0.0

    model = HeteroLinkPredictor(
        {"rna": seq_dim + 1}, hidden_dim=8, num_layers=1, num_relations=1,
        num_node_types=1, model="rgcn", decoder="dot", rna_num_subtypes=2,
    )
    opt = torch.optim.Adam(model.parameters(), lr=1e-2)
    u = torch.tensor([0, 1, 2]); v = torch.tensor([1, 2, 3]); r = torch.tensor([0, 0, 0])
    y = torch.tensor([1.0, 0.0, 1.0])
    loss_fn = torch.nn.BCEWithLogitsLoss()

    losses = []
    no_seq_grad_seen = False
    for _ in range(5):
        opt.zero_grad()
        z = model.encode(x, tidx, ei, et, node_type, n, has_sequence, subtype_id)
        logits = model.score(z, u, v, r)
        loss = loss_fn(logits, y)
        loss.backward()
        grad = model.encoder.seq_feature_block.no_seq_embedding.embedding.weight.grad
        if grad is not None and grad.abs().sum().item() > 0:
            no_seq_grad_seen = True
        opt.step()
        losses.append(loss.item())

    assert no_seq_grad_seen
    assert losses[0] != losses[-1]
