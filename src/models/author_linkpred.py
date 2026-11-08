"""Adapters around pinned author implementations, preserving their learned layers."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import torch
from torch import nn


def load_module(name: str, path: Path, replacements: dict[str, str] | None = None) -> ModuleType:
    """Load author modules under isolated names to avoid their `src` collisions."""
    if name in sys.modules:
        return sys.modules[name]
    module = ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    source = path.read_text()
    for before, after in (replacements or {}).items():
        source = source.replace(before, after)
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


class AuthorNCN(nn.Module):
    """Use the original NCN encoder and common-neighbor predictor."""
    def __init__(self, root: Path, input_dim: int, hidden: int, layers: int, dropout: float) -> None:
        super().__init__()
        folder = root / "third_party/NeuralCommonNeighbor"
        utils = load_module("meeting_ncn_utils", folder / "utils.py")
        author = load_module("meeting_ncn_model", folder / "model.py", {"from utils import adjoverlap": "from meeting_ncn_utils import adjoverlap"})
        self.encoder = author.GCN(input_dim, hidden, hidden, layers, dropout, ln=True, res=True, conv_fn="gcn")
        self.predictor = author.CNLinkPredictor(hidden, hidden, 1, 3, dropout, ln=True, cndeg=-1, tailact=True)
        self.adjacency = None

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Encode the supplied, possibly target-masked, training graph."""
        from torch_sparse import SparseTensor
        self.adjacency = SparseTensor.from_edge_index(edge_index, sparse_sizes=(len(x), len(x))).coalesce()
        return self.encoder(x, self.adjacency)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Score an undirected pair with the author's symmetric NCN predictor."""
        return self.predictor(z, self.adjacency, pairs.t()).reshape(-1)


class AuthorSketch(nn.Module):
    """Use original BUDDY/ELPH layers and cached, fixed-graph author sketches."""
    def __init__(self, root: Path, name: str, x: torch.Tensor, edge_index: torch.Tensor,
                 known_pairs: np.ndarray, hidden: int, dropout: float, sketch_cfg: dict) -> None:
        super().__init__()
        folder = root / "third_party/subgraph-sketching/src"
        load_module("meeting_sketch_gnn", folder / "models/gnn.py")
        hashing = load_module("meeting_sketch_hashing", folder / "hashing.py")
        author = load_module("meeting_sketch_elph", folder / "models/elph.py",
            {"from src.models.gnn import": "from meeting_sketch_gnn import", "from src.hashing import": "from meeting_sketch_hashing import"})
        args = SimpleNamespace(max_hash_hops=2, floor_sf=True, use_zero_one=False,
            minhash_num_perm=sketch_cfg["minhash_permutations"], hll_p=sketch_cfg["hll_p"], use_feature=True,
            feature_dropout=dropout, label_dropout=dropout, hidden_channels=hidden,
            feature_prop="residual", propagate_embeddings=False, sign_k=0, sign_dropout=dropout,
            add_normed_features=False, use_RA=False)
        self.name = name
        self.model = (author.BUDDY(args, x.shape[1]) if name == "buddy" else author.ELPH(args, x.shape[1])).to(x.device)
        hashes = hashing.ElphHashes(args)
        with torch.no_grad():
            table, cards = hashes.build_hash_tables(len(x), edge_index.cpu())
            table = {k: {key: value.to(x.device) for key, value in values.items()} for k, values in table.items()}
            cards = cards.to(x.device)
            pairs = np.unique(np.concatenate([known_pairs, known_pairs[:, ::-1]]), axis=0)
            codes = pairs[:, 0] * len(x) + pairs[:, 1]
            order = np.argsort(codes)
            pairs, codes = pairs[order], codes[order]
            sf = hashes.get_subgraph_features(torch.as_tensor(pairs, device=x.device), table, cards,
                                               batch_size=sketch_cfg["precompute_batch_size"])
        self.register_buffer("pair_codes", torch.as_tensor(codes, device=x.device))
        self.register_buffer("sketch_features", sf)
        self.n = len(x)
        self.args = args

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor | None) -> torch.Tensor:
        """Cache nonlearned hashes; ELPH's original feature convolutions still train."""
        if self.name == "buddy":
            return x
        z = self.model._encode_features(x)
        for k in range(1, self.args.max_hash_hops + 1):
            z = self.model.feature_conv(z, edge_index, k)
        return z

    def directional(self, z: torch.Tensor, pairs: torch.Tensor) -> torch.Tensor:
        """Look up exact author-computed sketches for the declared candidate set."""
        codes = pairs[:, 0] * self.n + pairs[:, 1]
        indexes = torch.searchsorted(self.pair_codes, codes)
        if not torch.equal(self.pair_codes[indexes], codes):
            raise RuntimeError("pair missing from fixed sketch cache")
        sf = self.sketch_features[indexes]
        node_features = z[pairs]
        if self.name == "buddy":
            return self.model(sf, node_features).reshape(-1)
        return self.model.predictor(sf, node_features).reshape(-1)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Average the original directional scorer over both undirected orientations."""
        return .5 * (self.directional(z, pairs) + self.directional(z, pairs.flip(1)))
