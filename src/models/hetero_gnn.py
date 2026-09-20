"""Heterogeneous graph neural networks for knowledge-graph link prediction.

Pure-PyTorch message passing (no PyTorch Geometric dependency) so the models
run anywhere a plain ``torch`` wheel installs -- important for HPC portability.
Three encoders are provided, selected by name:

  * ``rgcn``  -- relation-specific weight matrices (R-GCN).
  * ``sage``  -- mean-aggregation GraphSAGE (relation-agnostic structure).
  * ``hgt``   -- type- and relation-aware multi-head attention (HGT-style).

Each encoder maps per-node-type input features (e.g. RNA-FM 640-d for RNA,
PubMedBERT 768-d for disease) through type-specific input projections into a
shared hidden space, then runs ``num_layers`` of message passing over a
homogeneous view (global node index + edge_type ids).  A :class:`KGDecoder`
scores (head, relation, tail) triples.
"""
from __future__ import annotations

import warnings
from typing import Dict, List, Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

# index_reduce_ (used for a numerically stable scatter-softmax) is marked beta in
# current torch releases; the API we use is stable enough for our purposes.
warnings.filterwarnings("ignore", message=".*index_reduce.*")


# ---------------------------------------------------------------------------
# scatter helpers (index_add / index_reduce based)
# ---------------------------------------------------------------------------

def scatter_add(src: torch.Tensor, index: torch.Tensor, num_nodes: int) -> torch.Tensor:
    out = src.new_zeros((num_nodes,) + tuple(src.shape[1:]))
    out.index_add_(0, index, src)
    return out


def scatter_mean(src: torch.Tensor, index: torch.Tensor, num_nodes: int) -> torch.Tensor:
    out = scatter_add(src, index, num_nodes)
    ones = src.new_ones(src.shape[0])
    count = torch.zeros(num_nodes, device=src.device, dtype=src.dtype)
    count.index_add_(0, index, ones)
    count = count.clamp(min=1.0)
    shape = [num_nodes] + [1] * (src.dim() - 1)
    return out / count.view(shape)


def scatter_softmax(scores: torch.Tensor, index: torch.Tensor, num_nodes: int) -> torch.Tensor:
    """Softmax over incoming edges per destination node. ``scores`` is (E, C)."""
    channels = scores.size(1)
    max_per = scores.new_full((num_nodes, channels), float("-inf"))
    max_per.index_reduce_(0, index, scores, "amax", include_self=True)
    centered = scores - max_per[index]
    exp = centered.exp()
    denom = torch.zeros((num_nodes, channels), device=scores.device, dtype=scores.dtype)
    denom.index_add_(0, index, exp)
    return exp / (denom[index] + 1e-16)


# ---------------------------------------------------------------------------
# input projection
# ---------------------------------------------------------------------------

class NoSequenceEmbedding(nn.Module):
    """Learned per-RNA-subtype fallback vector for nodes with no sequence.

    Backprop-updated (unlike a precomputed hash vector), and shared across all
    no-sequence nodes of the same fine-grained RNA subtype (miRNA/lncRNA/...).
    """

    def __init__(self, num_types: int, dim: int, init_std: float = 0.02) -> None:
        super().__init__()
        self.embedding = nn.Embedding(num_types, dim)
        nn.init.normal_(self.embedding.weight, std=init_std)

    def forward(self, subtype_id: torch.Tensor) -> torch.Tensor:
        return self.embedding(subtype_id)


class SequenceFeatureBlock(nn.Module):
    """Assemble RNA input features from real sequence content plus a learned
    fallback for nodes with no sequence, with an explicit indicator column.

    Given raw per-node sequence features ``(N, seq_dim)`` (zeros where
    ``has_sequence == 0``), a ``has_sequence`` mask ``(N,)``, and an integer
    ``subtype_id`` ``(N,)``, returns ``(N, seq_dim + 1)``: rows with a real
    sequence pass their feature unchanged; rows without one get the learned
    per-subtype fallback. The indicator is appended as an explicit last
    column rather than left implicit in the vector norm.
    """

    def __init__(self, num_subtypes: int, seq_dim: int, init_std: float = 0.02) -> None:
        super().__init__()
        self.seq_dim = seq_dim
        self.no_seq_embedding = NoSequenceEmbedding(num_subtypes, seq_dim, init_std)

    def forward(
        self,
        seq_features: torch.Tensor,
        has_sequence: torch.Tensor,
        subtype_id: torch.Tensor,
    ) -> torch.Tensor:
        has_seq = has_sequence.to(seq_features.dtype).view(-1, 1)
        fallback = self.no_seq_embedding(subtype_id)
        content = torch.where(has_seq.bool(), seq_features, fallback)
        return torch.cat([content, has_seq], dim=-1)


class TypedInputProjection(nn.Module):
    """Project per-node-type features into a shared hidden space."""

    def __init__(self, type_dims: Dict[str, int], hidden_dim: int) -> None:
        super().__init__()
        self.hidden_dim = hidden_dim
        self.lins = nn.ModuleDict(
            {t: nn.Linear(d, hidden_dim) for t, d in type_dims.items()}
        )

    def forward(
        self,
        x_by_type: Dict[str, torch.Tensor],
        type_index: Dict[str, torch.Tensor],
        num_nodes: int,
    ) -> torch.Tensor:
        device = next(self.parameters()).device
        h = torch.zeros(num_nodes, self.hidden_dim, device=device)
        for t, lin in self.lins.items():
            x = x_by_type.get(t)
            if x is None or x.shape[0] == 0:
                continue
            h = h.index_copy(0, type_index[t], F.relu(lin(x)))
        return h


# ---------------------------------------------------------------------------
# convolution layers
# ---------------------------------------------------------------------------

class RGCNLayer(nn.Module):
    def __init__(self, hidden_dim: int, num_relations: int, dropout: float = 0.2) -> None:
        super().__init__()
        self.num_relations = num_relations
        self.self_lin = nn.Linear(hidden_dim, hidden_dim)
        self.rel_w = nn.Parameter(torch.empty(num_relations, hidden_dim, hidden_dim))
        nn.init.xavier_uniform_(self.rel_w)
        self.dropout = nn.Dropout(dropout)

    def forward(self, h, edge_index, edge_type, node_type=None):
        src, dst = edge_index[0], edge_index[1]
        agg = torch.zeros_like(h)
        deg = torch.zeros(h.size(0), device=h.device, dtype=h.dtype)
        for r in range(self.num_relations):
            mask = edge_type == r
            if not bool(mask.any()):
                continue
            s, d = src[mask], dst[mask]
            msg = h[s] @ self.rel_w[r]
            agg.index_add_(0, d, msg)
            deg.index_add_(0, d, torch.ones(d.size(0), device=h.device, dtype=h.dtype))
        agg = agg / deg.clamp(min=1.0).unsqueeze(-1)
        return self.dropout(F.relu(self.self_lin(h) + agg))


class SAGELayer(nn.Module):
    def __init__(self, hidden_dim: int, num_relations: int = 0, dropout: float = 0.2) -> None:
        super().__init__()
        self.self_lin = nn.Linear(hidden_dim, hidden_dim)
        self.neigh_lin = nn.Linear(hidden_dim, hidden_dim)
        self.dropout = nn.Dropout(dropout)

    def forward(self, h, edge_index, edge_type=None, node_type=None):
        src, dst = edge_index[0], edge_index[1]
        agg = scatter_mean(h[src], dst, h.size(0))
        return self.dropout(F.relu(self.self_lin(h) + self.neigh_lin(agg)))


class HGTLayer(nn.Module):
    """Type- and relation-aware multi-head attention (HGT-style)."""

    def __init__(
        self,
        hidden_dim: int,
        num_relations: int,
        num_node_types: int,
        heads: int = 4,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        assert hidden_dim % heads == 0, "hidden_dim must be divisible by heads"
        self.heads = heads
        self.d_head = hidden_dim // heads
        self.hidden_dim = hidden_dim
        self.k_lin = nn.ModuleList([nn.Linear(hidden_dim, hidden_dim) for _ in range(num_node_types)])
        self.q_lin = nn.ModuleList([nn.Linear(hidden_dim, hidden_dim) for _ in range(num_node_types)])
        self.v_lin = nn.ModuleList([nn.Linear(hidden_dim, hidden_dim) for _ in range(num_node_types)])
        self.a_lin = nn.ModuleList([nn.Linear(hidden_dim, hidden_dim) for _ in range(num_node_types)])
        self.rel_att = nn.Parameter(torch.ones(num_relations, heads, self.d_head))
        self.skip = nn.Parameter(torch.ones(num_node_types))
        self.dropout = nn.Dropout(dropout)

    def _by_type(self, lins, h, node_type):
        out = torch.zeros_like(h)
        for t, lin in enumerate(lins):
            mask = node_type == t
            if bool(mask.any()):
                out = out.index_copy(0, mask.nonzero(as_tuple=True)[0], lin(h[mask]))
        return out

    def forward(self, h, edge_index, edge_type, node_type):
        n = h.size(0)
        src, dst = edge_index[0], edge_index[1]
        k = self._by_type(self.k_lin, h, node_type).view(n, self.heads, self.d_head)
        q = self._by_type(self.q_lin, h, node_type).view(n, self.heads, self.d_head)
        v = self._by_type(self.v_lin, h, node_type).view(n, self.heads, self.d_head)

        k_e = k[src] * self.rel_att[edge_type]          # (E, heads, d_head)
        score = (q[dst] * k_e).sum(dim=-1) / (self.d_head ** 0.5)  # (E, heads)
        alpha = scatter_softmax(score, dst, n)           # (E, heads)
        msg = v[src] * alpha.unsqueeze(-1)               # (E, heads, d_head)
        agg = scatter_add(msg.reshape(msg.size(0), -1), dst, n)  # (N, hidden)
        agg = self._by_type(self.a_lin, agg, node_type)

        skip = torch.sigmoid(self.skip)[node_type].unsqueeze(-1)
        out = F.gelu(agg) * (1.0 - skip) + h * skip
        return self.dropout(out)


_LAYERS = {"rgcn": RGCNLayer, "sage": SAGELayer, "hgt": HGTLayer}


# ---------------------------------------------------------------------------
# encoder + decoder + full model
# ---------------------------------------------------------------------------

class HeteroGNNEncoder(nn.Module):
    def __init__(
        self,
        type_dims: Dict[str, int],
        hidden_dim: int = 256,
        num_layers: int = 2,
        num_relations: int = 1,
        num_node_types: int = 2,
        model: str = "rgcn",
        heads: int = 4,
        dropout: float = 0.2,
        rna_num_subtypes: Optional[int] = None,
        no_seq_init_std: float = 0.02,
    ) -> None:
        super().__init__()
        if model not in _LAYERS:
            raise ValueError(f"unknown model {model!r}; choose from {sorted(_LAYERS)}")
        self.model = model
        # When given, "rna" inputs are seq_dim + 1 wide (real/fallback content
        # plus a has_sequence indicator); see SequenceFeatureBlock. Callers
        # that don't need this (e.g. non-RNA-only graphs, toy tests) simply
        # don't pass rna_num_subtypes and get the plain per-type Linear path.
        self.seq_feature_block: Optional[SequenceFeatureBlock] = None
        if rna_num_subtypes is not None and "rna" in type_dims:
            self.seq_feature_block = SequenceFeatureBlock(
                rna_num_subtypes, type_dims["rna"] - 1, no_seq_init_std
            )
        self.input_proj = TypedInputProjection(type_dims, hidden_dim)
        self.layers = nn.ModuleList()
        for _ in range(num_layers):
            if model == "hgt":
                self.layers.append(
                    HGTLayer(hidden_dim, num_relations, num_node_types, heads, dropout)
                )
            elif model == "rgcn":
                self.layers.append(RGCNLayer(hidden_dim, num_relations, dropout))
            else:
                self.layers.append(SAGELayer(hidden_dim, num_relations, dropout))

    def forward(
        self,
        x_by_type,
        type_index,
        edge_index,
        edge_type,
        node_type,
        num_nodes,
        rna_has_sequence: Optional[torch.Tensor] = None,
        rna_subtype_id: Optional[torch.Tensor] = None,
    ):
        if (
            self.seq_feature_block is not None
            and "rna" in x_by_type
            and rna_has_sequence is not None
            and rna_subtype_id is not None
        ):
            x_by_type = dict(x_by_type)
            x_by_type["rna"] = self.seq_feature_block(
                x_by_type["rna"], rna_has_sequence, rna_subtype_id
            )
        h = self.input_proj(x_by_type, type_index, num_nodes)
        for layer in self.layers:
            h = layer(h, edge_index, edge_type, node_type) + h  # residual
        return h


class KGDecoder(nn.Module):
    """Score (head, relation, tail) triples from node embeddings."""

    def __init__(
        self,
        hidden_dim: int,
        num_relations: int,
        rel_dim: Optional[int] = None,
        mode: str = "distmult",
    ) -> None:
        super().__init__()
        self.mode = mode
        self.num_relations = num_relations
        if mode == "distmult":
            if rel_dim is not None:
                self.rel_proj = nn.Linear(rel_dim, hidden_dim)
            else:
                self.rel_proj = None
                self.rel_diag = nn.Parameter(torch.randn(num_relations, hidden_dim) * 0.1)
        elif mode == "bilinear":
            self.bilinear = nn.Bilinear(hidden_dim, hidden_dim, 1)
        elif mode == "mlp":
            self.mlp = nn.Sequential(
                nn.Linear(2 * hidden_dim, hidden_dim), nn.ReLU(),
                nn.Linear(hidden_dim, 1),
            )
        elif mode != "dot":
            raise ValueError(f"unknown decoder mode {mode!r}")

    def forward(self, zu, zv, rel_idx, rel_emb=None):
        if self.mode == "dot":
            return (zu * zv).sum(dim=-1)
        if self.mode == "distmult":
            if self.rel_proj is not None and rel_emb is not None:
                diag = self.rel_proj(rel_emb)[rel_idx]
            else:
                diag = self.rel_diag[rel_idx]
            return (zu * diag * zv).sum(dim=-1)
        if self.mode == "bilinear":
            return self.bilinear(zu, zv).squeeze(-1)
        return self.mlp(torch.cat([zu, zv], dim=-1)).squeeze(-1)


class HeteroLinkPredictor(nn.Module):
    """Full heterogeneous GNN link predictor: encoder + relation-aware decoder."""

    def __init__(
        self,
        type_dims: Dict[str, int],
        hidden_dim: int = 256,
        num_layers: int = 2,
        num_relations: int = 1,
        num_node_types: int = 2,
        model: str = "rgcn",
        decoder: str = "distmult",
        rel_dim: Optional[int] = None,
        heads: int = 4,
        dropout: float = 0.2,
        rna_num_subtypes: Optional[int] = None,
        no_seq_init_std: float = 0.02,
    ) -> None:
        super().__init__()
        self.encoder = HeteroGNNEncoder(
            type_dims, hidden_dim, num_layers, num_relations,
            num_node_types, model, heads, dropout,
            rna_num_subtypes, no_seq_init_std,
        )
        self.decoder = KGDecoder(hidden_dim, num_relations, rel_dim, decoder)

    def encode(
        self,
        x_by_type,
        type_index,
        edge_index,
        edge_type,
        node_type,
        num_nodes,
        rna_has_sequence: Optional[torch.Tensor] = None,
        rna_subtype_id: Optional[torch.Tensor] = None,
    ):
        return self.encoder(
            x_by_type, type_index, edge_index, edge_type, node_type, num_nodes,
            rna_has_sequence, rna_subtype_id,
        )

    def score(self, z, u, v, rel, rel_emb=None):
        return self.decoder(z[u], z[v], rel, rel_emb)
