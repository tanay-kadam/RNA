"""Pinned author architectures exposed to the fixed RNA/PPI evaluation protocol."""
from __future__ import annotations

import copy
import ast
from functools import lru_cache
import hashlib
import importlib
import os
import pickle
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np

import torch
from torch import nn

from src.models.author_linkpred import load_module


def resolve_adapter(name: str, adapters: dict) -> dict:
    """Resolve declared configuration inheritance without changing its parent."""
    result = copy.deepcopy(adapters[name])
    parent = result.pop("extends", None)
    if parent:
        base = resolve_adapter(parent, adapters)
        base.update(result)
        result = base
    return result


class AuthorKGE(nn.Module):
    """Use the unmodified author scorer, averaging undirected query orientations."""
    def __init__(self, root: Path, spec: dict, n: int, relations: int, hidden: int, gamma: float) -> None:
        super().__init__()
        path = root / "third_party/leaderboard" / spec["source"]
        module_name = "leaderboard_kge_" + hashlib.sha256(str(path).encode()).hexdigest()[:12]
        # Author dataset iterators are unused; importing their absolute name
        # would collide across independently published repositories.
        author = load_module(module_name, path, {"from dataloader import TestDataset": "TestDataset = None"})
        constructor = copy.deepcopy(spec.get("constructor", {}))
        if "args" in constructor:
            constructor["args"] = SimpleNamespace(**constructor["args"])
        self.model = author.KGEModel(model_name=spec["family"], nentity=n, nrelation=relations,
                                    hidden_dim=hidden, gamma=gamma, evaluator=None, **constructor)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Return trainable author embeddings without using evaluation structure."""
        return self.model.entity_embedding

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Retain native scores and symmetrize the explicitly undirected task."""
        rel = torch.full_like(pairs[:, 0], relation)
        forward = torch.stack([pairs[:, 0], rel, pairs[:, 1]], dim=1)
        backward = torch.stack([pairs[:, 1], rel, pairs[:, 0]], dim=1)
        return .5 * (self.model(forward).reshape(-1) + self.model(backward).reshape(-1))


class AutoBLMScorerBase(nn.Module):
    """Provide the released scorer's two configuration accesses without a dataset loader."""
    def __init__(self, config: dict, dataset: object, configuration_key: str | None = None) -> None:
        super().__init__()
        self.config = config

    def get_option(self, key: str) -> object:
        """Expose the pinned searched structure and block count."""
        return self.config[key]


class AuthorAutoBLM(nn.Module):
    """Native published searched bilinear structure with project pair supervision."""
    def __init__(self, root: Path, spec: dict, n: int) -> None:
        super().__init__()
        path = root / "third_party/leaderboard" / spec["source"]
        author = load_module("leaderboard_autoblm_" + hashlib.sha256(str(path).encode()).hexdigest()[:12], path,
            {"from kgbench import Config, Dataset": "Config = Dataset = object",
             "from kgbench.model.kge_model import RelationalScorer, KgeModel":
                 f"from {__name__} import AutoBLMScorerBase as RelationalScorer\nKgeModel = torch.nn.Module"})
        self.scorer = author.AutoBLMScorer({"A": spec["structure"], "K": spec["blocks"], "job.device": "cpu"}, None)
        self.entities, self.relations = nn.Embedding(n, spec["hidden_dim"]), nn.Embedding(3, spec["hidden_dim"])
        nn.init.normal_(self.entities.weight, std=.1)
        nn.init.normal_(self.relations.weight, std=.1)
        self.dropout = spec["dropout"]

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Use native lookup embeddings; topology enters the saved training pairs."""
        return self.entities.weight

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Keep the exact released block scorer and symmetrize project queries."""
        self.scorer.config["job.device"] = z.device
        drop = lambda value: torch.nn.functional.dropout(value, self.dropout, self.training)
        h, t = drop(z[pairs[:, 0]]), drop(z[pairs[:, 1]])
        r = drop(self.relations(torch.full_like(pairs[:, 0], relation)))
        return .5 * (self.scorer.score_emb(h, r, t, "spo") + self.scorer.score_emb(t, r, h, "spo")).reshape(-1)


class AuthorStarGraph(nn.Module):
    """Native two-hop anchor/path tokenizer, attention stack and TripleRE scorer."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int, edges: torch.Tensor) -> None:
        super().__init__()
        source = root / "third_party/leaderboard" / spec["source"]
        graph = edges.T.cpu().numpy()
        graph = graph[graph[:, 0] < graph[:, 1]]
        relation = np.full((len(graph), 1), spec["task_relation"])
        triples = np.column_stack([graph[:, 0], relation, graph[:, 1]])
        fingerprint = hashlib.sha256(triples.tobytes() + repr((spec["anchors"], spec["sample_anchors"])).encode()).hexdigest()
        directory = root / spec["token_directory"] / fingerprint
        directory.mkdir(parents=True, exist_ok=True)
        name = "leaderboard_star_" + fingerprint[:16]
        trans = load_module(name + "_transformer", source.parent / "transfile.py")
        author = load_module(name, source, {
            "from transfile import TransformerBlock": f"from {trans.__name__} import TransformerBlock",
            "'data/": "'" + str(directory) + "/",
            "if len(tmp_nbors & anchors) / len(tmp_nbors) > skip_ratio:": "if not tmp_nbors or len(tmp_nbors & anchors) / len(tmp_nbors) > skip_ratio:",
        })
        processor = SimpleNamespace(nentity=n, nrelation=3, name="project_" + fingerprint,
                                    get_original_train_triples=lambda: triples)
        args = SimpleNamespace(model="TripleRE", hidden_dim=hidden, gamma=6., triplere_u=.1,
            sample_anchors=spec["sample_anchors"], use_anchor_path=True, sample_center=False, sample_neighbors=0,
            anchor_size=min(spec["anchors"], len(np.unique(graph))), anchor_skip_ratio=.5,
            anchor_share_embedding=False, attn_layers_num=1, add_type_embedding=True,
            node_dim=0, mlp_ratio=4, head_dim=0, drop=.05, merge_strategy="mean_pooling")
        self.model = author.KGEModel(processor, args)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Native endpoint encoding happens inside scoring to limit training memory."""
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Average native forward and reverse TripleRE scores for undirected edges."""
        h, t = pairs[:, :1], pairs[:, 1:]
        r = torch.full_like(h, relation)
        return .5 * (self.model(h, r, t) + self.model(t, r, h)).reshape(-1)


class AuthorAStar(nn.Module):
    """Use the native learned A* frontier and relational message passing."""
    def __init__(self, root: Path, spec: dict, hidden: int) -> None:
        super().__init__()
        self.spec = spec
        headers = root / spec["python_headers"]
        os.environ["CPATH"] = str(headers / "python3.10") + ":" + str(headers) + ":" + os.environ.get("CPATH", "")
        os.environ["TORCH_EXTENSIONS_DIR"] = str(root / spec["extension_directory"])
        os.environ["MAX_JOBS"] = str(spec["compile_workers"])
        os.environ.setdefault("TORCH_CUDA_ARCH_LIST", spec["cuda_arch"])
        os.environ["PATH"] = str(root / spec["ninja_directory"]) + ":" + os.environ["PATH"]
        base = root / "third_party/leaderboard" / spec["source"].split("/")[0] / "reasoning"
        name = "leaderboard_astar_reasoning"
        if name not in sys.modules:
            package = ModuleType(name)
            package.__path__ = [str(base)]
            sys.modules[name] = package
        layer = importlib.import_module(name + ".layer")
        author = importlib.import_module(name + ".model")
        conv = layer.GeneralizedRelationalConv(hidden, hidden, 3, hidden,
            message_func="distmult", aggregate_func="sum", layer_norm=True, dependent=True)
        self.model = author.AStarNetwork(conv, spec["layers"], indicator_func="ppr", short_cut=True,
            node_ratio=spec["node_ratio"], test_node_ratio=spec["test_node_ratio"], break_tie=False, edge_dropout=.2)
        self.cached_edges, self.graph = None, None

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Create the native relation graph; the author adds inverse edges itself."""
        from torchdrug import data
        if self.cached_edges is not edge_index:
            keep = edge_index[0] < edge_index[1]
            relation = torch.full_like(edge_index[0, keep], self.spec["task_relation"])
            triples = torch.stack([edge_index[0, keep], edge_index[1, keep], relation], dim=1)
            self.graph = data.Graph(triples, num_node=len(x), num_relation=3)
            self.cached_edges = edge_index
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Use native query-edge removal during training and canonical orientation."""
        pairs = pairs.sort(dim=1).values
        heads, inverse, counts = torch.unique(pairs[:, 0], sorted=True, return_inverse=True, return_counts=True)
        width = int(counts.max())
        h = heads[:, None].expand(-1, width)
        t = heads[:, None].expand(-1, width).clone()
        positions = torch.empty_like(inverse)
        for i in range(len(heads)):
            mask = inverse == i
            count = int(counts[i])
            t[i, :count] = pairs[mask, 1]
            t[i, count:] = t[i, 0]
            positions[mask] = torch.arange(count, device=z.device)
        r = torch.full_like(h, relation)
        loss = torch.zeros((), device=z.device) if self.training else None
        scores = self.model(self.graph, h, t, r, all_loss=loss)
        return scores[inverse, positions]


def author_module(root: Path, relative: str) -> object:
    """Load author modules while renaming their conflicting sibling imports."""
    path = root / "third_party/leaderboard" / relative
    name = "leaderboard_native_" + hashlib.sha256(str(path).encode()).hexdigest()[:12]
    if relative == "liulizhi1996__TopoLink/src/models/model.py":
        sga = load_module(name + "_sga", path.parent / "sga.py")
        gps = load_module(name + "_gps", path.parent / "gps_conv.py",
                          {"from src.models.sga import": f"from {sga.__name__} import"})
        vit = load_module(name + "_vit", path.parent / "vit.py")
        pair = load_module(name + "_pair", path.parent / "pair_aggr.py",
                           {"x[:, 0, :].squeeze(), x[:, 1, :].squeeze()": "x[:, 0, :], x[:, 1, :]"})
        return load_module(name, path, {"from src.models.gps_conv import": f"from {gps.__name__} import",
            "from src.models.vit import": f"from {vit.__name__} import",
            "from src.models.pair_aggr import": f"from {pair.__name__} import"})
    if relative == "Graph-COM__SUREL/models/model.py":
        layer = load_module(name + "_layer", path.parent / "layer.py")
        return load_module(name, path, {"from models.layer import": f"from {layer.__name__} import"})
    if relative in {"anonymous20221001__SIEG_OGB/models.py", "jingsonglv__CFG/models.py"}:
        timer = load_module(name + "_timer", path.parent / "timer_guard.py")
        graphormer = load_module(name + "_graphormer", path.parent / "graphormer/model.py",
                                 {"from timer_guard import TimerGuard": f"from {timer.__name__} import TimerGuard"})
        ngnn = load_module(name + "_ngnn", path.parent / "ngnn_models.py")
        return load_module(name, path, {
            "from graphormer.model import Graphormer": f"from {graphormer.__name__} import Graphormer",
            "import ngnn_models": f"import {ngnn.__name__} as ngnn_models",
            "for key in data.keys:": "for key in data.keys():",
        })
    if relative == "lightaime__deep_gcns_torch/examples/ogb/ogbl_collab/model.py":
        base = root / "third_party/leaderboard/lightaime__deep_gcns_torch"
        package = name + "_dependencies"
        if package not in sys.modules:
            module = ModuleType(package)
            module.__path__ = [str(base)]
            sys.modules[package] = module
            for suffix, location in [("utils", "utils"), ("sparse", "gcn_lib/sparse")]:
                child = ModuleType(package + "." + suffix)
                child.__path__ = [str(base / location)]
                sys.modules[child.__name__] = child
            for suffix in ["data_util", "pyg_util"]:
                load_module(package + ".utils." + suffix, base / "utils" / (suffix + ".py"))
            load_module(package + ".sparse.torch_nn", base / "gcn_lib/sparse/torch_nn.py",
                        {"from utils.data_util import": f"from {package}.utils.data_util import"})
            for suffix in ["torch_edge", "torch_message"]:
                load_module(package + ".sparse." + suffix, base / "gcn_lib/sparse" / (suffix + ".py"))
            load_module(package + ".sparse.torch_vertex", base / "gcn_lib/sparse/torch_vertex.py",
                        {"from utils.pyg_util import": f"from {package}.utils.pyg_util import"})
        return load_module(name, path, {"import __init__": "", "from gcn_lib.sparse.": f"from {package}.sparse."})
    replacements = {"from logger import Logger": "Logger = None"}
    layers = path.parent / "layers.py"
    if layers.exists() and "from layers import" in path.read_text():
        layers_name = name + "_layers"
        load_module(layers_name, layers)
        replacements["from layers import"] = f"from {layers_name} import"
    if relative == "Chillee__ogb_ddi/ogbl_ddi/gnn.py":
        # The released JK implementation forgets to collect its layer outputs.
        replacements["        sftmax = F.softmax(self.weights)"] = "            out.append(x)\n        sftmax = F.softmax(self.weights, dim=0)"
    node_label = path.parent / "node_label.py"
    if node_label.exists() and "from node_label import" in path.read_text():
        label_name = name + "_node_label"
        load_module(label_name, node_label)
        replacements["from node_label import"] = f"from {label_name} import"
    sibling_utils = path.parent / "utils.py"
    if sibling_utils.exists() and "from utils import drop_edge" in path.read_text():
        utils_name = name + "_utils"
        load_module(utils_name, sibling_utils)
        replacements["from utils import drop_edge"] = f"from {utils_name} import drop_edge"
    attention = path.parent / "graph_global_attention_layer.py"
    if attention.exists():
        attention_name = name + "_attention"
        load_module(attention_name, attention, {
            "torch.ones((V_T.shape[1],1)).to(torch.device('cuda'))": "V_T.new_ones((V_T.shape[1], 1))",
            "torch.ones((V_T.shape[1],1)).to(torch.device(device))": "V_T.new_ones((V_T.shape[1], 1))"})
        replacements["from graph_global_attention_layer import"] = f"from {attention_name} import"
        replacements["from plnlp.graph_global_attention_layer import"] = f"from {attention_name} import"
    return load_module(name, path, replacements)


def author_definitions(root: Path, relative: str, replacements: dict[str, str] | None = None) -> object:
    """Load exact definitions without unguarded dataset downloads/training cells."""
    path = root / "third_party/leaderboard" / relative
    name = "leaderboard_definitions_" + hashlib.sha256(str(path).encode()).hexdigest()[:12]
    if name in sys.modules:
        return sys.modules[name]
    source = path.read_text()
    for before, after in (replacements or {}).items():
        source = source.replace(before, after)
    parsed = ast.parse(source, str(path))
    body = []
    for node in parsed.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef)):
            body.append(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            try:
                ast.literal_eval(node.value)
                body.append(node)
            except (ValueError, TypeError):
                pass
    parsed.body = body
    module = ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(parsed, str(path), "exec"), module.__dict__)
    return module


class AuthorMPLP(nn.Module):
    """Use native signature propagation with fixed evaluation randomness."""
    def __init__(self, root: Path, spec: dict, input_dim: int, hidden: int) -> None:
        super().__init__()
        self.spec = spec
        module = author_module(root, spec["source"])
        self.encoder = module.GCN(input_dim, hidden, hidden, 2, .2, .2)
        self.predictor = module.MPLP(hidden, hidden, 3, .2, .2, prop_type="combine",
                                     signature_dim=spec.get("signature_dim", 1024), use_degree="none")
        self.adjacency = None

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Rebuild structure for masked training; freeze author sketches at evaluation."""
        from torch_sparse import SparseTensor
        self.adjacency = SparseTensor.from_edge_index(edge_index, sparse_sizes=(len(x), len(x))).coalesce()
        self.predictor.nodelabel.cached_two_hop_adj = None
        z = self.encoder(x, self.adjacency)
        if not self.training:
            devices = [x.device.index or 0] if x.is_cuda else []
            with torch.random.fork_rng(devices=devices):
                torch.manual_seed(self.spec.get("evaluation_signature_seed", 20261024))
                self.predictor(z, self.adjacency, edge_index[:, :1], cache_mode="build")
        return z

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Evaluation uses one immutable cache across every candidate batch."""
        pairs = pairs.sort(dim=1).values
        return self.predictor(z, self.adjacency, pairs.t(), cache_mode=None if self.training else "use").reshape(-1)


class AuthorPairMLP(nn.Module):
    """Native MLP+CN&RA&AA features and two-class author MLP."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, edge_index: torch.Tensor) -> None:
        super().__init__()
        import scipy.sparse as sp
        feature_module = author_definitions(root, spec["feature_source"], {
            "src, dst = link_index[0, idx], link_index[1, idx]": "src, dst = link_index[0, idx].numpy(), link_index[1, idx].numpy()"})
        author = author_module(root, spec["source"])
        self.model = author.MLP(2 * input_dim + 3, class_num=2)
        self.n = n
        edges = edge_index.detach().cpu().numpy()
        adjacency = sp.csr_matrix((np.ones(edges.shape[1], dtype=np.float32), (edges[0], edges[1])), shape=(n, n))
        known = np.unique(np.sort(spec["known_pairs"], axis=1), axis=0)
        cn, ra, aa = feature_module.resource_allocation(adjacency, torch.as_tensor(known), batch_size=16384)
        self.register_buffer("pair_codes", torch.as_tensor(known[:, 0] * n + known[:, 1]))
        self.register_buffer("structural_features", torch.stack([cn, ra, aa], dim=1))
        assert torch.isfinite(self.structural_features).all()

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Native pair features use the fixed training graph and reference attributes."""
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Average native two-class log-odds over both orientations."""
        canonical = pairs.sort(dim=1).values
        codes = canonical[:, 0] * self.n + canonical[:, 1]
        index = torch.searchsorted(self.pair_codes, codes)
        if not torch.equal(self.pair_codes[index], codes):
            raise RuntimeError("pair missing from native structural feature cache")
        sf = self.structural_features[index]
        a, b = z[pairs[:, 0]], z[pairs[:, 1]]
        forward = self.model(torch.cat([a, b, sf], dim=1))
        reverse = self.model(torch.cat([b, a, sf], dim=1))
        return .5 * (forward[:, 1] - forward[:, 0] + reverse[:, 1] - reverse[:, 0])


class AuthorPyG(nn.Module):
    """Keep author encoders/predictors, converting their sigmoid to BCE logits."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, hidden: int) -> None:
        super().__init__()
        self.spec = spec
        module = author_module(root, spec["source"])
        self.node_embedding = nn.Embedding(n, hidden) if spec.get("node_embedding_only") else None
        size = hidden if self.node_embedding is not None else input_dim
        size *= spec.get("sign_hops", 0) + 1
        self.encoder = getattr(module, spec["encoder"])(size, hidden, hidden, spec.get("layers", 2), spec.get("dropout", .2), **spec.get("encoder_kwargs", {}))
        decoder = author_module(root, spec["decoder_source"]) if "decoder_source" in spec else module
        self.predictor = getattr(decoder, spec.get("decoder", "LinkPredictor"))(hidden, hidden, 1, spec.get("decoder_layers", 3), spec.get("dropout", .2), **spec.get("decoder_kwargs", {}))
        self.active_nodes = None
        self.cached_edges = None
        self.cached_adjacency = None

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Use only the declared stage's nodes for global-attention variants."""
        from torch_sparse import SparseTensor
        features = self.node_embedding.weight if self.node_embedding is not None else x
        if self.spec.get("sign_hops"):
            from torch_geometric.data import Data
            from torch_geometric.transforms import SIGN
            if self.cached_edges is not edge_index:
                data = SIGN(self.spec["sign_hops"])(Data(x=features, edge_index=edge_index.contiguous(), num_nodes=len(x)))
                self.sign_features = torch.cat([data.x] + [data[f"x{i}"] for i in range(1, self.spec["sign_hops"] + 1)], dim=1)
            features = self.sign_features
        active = self.active_nodes if self.spec.get("global_attention") else None
        edges = edge_index
        if active is not None:
            mapping = torch.full((len(x),), -1, dtype=torch.long, device=x.device)
            mapping[active] = torch.arange(len(active), device=x.device)
            edges = mapping[edge_index]
            edges = edges[:, (edges >= 0).all(dim=0)]
            features = features[active]
        if active is not None or self.cached_edges is not edge_index:
            adj = SparseTensor.from_edge_index(edges, sparse_sizes=(len(features), len(features))).coalesce()
            if self.spec.get("normalize_adjacency"):
                adj = adj.set_diag()
                degree = adj.sum(dim=1).clamp_min(1).pow(-.5)
                adj = degree[:, None] * adj * degree[None, :]
            self.cached_edges, self.cached_adjacency = edge_index, adj
            for module in self.encoder.modules():
                if hasattr(module, "_cached_adj_t"):
                    module._cached_adj_t = None
                if hasattr(module, "_cached_edge_index"):
                    module._cached_edge_index = None
        z = self.encoder(features, edges if self.spec.get("edge_format") == "tensor" else self.cached_adjacency)
        if active is not None:
            z = torch.zeros((len(x), z.shape[1]), device=z.device, dtype=z.dtype).index_copy(0, active, z)
        return z

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Symmetrize concatenation decoders while preserving native pair scoring."""
        a, b = z[pairs[:, 0]], z[pairs[:, 1]]
        p = .5 * (self.predictor(a.clone(), b.clone()).reshape(-1) + self.predictor(b.clone(), a.clone()).reshape(-1))
        return p if self.spec.get("outputs_logits") else torch.logit(p.clamp(1e-7, 1 - 1e-7))


class AuthorDGL(nn.Module):
    """Use the original NGNN or refined-GAE DGL layers and pair decoder."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, hidden: int) -> None:
        super().__init__()
        module = author_module(root, spec["source"])
        self.spec = spec
        self.node_embedding = nn.Embedding(n, hidden) if spec.get("node_embedding_only") else None
        size = hidden if self.node_embedding is not None else input_dim
        if spec["architecture"] == "ngnn":
            self.encoder = getattr(module, spec["encoder"])(size, hidden, hidden, spec.get("layers", 2), .2, spec.get("ngnn_type", "input"), "ogbl-ppa")
            self.predictor = module.LinkPredictor(hidden, hidden, 1, 3, .2)
        elif spec["architecture"] == "refined":
            self.encoder = module.GCN(size, hidden, prop_step=2, residual=.1, dropout=.2)
            self.predictor = module.Hadamard_MLPPredictor(hidden, .2, layer=5, res=True)
        elif spec["architecture"] == "agdn":
            options = {"dropout": .2, "input_drop": .1, "attn_drop": .1, "edge_drop": 0., "diffusion_drop": .1,
                       **spec.get("agdn_kwargs", {})}
            self.encoder = module.AGDN(size, hidden, hidden, spec.get("layers", 2),
                                       spec.get("heads", 2), spec.get("diffusion_hops", 3),
                                       **options)
            self.predictor = module.LinkPredictor(hidden, hidden, 1, 3, .2)
        else:
            raise ValueError(spec["architecture"])
        self.cached_edges, self.cached_graph = None, None
        if self.node_embedding is not None and spec.get("node_embedding_init") == "xavier":
            nn.init.xavier_uniform_(self.node_embedding.weight)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Retain isolated evaluation nodes with self loops, never held-out pairs."""
        import dgl
        if self.cached_edges is not edge_index:
            self.cached_graph = dgl.add_self_loop(dgl.graph((edge_index[0], edge_index[1]), num_nodes=len(x), device=x.device))
            self.cached_edges = edge_index
        return self.encoder(self.cached_graph, self.node_embedding.weight if self.node_embedding is not None else x)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Refined-GAE returns logits; the original NGNN returns probabilities."""
        a, b = z[pairs[:, 0]], z[pairs[:, 1]]
        score = .5 * (self.predictor(a, b).reshape(-1) + self.predictor(b, a).reshape(-1))
        return torch.logit(score.clamp(1e-7, 1 - 1e-7)) if self.spec["architecture"] == "ngnn" else score


class AuthorEPS(AuthorPyG):
    """Native GraphSAGE ranking on an explicitly predicted augmented graph."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, hidden: int) -> None:
        from torch_sparse import SparseTensor
        super().__init__(root, spec, n, input_dim, hidden)
        self.n = n
        with np.load(spec["proposal_file"]) as saved:
            proposals = saved["pairs"][:spec["proposal_count"]]
        self.register_buffer("proposed_edges", torch.as_tensor(proposals.T.copy()))
        self.base_edges, self.augmented_edges = None, None
        source = root / "third_party/leaderboard" / spec["augmentation_source"]
        tree = ast.parse(source.read_text())
        tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "add_edges"]
        context = {"torch": torch, "SparseTensor": SparseTensor}
        exec(compile(tree, str(source), "exec"), context)
        self.native_add_edges = context["add_edges"]

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Add only saved filter guesses as structure, retaining original training labels."""
        if self.base_edges is not edge_index:
            augmented = self.native_add_edges("rna_ppi", edge_index.cpu(), torch.ones(edge_index.shape[1]),
                                               self.proposed_edges.cpu(), self.n).to(x.device)
            row, col, _ = augmented.coo()
            self.augmented_edges = torch.stack([row, col])
            self.base_edges = edge_index
        return super().encode(x, self.augmented_edges, edge_types, node_types, adjacency)


class AuthorDeeperGCN(nn.Module):
    """Native residual GENConv stack with a declared feature-width projection."""
    def __init__(self, root: Path, spec: dict, input_dim: int, hidden: int) -> None:
        super().__init__()
        module = author_module(root, spec["source"])
        args = SimpleNamespace(num_layers=spec["layers"], hidden_channels=hidden, dropout=.2,
                               block="res+", conv="gen", gcn_aggr="softmax", t=1., learn_t=True,
                               p=1., learn_p=False, y=0., learn_y=False, msg_norm=True,
                               learn_msg_scale=True, norm="layer", mlp_layers=2, scale_msg=False,
                               num_tasks=1, lp_num_layers=3, lp_norm="none")
        self.projection = nn.Linear(input_dim, hidden)
        self.encoder, self.predictor = module.DeeperGCN(args), module.LinkPredictor(args)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Retain native residual, message-normalization and checkpoint behavior."""
        return self.encoder(self.projection(x), edge_index)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Convert the native Hadamard decoder probability to a BCE logit."""
        p = self.predictor(z[pairs[:, 0]], z[pairs[:, 1]]).reshape(-1)
        return torch.logit(p.clamp(1e-7, 1 - 1e-7))


def structural_node_features(n: int, edges: np.ndarray, anchors: int, max_distance: int,
                             walk_steps: int, seed: int) -> np.ndarray:
    """Compute DEA statistics with sparse walks and exact disconnected closeness."""
    import igraph as ig
    import networkx as nx
    import scipy.sparse as sp
    graph = nx.Graph()
    graph.add_nodes_from(range(n))
    graph.add_edges_from(edges.T.tolist())
    native = ig.Graph(n=n, edges=edges.T.tolist(), directed=False)
    native.simplify()
    degree = np.asarray(native.degree(), dtype=np.float64)
    pagerank = nx.pagerank(graph)
    clustering = nx.clustering(graph)
    closeness = np.nan_to_num(np.asarray(native.closeness(normalized=True)), nan=0.)
    components = native.connected_components()
    component_sizes = np.asarray(components.sizes())[components.membership]
    closeness *= np.maximum(component_sizes - 1, 0) / max(n - 1, 1)
    warm = np.flatnonzero(degree)
    chosen = np.random.default_rng(seed).choice(warm, min(anchors, len(warm)), replace=False)
    histogram = np.zeros((n, max_distance + 1), dtype=np.float64)
    for node in chosen:
        for other, distance in nx.single_source_shortest_path_length(graph, int(node)).items():
            histogram[other, min(distance, max_distance)] += 1 / len(chosen)
    adjacency = sp.csr_matrix((np.ones(edges.shape[1]), (edges[0], edges[1])), shape=(n, n))
    adjacency.data.fill(1.)
    transition = sp.diags(1 / np.maximum(degree, 1)) @ adjacency
    mean = np.full(n, 1 / n)
    landing = [mean]
    for _ in range(walk_steps):
        mean = np.asarray(mean @ transition).reshape(-1)
        landing.append(mean)
    statistics = np.column_stack([degree, [pagerank[i] for i in range(n)],
                                  [clustering[i] for i in range(n)], closeness])
    return np.column_stack([statistics, histogram, np.stack(landing, axis=1)]).astype(np.float32)


def split_native_dea(module: object) -> None:
    """Factor native forward at its endpoint gather, preserving all layer code."""
    import inspect
    import textwrap
    tree = ast.parse(textwrap.dedent(inspect.getsource(module.DEA_GNN_JK.forward)))
    function = tree.body[0]
    boundary = next(i for i, statement in enumerate(function.body)
                    if isinstance(statement, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "gnn_embed" for t in statement.targets))
    encoder, decoder = copy.deepcopy(function), copy.deepcopy(function)
    encoder.name = "encode_graph"
    encoder.body = encoder.body[:boundary] + [ast.Return(value=ast.Name(id="out", ctx=ast.Load()))]
    decoder.name = "score_encoded"
    decoder.args.args = [ast.arg(arg="self"), ast.arg(arg="out"), ast.arg(arg="edge_label_index")]
    decoder.body = decoder.body[boundary:]
    compiled = ast.fix_missing_locations(ast.Module(body=[encoder, decoder], type_ignores=[]))
    exec(compile(compiled, inspect.getfile(module.DEA_GNN_JK), "exec"), module.__dict__)
    module.DEA_GNN_JK.encode_graph, module.DEA_GNN_JK.score_encoded = module.encode_graph, module.score_encoded


class AuthorDEA(nn.Module):
    """Native DEA TAGConv/JK stack and its structural node encodings."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int, edges: torch.Tensor) -> None:
        super().__init__()
        module = author_module(root, spec["source"])
        split_native_dea(module)
        features = structural_node_features(n, edges.cpu().numpy(), spec["anchors"], spec["max_distance"],
                                             spec["walk_steps"], spec["feature_seed"])
        warm = np.unique(edges.cpu().numpy())
        minimum, maximum = features[warm].min(axis=0), features[warm].max(axis=0)
        features = (features - minimum) / (maximum - minimum + 1e-6)
        self.register_buffer("structural_features", torch.as_tensor(features))
        self.model = module.DEA_GNN_JK(n, hidden, hidden + features.shape[1], hidden, hidden,
            spec["layers"], hidden, hidden, dropout=spec["dropout"], gnn_batchnorm=True, mlp_batchnorm=True,
            K=spec["tag_hops"], jk_mode="max")

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Encode the training graph with the author's original forward prefix."""
        return self.model.encode_graph(self.structural_features, edge_index, None)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Apply the author's symmetric Hadamard MLP and batch normalization."""
        return self.model.score_encoded(z, pairs.T).reshape(-1)


class AuthorAugmentedLRGA(AuthorPyG):
    """Preserve the released Node2Vec parameterization and five augmentation columns."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int, edges: torch.Tensor) -> None:
        import networkx as nx
        super().__init__(root, spec, n, hidden, hidden)
        author = author_module(root, spec["source"])
        self.native_embedding = author.Node2Vec(edges, hidden - 5, walk_length=20, context_size=10,
                                                walks_per_node=10, num_nodes=n)
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        graph.add_edges_from(edges.T.cpu().tolist())
        pagerank, clustering = nx.pagerank(graph), nx.clustering(graph)
        features = [[1., pagerank[i], clustering[i], clustering[i], clustering[i]] for i in range(n)]
        self.register_buffer("augmentation", torch.tensor(features, dtype=torch.float32))

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Native release trains these embeddings with link loss, without walk loss."""
        features = torch.cat([self.native_embedding.embedding.weight, self.augmentation], dim=1)
        return super().encode(features, edge_index, edge_types, node_types, adjacency)


def nodepiece_tokens(root: Path, spec: dict, n: int, edges: np.ndarray) -> SimpleNamespace:
    """Mine native BFS tokens from training structure, including isolated nodes."""
    from igraph import Graph
    source = root / "third_party/leaderboard" / spec["tokenizer_source"]
    paths = spec.get("tokenizer_paths", spec["sample_paths"])
    options = (n, spec["anchors"], paths, hashlib.sha256(source.read_bytes()).hexdigest())
    fingerprint = hashlib.sha256(edges.tobytes() + repr(options).encode()).hexdigest()
    directory = root / "results/runs/leaderboard_variants_20261024/nodepiece_tokens"
    directory.mkdir(parents=True, exist_ok=True)
    file = directory / (fingerprint + ".pkl")
    if file.exists():
        return SimpleNamespace(**pickle.loads(file.read_bytes()))
    module = load_module("leaderboard_tokenizer_" + hashlib.sha256(str(source).encode()).hexdigest()[:12], source,
                         {"from pykeen.triples import TriplesFactory": "TriplesFactory = object",
                          "from torch_geometric.data.cluster import ClusterData": "from torch_geometric.loader import ClusterData"})
    tokenizer = module.NodePiece_OGB.__new__(module.NodePiece_OGB)
    tokenizer.triples_factory = SimpleNamespace(num_entities=n)
    tokenizer.rand_limit = 0
    tokenizer.sp_limit = paths
    tokenizer.num_paths = paths
    tokenizer.tkn_mode, tokenizer.dir = "bfs", "all"
    tokenizer.batch_size, tokenizer.NOTHING_TOKEN = 128, -99
    graph = Graph(n=n, edges=edges.T.tolist(), directed=False)
    degree = np.asarray(graph.degree())
    active = np.flatnonzero(degree > 0)
    anchors = active[np.argsort(-degree[active], kind="stable")[:spec["anchors"]]].tolist()
    vocab = tokenizer.create_all_paths(graph, anchors)
    tokens = anchors + [-1, -10, -100, -2, -99]
    result = {"vocab": vocab, "token2id": {token: i for i, token in enumerate(tokens)}, "PADDING_TOKEN": -100,
              "max_seq_len": max(d for value in vocab.values() for d in value["dists"]),
              "anchor_ids": anchors, "graph_sha256": hashlib.sha256(edges.tobytes()).hexdigest(),
              "tokenizer_source_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    temporary = file.with_suffix(".inprogress")
    temporary.write_bytes(pickle.dumps(result))
    temporary.replace(file)
    return SimpleNamespace(**result)


class AuthorNodePiece(nn.Module):
    """Native NodePiece encoder and scoring family with training-only BFS tokens."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int, x: torch.Tensor,
                 edges: torch.Tensor, node_types: torch.Tensor) -> None:
        super().__init__()
        source = root / "third_party/leaderboard" / spec["source"]
        module = load_module("leaderboard_nodepiece_" + hashlib.sha256(str(source).encode()).hexdigest()[:12], source,
                             {"from ogb_wikikg2.dataloader import TestDataset": "TestDataset = None",
                              "random.sample(e2r[i],": "random.sample(sorted(e2r[i]),"})
        tokens = nodepiece_tokens(root, spec, n, edges.detach().cpu().numpy())
        relation = torch.full((edges.shape[1],), spec["task_relation"], dtype=torch.long, device=edges.device)
        # The original runners reserve three coarse relations, their inverses,
        # and a padding relation; their encoders zero the final table row.
        relation = relation.clone()
        relation[edges.shape[1] // 2:] += 3
        triples = {"head": edges[0].cpu().numpy(), "tail": edges[1].cpu().numpy(), "relation": relation.cpu().numpy()}
        self.model = module.KGEModel(model_name=spec["family"], nentity=n, nrelation=7, hidden_dim=hidden,
                                    gamma=spec.get("gamma", 6.), evaluator=None, tokenizer=tokens, pooler="cat",
                                    use_rels=False, rel_policy="cat", sample_paths=spec["sample_paths"],
                                    trf_layers=1, trf_heads=4, trf_hidden=hidden, drop=.05, use_distances=True,
                                    max_seq_len=tokens.max_seq_len + 3, sample_rels=spec.get("sample_rels", 12),
                                    triples=triples, ablate_anchors=False, device=x.device, **spec.get("constructor", {}))
        # Native hash tensors are plain attributes; persist them for exact replay.
        for key in ["hashes", "distances", "unique_1hop_relations"]:
            if hasattr(self.model, key) and key not in self.model._buffers:
                value = getattr(self.model, key)
                delattr(self.model, key)
                self.model.register_buffer(key, value)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Encode queried entities with the native anchor/relation pooling path."""
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Average the two native directed scores for the undirected task."""
        rel = torch.full_like(pairs[:, 0], relation)
        forward = torch.stack([pairs[:, 0], rel, pairs[:, 1]], dim=1)
        reverse = torch.stack([pairs[:, 1], rel, pairs[:, 0]], dim=1)
        return .5 * (self.model(forward).reshape(-1) + self.model(reverse).reshape(-1))


def digpiece_files(root: Path, spec: dict, n: int, edges: np.ndarray, relations: np.ndarray) -> tuple[Path, Path]:
    """Execute the released DigPiece selection cells on project training triples."""
    tokens = nodepiece_tokens(root, spec, n, edges)
    fingerprint = hashlib.sha256(edges.tobytes() + repr((spec["anchors"], spec["tokenizer_paths"])).encode()).hexdigest()
    directory = root / "results/runs/leaderboard_variants_20261024/digpiece_tokens" / fingerprint
    directory.mkdir(parents=True, exist_ok=True)
    anchor, neighbor = directory / "anchors.pkl", directory / "neighbors.pkl"
    if anchor.exists() and neighbor.exists():
        return anchor, neighbor
    raw = directory / "raw_anchors.pkl"
    raw.write_bytes(pickle.dumps((tokens.anchor_ids + [-1, -10, -100, -2], [], copy.deepcopy(tokens.vocab))))
    train = {"head": edges[0], "tail": edges[1], "relation": relations}
    for filename, start, output in [("create_for_digpiece_anchors.py", "nbors", anchor),
                                    ("create_for_digpiece_neighbors.py", "heads", neighbor)]:
        source = root / "third_party/leaderboard/destwang__InterHT" / filename
        parsed = ast.parse(source.read_text(), str(source))
        body, started = [], False
        for node in parsed.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                if not isinstance(node, ast.ImportFrom) or node.module != "ogb.linkproppred":
                    body.append(node)
                continue
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == start for t in node.targets):
                started = True
            if not started:
                continue
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "anchor_file" for t in node.targets):
                continue
            body.append(node)
        parsed.body = body
        for node in ast.walk(parsed):
            if isinstance(node, ast.Constant) and node.value == "data/node_digpiece_neighbors.pkl":
                node.value = str(neighbor)
        context = {"__name__": "leaderboard_digpiece_preparation", "train_triples": train, "train": train,
                   "num_nodes": n, "nentity": n, "dataset": SimpleNamespace(graph={"num_nodes": n}),
                   "anchor_file": str(raw), "neighbor_file": str(output)}
        exec(compile(parsed, str(source), "exec"), context)
    return anchor, neighbor


class AuthorNodePiecePlus(AuthorNodePiece):
    """Native InterHT+ DigPiece attention with rebuilt project graph artifacts."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int, x: torch.Tensor,
                 edges: torch.Tensor, node_types: torch.Tensor) -> None:
        nn.Module.__init__(self)
        relations = np.full(edges.shape[1], spec["task_relation"], dtype=np.int64)
        relations[edges.shape[1] // 2:] += 3
        arrays = edges.cpu().numpy()
        anchor, neighbor = digpiece_files(root, spec, n, arrays, relations)
        source = root / "third_party/leaderboard" / spec["source"]
        name = "leaderboard_digpiece_" + hashlib.sha256((str(source) + str(anchor)).encode()).hexdigest()[:12]
        attention = load_module(name + "_attention", source.parent / "transfile.py")
        module = load_module(name, source, {
            "from ogb_wikikg2.dataloader import TestDataset": "TestDataset = None",
            "from ogb_wikikg2.transfile import TransformerBlock": f"from {attention.__name__} import TransformerBlock",
            "anchor_file = 'data/node_digpiece_anchors.pkl'": f"anchor_file = {str(anchor)!r}",
            "neighbor_file = 'data/node_digpiece_neighbors.pkl'": f"neighbor_file = {str(neighbor)!r}",
            "num_nbs = 956596": f"num_nbs = {n}",
        })
        triples = {"head": arrays[0], "tail": arrays[1], "relation": relations}
        self.model = module.KGEModel("InterHT", n, 7, hidden, spec.get("gamma", 6.), None, .05, triples)


class AuthorMAD(nn.Module):
    """Native MAD fields and memory with cold-safe support sampling."""
    def __init__(self, root: Path, spec: dict, n: int, x: torch.Tensor, edges: torch.Tensor) -> None:
        super().__init__()
        source = root / "third_party/leaderboard" / spec["source"]
        text = source.read_text()
        start = text.index("        if self.n_nearest and not self.training:")
        end = text.index("        srcdiff =", start)
        replacements = {
            "from logger import Logger": "Logger = None",
            text[start:end]: "        if self.n_nearest and not self.training:\n            mid0 = self.nearest_cache[:, src]\n            mid1 = self.nearest_cache[:, dst]\n",
            "torch.randint(\n            0, self.n_nodes, (self.n_heads, n, self.n_samples))":
                "self.sampling_nodes[torch.randint(0, len(self.sampling_nodes), (self.n_heads, n, self.n_samples), device=self.pos.device)]",
            "torch.arange(self.n_heads)": "torch.arange(self.n_heads, device=self.pos.device)",
        }
        module = author_definitions(root, spec["source"], replacements)
        module.hasGPU = x.is_cuda
        self.spec, self.active_nodes = spec, None
        self.model = module.MADGraph(n, spec["node_dim"], edges[0].cpu(), edges[1].cpu(), n_heads=spec["heads"],
                                     n_samples=spec["samples"], n_sentinels=8, memory=2, softmin=True,
                                     n_nearest=spec["nearest"])
        nn.init.xavier_uniform_(self.model.pos)
        nn.init.xavier_uniform_(self.model.field)
        self.model.uncertainty.data.fill_(1.)
        structure = self.model.edge
        delattr(self.model, "edge")
        self.model.register_buffer("edge", structure, persistent=False)
        self.model.register_buffer("sampling_nodes", torch.arange(n, device=x.device), persistent=False)
        self.model.register_buffer("nearest_cache", None, persistent=False)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Cache exact native nearest supports once per evaluation checkpoint."""
        active = self.active_nodes if self.active_nodes is not None else torch.arange(len(x), device=x.device)
        self.model.sampling_nodes = active
        if not self.training:
            with torch.no_grad():
                nearest = torch.zeros((self.spec["heads"], len(x), self.spec["nearest"]), dtype=torch.long, device=x.device)
                if len(active) <= self.spec["nearest"]:
                    raise RuntimeError("insufficient active nodes for native nearest-support evaluation")
                for head in range(self.spec["heads"]):
                    reference = self.model.pos[head, active]
                    for begin in range(0, len(active), 256):
                        ids = active[begin:begin + 256]
                        distances = torch.cdist(self.model.pos[head, ids], reference, compute_mode="donot_use_mm_for_euclid_dist")
                        local = distances.topk(1 + self.spec["nearest"], largest=False).indices[:, 1:]
                        nearest[head, ids] = active[local]
                self.model.nearest_cache = nearest
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Canonical undirected queries and native deterministic nearest evaluation."""
        return self.model(pairs.sort(dim=1).values)


def split_native_predictor(module: object) -> None:
    """Factor the exact native graph pass from its query decoder for batching."""
    path = Path(module.__file__)
    tree = ast.parse(path.read_text())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Predictor")
    forward = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "forward")
    split = next(i for i, node in enumerate(forward.body) if isinstance(node, ast.Assign)
                 and isinstance(node.value, ast.BinOp) and isinstance(node.value.left, ast.Subscript)
                 and "edge_batch" in ast.unparse(node.value))
    encode = copy.deepcopy(forward)
    encode.name = "encode_graph"
    encode.args.args = encode.args.args[:2]
    encode.body = encode.body[1:split] + [ast.Return(value=ast.Name(id="x", ctx=ast.Load()))]
    score = copy.deepcopy(forward)
    score.name = "score_encoded"
    score.args.args[1].arg = "x"
    score.body = score.body[split:]
    compiled = ast.fix_missing_locations(ast.Module(body=[encode, score], type_ignores=[]))
    exec(compile(compiled, str(path), "exec"), module.__dict__)
    module.Predictor.encode_graph = module.encode_graph
    module.Predictor.score_encoded = module.score_encoded


class AuthorHeuristicEncoding(nn.Module):
    """Native GNNHE predictor and quantized training-graph heuristics."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, hidden: int,
                 edges: torch.Tensor) -> None:
        super().__init__()
        from torch_sparse import SparseTensor
        module = load_module("leaderboard_he_" + hashlib.sha256(spec["source"].encode()).hexdigest()[:12],
                             root / "third_party/leaderboard" / spec["source"], {"from horology import Timing": "Timing = None"})
        split_native_predictor(module)
        use_he = spec.get("heuristic_encoding", False)
        self.args = SimpleNamespace(dataset="project", num_nodes=n, device=edges.device, dropout=.2,
            use_node_emb=not use_he, use_feature=use_he, use_degree=False,
            use_dist=use_he, use_cn=use_he, use_ja=False, use_aa=use_he, use_ra=False,
            max_dist=3, max_cn=100, max_ja=10, max_aa=200, max_ra=20, max_degree=1000,
            dim_encoding=32, dim_node_emb=hidden, dim_in=input_dim if use_he else hidden, dim_hidden=hidden,
            n_layers=2, n_heads=2 if use_he else 1, bias=True, residual=True, reduce="add",
            mask_atten="Multiply", mask_combine="only_atten", mask_weight="same", dropout_mask=0.,
            atten_type="Multiply", atten_combine="only_atten", dim_atten=5 if use_he else 2,
            negative_slope=.2, n_layers_mlp=4 if use_he else 3, layer_norm_use=False, use_layer_norm=False)
        self.model, self.use_he = module.Predictor(self.args), use_he
        for key in ["mask_decay", "adj_decay"]:
            if hasattr(self.model, key):
                getattr(self.model, key).data.fill_(1.)
        self.adjacency = SparseTensor.from_edge_index(edges, sparse_sizes=(n, n)).coalesce().fill_value(1.)
        self.graph = None
        if use_he:
            import scipy.sparse as sp
            source = root / "third_party/leaderboard" / spec["heuristic_source"]
            tree = ast.parse(source.read_text())
            tree.body = [node for node in tree.body if isinstance(node, (ast.ClassDef, ast.FunctionDef))
                         and node.name in {"Distance_edges", "remove_self_connection"}]
            context = {"np": np, "ssp": sp, "torch": torch, "Dataset": torch.utils.data.Dataset}
            exec(compile(tree, str(source), "exec"), context)
            native = context["Distance_edges"].__new__(context["Distance_edges"])
            a = edges.cpu().numpy()
            native.adj = sp.csr_matrix((np.ones(a.shape[1], dtype=np.float32), (a[0], a[1])), shape=(n, n))
            native.adj.setdiag(0)
            native.adj.eliminate_zeros()
            native.adj_t = native.adj.transpose()
            native.neis_sum = np.asarray(native.adj.sum(axis=1)).reshape(-1)
            with np.errstate(divide="ignore", invalid="ignore"):
                log = np.nan_to_num(1 / np.log(native.neis_sum), nan=0, posinf=1.5, neginf=0)
                ra = np.nan_to_num(1 / native.neis_sum, nan=0, posinf=0, neginf=0)
            native.adj_log = native.adj.multiply(log).tocsr().transpose()
            native.adj_ra = native.adj.multiply(ra).tocsr().transpose()
            native.num_loop, native.args = 1, SimpleNamespace(max_dist=3, float=np.float32)
            pairs = np.unique(np.sort(spec["known_pairs"], axis=1), axis=0)
            native.posneg_splits, native.edges_dict = ["query"], {"query": pairs.T}
            native.perms = [[begin, min(begin + 100, n)] for begin in range(0, n, 100)]
            raw = np.concatenate([native[i]["query"] for i in range(len(native))], axis=1)
            features = np.stack([raw[2], np.clip(raw[3], 0, 100), np.clip(raw[5] * 10, 0, 200)], axis=1).astype(np.int64)
            self.register_buffer("pair_codes", torch.as_tensor(pairs @ np.array([n, 1])))
            self.register_buffer("heuristics", torch.as_tensor(features))
        self.n = n

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Run native graph layers once, rather than once per candidate batch."""
        from torch_sparse import SparseTensor
        self.args.device = x.device
        adj = SparseTensor.from_edge_index(edge_index, sparse_sizes=(len(x), len(x))).coalesce().fill_value(1.)
        self.graph = SimpleNamespace(x=x, mask=adj, adj_gnn=adj)
        return self.model.encode_graph(self.graph)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Use the unchanged native heuristic embeddings and native pair decoder."""
        pairs = pairs.sort(dim=1).values
        if self.use_he:
            codes = pairs[:, 0] * self.n + pairs[:, 1]
            indexes = torch.searchsorted(self.pair_codes, codes)
            if (indexes >= len(self.pair_codes)).any() or not torch.equal(self.pair_codes[indexes], codes):
                raise RuntimeError("query missing from native heuristic table")
            pairs = torch.cat([pairs, self.heuristics[indexes]], dim=1)
        return torch.logit(self.model.score_encoded(z, pairs).reshape(-1).clamp(1e-7, 1 - 1e-7))


class AuthorDistanceSAGE(nn.Module):
    """Native path-aware edge-message encoders with training-only anchor distances."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int, edges: torch.Tensor) -> None:
        super().__init__()
        import networkx as nx
        module = author_module(root, spec["source"])
        distance = author_module(root, spec["feature_source"])
        self.spec = spec
        self.node_embedding, self.edge_embedding = nn.Embedding(n, hidden), nn.Embedding(spec["samples"], hidden)
        nn.init.xavier_uniform_(self.node_embedding.weight)
        nn.init.xavier_uniform_(self.edge_embedding.weight)
        self.encoder = module.GraphSAGE(hidden, hidden, hidden, 2, .3)
        self.predictor = getattr(module, spec.get("decoder", "LinkPredictor"))(hidden, hidden, 1, 3, .3)
        array = edges.cpu().numpy()
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        graph.add_edges_from(array.T.tolist())
        active = np.unique(array)
        rng = np.random.default_rng(spec["preprocessing_seed"])
        anchors = rng.choice(active, min(len(active), spec["anchors"]), replace=False)
        subsets = np.stack([rng.choice(len(anchors), min(len(anchors), spec["anchor_subset"]), replace=False)
                            for _ in range(spec["samples"])])
        spd = distance.get_spd_matrix(graph, anchors, max_spd=spec["max_distance"])
        node_pools = spd[:, subsets].mean(axis=2)
        attributes = .5 * (node_pools[array[0]] + node_pools[array[1]])
        minimum, maximum = attributes.min(axis=0, keepdims=True), attributes.max(axis=0, keepdims=True)
        attributes = (attributes - minimum) / (maximum - minimum + 1e-6)
        self.register_buffer("edge_attributes", torch.as_tensor(attributes, dtype=torch.float32))
        self.register_buffer("training_edges", edges.cpu())
        self.register_buffer("anchor_ids", torch.as_tensor(anchors))
        self.register_buffer("anchor_subsets", torch.as_tensor(subsets))

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Use native edge-aware messages; every fitted statistic comes from train."""
        if not torch.equal(edge_index, self.training_edges):
            raise RuntimeError("distance edge attributes do not match the declared training graph")
        return self.encoder(self.node_embedding.weight, edge_index, self.edge_attributes, self.edge_embedding.weight)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Keep native Hadamard pair prediction and declared probability semantics."""
        value = self.predictor(z[pairs[:, 0]], z[pairs[:, 1]]).reshape(-1)
        return value if self.spec.get("outputs_logits") else torch.logit(value.clamp(1e-7, 1 - 1e-7))


class AuthorNativeKBC(nn.Module):
    """Use author KBC classes, including genuine relation-prediction objectives."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int) -> None:
        super().__init__()
        self.spec = spec
        if "package_module" in spec:
            package_root = root / "third_party/leaderboard" / spec["package_root"]
            sys.path.insert(0, str(package_root))
            module = importlib.import_module(spec["package_module"])
        else:
            module = author_module(root, spec["source"])
        self.model = getattr(module, spec["class"])((n, 3, n), rank=hidden, **spec.get("constructor", {}))
        self.regularizer = None
        if "regularizer" in spec:
            reg = author_module(root, spec["regularizer_source"])
            self.regularizer = getattr(reg, spec["regularizer"])(spec["regularizer_weight"])

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Scoring indexes native entity tables directly; input features are unused."""
        return x

    def triples(self, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Expose the task's declared coarse relation to the native implementation."""
        return torch.stack([pairs[:, 0], torch.full_like(pairs[:, 0], relation), pairs[:, 1]], dim=1)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Preserve native potentials and optionally log nonnegative densities."""
        forward = self.model.score(self.triples(pairs, relation)).reshape(-1)
        reverse = self.model.score(self.triples(pairs.flip(1), relation)).reshape(-1)
        if self.spec.get("score_transform") == "log_nonnegative":
            forward, reverse = forward.clamp_min(1e-12).log(), reverse.clamp_min(1e-12).log()
        return .5 * (forward + reverse)

    def auxiliary_loss(self, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Use positive training triples only; never derive objectives from test labels."""
        triples = self.triples(pairs, relation)
        result = self.model.score(triples).sum() * 0.
        weight = self.spec.get("relation_prediction_weight", 0.)
        if weight and len(pairs):
            logits, _ = self.model(triples, score_rhs=False, score_rel=True)
            reverse, _ = self.model(self.triples(pairs.flip(1), relation), score_rhs=False, score_rel=True)
            result = weight * .5 * (nn.functional.cross_entropy(logits, triples[:, 1]) + nn.functional.cross_entropy(reverse, triples[:, 1]))
        if self.regularizer is not None and len(pairs):
            if self.spec["regularizer"] == "DURA_UniBi_3":
                h = self.model.embeddings[0](triples[:, 0])
                r = self.model.embeddings[1](triples[:, 1])
                tail = self.model.embeddings[0](triples[:, 2])
                if self.model.rel_norm:
                    r = r / r.max(dim=-1, keepdim=True).values
                factors = (h, self.model.Rot_u(triples[:, 1]), self.model.Rot_v(triples[:, 1]), r, tail)
            else:
                factors = self.model.get_factor(triples)
            result = result + self.regularizer.penalty(triples, factors)[0]
        return result


@lru_cache(maxsize=2)
def load_subgraph_cache(path: str) -> dict:
    """Share immutable structure across sequential SEAL variants in a worker."""
    return dict(np.load(path))


def native_walk_tokens(root: Path, spec: dict, n: int, edges: np.ndarray) -> dict:
    """Cache single-threaded seeded native walk encodings for the training graph."""
    import scipy.sparse as sp
    import surel_gacc
    import subg_acc
    from filelock import FileLock
    from scripts.run_meeting_benchmark import digest
    native = subg_acc if spec["plus"] else surel_gacc
    fingerprint = hashlib.sha256(edges.tobytes() + repr((n, spec["plus"], spec["walks"], spec["steps"],
        spec["sampling_seed"], digest(Path(native.__file__)), "isolates_manifest_v2")).encode()).hexdigest()
    directory = root / spec["walk_cache_directory"]
    directory.mkdir(parents=True, exist_ok=True)
    file = directory / (fingerprint + ".pkl")
    with FileLock(str(file) + ".lock"):
        if file.exists():
            import json
            assert digest(file) == json.loads(file.with_suffix(".json").read_text())["sha256"]
            return pickle.loads(file.read_bytes())
        adjacency = sp.csr_matrix((np.ones(edges.shape[1]), (edges[0], edges[1])), shape=(n, n))
        adjacency.sort_indices()
        options = dict(num_walks=spec["walks"], num_steps=spec["steps"] - 1, nthread=1, seed=spec["sampling_seed"])
        if spec["plus"]:
            warm = np.flatnonzero(np.diff(adjacency.indptr)).astype(np.int32)
            size, remap, encoding = subg_acc.gset_sampler(adjacency.indptr, adjacency.indices, warm, **options)
            rows = np.repeat(warm, size)
            matrix = sp.csr_matrix((remap[1] + 1, (rows, remap[0])), shape=(n, n))
            encoding = np.vstack([np.zeros((1, spec["steps"])), encoding])
            # The released C sampler leaves isolated remap IDs uninitialized.
            # Its documented absorbing walk has the same count at every step.
            isolated = np.flatnonzero(np.diff(adjacency.indptr) == 0)
            if len(isolated):
                matrix += sp.csr_matrix((np.full(len(isolated), len(encoding)), (isolated, isolated)), shape=(n, n))
                encoding = np.vstack([encoding, np.full((1, spec["steps"]), spec["walks"])])
            matrix.sort_indices()
            result = {"matrix": matrix, "encoding": encoding.astype(np.float32) / spec["walks"]}
        else:
            walks, records = surel_gacc.run_walk(adjacency.indptr, adjacency.indices,
                np.arange(n, dtype=np.int32), replacement=True, **options)
            result = {"walks": walks, "keys": list(records[:, 0]), "counts": list(records[:, 1])}
        result.update(fingerprint=fingerprint, native_binary_sha256=digest(Path(native.__file__)))
        temporary = file.with_suffix(".partial")
        temporary.write_bytes(pickle.dumps(result, protocol=5))
        temporary.replace(file)
        from scripts.run_meeting_benchmark import write_json
        write_json(file.with_suffix(".json"), {"sha256": digest(file), "fingerprint": fingerprint,
            "native_binary_sha256": result["native_binary_sha256"], "sampling_seed": spec["sampling_seed"],
            "walks": spec["walks"], "steps": spec["steps"], "single_threaded": True,
            "training_edge_sha256": hashlib.sha256(edges.tobytes()).hexdigest()})
    return result


class AuthorSUREL(nn.Module):
    """Native random walks, relative landing encodings, joins and SUREL models."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, hidden: int, edges: torch.Tensor) -> None:
        super().__init__()
        self.spec = spec
        self.tokens = native_walk_tokens(root, spec, n, edges.cpu().numpy())
        author = author_module(root, spec["source"])
        if spec["plus"]:
            self.model = author.Net(2, spec["steps"], hidden, 1, x_dim=input_dim,
                                     use_feature=spec["use_features"], dropout=.5, aggrs="attn")
            self.gather = author_module(root, spec["gather_source"]).gather
            self.register_buffer("encoding", torch.as_tensor(self.tokens["encoding"]))
        else:
            self.model = author.Net(2, spec["steps"], hidden, 1, spec["walks"], use_feature=False, dropout=.5)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Walks use the immutable training graph; inference never samples test edges."""
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Canonical orientation makes the explicitly undirected query reproducible."""
        queries = np.sort(pairs.detach().cpu().numpy(), axis=1)
        if self.spec["plus"]:
            x, ptr = self.gather(queries.T, self.tokens["matrix"], z.device, ptr=True, encode=self.encoding)
            features = z[torch.as_tensor(queries.T, device=z.device)] if self.spec["use_features"] else None
            return self.model(x, ptr, feature=features).reshape(-1)
        import surel_gacc
        nodes = np.unique(queries)
        walks, keys, counts = self.tokens["walks"][nodes], [self.tokens["keys"][i] for i in nodes], [self.tokens["counts"][i] for i in nodes]
        joined, _ = surel_gacc.sjoin(walks, keys, queries, return_idx=True, nthread=1)
        joined = joined.reshape(2, -1, 2)
        encoding = np.vstack([np.zeros((1, self.spec["steps"])), np.concatenate(counts)]).astype(np.float32) / self.spec["walks"]
        tensor = torch.as_tensor(encoding[joined], device=z.device)
        return self.model(tensor).reshape(-1)


class AuthorS3GRL(nn.Module):
    """Native PoSPlus MLP with exact query-deleted diffusion on cached graphs."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, hidden: int) -> None:
        super().__init__()
        self.spec, self.n = spec, n
        self.cache = load_subgraph_cache(spec["cache_file"])
        author = author_module(root, spec["source"])
        self.model = author.S3GRLLight(hidden, spec["sign_hops"], SimpleNamespace(num_features=input_dim + 1),
            use_feature=True, dropout=spec["dropout"], k_heuristic=1, k_pool_strategy="mean", use_mlp=False)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Sequence features are gathered by the exact enclosing node lists."""
        return x

    def diffusion_batch(self, z: torch.Tensor, pairs: torch.Tensor) -> tuple[list[torch.Tensor], list[torch.Tensor]]:
        """Block diagonal propagation equals native per-graph powers times features."""
        from torch_geometric.nn.conv.gcn_conv import gcn_norm
        queries = np.sort(pairs.detach().cpu().numpy(), axis=1)
        codes = queries[:, 0] * self.n + queries[:, 1]
        indexes = np.searchsorted(self.cache["pair_codes"], codes)
        if np.any(indexes >= len(self.cache["pair_codes"])) or not np.array_equal(self.cache["pair_codes"][indexes], codes):
            raise RuntimeError("query missing from PoSPlus enclosing graph cache")
        ids, edges, batches, labels, offset = [], [], [], [], 0
        for batch, index in enumerate(indexes):
            ns, ne = self.cache["node_offsets"][index:index + 2]
            es, ee = self.cache["edge_offsets"][index:index + 2]
            size = int(ne - ns)
            ids.append(self.cache["nodes"][ns:ne])
            edges.append(self.cache["edge_index"][:, es:ee] + offset)
            batches.append(np.full(size, batch))
            label = np.zeros((size, 1), dtype=np.float32)
            label[:2] = 1.
            labels.append(label)
            offset += size
        node_ids = torch.as_tensor(np.concatenate(ids).astype(np.int64), device=z.device)
        edge_index = torch.as_tensor(np.concatenate(edges, axis=1).astype(np.int64), device=z.device)
        batch = torch.as_tensor(np.concatenate(batches), device=z.device)
        x = torch.cat([torch.as_tensor(np.concatenate(labels), device=z.device), z[node_ids]], dim=1)
        edge_index, weights = gcn_norm(edge_index, edge_weight=torch.ones(edge_index.shape[1], device=z.device),
                                       num_nodes=len(x), improved=True, add_self_loops=True)
        xs = [x]
        operator = torch.sparse_coo_tensor(edge_index, weights, (len(x), len(x)), device=z.device).coalesce()
        for _ in range(self.spec["sign_hops"]):
            # Sparse multiplication avoids an edge-by-feature tensor that can
            # exceed GPU memory even when all graph/node arrays fit comfortably.
            x = torch.sparse.mm(operator, x)
            xs.append(x)
        return xs, [batch] * len(xs)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Retain the native operator MLP, endpoint product and neighbor pooling."""
        xs, batches = self.diffusion_batch(z, pairs)
        return self.model(xs, batches).reshape(-1)


class AuthorSEAL(nn.Module):
    """Native SEAL DGCNN with exact cached query-deleted enclosing subgraphs."""
    def __init__(self, root: Path, spec: dict, n: int, input_dim: int, hidden: int) -> None:
        super().__init__()
        self.spec, self.n = spec, n
        self.stage = "train"
        self.base_cache = load_subgraph_cache(spec["cache_file"])
        self.test_cache = None
        if spec.get("validation_input"):
            self.test_cache = load_subgraph_cache(spec["test_cache_file"])
        pairs = np.sort(spec["training_pairs"][:1000], axis=1)
        lookup = np.searchsorted(self.base_cache["pair_codes"], pairs[:, 0] * n + pairs[:, 1])
        sizes = np.diff(self.base_cache["node_offsets"])[lookup]
        self.k = max(10, int(np.sort(sizes)[int(np.ceil(.6 * len(sizes))) - 1]))
        author = author_module(root, spec["source"])
        max_z = int(self.base_cache["labels"].max()) + 1
        if self.test_cache is not None:
            max_z = max(max_z, int(self.test_cache["labels"].max()) + 1)
        # A fixed label vocabulary prevents evaluation-derived parameter shapes.
        if max_z > spec.get("max_z", 1000):
            raise RuntimeError("DRNL labels exceed the declared embedding vocabulary")
        self.architecture = spec.get("architecture", "seal")
        self.pair_cache = None
        if self.architecture == "ngnn_seal":
            self.model = author.DGCNN(hidden, spec.get("layers", 3), spec.get("max_z", 1000), self.k,
                feature_dim=input_dim if spec.get("use_features", True) else 0, ngnn_type="input", num_ngnn_layers=1)
        elif self.architecture == "sieg":
            self.pair_cache = dict(np.load(spec["pair_cache_file"]))
            assert np.array_equal(self.pair_cache["pair_codes"], self.base_cache["pair_codes"])
            args = SimpleNamespace(use_rpe=False, num_step=0, rpe_hidden_dim=hidden, use_ignn=False,
                mlp_hidden_channels=hidden, num_heads=8, grpe_cross=True, use_len_spd=True, use_num_spd=True,
                use_cnb_jac=True, use_cnb_aa=True, use_cnb_ra=True, use_degree=False, mul_bias=False,
                gravity_type=0, hidden_channels=hidden, num_layers=3, max_z=spec.get("max_z", 1000),
                dropout=.5, ngnn_type="input", num_ngnn_layers=1)
            args.use_cnb_ra = spec.get("use_cnb_ra", True)
            args.use_cnb_swing = spec.get("circle_feature") == "undir_swing"
            args.use_cnb_bridge = spec.get("circle_feature") == "undir_bridge"
            constructor = getattr(author, spec["model_class"])
            if spec.get("dgl_subgraphs"):
                self.model = constructor(args, hidden, 3, args.max_z, self.k, feature_dim=input_dim,
                    use_feature=spec.get("use_features", True), use_feature_GT=spec.get("use_feature_gt", True))
            else:
                self.model = constructor(args, hidden, 3, args.max_z, self.k,
                    train_dataset=SimpleNamespace(num_features=input_dim), use_feature=spec.get("use_features", True),
                    use_feature_GT=spec.get("use_feature_gt", True))
        elif self.architecture == "topolink":
            if spec.get("project_auxiliary_module"):
                file = root / spec["project_auxiliary_module"]
                module = load_module("topology_aux_" + hashlib.sha256(str(file).encode()).hexdigest()[:16], file)
                self.persistence = module.native_persistence(root, spec)
            else:
                from src.models.leaderboard_remaining import native_persistence
                self.persistence = native_persistence(root, spec)
            self.model = author.TopoLink(hidden, spec.get("layers", 3), spec.get("max_z", 1000), k=self.k,
                train_dataset=SimpleNamespace(num_features=input_dim), use_feature=True,
                use_ph=True, pi_dim=spec["pi_dimension"], use_pe=False, attn_type="sga")
        else:
            self.model = author.DGCNN(hidden, spec.get("layers", 3), spec.get("max_z", 1000), k=self.k,
                                     train_dataset=SimpleNamespace(num_features=input_dim), use_feature=spec.get("use_features", True))

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Features are gathered only for each cached enclosing graph at scoring."""
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Assemble native PyG batches; cached graphs are canonical and undirected."""
        from torch_geometric.data import Batch, Data
        cache = self.test_cache if self.stage == "test" and self.test_cache is not None else self.base_cache
        queries = np.sort(pairs.detach().cpu().numpy(), axis=1)
        codes = queries[:, 0] * self.n + queries[:, 1]
        indexes = np.searchsorted(cache["pair_codes"], codes)
        if np.any(indexes >= len(cache["pair_codes"])) or not np.array_equal(cache["pair_codes"][indexes], codes):
            raise RuntimeError("query missing from exact subgraph cache")
        graphs = []
        for index in indexes:
            ns, ne = cache["node_offsets"][index:index + 2]
            es, ee = cache["edge_offsets"][index:index + 2]
            ids = torch.as_tensor(cache["nodes"][ns:ne].astype(np.int64), device=z.device)
            graph = Data(edge_index=torch.as_tensor(cache["edge_index"][:, es:ee].astype(np.int64), device=z.device),
                         z=torch.as_tensor(cache["labels"][ns:ne].astype(np.int64), device=z.device), num_nodes=int(ne - ns))
            if self.spec.get("use_features", True) or self.architecture == "sieg":
                graph.x = z[ids]
            if self.architecture == "sieg":
                graph.edge_weight = torch.ones(int(ee - es), device=z.device)
                graph.node_id = ids
                graph.pair_x = graph.x[:2].unsqueeze(0)
                graph.pair_z = graph.z[:2].unsqueeze(0)
                graph.pair_edge_idx = torch.tensor([[[0, 1], [1, 0]]], device=z.device)
                graph.pair_attn_bias = torch.zeros((1, 3, 3), device=z.device)
                for name in ["len_shortest_path", "num_shortest_path", "undir_jac", "undir_aa", "undir_ra"] + ([self.spec["circle_feature"]] if "circle_feature" in self.spec else []):
                    value = self.pair_cache[name][index]
                    matrix = torch.zeros((1, 2, 2), dtype=torch.long if name in {"len_shortest_path", "num_shortest_path"} else torch.float32, device=z.device)
                    matrix[0, 0, 1] = matrix[0, 1, 0] = int(value) if matrix.dtype == torch.long else float(value)
                    graph["pair_" + name] = matrix
            graphs.append(graph)
        if self.architecture == "topolink":
            values = []
            for index, graph in zip(indexes, graphs):
                image = self.persistence(cache, int(index))
                pi = torch.as_tensor(image, device=z.device)
                # Native SGA ignores batch boundaries. One enclosing graph per
                # native call prevents predictions from depending on other queries.
                values.append(self.model(graph.z, graph.edge_index,
                    torch.zeros(graph.num_nodes, dtype=torch.long, device=z.device), feat=graph.x, pi=pi).reshape(-1))
            return torch.cat(values)
        batch = Batch.from_data_list(graphs)
        if self.architecture == "ngnn_seal" or self.spec.get("dgl_subgraphs"):
            import dgl
            subgraphs = [dgl.add_self_loop(dgl.graph((g.edge_index[0], g.edge_index[1]), num_nodes=g.num_nodes, device=z.device)) for g in graphs]
            dgl_batch = dgl.batch(subgraphs)
            if self.architecture == "sieg":
                dgl_batch.x = batch.pair_x
                for key in ["attn_bias", "len_shortest_path", "num_shortest_path", "undir_jac", "undir_aa", "undir_ra"] + ([self.spec["circle_feature"]] if "circle_feature" in self.spec else []):
                    setattr(dgl_batch, key, batch["pair_" + key])
            return self.model(dgl_batch, batch.z, x=batch.x).reshape(-1)
        if self.architecture == "sieg":
            return self.model(batch).reshape(-1)
        return self.model(batch.z, batch.edge_index, batch.batch, x=batch.x).reshape(-1)


def make_adapter(root: Path, spec: dict, n: int, input_dim: int, config: dict, x: torch.Tensor,
                 edge_index: torch.Tensor, node_types: torch.Tensor) -> nn.Module:
    """Create only explicitly implemented author adapters; reject unknown kinds."""
    hidden = spec.get("hidden_dim", config["hidden_dim"])
    if spec["kind"] in {"author_sampled", "author_sampled_agdn", "author_anchor_sage", "author_cflp", "author_graphgpt"} and spec.get("project_adapter_module"):
        path = root / spec["project_adapter_module"]
        module = load_module("frozen_remaining_" + hashlib.sha256(str(path).encode()).hexdigest()[:16], path)
        if spec["kind"] == "author_graphgpt":
            return module.AuthorGraphGPT(root, spec, n, input_dim, edge_index, node_types)
        if spec["kind"] == "author_anchor_sage":
            return module.AuthorAnchorSAGE(root, spec, n, hidden, edge_index)
        if spec["kind"] == "author_cflp":
            return module.AuthorCFLP(root, spec, n, input_dim, hidden, edge_index, x)
        constructor = module.AuthorSampled if spec["kind"] == "author_sampled" else module.AuthorSampledAGDN
        return constructor(root, spec, n, input_dim, hidden, edge_index)
    if spec["kind"] == "author_graphgpt":
        from src.models.graphgpt_author import AuthorGraphGPT
        return AuthorGraphGPT(root, spec, n, input_dim, edge_index, node_types)
    if spec["kind"] == "author_sampled":
        from src.models.leaderboard_remaining import AuthorSampled
        return AuthorSampled(root, spec, n, input_dim, hidden, edge_index)
    if spec["kind"] == "author_sampled_agdn":
        from src.models.leaderboard_remaining import AuthorSampledAGDN
        return AuthorSampledAGDN(root, spec, n, input_dim, hidden, edge_index)
    if spec["kind"] == "author_anchor_sage":
        from src.models.leaderboard_remaining import AuthorAnchorSAGE
        return AuthorAnchorSAGE(root, spec, n, hidden, edge_index)
    if spec["kind"] == "author_cflp":
        from src.models.leaderboard_remaining import AuthorCFLP
        return AuthorCFLP(root, spec, n, input_dim, hidden, edge_index, x)
    if spec["kind"] == "author_kge":
        return AuthorKGE(root, spec, n, 3, hidden, spec.get("gamma", config["gamma"]))
    if spec["kind"] == "author_autoblm":
        return AuthorAutoBLM(root, spec, n)
    if spec["kind"] == "author_stargraph":
        return AuthorStarGraph(root, spec, n, hidden, edge_index)
    if spec["kind"] == "author_astar":
        return AuthorAStar(root, spec, hidden)
    if spec["kind"] == "author_pyg":
        return AuthorPyG(root, spec, n, input_dim, hidden)
    if spec["kind"] == "author_eps":
        return AuthorEPS(root, spec, n, input_dim, hidden)
    if spec["kind"] == "author_dgl":
        return AuthorDGL(root, spec, n, input_dim, hidden)
    if spec["kind"] == "author_deepergcn":
        return AuthorDeeperGCN(root, spec, input_dim, hidden)
    if spec["kind"] == "author_dea":
        return AuthorDEA(root, spec, n, hidden, edge_index)
    if spec["kind"] == "author_augmented_lrga":
        return AuthorAugmentedLRGA(root, spec, n, hidden, edge_index)
    if spec["kind"] == "author_nodepiece":
        return AuthorNodePiece(root, spec, n, hidden, x, edge_index, node_types)
    if spec["kind"] == "author_nodepiece_plus":
        return AuthorNodePiecePlus(root, spec, n, hidden, x, edge_index, node_types)
    if spec["kind"] == "author_mad":
        return AuthorMAD(root, spec, n, x, edge_index)
    if spec["kind"] == "author_gnnhe":
        return AuthorHeuristicEncoding(root, spec, n, input_dim, hidden, edge_index)
    if spec["kind"] == "author_distance_sage":
        return AuthorDistanceSAGE(root, spec, n, hidden, edge_index)
    if spec["kind"] == "author_kbc":
        return AuthorNativeKBC(root, spec, n, hidden)
    if spec["kind"] == "author_seal":
        return AuthorSEAL(root, spec, n, input_dim, hidden)
    if spec["kind"] == "author_s3grl":
        return AuthorS3GRL(root, spec, n, input_dim, hidden)
    if spec["kind"] == "author_surel":
        return AuthorSUREL(root, spec, n, input_dim, hidden, edge_index)
    if spec["kind"] == "author_mplp":
        return AuthorMPLP(root, spec, input_dim, hidden)
    if spec["kind"] == "author_pair_mlp":
        return AuthorPairMLP(root, spec, n, input_dim, edge_index)
    raise ValueError(f"unimplemented author adapter kind: {spec['kind']}")
