"""Label expansion and training-query isolation without changing held-out candidates."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np


def expanded_protocol(data: dict[str, np.ndarray], protocol: dict[str, np.ndarray],
                      cohort: set[tuple[int, int]], seed: int, n_bins: int) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Preserve legacy query blocks and append strictly matched warm-only labels."""
    p={k:v.copy() for k,v in protocol.items()};warm=set(map(int,p['warm_nodes']))
    eligible={tuple(sorted(pair)) for pair in cohort if all(int(v) in warm for v in pair)}
    structure=p['message_rri'];p['message_rri']=structure[np.array([tuple(sorted(map(int,r))) not in eligible for r in structure])]
    n=int(p['train_labels'].sum());positive=p['train_pairs'][:n];negative=p['train_pairs'][n:]
    if len(negative)!=n or not np.all(p['train_labels'][:n]==1) or not np.all(p['train_labels'][n:]==0):raise ValueError('aligned candidate halves required')
    np.testing.assert_array_equal(positive[:,0],negative[:,0])
    legacy={tuple(sorted(map(int,r))) for r in positive}
    if not legacy<=eligible:raise ValueError('legacy positives outside warm evidence cohort')
    blocked={tuple(sorted(map(int,r))) for r in data['rri']}
    for phase in ['train','val','test']:
        blocked.update(tuple(sorted(map(int,r))) for r in p[phase+'_pairs'][p[phase+'_labels']==0])
    degree=p['degree'];subtypes=p['subtype_ids'];allowed=p['warm_nodes']
    boundaries=np.unique(np.quantile(degree[allowed],np.linspace(0,1,n_bins+1)))
    bins=np.searchsorted(boundaries[1:-1],degree,side='right');buckets: dict[tuple[int,int],list[int]]=defaultdict(list)
    for node in allowed:buckets[(int(subtypes[node]),int(bins[node]))].append(int(node))
    rng=np.random.default_rng(seed);extra_pos=[];extra_neg=[];shortfall=0
    for a,b in sorted(eligible-legacy):
        if rng.integers(2):a,b=b,a
        pool=buckets[(int(subtypes[b]),int(bins[b]))]
        choices=[v for v in pool if v!=a and tuple(sorted((a,v))) not in blocked]
        if not choices:shortfall+=1;continue
        v=int(rng.choice(choices));extra_pos.append((a,b));extra_neg.append((a,v));blocked.add(tuple(sorted((a,v))))
    pos=np.concatenate([positive,np.asarray(extra_pos,dtype=np.int64).reshape(-1,2)])
    neg=np.concatenate([negative,np.asarray(extra_neg,dtype=np.int64).reshape(-1,2)])
    p['legacy_train_pairs']=p['train_pairs'];p['legacy_train_labels']=p['train_labels']
    p['expanded_train_pairs']=np.concatenate([pos,neg]);p['expanded_train_labels']=np.r_[np.ones(len(pos)),np.zeros(len(pos))].astype(np.float32)
    p['supervised_positive']=pos
    meta={'eligible_warm_evidence_pairs':len(eligible),'legacy_positives':n,'expanded_positives':len(pos),
          'extra_retained':len(extra_pos),'extra_shortfall':shortfall,'message_edges_before':len(structure),
          'message_edges_after':len(p['message_rri']),'negative_matching_degree':'unchanged original structure degree bins',
          'validation_test_candidates_unchanged':True}
    return p,meta


def sample_cold_heads(pairs: np.ndarray, warm_nodes: np.ndarray, fraction: float,
                      rng: np.random.Generator) -> tuple[np.ndarray,np.ndarray]:
    """Keep each observed/negative query block together under the same node mask."""
    if not 0<fraction<=1:raise ValueError('head mask fraction must be in (0,1]')
    if len(pairs)%2 or len(pairs)==0:raise ValueError('nonempty paired candidate halves required')
    n=len(pairs)//2;np.testing.assert_array_equal(pairs[:n,0],pairs[n:,0])
    mask=warm_nodes[rng.random(len(warm_nodes))<fraction]
    if not np.isin(pairs[:n,0],mask).any():mask=np.unique(np.r_[mask,rng.choice(pairs[:n,0])])
    selected=np.flatnonzero(np.isin(pairs[:n,0],mask))
    return mask,np.r_[selected,selected+n]


def isolate_heads(edges: np.ndarray, masked_nodes: np.ndarray) -> np.ndarray:
    """Drop every edge touching a sampled training mask, in both directions."""
    return edges[~np.isin(edges,masked_nodes).any(axis=1)]
