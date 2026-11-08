"""Load pinned GraphGPT modules and native Eulerian tokenization in isolation."""
from __future__ import annotations

import copy
import hashlib
import importlib
import json
from pathlib import Path
import random
import sys
from types import ModuleType, SimpleNamespace
from functools import lru_cache

import numpy as np
import scipy.sparse as sp
import torch
from torch import nn

from src.models.author_linkpred import load_module


def package(name: str, path: Path) -> ModuleType:
    """Assign a private package namespace without invoking unrelated dataset loaders."""
    if name not in sys.modules:
        module = ModuleType(name)
        module.__path__ = [str(path)]
        sys.modules[name] = module
    return sys.modules[name]


def load_graphgpt_sources(root: Path, spec: dict) -> SimpleNamespace:
    """Import native model/tokenizer definitions with their pinned Transformers API."""
    dependencies = str(root / spec["dependencies"])
    if dependencies not in sys.path:
        sys.path.insert(0, dependencies)
    import transformers
    if transformers.__version__ != "4.38.2":
        raise RuntimeError("GraphGPT requires its isolated Transformers 4.38.2 environment")
    base = root / "third_party/leaderboard" / spec["repository"] / "src"
    prefix = "leaderboard_graphgpt_v040"
    package(prefix, base)
    utils = package(prefix + ".utils", base / "utils")
    package(prefix + ".data", base / "data")
    package(prefix + ".models", base / "models")
    package(prefix + ".models.graphgpt", base / "models/graphgpt")
    nx = importlib.import_module(prefix + ".utils.nx_utils")
    tokenizer_utils = importlib.import_module(prefix + ".utils.tokenizer_utils")
    utils.graph2path = nx.graph2path
    utils.prepare_inputs_for_task = tokenizer_utils.prepare_inputs_for_task
    utils.TASK_TYPES = tokenizer_utils.TASK_TYPES
    tokenizer = importlib.import_module(prefix + ".data.tokenizer")
    vocab = importlib.import_module(prefix + ".data.vocab_builder")
    configuration = importlib.import_module(prefix + ".models.graphgpt.configuration_graphgpt")
    load_module(prefix + ".models.graphgpt.utils_graphgpt", base / "models/graphgpt/utils_graphgpt.py",
        {"from src.utils.attn_mask_utils import": f"from {prefix}.utils.attn_mask_utils import"})
    model_path = base / "models/graphgpt/modeling_graphgpt.py"
    model = load_module(prefix + ".models.graphgpt.modeling_graphgpt", model_path,
        {"from src.utils.modules_utils import": f"from {prefix}.utils.modules_utils import",
         "from src.utils.loss_utils import": f"from {prefix}.utils.loss_utils import",
         "def _update_causal_mask(self, attention_mask, input_tensor, **kwargs):":
             "def _update_causal_mask(self, attention_mask, input_tensor, *args, **kwargs):"})
    return SimpleNamespace(tokenizer=tokenizer, vocabulary=vocab, configuration=configuration,
                           model=model, prefix=prefix)


class NativeGraphTokenizer:
    """Sample training structure and use the author's complete stacked GST tokenizer."""
    def __init__(self, root: Path, spec: dict, n: int, edges: np.ndarray, types: np.ndarray) -> None:
        from filelock import FileLock
        from torch_geometric.data import Data
        self.source = load_graphgpt_sources(root, spec)
        self.spec, self.n, self.types = spec, n, np.asarray(types)
        self.adjacency = sp.csr_matrix((np.ones(edges.shape[1]), (edges[0], edges[1])), shape=(n, n))
        self.adjacency.sort_indices()
        fingerprint = hashlib.sha256(edges.tobytes() + types.tobytes() + repr((spec["neighbors"], spec["token_seed"])).encode()).hexdigest()
        directory = root / spec["token_directory"] / fingerprint
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        conf = json.loads((root / "third_party/leaderboard" / spec["repository"] / spec["tokenization_config"]).read_text())
        conf.update(name_or_path=str(directory), dataset="rna_ppi", attr_world_identifier="rna_ppi", task_type="edge")
        conf["semantics"]["node"].update(discrete="x", dim=1, embed="x_embed", embed_dim=1, continuous=None)
        conf["semantics"]["edge"].update(discrete=None, dim=0, continuous=None)
        conf["semantics"]["attr_assignment"] = "first"
        conf["semantics"]["attr_mask_ratio"] = 0
        conf["semantics"]["graph"].update(discrete=None, continuous=None)
        with FileLock(str(directory / "vocabulary.lock")):
            self.source.vocabulary.build_vocab([Data(x=torch.as_tensor(types[:, None]))], conf)
        self.config = conf
        self.tokenizer = self.source.tokenizer.StackedGSTTokenizer(copy.deepcopy(conf), stack_method="short")
        pretrain = copy.deepcopy(conf)
        pretrain["task_type"] = "pretrain-mlm"
        self.pretrain_tokenizer = self.source.tokenizer.StackedGSTTokenizer(pretrain, stack_method="short")

    def set_native_rng(self, seed: int) -> random.Random:
        """Keep native Python sampling reproducible without perturbing model dropout RNG."""
        rng = random.Random(seed)
        for name, module in list(sys.modules.items()):
            if name.startswith(self.source.prefix) and hasattr(module, "random"):
                module.random = rng
        return rng

    def query_graph(self, pair: np.ndarray, seed: int) -> object:
        """Delete the query before neighbor sampling, including isolated cold endpoints."""
        from torch_geometric.data import Data
        a, b = sorted(int(v) for v in pair)
        rng = self.set_native_rng(seed)
        nodes = [a, b]
        for center, other in [(a, b), (b, a)]:
            neighbors = self.adjacency.indices[self.adjacency.indptr[center]:self.adjacency.indptr[center+1]]
            available = [int(v) for v in neighbors if v != other]
            chosen = rng.sample(available, min(len(available), self.spec["neighbors"]))
            nodes.extend(chosen)
        nodes = np.asarray([a, b] + sorted(set(nodes) - {a, b}), dtype=np.int64)
        graph = self.adjacency[nodes][:, nodes].tolil()
        graph[0, 1] = graph[1, 0] = 0
        graph = graph.tocsr()
        graph.eliminate_zeros()
        row, col = graph.nonzero()
        # IDs are an index channel for gathering real RNA/ESM features later;
        # they never enter the transformer as numerical scientific features.
        return Data(x=torch.as_tensor(self.types[nodes, None]), x_embed=torch.as_tensor((nodes + 1)[:, None], dtype=torch.float32),
            edge_index=torch.as_tensor(np.stack([row, col])), num_nodes=len(nodes), root_n_id=torch.tensor([0, 1]),
            idx=0, y=torch.tensor(0), original_node_ids=torch.as_tensor(nodes))

    def tokenize(self, pair: np.ndarray, *, pretrain: bool = False, offset: int = 0) -> dict:
        """Return native stacked tokens and compact raw-feature gather indexes."""
        pair = np.sort(np.asarray(pair, dtype=np.int64))
        seed = int.from_bytes(hashlib.sha256(pair.tobytes() + str((self.spec["token_seed"], offset)).encode()).digest()[:8], "little")
        graph = self.query_graph(pair, seed)
        tokenizer = self.pretrain_tokenizer if pretrain else self.tokenizer
        for _ in range(100):
            encoded = tokenizer(graph)
            if not pretrain or np.any(np.asarray(encoded["labels"]) != -100):
                break
        else:
            raise RuntimeError("native SMTP masking generated no supervised tokens")
        ids = np.asarray(encoded["input_ids"], dtype=np.int64)
        gather = np.asarray(encoded["embed"], dtype=np.int64).reshape(-1)
        if len(ids) > self.spec["sequence_length"]:
            raise RuntimeError("native Eulerian sequence exceeds the declared position budget")
        assert len(ids) == len(gather)
        assert np.all((gather >= 0) & (gather <= self.n))
        return {"input_ids": ids, "embedding_indexes": gather,
                "labels": np.asarray(encoded["labels"], dtype=np.int64),
                "position_ids": np.asarray(encoded["position_ids"], dtype=np.int64)}


class AuthorGraphGPT(nn.Module):
    """Native stacked GraphGPT with training-only SMTP and a native binary head."""
    def __init__(self, root: Path, spec: dict, n: int, width: int, edges: torch.Tensor,
                 types: torch.Tensor) -> None:
        super().__init__()
        self.spec = spec
        self.tokenizer = NativeGraphTokenizer(root, spec, n, edges.cpu().numpy(), types.cpu().numpy())
        probe = self.tokenizer.tokenize(np.array([0, 1]))
        self.stacked_features = int(probe["input_ids"].shape[1])
        source = self.tokenizer.source
        self.configuration = source.configuration.GraphGPTConfig(vocab_size=self.tokenizer.tokenizer.vocab_size,
            hidden_size=spec["hidden_dim"], intermediate_size=spec["intermediate_size"],
            num_hidden_layers=spec["layers"], num_attention_heads=spec["heads"],
            max_position_embeddings=spec["sequence_length"], causal_attention=False, hidden_act="gelu",
            stacked_feat=self.stacked_features, stack_method="short", stacked_feat_agg_method="gated", embed_dim=width,
            next_n_token=self.stacked_features, num_labels=2, problem_type="single_label_classification", use_ntp=False,
            use_cache=False, attention_dropout=0., pooling_method="last")
        self.model = source.model.GraphGPTDoubleHeadsModel(self.configuration)
        self.model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        self.dtype = torch.bfloat16 if spec.get("bfloat16") else torch.float32
        self.model.to(dtype=self.dtype)
        self.cached_tokenize = lru_cache(maxsize=spec["token_cache_size"])(self._tokenize)

    def _tokenize(self, a: int, b: int) -> dict:
        return self.tokenizer.tokenize(np.array([a, b]))

    def batch(self, features: torch.Tensor, encoded: list[dict], pretrain: bool = False) -> dict:
        """Right-pad native token sequences; gather real sequence vectors by index."""
        length = max(len(value["input_ids"]) for value in encoded)
        device = features.device
        ids = torch.zeros((len(encoded), length, self.stacked_features), dtype=torch.long, device=device)
        mask = torch.zeros((len(encoded), length), dtype=torch.long, device=device)
        positions = torch.zeros_like(mask)
        raw = torch.zeros((len(encoded), length, features.shape[1]), dtype=self.dtype, device=device)
        labels = torch.full_like(ids, -100)
        for i, value in enumerate(encoded):
            if value["input_ids"].shape[1] != self.stacked_features:
                raise ValueError("native token width differs from the configured model width")
            size = len(value["input_ids"])
            ids[i, :size] = torch.as_tensor(value["input_ids"], device=device)
            mask[i, :size] = 1
            positions[i, :size] = torch.as_tensor(value["position_ids"], device=device)
            gather = torch.as_tensor(value["embedding_indexes"], device=device)
            raw[i, :size] = features[(gather-1).clamp_min(0)].to(self.dtype) * (gather > 0)[:, None]
            if pretrain:
                labels[i, :size] = torch.as_tensor(value["labels"], device=device)
        result = dict(input_ids=ids, attention_mask=mask, position_ids=positions, inputs_raw_embeds=raw)
        if pretrain:
            result["labels"] = labels
        return result

    def encode(self, x: torch.Tensor, *args: object) -> torch.Tensor:
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        chunks = []
        pairs = pairs.detach().cpu().sort(dim=1).values.numpy()
        size = self.spec["micro_batch_size"]
        for start in range(0, len(pairs), size):
            tokens = [self.cached_tokenize(int(a), int(b)) for a, b in pairs[start:start+size]]
            logits = self.model(**self.batch(z, tokens)).task_logits.float()
            chunks.append(logits[:, 1] - logits[:, 0])
        return torch.cat(chunks)

    def pretrain(self, x: torch.Tensor, pairs: np.ndarray, out: Path, smoke: bool) -> dict:
        """Optimize native SMTP only on immutable training edges, before fine tuning."""
        import copy
        from scripts.run_meeting_benchmark import digest, write_json
        from src.utils import get_logger
        log = get_logger(__name__)
        config = copy.deepcopy(self.configuration)
        config.causal_attention = False
        causal = self.tokenizer.source.model.GraphGPTCausal(config).to(device=x.device, dtype=self.dtype)
        for name in ["model", "stacked_feat_agg", "embed_proj", "embed_layernorm", "raw_embed_dropout"]:
            if hasattr(self.model, name):
                setattr(causal, name, getattr(self.model, name))
        causal.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        causal.train()
        optimizer = torch.optim.Adam(causal.parameters(), lr=self.spec["pretrain_lr"])
        rng = np.random.default_rng(self.spec["token_seed"])
        records = []
        steps = min(2, self.spec["pretrain_steps"]) if smoke else self.spec["pretrain_steps"]
        for step in range(steps):
            indexes = rng.integers(len(pairs), size=self.spec["micro_batch_size"])
            tokens = [self.tokenizer.tokenize(pair, pretrain=True, offset=step+1) for pair in pairs[indexes]]
            optimizer.zero_grad()
            output = causal(**self.batch(x, tokens, pretrain=True))
            if not torch.isfinite(output.loss):
                raise RuntimeError("nonfinite native SMTP loss")
            output.loss.backward()
            torch.nn.utils.clip_grad_norm_(causal.parameters(), 1.)
            optimizer.step()
            records.append({"step":step+1,"loss":float(output.loss.detach())})
            if step == 0 or (step+1) % 100 == 0:
                log.info("SMTP step %d/%d loss %.5f", step+1, steps, records[-1]["loss"])
        torch.save(causal.state_dict(), out / "smtp_checkpoint.pt")
        write_json(out / "smtp_history.json", {"steps":records})
        del optimizer, causal
        if x.is_cuda:
            torch.cuda.empty_cache()
        return {"steps":steps, "checkpoint":str(out / "smtp_checkpoint.pt"),
            "checkpoint_sha256":digest(out / "smtp_checkpoint.pt"), "history_sha256":digest(out / "smtp_history.json"),
            "training_positive_pairs_sha256":hashlib.sha256(pairs.tobytes()).hexdigest(),
            "scope":"Project-budget native SMTP on training-only RNA/PPI subgraphs; original multi-billion-token OGB pretraining is not reproduced."}
