"""GraphGPT uses native tokens while excluding queried edges and cold neighbors."""
from pathlib import Path

import numpy as np
import pytest
import torch
import yaml

from src.models.graphgpt_author import NativeGraphTokenizer

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def tokenizer() -> NativeGraphTokenizer:
    cfg = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())
    spec = cfg["graphgpt_sources"]
    if not (ROOT / "third_party/leaderboard" / spec["repository"]).exists():
        pytest.skip("native GraphGPT release is on seeklab")
    edge = np.array([[0, 1, 1, 2, 2, 3], [1, 0, 2, 1, 3, 2]])
    return NativeGraphTokenizer(ROOT, spec, 6, edge, np.array([0, 0, 0, 0, 1, 1]))


def test_native_eulerian_query_tokenization_is_reproducible_and_cold_safe(tokenizer: NativeGraphTokenizer) -> None:
    graph = tokenizer.query_graph(np.array([0, 1]), 2)
    assert not (((graph.edge_index[0] == 0) & (graph.edge_index[1] == 1)) | ((graph.edge_index[0] == 1) & (graph.edge_index[1] == 0))).any()
    first = tokenizer.tokenize(np.array([0, 1]))
    repeated = tokenizer.tokenize(np.array([1, 0]))
    assert all(np.array_equal(first[key], repeated[key]) for key in first)
    cold = tokenizer.query_graph(np.array([4, 5]), 2)
    assert cold.num_nodes == 2 and cold.edge_index.shape[1] == 0
    encoded = tokenizer.tokenize(np.array([4, 5]))
    assert set(encoded["embedding_indexes"]) <= {0, 5, 6}
    masked = tokenizer.tokenize(np.array([0, 2]), pretrain=True)
    assert np.any(masked["labels"] != -100)
    assert masked["input_ids"].shape == masked["labels"].shape


def test_native_graphgpt_supervised_and_smtp_gradients(tokenizer: NativeGraphTokenizer) -> None:
    source = tokenizer.source
    config = source.configuration.GraphGPTConfig(vocab_size=tokenizer.tokenizer.vocab_size,
        hidden_size=128, intermediate_size=512, num_hidden_layers=2, num_attention_heads=2,
        max_position_embeddings=1024, causal_attention=False, stacked_feat=3, stack_method="short",
        stacked_feat_agg_method="gated", embed_dim=8, next_n_token=3, num_labels=2,
        problem_type="single_label_classification", use_ntp=False, use_cache=False, attention_dropout=0.)
    model = source.model.GraphGPTDoubleHeadsModel(config)
    encoded = tokenizer.tokenize(np.array([0, 2]))
    ids = torch.as_tensor(encoded["input_ids"])[None]
    features = torch.randn(7, 8)
    features[0] = 0
    raw = features[torch.as_tensor(encoded["embedding_indexes"])][None]
    output = model(input_ids=ids, attention_mask=torch.ones(ids.shape[:2], dtype=torch.long),
        inputs_raw_embeds=raw, task_labels=torch.tensor([1]))
    assert torch.isfinite(output.task_loss)
    output.task_loss.backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())
    causal = source.model.GraphGPTCausal(config)
    masked = tokenizer.tokenize(np.array([0, 2]), pretrain=True)
    ids = torch.as_tensor(masked["input_ids"])[None]
    raw = features[torch.as_tensor(masked["embedding_indexes"])][None]
    output = causal(input_ids=ids, attention_mask=torch.ones(ids.shape[:2], dtype=torch.long),
        inputs_raw_embeds=raw, labels=torch.as_tensor(masked["labels"])[None])
    assert torch.isfinite(output.loss)
    output.loss.backward()


@pytest.mark.parametrize("name", ["GraphGPT(SMTP)", "GraphGPT(SMTP) [citation medium]", "GraphGPT(d1n30)"])
def test_adapter_pretraining_transfer_padding_and_checkpoint(tmp_path: Path, name: str) -> None:
    from src.models.graphgpt_author import AuthorGraphGPT
    from src.utils import set_seed
    set_seed(0)
    cfg = yaml.safe_load((ROOT / "configs/leaderboard_variants.yaml").read_text())
    spec = cfg["adapters"][name]
    if not (ROOT / "third_party/leaderboard" / spec["source"]).exists():
        pytest.skip("native source is on seeklab")
    spec = {**spec, "hidden_dim":128, "intermediate_size":512, "layers":2,"heads":2,
            "bfloat16":False,"micro_batch_size":2,"pretrain_steps":2}
    edge = torch.tensor([[0,1,1,2,2,3],[1,0,2,1,3,2]])
    model = AuthorGraphGPT(ROOT,spec,6,8,edge,torch.tensor([0,0,0,0,1,1]))
    expected_width = 3 if name == "GraphGPT(SMTP)" else 2
    assert model.stacked_features == model.configuration.next_n_token == expected_width
    x = torch.randn(6,8)
    before = model.model.model.embed_tokens.weight.detach().clone()
    report = model.pretrain(x, edge.T.numpy(), tmp_path, True)
    assert report["steps"] == 2 and Path(report["checkpoint"]).is_file()
    assert not torch.equal(before, model.model.model.embed_tokens.weight)
    model.eval()
    query = torch.tensor([[0,2],[4,5]])
    with torch.no_grad():
        batched = model.score(x,query,0)
        single = torch.cat([model.score(x,p[None],0) for p in query])
    assert torch.allclose(batched,single,atol=1e-5,rtol=1e-5)
