"""Run bounded, CUDA-required real-data diagnostics with checkpoint replay."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import platform
import sys
from typing import Any

import numpy as np
import torch
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.models.pivot_diagnostics import ForecastRegressor, binary_state_features, conditional_log_prob
from src.utils import get_logger, set_seed, setup_logging

LOG=get_logger(__name__)


def digest(path: Path) -> str:
    """Hash immutable execution inputs."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Persist machine-readable records without NaN extensions."""
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def fit_contacts(data: np.lib.npyio.NpzFile, cfg: dict[str,Any], out: Path, smoke: bool) -> dict[str,Any]:
    """Compare exactly normalized order-1/2/3 models on fixed count histograms."""
    hist=data['hist']; n=len(data['vocabulary']); bins=hist.shape[2]
    state_np,_=binary_state_features(n,1)
    states=torch.tensor(state_np,device='cuda',dtype=torch.float64)
    sizes=torch.tensor(state_np.sum(1),device='cuda',dtype=torch.long)
    train=torch.tensor(hist[0,0],device='cuda',dtype=torch.float64)
    validation=torch.tensor(hist[0,1],device='cuda',dtype=torch.float64)
    if train.sum()==0 or validation.sum()==0:
        raise ValueError('empty contact train/validation data')
    seeds=cfg['training']['seeds'][:1] if smoke else cfg['training']['seeds']
    predictions={}; selected=[]
    for order in [1,2,3]:
        _,feature_np=binary_state_features(n,order)
        extra=torch.tensor(feature_np[:,n:],device='cuda',dtype=torch.float64)
        for seed in seeds:
            candidates=[]
            for lr in cfg['training']['learning_rates'][:1] if smoke else cfg['training']['learning_rates']:
                for wd in cfg['training']['weight_decays'][:1] if smoke else cfg['training']['weight_decays']:
                    set_seed(seed)
                    bias=torch.nn.Parameter(torch.randn((bins,n),device='cuda',dtype=torch.float64)*.001)
                    theta=torch.nn.Parameter(torch.randn((extra.shape[1],),device='cuda',dtype=torch.float64)*.001)
                    optimizer=torch.optim.Adam([bias,theta],lr=lr,weight_decay=wd)
                    best=float('inf'); best_state=None; best_epoch=0; curve=[]
                    epochs=3 if smoke else cfg['training']['epochs']
                    for epoch in range(1,epochs+1):
                        optimizer.zero_grad()
                        energy=bias@states.T+(extra@theta)[None,:]
                        logp=conditional_log_prob(energy,sizes)
                        loss=-(train*logp).sum()/train.sum()
                        if not torch.isfinite(loss):
                            raise RuntimeError('nonfinite contact loss')
                        loss.backward();optimizer.step()
                        if epoch%10==0 or epoch==epochs:
                            with torch.no_grad():
                                lp=conditional_log_prob(bias@states.T+(extra@theta)[None,:],sizes)
                                value=float((-(validation*lp).sum()/validation.sum()).item())
                            curve.append({'epoch':epoch,'train_nll':float(loss.item()),'validation_nll':value})
                            if value<best:
                                best=value;best_epoch=epoch;best_state={'bias':bias.detach().cpu().clone(),'theta':theta.detach().cpu().clone()}
                    filename=f'contacts_order{order}_seed{seed}_lr{lr}_wd{wd}.pt'
                    torch.save(best_state,out/filename)
                    candidates.append({'validation_nll':best,'checkpoint':filename,'epoch':best_epoch,'lr':lr,'weight_decay':wd,'curve':curve})
            winner=min(candidates,key=lambda r:r['validation_nll'])
            checkpoint=torch.load(out/winner['checkpoint'],weights_only=True)
            with torch.no_grad():
                lp=conditional_log_prob(checkpoint['bias'].cuda()@states.T+(extra@checkpoint['theta'].cuda())[None,:],sizes).cpu().numpy()
            np.testing.assert_allclose(np.exp(lp[:,sizes.cpu().numpy()==2]).sum(1),1,atol=1e-9)
            replay_validation=float(-(hist[0,1]*lp).sum()/hist[0,1].sum())
            if abs(replay_validation-winner['validation_nll'])>1e-9:
                raise RuntimeError('contact checkpoint replay mismatch')
            predictions[f'order{order}_seed{seed}']=lp
            record={'order':order,'seed':seed,'selected':winner,'candidates':candidates,'checkpoint_replay_absolute_error':abs(replay_validation-winner['validation_nll'])}
            selected.append(record)
            LOG.info('Contacts order=%d seed=%d selected validation=%.6f',order,seed,replay_validation)
    result={'status':'smoke_completed' if smoke else 'completed','fits':sum(len(r['candidates']) for r in selected),'selected':selected,'scope':'conditional cluster diagnostic; no independent replicate validation','test':{}}
    if not smoke:
        np.savez_compressed(out/'contact_log_probabilities.npz',**predictions)
        for condition,index in [('dmso',0),('actd',1)]:
            count=hist[index,2]
            result['test'][condition]={'clusters':int(count.sum()),'models':{}}
            for order in [1,2,3]:
                per_seed=[float(-(count*predictions[f'order{order}_seed{s}']).sum()/count.sum()) for s in seeds]
                result['test'][condition]['models'][str(order)]={'nll_per_seed':per_seed,'mean_nll':float(np.mean(per_seed)),'sd_nll':float(np.std(per_seed,ddof=1))}
            delta=np.mean([predictions[f'order3_seed{s}']-predictions[f'order2_seed{s}'] for s in seeds],axis=0)
            probability=count.ravel()/count.sum()
            rng=np.random.default_rng(cfg['seed'])
            bootstrap=[]
            for _ in range(cfg['training']['bootstrap_replicates']):
                draw=rng.multinomial(int(count.sum()),probability)
                bootstrap.append(float(draw@delta.ravel()/count.sum()))
            result['test'][condition]['triple_over_pair_nll_gain']=float((count*delta).sum()/count.sum())
            result['test'][condition]['conditional_cluster_bootstrap_interval']=np.quantile(bootstrap,[.025,.975]).tolist()
        result['scope_warning']='Intervals condition on these pooled treatment sources, fitted models and selected RNA vocabulary. They do not measure independent-library biological uncertainty or correct systematic detection bias.'
    write_json(out/'contacts.json',result)
    return result


def fit_folding(data: np.lib.npyio.NpzFile,cfg: dict[str,Any],out: Path,smoke: bool) -> dict[str,Any]:
    """Compare autoregression and nonlinear forecasts on identical observed history."""
    xtrain=data['train_x'];ytrain=data['train_y']
    if len(ytrain)==0:
        raise ValueError('empty folding training data')
    xmean=np.nanmean(xtrain,axis=0);xscale=np.nanstd(xtrain,axis=0);xscale[xscale<1e-8]=1
    ymean=float(np.mean(ytrain));yscale=float(np.std(ytrain))
    tensors={}
    for role in ['train','validation','test']:
        x=np.where(np.isfinite(data[role+'_x']),data[role+'_x'],xmean)
        tensors[role+'_x']=torch.tensor((x-xmean)/xscale,device='cuda',dtype=torch.float32)
        tensors[role+'_y']=torch.tensor((data[role+'_y']-ymean)/yscale,device='cuda',dtype=torch.float32)
    np.savez_compressed(out/'folding_normalization.npz',xmean=xmean,xscale=xscale,ymean=ymean,yscale=yscale)
    seeds=cfg['training']['seeds'][:1] if smoke else cfg['training']['seeds']
    predictions={};selected=[]
    for name,hidden in [('linear',None),('mlp',cfg['training']['hidden_dim'])]:
        for seed in seeds:
            candidates=[]
            for lr in cfg['training']['learning_rates'][:1] if smoke else cfg['training']['learning_rates']:
                for wd in cfg['training']['weight_decays'][:1] if smoke else cfg['training']['weight_decays']:
                    set_seed(seed);model=ForecastRegressor(xtrain.shape[1],hidden).cuda()
                    optimizer=torch.optim.Adam(model.parameters(),lr=lr,weight_decay=wd)
                    best=float('inf');state=None;best_epoch=0;curve=[]
                    epochs=3 if smoke else cfg['training']['epochs']
                    for epoch in range(1,epochs+1):
                        optimizer.zero_grad();pred=model(tensors['train_x'])
                        loss=torch.mean((pred-tensors['train_y'])**2)
                        if not torch.isfinite(loss):raise RuntimeError('nonfinite folding loss')
                        loss.backward();optimizer.step()
                        if epoch%10==0 or epoch==epochs:
                            with torch.no_grad():
                                errors=torch.abs(model(tensors['validation_x'])-tensors['validation_y']).cpu().numpy()*yscale
                            groups=data['validation_group'];value=float(np.mean([errors[groups==g].mean() for g in np.unique(groups)]))
                            curve.append({'epoch':epoch,'train_mse_scaled':float(loss.item()),'validation_macro_mae':value})
                            if value<best:
                                best=value;best_epoch=epoch;state=deepcopy({k:v.detach().cpu() for k,v in model.state_dict().items()})
                    filename=f'folding_{name}_seed{seed}_lr{lr}_wd{wd}.pt';torch.save(state,out/filename)
                    candidates.append({'validation_macro_mae':best,'checkpoint':filename,'epoch':best_epoch,'lr':lr,'weight_decay':wd,'curve':curve})
            winner=min(candidates,key=lambda r:r['validation_macro_mae'])
            replay=ForecastRegressor(xtrain.shape[1],hidden).cuda();replay.load_state_dict(torch.load(out/winner['checkpoint'],weights_only=True))
            with torch.no_grad():
                validation_prediction=replay(tensors['validation_x']).cpu().numpy()*yscale+ymean
                if not smoke:predictions[f'{name}_seed{seed}']=replay(tensors['test_x']).cpu().numpy()*yscale+ymean
            groups=data['validation_group'];errors=abs(validation_prediction-data['validation_y'])
            reloaded=float(np.mean([errors[groups==g].mean() for g in np.unique(groups)]))
            if abs(reloaded-winner['validation_macro_mae'])>1e-8:raise RuntimeError('folding checkpoint replay mismatch')
            selected.append({'model':name,'seed':seed,'selected':winner,'candidates':candidates,'checkpoint_replay_absolute_error':abs(reloaded-winner['validation_macro_mae'])})
            LOG.info('Folding %s seed=%d selected validation=%.8f',name,seed,reloaded)
    result={'status':'smoke_completed' if smoke else 'completed','fits':sum(len(r['candidates']) for r in selected),'selected':selected,'units':'background-corrected mutation-rate reactivity','scope':'late-length profile forecasts, three known RNA families; not schedule or unseen-sequence generalization'}
    if not smoke:
        predictions['persistence']=data['test_x'][:,0]
        predictions['training_mean']=np.full(len(data['test_y']),ymean)
        np.savez_compressed(out/'folding_predictions.npz',**predictions,target=data['test_y'],group=data['test_group'],length=data['test_length'],position=data['test_position'])
        metrics={}
        for name in ['training_mean','persistence','linear','mlp']:
            names=[name] if name in predictions else [f'{name}_seed{s}' for s in seeds]
            per_seed=[];by_group={}
            for predname in names:
                errors=abs(predictions[predname]-data['test_y'])
                group_metrics={str(data['groups'][g]):float(errors[data['test_group']==g].mean()) for g in np.unique(data['test_group'])}
                by_group[predname]=group_metrics;per_seed.append(float(np.mean(list(group_metrics.values()))))
            metrics[name]={'macro_mae_per_seed':per_seed,'mean_macro_mae':float(np.mean(per_seed)),'by_condition':by_group}
        result['test']=metrics
        result['comparison_warning']='Only three family systems and two experimental replicates; no biological confidence or causal kinetic-state claim is warranted. No kinetic-simulator comparison was run for this narrower forecast endpoint.'
    write_json(out/'folding.json',result)
    return result


def main() -> None:
    """Require CUDA, smoke approval and exact preparation hashes before fits."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--smoke',action='store_true');args=parser.parse_args()
    path=ROOT/args.config;cfg=yaml.safe_load(path.read_text());set_seed(cfg['seed']);torch.set_num_threads(cfg['training']['threads'])
    run=ROOT/cfg['paths']['results_dir'];prepared=json.loads((run/'prepared.json').read_text())
    if digest(path)!=prepared['config_sha256']:raise ValueError('config changed after preparation')
    coverage=json.loads((ROOT/cfg['paths']['feature_coverage']).read_text())
    if not coverage.get('rna_fm_used'):raise ValueError('repository RNA-FM prerequisite not satisfied')
    if not torch.cuda.is_available():raise RuntimeError('CUDA required; no CPU fallback')
    out=run/('smoke' if args.smoke else 'gpu');out.mkdir(exist_ok=False)
    setup_logging('INFO',log_file=out/'run.log')
    if not args.smoke:
        smoke=json.loads((run/'smoke'/'summary.json').read_text())
        if smoke['status']!='completed' or smoke['config_sha256']!=digest(path):raise RuntimeError('matching successful smoke required')
    environment={'torch':torch.__version__,'numpy':np.__version__,'python':platform.python_version(),'device':torch.cuda.get_device_name(0),'cuda_visible_devices':__import__('os').environ.get('CUDA_VISIBLE_DEVICES'),'feature_coverage':coverage,'note':'Existing RNA-FM receipt is a repository precondition; diagnostic models use their declared assay-specific features, not unverified RNA-FM embeddings.'}
    write_json(out/'environment.json',environment);LOG.info('Verified CUDA device %s',environment['device'])
    files=[path,ROOT/cfg['design_file'],Path(__file__),ROOT/'src/models/pivot_diagnostics.py',ROOT/'scripts/prepare_rna_pivot_diagnostics.py',ROOT/'src/datasets/pivot_sources.py',run/'contacts.npz',run/'folding.npz']
    write_json(out/'execution_manifest.json',{'command':sys.argv,'files':{str(f.relative_to(ROOT)):digest(f) for f in files},'config':cfg})
    contacts=fit_contacts(np.load(run/'contacts.npz'),cfg,out,args.smoke)
    folding=fit_folding(np.load(run/'folding.npz'),cfg,out,args.smoke)
    write_json(out/'summary.json',{'status':'completed','config_sha256':digest(path),'device':environment['device'],'contacts_fits':contacts['fits'],'folding_fits':folding['fits'],'smoke':args.smoke,'scope':'Two narrower diagnostics; original five claims require separate eligibility decisions.'})
    LOG.info('Completed requested diagnostics; exact checkpoint replay passed')


if __name__=='__main__':
    main()
