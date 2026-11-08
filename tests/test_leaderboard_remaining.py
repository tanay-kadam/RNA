"""Sampling and structural distance adapters retain gradients on cold-safe graphs."""
from pathlib import Path

import pytest
import torch
import yaml

from src.models.leaderboard_variants import make_adapter, resolve_adapter
from src.utils import set_seed

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ["NeighborSampling (SAGE aggr)", "ClusterGCN (GCN aggr)",
    "GraphSAINT (GCN aggr)", "AGDN w/GraphSAINT", "GraphSAGE+anchor distance", "CFLP (w/ JKNet)"])
def test_native_remaining_training_and_cold_inference(name: str) -> None:
    set_seed(0)
    cfg = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())
    spec = resolve_adapter(name, cfg["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("author code is on seeklab")
    spec.update(partitions=4, walk_starts=4, anchors=8)
    x = torch.randn(12, 8)
    edges = torch.tensor([[0,1,1,2,2,3,3,0,4,5,5,6], [1,0,2,1,3,2,0,3,5,4,6,5]])
    pairs = torch.tensor([[0,1],[0,2],[4,5],[4,6]])
    labels = torch.tensor([1.,0.,1.,0.])
    spec["training_pairs"] = pairs.numpy()
    model = make_adapter(ROOT, spec, 12, 8, {"hidden_dim":16}, x, edges, torch.zeros(12,dtype=torch.long))
    model.train()
    if hasattr(model, "training_loss"):
        loss = model.training_loss(x, edges, pairs, labels)
    else:
        loss = torch.nn.functional.binary_cross_entropy_with_logits(model.score(model.encode(x,edges,None,None,None),pairs,0), labels)
    assert torch.isfinite(loss)
    loss.backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())
    model.eval()
    with torch.no_grad():
        encoded = model.encode(x,edges,None,None,None)
        scores = model.score(encoded,torch.tensor([[10,11],[0,10]]),0)
    assert torch.isfinite(scores).all()
    if hasattr(model,"anchor_ids"):
        assert set(model.anchor_ids.tolist()) <= set(edges.reshape(-1).tolist())


@pytest.mark.parametrize("name", ["CFLP (w/ JKNet)", "AGDN w/GraphSAINT"])
def test_cold_node_features_cannot_change_native_training_loss(name: str) -> None:
    import copy
    import dgl
    set_seed(0)
    cfg = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())
    spec = resolve_adapter(name,cfg["adapters"])
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("native source is on seeklab")
    spec.update(walk_starts=128)
    edges = torch.tensor([[0,1,1,2,2,3,3,0,4,5,5,6],[1,0,2,1,3,2,0,3,5,4,6,5]])
    pairs = torch.tensor([[0,1],[0,2],[4,5],[4,6]])
    spec["training_pairs"] = pairs.numpy()
    x = torch.randn(12,8)
    model = make_adapter(ROOT,spec,12,8,{"hidden_dim":16},x,edges,torch.zeros(12,dtype=torch.long))
    second = copy.deepcopy(model)
    changed = x.clone()
    changed[7:] = changed[7:] * 1000 + 1000
    labels = torch.tensor([1.,0.,1.,0.])
    losses = []
    for candidate,features in [(model,x),(second,changed)]:
        set_seed(4)
        dgl.seed(4)
        dgl.random.seed(4)
        candidate.train()
        losses.append(candidate.training_loss(features,edges,pairs,labels).detach())
    assert torch.allclose(*losses,atol=1e-7,rtol=1e-7)
