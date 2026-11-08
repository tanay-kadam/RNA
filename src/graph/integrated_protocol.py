"""Training-only sequence partitions and ontology features for the integrated study."""
from __future__ import annotations

import numpy as np


def ontology_features(disease_ids: list[str], parents: dict[str,list[str]], dimension: int) -> np.ndarray:
    """Hash ontology ancestors, never similarities derived from association labels."""
    from hashlib import sha256
    result=np.zeros((len(disease_ids),dimension),dtype=np.float32)
    for i,disease in enumerate(disease_ids):
        stack=[disease];seen=set()
        while stack:
            term=stack.pop()
            if term in seen:continue
            seen.add(term);stack.extend(parents.get(term,[]))
        for term in seen:
            h=sha256(term.encode()).digest();index=int.from_bytes(h[:4],'little')%dimension
            result[i,index]+=1 if h[4]%2 else -1
        norm=np.linalg.norm(result[i])
        if norm:result[i]/=norm
    return result


def encoder_protocol(interactions: list[dict], original_to_covered: dict[int,int], sequence_groups: np.ndarray,
                     all_known_rri: np.ndarray, subtypes: np.ndarray, heldout_publications: set[str],
                     validation_fraction: float, supervised_fraction: float, seed: int) -> dict[str,np.ndarray]:
    """Use only permitted witnesses and keep complete sequence groups out of training."""
    rng=np.random.default_rng(seed)
    groups=np.unique(sequence_groups);rng.shuffle(groups)
    val_groups=set(groups[:max(1,int(len(groups)*validation_fraction))])
    val_nodes=np.flatnonzero(np.isin(sequence_groups,list(val_groups)));warm=np.flatnonzero(~np.isin(sequence_groups,list(val_groups)))
    validation=set(map(int,val_nodes));eligible=set()
    for row in interactions:
        if row['relation']!='rna_rna' or not (set(row['publications'])-heldout_publications):continue
        if row['a'] not in original_to_covered or row['b'] not in original_to_covered:continue
        a,b=original_to_covered[row['a']],original_to_covered[row['b']]
        if a<len(sequence_groups) and b<len(sequence_groups) and a!=b:eligible.add(tuple(sorted((a,b))))
    warm_pairs=np.array(sorted(p for p in eligible if not(set(p)&validation)),dtype=np.int64).reshape(-1,2)
    val_positive=np.array(sorted(p for p in eligible if bool(set(p)&validation)),dtype=np.int64).reshape(-1,2)
    rng.shuffle(warm_pairs);n=int(len(warm_pairs)*supervised_fraction)
    positive=warm_pairs[:n];message=warm_pairs[n:]
    for row in val_positive:
        if int(row[0]) not in validation:row[:]=row[::-1]
    blocked={tuple(sorted(map(int,p))) for p in all_known_rri}
    def matched(pairs: np.ndarray,allowed: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
        positives=[];negatives=[]
        pools={s:allowed[subtypes[allowed]==s] for s in np.unique(subtypes)}
        for a,b in pairs:
            pool=pools[subtypes[b]]
            if not len(pool):continue
            picked=None
            for candidate in rng.permutation(pool):
                pair=tuple(sorted((int(a),int(candidate))))
                if a!=candidate and pair not in blocked:
                    picked=int(candidate);blocked.add(pair);break
            if picked is not None:positives.append((a,b));negatives.append((a,picked))
        return np.array(positives,dtype=np.int64).reshape(-1,2),np.array(negatives,dtype=np.int64).reshape(-1,2)
    tp,tn=matched(positive,warm);vp,vn=matched(val_positive,warm)
    if not min(len(tp),len(vp)):raise ValueError('empty encoder development supervision')
    return {'train_pairs':np.concatenate([tp,tn]),'train_labels':np.r_[np.ones(len(tp)),np.zeros(len(tn))].astype(np.float32),
        'validation_pairs':np.concatenate([vp,vn]),'validation_labels':np.r_[np.ones(len(vp)),np.zeros(len(vn))].astype(np.float32),
        'message':message,'warm_nodes':warm,'validation_nodes':val_nodes}


def mean_adjacency(edges: np.ndarray,n: int,device: str) -> object:
    """Build a row-normalized undirected sparse mean without added self loops."""
    import torch
    if len(edges):
        arcs=np.concatenate([edges,edges[:,::-1]])
        degree=np.bincount(arcs[:,0],minlength=n)
        values=1/np.maximum(degree[arcs[:,0]],1)
    else:
        arcs=np.empty((0,2),dtype=np.int64);values=np.empty(0)
    return torch.sparse_coo_tensor(torch.tensor(arcs.T,dtype=torch.long,device=device),
        torch.tensor(values,dtype=torch.float32,device=device),(n,n)).coalesce()
