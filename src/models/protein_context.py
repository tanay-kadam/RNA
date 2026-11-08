"""Original plain-PyTorch protein-context fusion and sequence distillation."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F


def mean_adjacency(edges: np.ndarray, n: int, device: torch.device,
                   directed: bool = False) -> torch.Tensor:
    """Make a row-normalized adjacency without self loops; rows receive messages."""
    pairs = edges if directed else np.concatenate([edges, edges[:, ::-1]])
    index = torch.as_tensor(pairs.T.copy(), dtype=torch.long, device=device)
    values = torch.ones(len(pairs), device=device)
    matrix = torch.sparse_coo_tensor(index, values, (n, n)).coalesce()
    degree = torch.sparse.sum(matrix, dim=1).to_dense()
    return torch.sparse_coo_tensor(matrix.indices(), matrix.values() / degree[matrix.indices()[0]].clamp_min(1),
                                   (n, n)).coalesce()


class MeanSAGE(nn.Module):
    """Standard self-plus-neighbor mean aggregation, implemented in this repo."""

    def __init__(self, hidden: int, layers: int, dropout: float) -> None:
        super().__init__()
        self.self_layers = nn.ModuleList(nn.Linear(hidden, hidden) for _ in range(layers))
        self.neighbor_layers = nn.ModuleList(nn.Linear(hidden, hidden, bias=False) for _ in range(layers))
        self.dropout = dropout

    def forward(self, x: torch.Tensor, adjacency: torch.Tensor) -> torch.Tensor:
        """Aggregate only the explicitly supplied training adjacency."""
        for own, neighbor in zip(self.self_layers, self.neighbor_layers):
            x = F.dropout(F.relu(own(x) + neighbor(torch.sparse.mm(adjacency, x))), self.dropout, self.training)
        return x


class PairDecoder(nn.Module):
    """Symmetric interaction logits; no entity-ID parameters or query batching state."""

    def __init__(self, hidden: int, dropout: float) -> None:
        super().__init__()
        self.network = nn.Sequential(nn.Linear(2 * hidden, hidden), nn.ReLU(),
                                     nn.Dropout(dropout), nn.Linear(hidden, 1))

    def forward(self, z: torch.Tensor, pairs: torch.Tensor) -> torch.Tensor:
        """Score unordered pairs without materializing a dense pair matrix."""
        a, b = z[pairs[:, 0]], z[pairs[:, 1]]
        return self.network(torch.cat([a * b, (a - b).abs()], dim=-1)).squeeze(-1)


class SequenceStudent(nn.Module):
    """Identical sequence-only architecture for plain and distilled conditions."""

    def __init__(self, input_dim: int, hidden: int, dropout: float) -> None:
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(input_dim, hidden), nn.ReLU(), nn.Dropout(dropout),
                                     nn.Linear(hidden, hidden), nn.ReLU())
        self.decoder = PairDecoder(hidden, dropout)

    def encode(self, rna_features: torch.Tensor) -> torch.Tensor:
        """Accept RNA sequence/type features only; no graph argument exists."""
        return self.encoder(rna_features)


@dataclass
class ContextStructure:
    """Fixed structure; all matrices index the full RNA-first node space."""

    rri: torch.Tensor
    rpi: torch.Tensor
    ppi: torch.Tensor
    joint: torch.Tensor
    rna_available: torch.Tensor
    protein_available: torch.Tensor


def context_structure(protocol: dict[str, np.ndarray], n: int, nrna: int,
                      device: torch.device, shuffled: bool = False) -> ContextStructure:
    """Build relation branches and availability from training edges alone."""
    rri, ppi = protocol["message_rri"], protocol["message_ppi"]
    rpi = protocol["shuffled_rpi"] if shuffled else protocol["message_rpi"]
    available = lambda edges: torch.as_tensor(np.bincount(edges[:, 0], minlength=n)[:nrna] > 0, device=device)
    return ContextStructure(mean_adjacency(rri, n, device), mean_adjacency(rpi, n, device, directed=True),
        mean_adjacency(ppi, n, device), mean_adjacency(np.concatenate([rri, rpi, ppi]), n, device),
        available(np.concatenate([rri, rri[:, ::-1]])), available(rpi))


class ContextTeacher(nn.Module):
    """Availability-gated sequence, RNA-neighbor and protein-neighbor views."""

    def __init__(self, rna_dim: int, protein_dim: int, hidden: int, layers: int,
                 dropout: float, mode: str = "gate", protein_view: bool = True) -> None:
        super().__init__()
        if mode not in {"gate", "mean", "rna_sage", "joint_sage"}:
            raise ValueError(mode)
        self.mode, self.protein_view, self.dropout = mode, protein_view, dropout
        self.rna_projection = nn.Linear(rna_dim, hidden)
        self.protein_projection = nn.Linear(protein_dim, hidden)
        self.rna_encoder = MeanSAGE(hidden, layers, dropout)
        self.protein_encoder = MeanSAGE(hidden, layers, dropout)
        self.rna_neighbor = nn.Linear(hidden, hidden, bias=False)
        self.protein_neighbor = nn.Linear(hidden, hidden, bias=False)
        self.gate = nn.Sequential(nn.Linear(3 * hidden + 2, hidden), nn.ReLU(), nn.Linear(hidden, 3))
        self.decoder = PairDecoder(hidden, dropout)

    def encode(self, rna: torch.Tensor, protein: torch.Tensor,
               structure: ContextStructure) -> tuple[torch.Tensor, torch.Tensor]:
        """Return RNA representations and diagnostic view weights."""
        nrna = len(rna)
        s, p = F.relu(self.rna_projection(rna)), F.relu(self.protein_projection(protein))
        base = torch.cat([s, p])
        if self.mode in {"rna_sage", "joint_sage"}:
            adjacency = structure.rri if self.mode == "rna_sage" else structure.joint
            return self.rna_encoder(base, adjacency)[:nrna], s.new_zeros((nrna, 3))
        r = F.relu(self.rna_neighbor(torch.sparse.mm(structure.rri, self.rna_encoder(base, structure.rri)))[:nrna])
        # Protein messages cannot include an RNA self projection, so absence is meaningful.
        p_only = torch.cat([s.new_zeros(s.shape), p])
        p = F.relu(self.protein_neighbor(torch.sparse.mm(structure.rpi, self.protein_encoder(p_only, structure.ppi)))[:nrna])
        protein_available = structure.protein_available & self.protein_view
        available = torch.stack([torch.ones_like(protein_available), structure.rna_available, protein_available], dim=1)
        r = r * structure.rna_available[:, None]
        p = p * protein_available[:, None]
        views = torch.stack([s, r, p], dim=1)
        if self.mode == "mean":
            weights = available.to(s.dtype) / available.sum(dim=1, keepdim=True)
        else:
            gate_input = torch.cat([s, r, p, available[:, 1:].to(s.dtype)], dim=1)
            weights = self.gate(gate_input).masked_fill(~available, -torch.inf).softmax(dim=1)
        z = (weights[:, :, None] * views).sum(dim=1)
        return F.dropout(z, self.dropout, self.training), weights


def bernoulli_distillation(student: torch.Tensor, teacher: torch.Tensor,
                           temperature: float) -> torch.Tensor:
    """KL(teacher || student), with stopped teacher gradients and T-squared scaling."""
    if temperature <= 0:
        raise ValueError("temperature must be positive")
    teacher = teacher.detach() / temperature
    student = student / temperature
    q = teacher.sigmoid()
    kl = q * (F.logsigmoid(teacher) - F.logsigmoid(student))
    kl += (1 - q) * (F.logsigmoid(-teacher) - F.logsigmoid(-student))
    return kl.mean() * temperature ** 2
