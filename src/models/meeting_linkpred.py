"""Explicit small-budget link-prediction implementations for the meeting suite."""
from __future__ import annotations

import math
from typing import Callable

import numpy as np
import scipy.sparse as sp
import torch
from torch import nn
import torch.nn.functional as F

from .hetero_gnn import HGTLayer, RGCNLayer, SAGELayer


class GCNLayer(nn.Module):
    """Kipf–Welling symmetric normalized convolution with self loops."""
    def __init__(self, dim: int, dropout: float) -> None:
        super().__init__()
        self.linear = nn.Linear(dim, dim)
        self.dropout = dropout

    def forward(self, x: torch.Tensor, adjacency: torch.Tensor) -> torch.Tensor:
        return F.dropout(F.relu(torch.sparse.mm(adjacency, self.linear(x))), self.dropout, self.training)


def normalized_adjacency(edges: np.ndarray, n: int, device: torch.device) -> torch.Tensor:
    """Return D^-1/2 (A+I) D^-1/2 without dense adjacency allocation."""
    indexes = np.concatenate([edges.T, edges[:, ::-1].T, np.stack([np.arange(n)] * 2)], axis=1)
    index = torch.as_tensor(indexes, device=device, dtype=torch.long)
    values = torch.ones(index.shape[1], device=device)
    adj = torch.sparse_coo_tensor(index, values, (n, n)).coalesce()
    deg = torch.sparse.sum(adj, dim=1).to_dense().clamp_min(1)
    row, col = adj.indices()
    return torch.sparse_coo_tensor(adj.indices(), adj.values() / (deg[row] * deg[col]).sqrt(), (n, n)).coalesce()


class MeetingPredictor(nn.Module):
    """Symmetric binary predictors; HGT uses the repository's HGT-style layer."""
    def __init__(self, name: str, n: int, input_dim: int, hidden: int, layers: int,
                 dropout: float, relations: int, node_types: int) -> None:
        super().__init__()
        self.name = name
        self.hidden = hidden
        self.dropout = dropout
        self.is_kge = name in {"distmult", "complex", "rotate", "transe", "matrix_factorization"}
        if self.is_kge:
            self.entities = nn.Embedding(n, 2 * hidden if name in {"complex", "rotate"} else hidden)
            self.relations = nn.Embedding(relations, hidden * (2 if name == "complex" else 1))
            if name in {"rotate", "transe"}:
                nn.init.uniform_(self.entities.weight, -8. / hidden, 8. / hidden)
                nn.init.uniform_(self.relations.weight, -1. if name == "rotate" else -8. / hidden,
                                 1. if name == "rotate" else 8. / hidden)
            else:
                nn.init.normal_(self.entities.weight, std=1. / math.sqrt(hidden))
                nn.init.normal_(self.relations.weight, std=1. / math.sqrt(hidden))
            self.bias = nn.Parameter(torch.zeros(()))
        else:
            self.projection = nn.Linear(input_dim, hidden)
            self.layers = nn.ModuleList()
            for _ in range(0 if name == "mlp" else layers):
                if name == "gcn":
                    self.layers.append(GCNLayer(hidden, dropout))
                elif name == "sage":
                    self.layers.append(SAGELayer(hidden, dropout=dropout))
                elif name == "rgcn":
                    self.layers.append(RGCNLayer(hidden, relations, dropout))
                elif name == "hgt":
                    self.layers.append(HGTLayer(hidden, relations, node_types, heads=4, dropout=dropout))
                else:
                    raise ValueError(name)
            self.decoder = nn.Sequential(nn.Linear(2 * hidden, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, 1))
            self.relation_gates = nn.Embedding(relations, hidden)
            nn.init.ones_(self.relation_gates.weight)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, edge_types: torch.Tensor,
               node_types: torch.Tensor, adjacency: torch.Tensor) -> torch.Tensor:
        """Encode only the provided training structure."""
        if self.is_kge:
            return self.entities.weight
        z = F.relu(self.projection(x))
        for layer in self.layers:
            z = layer(z, adjacency) if self.name == "gcn" else layer(z, edge_index, edge_types, node_types)
        return z

    def directional(self, a: torch.Tensor, b: torch.Tensor, r: torch.Tensor) -> torch.Tensor:
        """Score standard KGE triples before symmetrizing the undirected task."""
        if self.name == "distmult":
            return (a * r * b).sum(dim=1)
        if self.name == "transe":
            return 6.0 - (a + r - b).norm(p=1, dim=1)
        ar, ai = a.chunk(2, dim=1)
        br, bi = b.chunk(2, dim=1)
        if self.name == "complex":
            rr, ri = r.chunk(2, dim=1)
            return (ar * rr * br + ai * rr * bi + ar * ri * bi - ai * ri * br).sum(dim=1)
        phase = r * math.pi
        rr, ri = phase.cos(), phase.sin()
        dr, di = ar * rr - ai * ri - br, ar * ri + ai * rr - bi
        return 6.0 - torch.sqrt(dr.square() + di.square() + 1e-12).sum(dim=1)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Return scores invariant to reversal of an undirected query."""
        a, b = z[pairs[:, 0]], z[pairs[:, 1]]
        if self.name == "matrix_factorization":
            return (a * b).sum(dim=1) + self.bias
        if self.is_kge:
            r = self.relations.weight[relation].expand(len(pairs), -1)
            return 0.5 * (self.directional(a, b, r) + self.directional(b, a, r)) + self.bias
        return self.decoder(torch.cat([a * b * self.relation_gates.weight[relation], (a - b).abs()], dim=1)).squeeze(1)


def structural_scores(adjacency: sp.csr_matrix, pairs: np.ndarray,
                      batch_size: int = 1024) -> dict[str, np.ndarray]:
    """Exact pairwise structural heuristics using the full training graph."""
    deg = np.asarray(adjacency.sum(axis=1)).ravel()
    inverse = np.divide(1., deg, out=np.zeros_like(deg), where=deg > 0)
    aa = np.divide(1., np.log(np.maximum(deg, 1)), out=np.zeros_like(deg), where=deg > 1)
    result = {name: np.empty(len(pairs), dtype=np.float32) for name in
              ["popularity", "common_neighbor", "adamic_adar", "resource_allocation", "jaccard"]}
    result["popularity"] = deg[pairs[:, 0]] + deg[pairs[:, 1]]
    for start in range(0, len(pairs), batch_size):
        batch = pairs[start:start + batch_size]
        common = adjacency[batch[:, 0]].multiply(adjacency[batch[:, 1]])
        cn = np.asarray(common.sum(axis=1)).ravel()
        result["common_neighbor"][start:start + len(batch)] = cn
        result["adamic_adar"][start:start + len(batch)] = np.asarray(common @ aa).ravel()
        result["resource_allocation"][start:start + len(batch)] = np.asarray(common @ inverse).ravel()
        denominator = deg[batch[:, 0]] + deg[batch[:, 1]] - cn
        result["jaccard"][start:start + len(batch)] = np.divide(cn, denominator, out=np.zeros_like(cn), where=denominator > 0)
    return result
