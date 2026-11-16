"""Recompute pilot metrics and run fixed-checkpoint support stress diagnostics."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
from scipy.special import expit
from sklearn.metrics import average_precision_score,roc_auc_score
import torch
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_one_week_tests import (digest,write_json,load_shared,reduced_features,pair_features,select_trials)
from src.models.one_week import SupportPredictor,block_difference
from src.models.rna_pairing import SeedEvidence
from src.utils import set_seed,setup_logging,get_logger

LOG=get_logger(__name__)


def support_signals(z: np.ndarray, pairs: np.ndarray, support: np.ndarray, bank: SeedEvidence,
                    prior: torch.nn.Module, mean: np.ndarray, std: np.ndarray,
                    device: torch.device) -> np.ndarray:
    """Rebuild adaptation covariates without using query outcomes."""
    a=z[pairs[:,1]];b=z[support]
    cos=(a[:,None]*b).sum(-1)/(np.linalg.norm(a,axis=-1)[:,None]*np.linalg.norm(b,axis=-1)).clip(1e-6)
    distances=np.abs(a[:,None]-b).mean(-1)
    sq=np.array([[int(h),int(s)] for h,ss in zip(pairs[:,0],support) for s in ss])
    with torch.no_grad():sp=prior(torch.as_tensor((pair_features(z,sq,bank)-mean)/std,device=device)).cpu().numpy().reshape(len(pairs),-1)
    sc=bank.features(sq)[0].reshape(len(pairs),support.shape[1],12);qc=bank.features(pairs)[0]
    return np.stack([cos,np.exp(-distances),expit(sp),np.tanh(np.abs(sc[:,:,:4]-qc[:,None,:4]).mean(-1)),
        np.tanh(sc[:,:,:4].mean(-1)),np.ones_like(cos)],-1).astype(np.float32)


def stress(cfg: dict, folder: Path) -> dict:
    """Replay clean predictions before testing foreign/redundant support replacement."""
    from src.models.one_week import PairScorer
    data,saved,p,_=load_shared(cfg);device=torch.device(cfg['training']['device']);tc=cfg['training'];fc=cfg['fewshot']
    episodes=json.loads((folder/'episodes.json').read_text());base=dict(np.load(folder/'predictions.npz'))
    bank=SeedEvidence(saved['sequences'],saved['arms'],1022,3,cfg['seed']);z=reduced_features(data,p['warm_nodes'],tc['pca_components'],cfg['seed'])
    raw=pair_features(z,p['train_pairs'],bank);mean,std=raw.mean(0),raw.std(0);std[std<1e-6]=1
    prior=PairScorer(raw.shape[1],tc['hidden'],tc['dropout']).to(device);prior.load_state_dict(torch.load(folder/'prior.pt',weights_only=False));prior.eval()
    forbidden={tuple(sorted(map(int,r))) for r in data['rri']};warm=p['warm_nodes'];rng=np.random.default_rng(cfg['seed']+102)
    trials=json.loads((folder/'trials.json').read_text());rows=[];predictions={};max_replay=0.
    for phase in ['val','test']:
        items=episodes[phase];pairs=np.array([[e['head'],q] for e in items for q in e['query']])
        support=np.array([e['support'] for e in items for _ in e['query']]);y=base[phase+'_labels'];priorvalues=base[phase+'_prior']
        with torch.no_grad():replayed=prior(torch.as_tensor((pair_features(z,pairs,bank)-mean)/std,device=device)).cpu().numpy()
        np.testing.assert_allclose(replayed,priorvalues,rtol=1e-5,atol=1e-5)
        replaced=support.copy();redundant=support.copy();redundant[:,1:]=support[:,:1]
        for head in np.unique(pairs[:,0]):
            ids=np.flatnonzero(pairs[:,0]==head);old=int(support[ids[0],0]);pool=warm[data['subtypes'][warm]==data['subtypes'][old]]
            valid=[int(v) for v in pool if v!=head and tuple(sorted((int(head),int(v)))) not in forbidden]
            if not valid:raise ValueError('no eligible foreign support for stress test')
            replaced[ids,0]=rng.choice(valid)
        signals={name:torch.as_tensor(support_signals(z,pairs,s,bank,prior,mean,std,device),device=device)
            for name,s in [('clean',support),('foreign_first',replaced),('all_redundant',redundant)]}
        for budget in [b for b in fc['budgets'] if b]:
            mask=torch.arange(max(fc['budgets']),device=device).unsqueeze(0).expand(len(pairs),-1)<budget
            for mode in fc['modes']:
                decay=select_trials([r for r in trials if r['budget']==budget],mode)
                for seed in tc['seeds']:
                    model=SupportPredictor(6,1 if mode=='shrinkage' else tc['hidden'],mode).to(device)
                    model.load_state_dict(torch.load(folder/f'{mode}_{budget}_{decay}_{seed}.pt',weights_only=False));model.eval()
                    with torch.no_grad():
                        for condition,sig in signals.items():
                            v=model(torch.as_tensor(priorvalues,device=device),sig,mask).cpu().numpy()
                            if condition=='clean':
                                np.testing.assert_allclose(v,base[f'{mode}_{budget}_{seed}_{phase}'],rtol=1e-5,atol=1e-5)
                                max_replay=max(max_replay,float(np.max(np.abs(v-base[f'{mode}_{budget}_{seed}_{phase}']))))
                            predictions[f'{phase}_{mode}_{budget}_{seed}_{condition}']=v
                            rows.append({'phase':phase,'mode':mode,'budget':budget,'seed':seed,'condition':condition,'ap':float(average_precision_score(y,v))})
        predictions[phase+'_labels']=y
    np.savez_compressed(folder/'stress_predictions.npz',**predictions)
    result={'status':'complete','rows':rows,'maximum_clean_replay_error':max_replay,
        'definition':'foreign_first replaces one known support with a same-type unreported warm partner; all_redundant repeats the first support',
        'limitation':'synthetic corruption and repetition; unreported partners are not confirmed noninteractions; no new fit or selection on stress results'}
    write_json(folder/'stress.json',result);return result


def verify(cfg: dict, leakcfg: dict) -> dict[str,Any]:
    """Recalculate all reported metrics from saved prediction arrays and check splits."""
    root=ROOT/cfg['results_dir']/cfg['run_name'];leakroot=ROOT/leakcfg['results_dir']/leakcfg['run_name']
    checks=[];hashes={}
    for task in ['region','specificity','fewshot','leakage','casrx']:
        folder=(leakroot if task=='leakage' else root)/task
        summary=json.loads((folder/'summary.json').read_text());pred=dict(np.load(folder/'predictions.npz'))
        for key,wanted in json.loads((folder/'manifest.json').read_text())['code_sha256'].items():
            if digest(ROOT/key)!=wanted:raise ValueError('source changed after run '+key)
        hashes[task]={f.name:digest(f) for f in folder.iterdir() if f.name in ['summary.json','manifest.json','selection.json','predictions.npz','audit.json','eligibility.json']}
        for row in summary['results']:
            for phase in ['val','test']:
                if task=='region':key=f"{row['mode']}_{row['seed']}_{phase}";labels=pred[phase+'_labels'];reported=row[phase]
                elif task=='specificity':
                    scores=pred[f"{row['mode']}_{row['seed']}_{phase}_blocks"];d=block_difference(scores)
                    accuracy=float((d>0).mean()+.5*(d==0).mean());np.testing.assert_allclose(accuracy,row[phase]['block_accuracy'],rtol=0,atol=1e-10)
                    key=f"{row['mode']}_{row['seed']}_{phase}_candidates"
                    cohort=np.load(root/'region'/'cohort.npz');labels=cohort[phase+'_labels'];reported=row[phase]
                elif task=='fewshot':
                    key=f"{row['mode']}_{row['budget']}_{row['seed']}_{phase}";labels=pred[phase+'_labels'];reported=row[phase]
                elif task=='leakage':key=f"{row['split']}_{row['mode']}_{row['seed']}_{phase}";labels=pred[row['split']+'_'+phase+'_labels'];reported=row[phase]
                else:
                    labels=pred[f"{row['test_context']}_{phase}_labels"]
                    values=np.zeros_like(labels) if row['mode']=='zero' else pred[f"{row['test_context']}_{row['mode']}_{row['seed']}_{phase}"]
                    np.testing.assert_allclose(float(np.abs(values-labels).mean()),row[phase+'_mae'],rtol=0,atol=1e-7);continue
                values=pred[key]
                np.testing.assert_allclose(average_precision_score(labels,values),reported['ap'],rtol=0,atol=1e-10)
                np.testing.assert_allclose(roc_auc_score(labels,values),reported['auroc'],rtol=0,atol=1e-10)
        checks.append(task+' saved prediction metrics reproduced')
    episodes=json.loads((root/'fewshot'/'episodes.json').read_text());headsets={ph:{e['head'] for e in items} for ph,items in episodes.items()}
    assert not(headsets['train']&headsets['val'] or headsets['train']&headsets['test'] or headsets['val']&headsets['test'])
    for items in episodes.values():
        for e in items:assert not(set(e['support'])&set(e['query']))
    checks.append('fewshot head splits and support/query disjointness checked')
    groups=np.load(leakroot/'leakage'/'relations.npz')['combined_groups'];p=np.load(leakroot/'leakage'/'combined_protocol.npz')
    phases={ph:set(groups[p[ph+'_nodes']]) for ph in ['warm','val','test']}
    assert not(phases['warm']&phases['val'] or phases['warm']&phases['test'] or phases['val']&phases['test'])
    checks.append('combined leakage components do not cross new node partitions')
    parts=np.load(root/'casrx'/'gene_partitions.npz');assert not(set(parts['train'])&set(parts['val']) or set(parts['train'])&set(parts['test']) or set(parts['val'])&set(parts['test']))
    checks.append('CasRx gene partitions disjoint')
    return {'status':'verified','checks':checks,'artifacts_sha256':hashes,'limitation':'same-author scripted replay and arithmetic checks, not independent review'}


def main() -> None:
    """Run stress diagnostics or final saved-artifact verification."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--leakage-config');parser.add_argument('--stress',action='store_true');args=parser.parse_args()
    cfg=yaml.safe_load((ROOT/args.config).read_text());cfg['_config_path']=args.config;set_seed(cfg['seed']);torch.set_num_threads(cfg['training']['threads'])
    root=ROOT/cfg['results_dir']/cfg['run_name'];setup_logging('INFO',log_file=root/'verify.log')
    if args.stress:result=stress(cfg,root/'fewshot')
    else:
        lc=yaml.safe_load((ROOT/args.leakage_config).read_text());result=verify(cfg,lc);write_json(root/'verification.json',result)
    print(json.dumps({'status':result['status'],'mode':'stress' if args.stress else 'verify'}))


if __name__=='__main__':main()
