"""Independent ranking metrics for recorded complete RNA candidate vectors."""
from __future__ import annotations

import numpy as np


def average_precision(labels: np.ndarray,scores: np.ndarray) -> float:
    """Integrate precision at distinct score thresholds, including exact ties."""
    labels=np.asarray(labels,dtype=np.int64);scores=np.asarray(scores)
    if len(labels)!=len(scores) or not np.isfinite(scores).all() or not set(np.unique(labels))<={0,1}:
        raise ValueError('invalid binary ranking vectors')
    positives=int(labels.sum())
    if not positives:raise ValueError('AP requires at least one observed positive')
    order=np.argsort(-scores,kind='stable');y=labels[order];s=scores[order]
    ends=np.r_[np.flatnonzero(s[1:]!=s[:-1]),len(s)-1]
    tp=np.cumsum(y)[ends];increments=np.diff(np.r_[0,tp])
    return float(np.sum((increments/positives)*(tp/(ends+1))))


def disease_metrics(scores: np.ndarray,diseases: np.ndarray,associations: list[dict],phase: str) -> dict:
    """Recompute AP/MRR/Hits from saved predictions with a separate implementation."""
    rows=[]
    for values,disease in zip(scores,diseases):
        disease=int(disease);training={r['rna'] for r in associations if r['disease']==disease and r['split']=='train'}
        positive={r['rna'] for r in associations if r['disease']==disease and r['split']==phase}
        candidates=np.array([i for i in range(len(values)) if i not in training]);labels=np.isin(candidates,list(positive)).astype(int)
        chosen=values[candidates];negative=chosen[labels==0]
        ranks=np.array([1+np.count_nonzero(negative>value)+.5*np.count_nonzero(negative==value) for value in chosen[labels==1]])
        if not len(ranks):raise ValueError('eligible disease lacks evaluation positives')
        rows.append({'disease':disease,'ap':average_precision(labels,chosen),'mrr':float(np.mean(1/ranks)),
            'hits10':float(np.mean(ranks<=10)),'positives':int(labels.sum()),'candidates':len(candidates)})
    return {'macro_ap':float(np.mean([r['ap'] for r in rows])),'macro_mrr':float(np.mean([r['mrr'] for r in rows])),'per_disease':rows}


def paired_interval(differences: np.ndarray,replicates: int,seed: int) -> list[float]:
    """Bootstrap paired diseases after averaging the matched seed differences."""
    values=np.asarray(differences).mean(0)
    rng=np.random.default_rng(seed)
    means=np.array([values[rng.integers(len(values),size=len(values))].mean() for _ in range(replicates)])
    return list(map(float,np.quantile(means,[.025,.975])))
