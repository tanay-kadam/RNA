"""RNA/disease prediction with learned, publication-budgeted graph evidence."""
from __future__ import annotations

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from src.graph.publication_paths import WitnessPath,budget_weights,publication_incidence


class PublicationDiseaseModel(nn.Module):
    """Shared feature scorer and typed-path scorer; PMIDs never enter learned features."""

    def __init__(self,rna_dim: int,protein_dim: int,disease_dim: int,hidden: int,dropout: float) -> None:
        super().__init__()
        self.rna=nn.Linear(rna_dim,hidden);self.protein=nn.Linear(protein_dim,hidden);self.disease=nn.Linear(disease_dim,hidden)
        self.relation=nn.Embedding(3,hidden)
        self.base=nn.Sequential(nn.Linear(2*hidden,hidden),nn.ReLU(),nn.Dropout(dropout),nn.Linear(hidden,1))
        self.path=nn.Sequential(nn.Linear(4*hidden+1,hidden),nn.ReLU(),nn.Dropout(dropout),nn.Linear(hidden,1))

    def encode(self,rna: torch.Tensor,protein: torch.Tensor,disease: torch.Tensor) -> torch.Tensor:
        """Keep node-type projections separate, then use a common feature space."""
        return torch.cat([F.relu(self.rna(rna)),F.relu(self.protein(protein)),F.relu(self.disease(disease))])

    def score(self,z: torch.Tensor,rna: int,disease_node: int,paths: tuple[WitnessPath,...],
              budgeted: bool,shuffled_seed: int | None = None) -> torch.Tensor:
        """The LP optimum has an envelope subgradient equal to its selected weights."""
        a,b=z[rna],z[disease_node];base=self.base(torch.cat([a,b])).squeeze(-1)
        if not paths:
            return base
        contexts=[]
        for path in paths:
            middle=z[list(path.nodes[1:-1])].mean(0)
            relation=self.relation(torch.tensor(path.relations,device=z.device)).mean(0)
            contexts.append(torch.cat([a,b,middle,relation,z.new_tensor([len(path.relations)])]))
        scores=F.softplus(self.path(torch.stack(contexts)).squeeze(-1))
        if budgeted:
            incidence=publication_incidence(paths,shuffled_seed)
            weights=budget_weights(scores.detach().double().cpu().numpy(),incidence)
            alpha=torch.as_tensor(weights,dtype=scores.dtype,device=z.device)
        else:
            alpha=torch.ones_like(scores)
        return base+(scores*alpha).sum()

    def score_batch(self,z: torch.Tensor,pairs: torch.Tensor,disease_offset: int,
                    paths: list[tuple[WitnessPath,...]],budgeted: bool,shuffled_seed: int | None = None) -> torch.Tensor:
        """Vectorize neural path scoring while keeping independent per-query budgets."""
        a,b=z[pairs[:,0]],z[pairs[:,1]+disease_offset]
        base=self.base(torch.cat([a,b],dim=1)).squeeze(-1)
        flat=[(i,path) for i,group in enumerate(paths) for path in group]
        if not flat:return base
        indices=torch.tensor([i for i,_ in flat],device=z.device)
        middle_ids=torch.tensor([[p.nodes[1],p.nodes[2] if len(p.nodes)==4 else p.nodes[1]] for _,p in flat],device=z.device)
        middle_mask=z.new_tensor([[1.,1.] if len(p.nodes)==4 else [1.,0.] for _,p in flat])
        middle=(z[middle_ids]*middle_mask[:,:,None]).sum(1)/middle_mask.sum(1,keepdim=True)
        rel_ids=torch.tensor([list(p.relations)+[0]*(3-len(p.relations)) for _,p in flat],device=z.device)
        rel_mask=z.new_tensor([[1.]*len(p.relations)+[0.]*(3-len(p.relations)) for _,p in flat])
        relation=(self.relation(rel_ids)*rel_mask[:,:,None]).sum(1)/rel_mask.sum(1,keepdim=True)
        lengths=z.new_tensor([[len(p.relations)] for _,p in flat])
        scores=F.softplus(self.path(torch.cat([a[indices],b[indices],middle,relation,lengths],dim=1)).squeeze(-1))
        alpha=np.ones(len(flat),dtype=np.float32);offset=0
        if budgeted:
            detached=scores.detach().double().cpu().numpy()
            for i,group in enumerate(paths):
                if group:
                    # Stable per-query shuffle is independent of score batching and labels.
                    seed=None if shuffled_seed is None else shuffled_seed+int(pairs[i,0])*100003+int(pairs[i,1])
                    alpha[offset:offset+len(group)]=budget_weights(detached[offset:offset+len(group)],publication_incidence(group,seed))
                offset+=len(group)
        contribution=torch.zeros_like(base).index_add(0,indices,scores*torch.as_tensor(alpha,device=z.device))
        return base+contribution


class RelationalDiseaseGNN(nn.Module):
    """Two relation-specific mean aggregation layers without learned entity IDs."""

    def __init__(self,rna_dim: int,protein_dim: int,disease_dim: int,hidden: int,dropout: float) -> None:
        super().__init__()
        self.features=PublicationDiseaseModel(rna_dim,protein_dim,disease_dim,hidden,dropout)
        self.self_layers=nn.ModuleList([nn.Linear(hidden,hidden) for _ in range(2)])
        self.relations=nn.ModuleList([nn.ModuleList([nn.Linear(hidden,hidden,bias=False) for _ in range(3)]) for _ in range(2)])
        self.dropout=dropout

    def encode(self,rna: torch.Tensor,protein: torch.Tensor,disease: torch.Tensor,adjacency: list[torch.Tensor]) -> torch.Tensor:
        """Adjacency contains permitted training witnesses and omits every target assertion."""
        z=self.features.encode(rna,protein,disease)
        for self_layer,transforms in zip(self.self_layers,self.relations):
            z=F.dropout(F.relu(self_layer(z)+sum(torch.sparse.mm(adj,transform(z)) for adj,transform in zip(adjacency,transforms))),p=self.dropout,training=self.training)
        return z

    def score(self,z: torch.Tensor,pairs: torch.Tensor,disease_offset: int) -> torch.Tensor:
        """Use the same feature decoder family as the path model."""
        return self.features.base(torch.cat([z[pairs[:,0]],z[pairs[:,1]+disease_offset]],dim=1)).squeeze(-1)
