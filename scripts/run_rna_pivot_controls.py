"""Stronger optimization controls for the completed RNA diagnostics."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import torch
import yaml

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.models.pivot_diagnostics import binary_state_features, conditional_log_prob
from src.utils import get_logger, set_seed, setup_logging

LOG=get_logger(__name__)


def save_json(path: Path, record: Any) -> None:
    """Write strict result records."""
    path.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


def main() -> None:
    """Smoke, fit deterministic controls on CUDA, and preserve replay evidence."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args()
    path=ROOT/args.config;cfg=yaml.safe_load(path.read_text());parent=yaml.safe_load((ROOT/cfg['parent_config']).read_text());set_seed(cfg['seed']);torch.set_num_threads(4)
    if not torch.cuda.is_available():raise RuntimeError('CUDA required')
    base=ROOT/parent['paths']['results_dir'];out=ROOT/cfg['output_dir'];out.mkdir(exist_ok=False)
    setup_logging('INFO',log_file=out/'run.log')
    state,feature=binary_state_features(3,2);size=torch.tensor(state.sum(1),device='cuda',dtype=torch.long)
    logp=conditional_log_prob(torch.zeros((1,8),device='cuda',dtype=torch.float64),size)
    torch.testing.assert_close(logp[:,size==2].exp().sum(1),torch.ones(1,device='cuda',dtype=torch.float64))
    a=torch.eye(3,device='cuda',dtype=torch.float64);torch.testing.assert_close(torch.linalg.pinv(a)@a,a)
    save_json(out/'smoke.json',{'status':'passed','device':torch.cuda.get_device_name(0),'normalization_and_linear_solve':True})
    save_json(out/'execution_manifest.json',{'command':sys.argv,'config':cfg,'files_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,ROOT/cfg['parent_config'],ROOT/cfg['design_file'],Path(__file__),base/'contacts.npz',base/'folding.npz']},'torch':torch.__version__,'device':torch.cuda.get_device_name(0)})
    data=np.load(base/'contacts.npz');hist=data['hist'];n=len(data['vocabulary']);bins=hist.shape[2]
    states_np,_=binary_state_features(n,1);states=torch.tensor(states_np,device='cuda',dtype=torch.float64);sizes=torch.tensor(states_np.sum(1),device='cuda',dtype=torch.long)
    train=torch.tensor(hist[0,0],device='cuda',dtype=torch.float64);val=torch.tensor(hist[0,1],device='cuda',dtype=torch.float64)
    contacts={};probabilities={}
    for order in [1,2,3]:
        _,f=binary_state_features(n,order);extra=torch.tensor(f[:,n:],device='cuda',dtype=torch.float64);candidates=[]
        for regularization in cfg['contact_regularization']:
            bias=torch.nn.Parameter(torch.zeros((bins,n),device='cuda',dtype=torch.float64));theta=torch.nn.Parameter(torch.zeros(extra.shape[1],device='cuda',dtype=torch.float64))
            optimizer=torch.optim.LBFGS([bias,theta],lr=1.0,max_iter=cfg['contact_max_iterations'],tolerance_grad=cfg['contact_gradient_tolerance'],tolerance_change=1e-12,line_search_fn='strong_wolfe')
            evaluations=[0]
            def closure():
                optimizer.zero_grad();lp=conditional_log_prob(bias@states.T+(extra@theta)[None,:],sizes)
                objective=-(train*lp).sum()/train.sum()+regularization*(bias.square().sum()+theta.square().sum())/2
                objective.backward();evaluations[0]+=1;return objective
            optimizer.step(closure);objective=closure()
            with torch.no_grad():
                lp=conditional_log_prob(bias@states.T+(extra@theta)[None,:],sizes)
                value=float((-(val*lp).sum()/val.sum()).item())
            filename=f'contacts_order{order}_lambda{regularization}.pt';torch.save({'bias':bias.detach().cpu(),'theta':theta.detach().cpu()},out/filename)
            candidates.append({'regularization':regularization,'validation_nll':value,'objective':float(objective.item()),'gradient_max':max(float(p.grad.abs().max().item()) if p.numel() else 0 for p in [bias,theta]),'function_evaluations':evaluations[0],'checkpoint':filename})
        winner=min(candidates,key=lambda x:x['validation_nll']);saved=torch.load(out/winner['checkpoint'],weights_only=True)
        with torch.no_grad():lp=conditional_log_prob(saved['bias'].cuda()@states.T+(extra@saved['theta'].cuda())[None,:],sizes).cpu().numpy()
        probabilities[f'order{order}']=lp
        replay=float(-(hist[0,1]*lp).sum()/hist[0,1].sum());assert abs(replay-winner['validation_nll'])<1e-9
        contacts[str(order)]={'selected':winner,'candidates':candidates,'test_nll':{name:float(-(hist[index,2]*lp).sum()/hist[index,2].sum()) for name,index in [('dmso',0),('actd',1)]}}
        LOG.info('Contact order %d selected lambda=%s validation=%.6f gradient=%.3g',order,winner['regularization'],replay,winner['gradient_max'])
    np.savez_compressed(out/'contact_probabilities.npz',**probabilities)
    save_json(out/'contacts.json',contacts)
    data=np.load(base/'folding.npz');scales=np.load(base/'gpu'/'folding_normalization.npz');tensors={}
    for role in ['train','validation','test']:
        x=np.where(np.isfinite(data[role+'_x']),data[role+'_x'],scales['xmean']);x=(x-scales['xmean'])/scales['xscale']
        tensors[role]=torch.tensor(np.column_stack([np.ones(len(x)),x]),device='cuda',dtype=torch.float64)
    y=torch.tensor((data['train_y']-scales['ymean'])/scales['yscale'],device='cuda',dtype=torch.float64)
    gram=tensors['train'].T@tensors['train']/len(y);rhs=tensors['train'].T@y/len(y)
    penalty=torch.eye(gram.shape[0],device='cuda',dtype=torch.float64);penalty[0,0]=0;candidates=[]
    for regularization in cfg['folding_ridge_regularization']:
        beta=torch.linalg.pinv(gram+regularization*penalty,rtol=1e-12)@rhs
        pred=(tensors['validation']@beta).cpu().numpy()*scales['yscale']+scales['ymean'];error=abs(pred-data['validation_y']);groups=data['validation_group']
        metric=float(np.mean([error[groups==g].mean() for g in np.unique(groups)]));filename=f'folding_ridge_lambda{regularization}.pt';torch.save(beta.cpu(),out/filename)
        candidates.append({'regularization':regularization,'validation_macro_mae':metric,'checkpoint':filename})
    winner=min(candidates,key=lambda x:x['validation_macro_mae']);beta=torch.load(out/winner['checkpoint'],weights_only=True).cuda();pred=(tensors['test']@beta).cpu().numpy()*scales['yscale']+scales['ymean']
    errors=abs(pred-data['test_y']);group_mae={str(data['groups'][g]):float(errors[data['test_group']==g].mean()) for g in np.unique(data['test_group'])}
    folding={'selected':winner,'candidates':candidates,'test_macro_mae':float(np.mean(list(group_mae.values()))),'test_by_condition':group_mae}
    np.savez_compressed(out/'folding_ridge_predictions.npz',prediction=pred,target=data['test_y'],group=data['test_group'])
    save_json(out/'folding.json',folding)
    LOG.info('Folding exact ridge selected lambda=%s test MAE=%.8f',winner['regularization'],folding['test_macro_mae'])
    save_json(out/'summary.json',{'status':'completed','device':torch.cuda.get_device_name(0),'contact_fits':12,'folding_fits':4,'stage':'post-pilot optimization controls; original claim scopes unchanged'})
    (out/'links_report.txt').write_text(f'Parent sources and receipts: {parent["paths"]["results_dir"]}/links_report.txt\n')


if __name__=='__main__':main()
