"""Source-controlled typed paths with query-specific evidence exclusion."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from itertools import product
from typing import Iterable

import numpy as np


@dataclass(frozen=True, order=True)
class WitnessPath:
    """One simple path and one explicit publication witness per constituent edge."""

    nodes: tuple[int, ...]
    relations: tuple[int, ...]
    witnesses: tuple[str, ...]

    @property
    def publications(self) -> tuple[str, ...]:
        """A publication used twice on one path consumes its budget only once."""
        return tuple(sorted(set(self.witnesses)))


class PublicationPaths:
    """Index verified RRI/RPI/RD witnesses; STRING alone cannot enter these paths."""

    def __init__(self, interactions: Iterable[dict], associations: Iterable[dict],
                 original_to_covered: dict[int, int], nrna: int, nprotein: int,
                 allowed_publications: set[str], max_paths: int) -> None:
        self.nrna = nrna
        self.disease_offset = nrna + nprotein
        self.max_paths = max_paths
        self.edges: dict[tuple[int,int], tuple[tuple[str,...],int]] = {}
        self.rna_neighbors: dict[int,set[int]] = {}
        self.protein_neighbors: dict[int,set[int]] = {}
        self.disease_rnas: dict[int,set[int]] = {}
        self.answer_publications: dict[tuple[int,int],set[str]] = {}
        for row in interactions:
            if row['a'] not in original_to_covered or row['b'] not in original_to_covered:
                continue
            a,b = original_to_covered[row['a']],original_to_covered[row['b']]
            pubs = tuple(sorted(set(row['publications']) & allowed_publications))
            if not pubs:
                continue
            if row['relation']=='rna_rna':
                relation=0
                self.rna_neighbors.setdefault(a,set()).add(b);self.rna_neighbors.setdefault(b,set()).add(a)
            elif row['relation']=='rna_protein':
                relation=1
                self.protein_neighbors.setdefault(a,set()).add(b);self.protein_neighbors.setdefault(b,set()).add(a)
            else:
                continue
            self.edges[tuple(sorted((a,b)))]=(pubs,relation)
        for row in associations:
            a,d = row['rna'],row['disease']
            self.answer_publications[(a,d)]=set(row['publications'])
            if row['split']!='train':
                continue
            pubs=tuple(sorted(set(row['publications']) & allowed_publications))
            if pubs:
                b=self.disease_offset+d
                self.edges[(a,b)]=(pubs,2)
                self.disease_rnas.setdefault(d,set()).add(a)

    def query(self, rna: int, disease: int, excluded: frozenset[str] = frozenset(),
              include_protein: bool = True, forbidden_associations: frozenset[tuple[int,int]] = frozenset()) -> tuple[WitnessPath,...]:
        """Bound witnesses by a label-independent hash after direct-answer removal."""
        target=self.disease_offset+disease; endpoints=self.disease_rnas.get(disease,set())
        candidates=[]
        for partner in sorted(self.rna_neighbors.get(rna,set()) & endpoints):
            if partner!=rna and (partner,disease) not in forbidden_associations:
                candidates.append((rna,partner,target))
        if include_protein:
            for protein in sorted(self.protein_neighbors.get(rna,set())):
                for partner in sorted(self.protein_neighbors.get(protein,set()) & endpoints):
                    if partner!=rna and (partner,disease) not in forbidden_associations:
                        candidates.append((rna,protein,partner,target))
        import heapq
        retained=[]
        seen=set()
        for nodes in candidates:
            if len(set(nodes))!=len(nodes):
                continue
            supports=[];relations=[]
            for a,b in zip(nodes,nodes[1:]):
                publications,relation=self.edges[tuple(sorted((a,b)))]
                permitted=tuple(p for p in publications if p not in excluded)
                if not permitted:
                    break
                # Bound alternative witnesses on one assertion before the Cartesian product.
                permitted=tuple(sorted(permitted,key=lambda p:sha256(p.encode()).digest())[:self.max_paths])
                supports.append(permitted);relations.append(relation)
            if len(supports)!=len(nodes)-1:
                continue
            for witnesses in product(*supports):
                path=WitnessPath(nodes,tuple(relations),tuple(witnesses))
                if path in seen:
                    continue
                key=int.from_bytes(sha256(repr(path).encode()).digest(),'big')
                entry=(-key,path)
                if len(retained)<self.max_paths:
                    heapq.heappush(retained,entry);seen.add(path)
                elif key < -retained[0][0]:
                    _,removed=heapq.heapreplace(retained,entry);seen.remove(removed);seen.add(path)
        return tuple(sorted(path for _,path in retained))


def publication_incidence(paths: tuple[WitnessPath,...], shuffled_seed: int | None = None) -> np.ndarray:
    """Build grouping metadata; the shuffle changes assignments, not just PMID names."""
    if not paths:
        return np.empty((0,0),dtype=np.float64)
    lists=[list(path.publications) for path in paths]
    if shuffled_seed is not None:
        flattened=[p for pubs in lists for p in pubs]
        np.random.default_rng(shuffled_seed).shuffle(flattened)
        offset=0
        for i,pubs in enumerate(lists):
            lists[i]=flattened[offset:offset+len(pubs)];offset+=len(pubs)
    publications=sorted({p for pubs in lists for p in pubs});index={p:i for i,p in enumerate(publications)}
    incidence=np.zeros((len(publications),len(paths)),dtype=np.float64)
    for j,pubs in enumerate(lists):
        for p in pubs:
            incidence[index[p],j]=1.
    return incidence


def budget_weights(scores: np.ndarray, incidence: np.ndarray) -> np.ndarray:
    """Solve the exact fractional publication packing and reject infeasible solutions."""
    from scipy.optimize import linprog
    scores=np.asarray(scores,dtype=np.float64)
    if not len(scores):
        return np.empty(0)
    if incidence.shape[1]!=len(scores) or not np.isfinite(scores).all() or np.any(scores<0):
        raise ValueError('invalid path scores or publication incidence')
    if np.any(incidence.sum(0)<1):
        raise ValueError('every path requires at least one publication')
    if np.all(incidence.sum(1)<=1):
        return np.ones(len(scores))
    if np.any(np.all(incidence>0,axis=1)):
        weights=np.zeros(len(scores));weights[int(np.argmax(scores))]=1
        return weights
    result=linprog(-scores,A_ub=incidence,b_ub=np.ones(len(incidence)),bounds=(0,1),method='highs')
    if not result.success:
        raise RuntimeError('publication budget solver failed: '+result.message)
    weights=np.clip(result.x,0,1)
    if np.max(incidence@weights,initial=0)>1+1e-7:
        raise RuntimeError('publication capacity violated')
    return weights
