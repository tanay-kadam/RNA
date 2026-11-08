"""Fixed factorial training, validation selection, replication and artifact replay."""
from __future__ import annotations

import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score,roc_auc_score,f1_score
import torch
import torch.nn.functional as F
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.develop_rna_pairing import cohort_pairs,filter_primary_pairs,score,feature_bank,suite_path as old_suite_path
from scripts.queue_protein_context_transfer_v2 import idle_gpus
from scripts.report_rna_pairing import validation_threshold
from scripts.run_protein_context_transfer import audit_protocol,check_plan,digest,write_json
from src.graph.cold_training import expanded_protocol,sample_cold_heads,isolate_heads
from src.graph.protein_context import build_transfer_protocol
from src.models.protein_context import mean_adjacency
from src.models.rna_pairing import PairingPredictor,pairing_channels,unary_composition
from src.utils import get_logger,set_seed,setup_logging

LOG=get_logger(__name__)


def suite_path(cfg: dict[str,Any]) -> Path:
    """Resolve the independent study directory."""
    return ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']


def job_path(cfg: dict[str,Any],job: dict[str,Any],smoke: bool=False) -> Path:
    """Give every partition, condition, factorial cell and seed its own record."""
    name=f"p{job['partition']}_{job['condition']}_{job['labels']}_{job['recipe']}_h{job['hidden']}_s{job['seed']}"
    return suite_path(cfg)/'trials'/(name+('_smoke' if smoke else ''))


def development_jobs(cfg: dict[str,Any]) -> list[dict[str,Any]]:
    """Enumerate the fixed equal-effort 72-fit development matrix."""
    ex=cfg['experiments']
    return [{'partition':ex['development_partition'],'condition':c,'labels':l,'recipe':r,'hidden':h,'seed':s}
            for c in ex['conditions'] for l in ex['label_regimes'] for r in ex['recipes'] for h in ex['hidden_grid'] for s in ex['init_seeds']]


def prepare(cfg: dict[str,Any],config_path: Path) -> dict[str,Any]:
    """Freeze three internal partitions and development features before fitting."""
    suite=suite_path(cfg);suite.mkdir(parents=True,exist_ok=True)
    if (suite/'plan.json').exists():plan=json.loads((suite/'plan.json').read_text());check_plan(plan);return plan
    scfg=yaml.safe_load((ROOT/cfg['source_config']).read_text());source=old_suite_path(scfg)
    original=json.loads((source/'plan.json').read_text());check_plan(original)
    data_path=ROOT/scfg['source_suite']/'inputs.npz';data=dict(np.load(data_path));check_plan(json.loads((ROOT/scfg['source_suite']/'plan.json').read_text()))
    cov=ROOT/scfg['features']['out_dir']/'feature_coverage.json'
    if json.loads(cov.read_text()).get('rna_fm_used') is not True:raise ValueError('genuine RNA-FM prerequisite failed')
    prior=ROOT/cfg['prior_ensemble'];check_plan(json.loads((prior/'plan.json').read_text()))
    prior_decision=json.loads((prior/'selection.json').read_text());prior_ap=next(r['mean_validation_ap'] for r in prior_decision['selected'] if r['condition']=='raw_seed')
    bank,saved=feature_bank(scfg,source);cohort=cohort_pairs(scfg,data)
    raw=np.concatenate([data['rna_features'],unary_composition(saved['sequences'],saved['arms'])],axis=1)
    nrna=len(raw);_,types=np.unique(data['subtypes'][:nrna],return_inverse=True)
    files={**original['files_sha256'],str(data_path.relative_to(ROOT)):digest(data_path),str(cov.relative_to(ROOT)):digest(cov)}
    for p in [source/'plan.json',prior/'plan.json',prior/'selection.json',prior/'ensemble_predictions.npz',prior/'verified_results.json']:
        files[str(p.relative_to(ROOT))]=digest(p)
    for seed in [cfg['experiments']['development_partition']]+cfg['experiments']['replication_partitions']:
        folder=suite/'partitions'/str(seed);folder.mkdir(parents=True,exist_ok=True)
        if seed==cfg['experiments']['development_partition']:
            base=dict(np.load(source/'protocol.npz'));meta=json.loads((source/'protocol.json').read_text())
        else:
            base,meta=build_transfer_protocol(data,data['sequence_groups'],scfg['experiments'],'cold_sequence',seed)
            base=filter_primary_pairs(base,cohort)
        expanded,counts=expanded_protocol(data,base,cohort,seed+910,scfg['experiments']['degree_bins'])
        for regime in ['legacy','expanded']:
            checked={**expanded,'train_pairs':expanded[regime+'_train_pairs'],'train_labels':expanded[regime+'_train_labels']};audit_protocol(data,checked)
        np.savez_compressed(folder/'protocol.npz',**expanded)
        warm=expanded['warm_nodes'];mean,std=raw[warm].mean(0),raw[warm].std(0);std[std<1e-6]=1
        x=np.concatenate([(raw-mean)/std,np.eye(types.max()+1)[types]],axis=1).astype(np.float32)
        np.savez_compressed(folder/'inputs.npz',x=x,mature_flags=np.array([bool(a) for a in saved['arms']],dtype=np.float32))
        features={}
        for phase,pairs in [('legacy',expanded['legacy_train_pairs']),('expanded',expanded['expanded_train_pairs']),('val',expanded['val_pairs'])]:
            features[phase+'_observed'],features[phase+'_decoys']=bank.features(pairs)
        np.savez_compressed(folder/'development_features.npz',**features)
        write_json(folder/'protocol.json',{'partition_seed':seed,'label_counts':counts,'warm_nodes':len(warm),
            'validation_nodes':len(expanded['val_nodes']),'test_nodes':len(expanded['test_nodes']),
            'val_positives':int(expanded['val_labels'].sum()),'test_positives':int(expanded['test_labels'].sum()),
            'grouping':'existing CD-HIT 90% identity/80% coverage representative clusters of encoder prefixes; not proven homology disjoint',
            'test_features_constructed':False,'original_protocol_metadata':meta})
        for p in folder.iterdir():files[str(p.relative_to(ROOT))]=digest(p)
        LOG.info('Prepared partition=%d counts=%s',seed,counts)
    sources={**original['code_sha256'],**{p:digest(ROOT/p) for p in ['scripts/run_rna_cold_training.py','src/graph/cold_training.py',cfg['design_file'],'scripts/report_rna_pairing.py','scripts/queue_protein_context_transfer_v2.py']}}
    plan={'config_path':str(config_path.relative_to(ROOT)),'config_sha256':digest(config_path),'config':cfg,
          'source_config':scfg,'source_suite':str(source.relative_to(ROOT)),'code_sha256':sources,'files_sha256':files,
          'development_jobs':development_jobs(cfg),'prior_raw_validation_ap':prior_ap,'created_at_utc':datetime.now(timezone.utc).isoformat()}
    write_json(suite/'plan.json',plan);write_json(suite/'summary.json',{'status':'prepared','new_test_scored':False})
    (suite/'links_report.txt').write_text(f"Design: {cfg['design_file']}\nPrior: {cfg['prior_ensemble']}\nInternal partitions, no external confirmation.\n")
    (suite/'resolved_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False));return plan


def load_trial(cfg: dict[str,Any],job: dict[str,Any],device: torch.device) -> tuple[dict,dict,dict,dict]:
    """Use common graph and legacy-fit channel normalization in both label regimes."""
    folder=suite_path(cfg)/'partitions'/str(job['partition']);p=dict(np.load(folder/'protocol.npz'));inputs=dict(np.load(folder/'inputs.npz'));f=dict(np.load(folder/'development_features.npz'))
    p['train_pairs']=p[job['labels']+'_train_pairs'];p['train_labels']=p[job['labels']+'_train_labels']
    legacy=pairing_channels(f['legacy_observed'],f['legacy_decoys'],job['condition']);mean,std=legacy.mean(0),legacy.std(0);std[std<1e-6]=1
    train=pairing_channels(f[job['labels']+'_observed'],f[job['labels']+'_decoys'],job['condition'])
    val=pairing_channels(f['val_observed'],f['val_decoys'],job['condition'])
    tensors={'x':torch.as_tensor(inputs['x'],device=device),'flags':torch.as_tensor(inputs['mature_flags'],device=device),
             'train_channels':torch.as_tensor((train-mean)/std,device=device),'val_channels':torch.as_tensor((val-mean)/std,device=device)}
    return p,inputs,tensors,{'mean':mean,'std':std}


def train(cfg: dict[str,Any],job: dict[str,Any],smoke: bool) -> dict[str,Any]:
    """Run a fixed per-device smoke/full fit and save canonical selection scores."""
    suite=suite_path(cfg);plan=json.loads((suite/'plan.json').read_text());check_plan(plan)
    if (suite/'selection.json').exists():
        selection=json.loads((suite/'selection.json').read_text())
        if job not in selection['replication_jobs']:raise ValueError('development selection locked; only frozen replication jobs allowed')
    elif job not in plan['development_jobs']:raise ValueError('trial outside frozen development grid')
    run=job_path(cfg,job,smoke);run.mkdir(parents=True,exist_ok=True);setup_logging('INFO',log_file=run/'train.log')
    if (run/'summary.json').exists():
        prior=json.loads((run/'summary.json').read_text())
        if prior['status'] in {'trained','smoke_passed'} and digest(run/'checkpoint.pt')==prior['checkpoint_sha256']:return prior
        raise RuntimeError('preserving an existing incomplete/failed attempt')
    set_seed(job['seed']);device=torch.device(cfg['training']['device'])
    if device.type=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA required')
    started=time.time();p,inputs,t,normal=load_trial(cfg,job,device);adj=mean_adjacency(p['message_rri'],len(inputs['x']),device)
    model=PairingPredictor(inputs['x'].shape[1],job['hidden'],cfg['training']['layers'],cfg['experiments']['dropout']).to(device)
    optimizer=torch.optim.Adam(model.parameters(),lr=cfg['training']['lr']);rng=np.random.default_rng(job['seed']+800)
    record={'status':'running','job':job,'smoke':smoke,'command':sys.argv,'config_sha256':plan['config_sha256'],
            'protocol_sha256':digest(suite/'partitions'/str(job['partition'])/'protocol.npz'),
            'device':torch.cuda.get_device_name(0) if device.type=='cuda' else 'explicit synthetic CPU','gpu':os.environ.get('CUDA_VISIBLE_DEVICES'),'test_evaluated':False}
    write_json(run/'summary.json',record);(run/'resolved_config.yaml').write_text(yaml.safe_dump({**cfg,'trial':job,'smoke':smoke},sort_keys=False))
    (run/'links_report.txt').write_text(f"Protocol: {suite/'partitions'/str(job['partition'])}\nDesign: {cfg['design_file']}\nValidation selection only.\n")
    val_ids=np.arange(len(p['val_pairs']))
    if smoke:val_ids=np.concatenate([np.flatnonzero(p['val_labels']==label)[:cfg['smoke']['validation_pairs_per_class']] for label in [1,0]])
    best=-1.;best_epoch=0;state=None;best_scores=None;history=[];set_seed(job['seed']+10000)
    for epoch in range(cfg['smoke']['epochs'] if smoke else cfg['training']['epochs']):
        mask,ids=sample_cold_heads(p['train_pairs'],p['warm_nodes'],cfg['training']['head_fraction'],rng)
        train_adj=mean_adjacency(isolate_heads(p['message_rri'],mask),len(inputs['x']),device) if job['recipe']=='masked' else adj
        model.train();optimizer.zero_grad();z=model.encode(t['x'],train_adj)
        logits=model.score(z,torch.as_tensor(p['train_pairs'][ids],device=device),t['train_channels'][ids],t['flags'])
        loss=F.binary_cross_entropy_with_logits(logits,torch.as_tensor(p['train_labels'][ids],device=device))
        if not torch.isfinite(loss):raise ValueError('nonfinite training loss')
        loss.backward()
        if any(v.grad is not None and not torch.isfinite(v.grad).all() for v in model.parameters()):raise ValueError('nonfinite training gradient')
        optimizer.step();model.eval()
        with torch.no_grad():z=model.encode(t['x'],adj)
        values=score(model,z,p['val_pairs'][val_ids],t['val_channels'][val_ids],t['flags'],cfg['training']['score_batch_size'])
        ap=float(average_precision_score(p['val_labels'][val_ids],values))
        history.append({'epoch':epoch+1,'loss':float(loss.detach()),'validation_ap':ap,'query_blocks':len(ids)//2,'masked_warm_nodes':len(mask),'message_edges':train_adj._nnz()//2})
        if ap>best:best=ap;best_epoch=epoch+1;state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()};best_scores=values.copy()
        if epoch==0 or (epoch+1)%25==0:LOG.info('%s epoch=%d valAP=%.5f',run.name,epoch+1,ap)
        if not smoke and epoch+1>=cfg['training']['min_epochs'] and epoch+1-best_epoch>=cfg['training']['patience']:break
    if state is None:raise RuntimeError('no checkpoint selected')
    torch.save({'state_dict':state,**normal,'selected_by':'validation AP','best_epoch':best_epoch},run/'checkpoint.pt')
    np.savez_compressed(run/'validation_predictions.npz',scores=best_scores,indexes=val_ids)
    write_json(run/'history.json',{'epochs':history});record.update(status='smoke_passed' if smoke else 'trained',validation_ap=best,
        best_epoch=best_epoch,stopped_epoch=len(history),elapsed_seconds=time.time()-started,
        checkpoint_sha256=digest(run/'checkpoint.pt'),validation_predictions_sha256=digest(run/'validation_predictions.npz'))
    write_json(run/'summary.json',record);return record


def select(cfg: dict[str,Any]) -> dict[str,Any]:
    """Freeze factorial settings and all replication jobs using development validation."""
    suite=suite_path(cfg);plan=json.loads((suite/'plan.json').read_text());check_plan(plan)
    if (suite/'selection.json').exists():return json.loads((suite/'selection.json').read_text())
    candidates=[]
    ex=cfg['experiments']
    for c in ex['conditions']:
        for l in ex['label_regimes']:
            for r in ex['recipes']:
                for h in ex['hidden_grid']:
                    jobs=[j for j in plan['development_jobs'] if (j['condition'],j['labels'],j['recipe'],j['hidden'])==(c,l,r,h)]
                    records=[json.loads((job_path(cfg,j)/'summary.json').read_text()) for j in jobs]
                    if any(z['status']!='trained' or z['test_evaluated'] for z in records):raise ValueError('all development fits must finish before selection')
                    candidates.append({'condition':c,'labels':l,'recipe':r,'hidden':h,'mean_validation_ap':float(np.mean([z['validation_ap'] for z in records])),
                        'runs':[{'job':j,'checkpoint_sha256':z['checkpoint_sha256'],'validation_ap':z['validation_ap']} for j,z in zip(jobs,records)]})
    selected=[sorted([r for r in candidates if r['condition']==c],key=lambda r:(-r['mean_validation_ap'],r['hidden'],r['labels']!='legacy',r['recipe']!='intact'))[0] for c in ex['conditions']]
    candidate=next(r for r in selected if r['condition']=='raw_seed');controls=[r['mean_validation_ap'] for r in selected if r['condition']!='raw_seed']
    gate=candidate['mean_validation_ap']>plan['prior_raw_validation_ap']+ex['min_prior_validation_gain'] and candidate['mean_validation_ap']>max(controls)+ex['min_control_validation_gain']
    cells=[{'condition':'raw_seed','labels':l,'recipe':r,'hidden':candidate['hidden']} for l in ex['label_regimes'] for r in ex['recipes']]
    cells += [{k:r[k] for k in ['condition','labels','recipe','hidden']} for r in selected if r['condition']!='raw_seed']
    replication=[{'partition':p,**cell,'seed':s} for p in ex['replication_partitions'] for cell in cells for s in ex['init_seeds']]
    final_jobs=[{'partition':p,**cell,'seed':s} for p in [ex['development_partition']]+ex['replication_partitions'] for cell in cells for s in ex['init_seeds']]
    decision={'status':'locked','selected':selected,'search':candidates,'proceed_to_test':gate,'replication_jobs':replication,
              'final_jobs':final_jobs,'plan_sha256':digest(suite/'plan.json'),'prior_raw_validation_ap':plan['prior_raw_validation_ap'],
              'selected_at_utc':datetime.now(timezone.utc).isoformat(),'new_test_scored':False}
    write_json(suite/'selection.json',decision);write_json(suite/'summary.json',{'status':'selection_locked' if gate else 'development_stopped','gate_passed':gate,'new_test_scored':False})
    return decision


def replay_job(cfg: dict[str,Any],job: dict[str,Any],observed: np.ndarray,decoys: np.ndarray) -> tuple[np.ndarray,dict[str,Any]]:
    """Reload the selected checkpoint and compare saved validation and CPU scores."""
    run=job_path(cfg,job);record=json.loads((run/'summary.json').read_text());device=torch.device(cfg['training']['device'])
    if digest(run/'checkpoint.pt')!=record['checkpoint_sha256']:raise ValueError('checkpoint changed')
    set_seed(job['seed']);p,inputs,t,normal=load_trial(cfg,job,device);state=torch.load(run/'checkpoint.pt',map_location=device,weights_only=False)
    for k in ['mean','std']:np.testing.assert_array_equal(normal[k],state[k])
    adj=mean_adjacency(p['message_rri'],len(inputs['x']),device)
    channels=torch.as_tensor((pairing_channels(observed,decoys,job['condition'])-normal['mean'])/normal['std'],device=device)
    def predict(target: torch.device,batch: int) -> tuple[np.ndarray,np.ndarray]:
        model=PairingPredictor(inputs['x'].shape[1],job['hidden'],cfg['training']['layers'],cfg['experiments']['dropout']).to(target)
        model.load_state_dict(state['state_dict']);model.eval()
        x=torch.as_tensor(inputs['x'],device=target);flags=torch.as_tensor(inputs['mature_flags'],device=target)
        with torch.no_grad():z=model.encode(x,adj.to(target))
        val=score(model,z,p['val_pairs'],t['val_channels'].to(target),flags,batch)
        test=score(model,z,p['test_pairs'],channels.to(target),flags,batch);return val,test
    val,test=predict(device,cfg['training']['score_batch_size']);saved=np.load(run/'validation_predictions.npz')['scores']
    np.testing.assert_allclose(val,saved,rtol=2e-5,atol=2e-5)
    if digest(run/'validation_predictions.npz')!=record['validation_predictions_sha256']:raise ValueError('validation scores changed')
    if float(average_precision_score(p['val_labels'],saved))!=record['validation_ap']:raise ValueError('canonical validation metric mismatch')
    for target in [device,torch.device('cpu')]:
        rv,rt=predict(target,cfg['training']['replay_batch_size']);np.testing.assert_allclose(val,rv,rtol=2e-5,atol=2e-5);np.testing.assert_allclose(test,rt,rtol=2e-5,atol=2e-5)
    pred_path=run/'predictions.npz'
    if pred_path.exists():
        old=np.load(pred_path);np.testing.assert_allclose(old['test'],test,rtol=2e-5,atol=2e-5);test=old['test']
    else:np.savez_compressed(pred_path,validation=saved,test=test)
    threshold=validation_threshold(p['val_labels'],saved)
    metrics={'ap':float(average_precision_score(p['test_labels'],test)),'auroc':float(roc_auc_score(p['test_labels'],test)),
             'f1':float(f1_score(p['test_labels'],test>=threshold)),'validation_threshold':threshold}
    record.update(status='completed',test_evaluated=True,metrics=metrics,predictions_sha256=digest(pred_path),verification={'saved_validation_replay':True,'checkpoint_replay':True,'cpu_reference':True,'score_atol':2e-5,'score_rtol':2e-5})
    write_json(run/'summary.json',record);return test,{**job,**metrics}


def bootstrap(labels: np.ndarray,groups: np.ndarray,candidate: list[np.ndarray],control: list[np.ndarray],count: int,seed: int) -> dict[str,Any]:
    """Estimate descriptive paired AP differences while retaining query blocks."""
    n=len(groups);np.testing.assert_array_equal(labels,np.r_[np.ones(n),np.zeros(n)])
    units=[np.flatnonzero(groups==g) for g in np.unique(groups)];rng=np.random.default_rng(seed);values=[]
    for _ in range(count):
        ids=np.concatenate([units[i] for i in rng.integers(len(units),size=len(units))]);ids=np.r_[ids,ids+n]
        values.append(float(np.mean([average_precision_score(labels[ids],a[ids])-average_precision_score(labels[ids],b[ids]) for a,b in zip(candidate,control)])))
    return {'lower':float(np.quantile(values,.025)),'upper':float(np.quantile(values,.975)),'replicates':count,'query_head_clusters':len(units),'seed':seed}


def evaluate(cfg: dict[str,Any]) -> dict[str,Any]:
    """Evaluate only frozen cells after development and replication complete."""
    suite=suite_path(cfg);plan=json.loads((suite/'plan.json').read_text());check_plan(plan);decision=json.loads((suite/'selection.json').read_text())
    if decision['status']!='locked' or not decision['proceed_to_test'] or decision['plan_sha256']!=digest(suite/'plan.json'):raise ValueError('locked passing selection required')
    if (suite/'verified_results.json').exists():raise RuntimeError('completed final results retained')
    for job in decision['final_jobs']:
        if json.loads((job_path(cfg,job)/'summary.json').read_text())['status'] not in {'trained','completed'}:raise ValueError('all final fits must finish before any evaluation')
    source=ROOT/plan['source_suite'];bank,_=feature_bank(plan['source_config'],source);data=dict(np.load(ROOT/plan['source_config']['source_suite']/'inputs.npz'))
    rows=[];contrasts=[];ablations=[];partition_metrics=[]
    selected={r['condition']:r for r in decision['selected']};seeds=cfg['experiments']['init_seeds']
    for partition in [cfg['experiments']['development_partition']]+cfg['experiments']['replication_partitions']:
        folder=suite/'partitions'/str(partition);p=dict(np.load(folder/'protocol.npz'));obs,decoy=bank.features(p['test_pairs'])
        np.savez_compressed(folder/'test_features.npz',observed=obs,decoys=decoy);predictions={};partrows=[]
        for job in [j for j in decision['final_jobs'] if j['partition']==partition]:
            values,row=replay_job(cfg,job,obs,decoy);predictions[(job['condition'],job['labels'],job['recipe'],job['seed'])]=values;rows.append(row);partrows.append(row)
        def get(c: str) -> list[np.ndarray]:
            spec=selected[c];return [predictions[(c,spec['labels'],spec['recipe'],s)] for s in seeds]
        positive_n=int(p['test_labels'].sum());np.testing.assert_array_equal(p['test_pairs'][:positive_n,0],p['test_pairs'][positive_n:,0])
        groups=data['sequence_groups'][p['test_pairs'][:positive_n,0]]
        for c in cfg['experiments']['conditions']:
            spec=selected[c];values=[r['ap'] for r in partrows if r['condition']==c and r['labels']==spec['labels'] and r['recipe']==spec['recipe']]
            partition_metrics.append({'partition':partition,'condition':c,'ap_mean':float(np.mean(values)),'ap_sample_sd':float(np.std(values,ddof=1))})
        comparisons=[(c,get(c)) for c in ['unary','decoy_seed']]
        if partition==cfg['experiments']['development_partition']:
            prior=np.load(ROOT/cfg['prior_ensemble']/'ensemble_predictions.npz');comparisons.append(('prior_ensemble',[prior[f'raw_seed_seed{s}'] for s in seeds]))
            old=json.loads((source/'family_selection.json').read_text());prior_raw=next(r for r in old['selected'] if r['condition']=='raw_seed')
            comparisons.append(('prior_single',[np.load(ROOT/r['run']/'predictions.npz')['test'] for r in prior_raw['runs']]))
        for control,values in comparisons:
            differences=[float(average_precision_score(p['test_labels'],a)-average_precision_score(p['test_labels'],b)) for a,b in zip(get('raw_seed'),values)]
            interval=bootstrap(p['test_labels'],groups,get('raw_seed'),values,cfg['evaluation']['bootstrap_replicates'],cfg['evaluation']['bootstrap_seed'])
            contrasts.append({'partition':partition,'control':control,'mean':float(np.mean(differences)),'sample_sd':float(np.std(differences,ddof=1)),
                              'paired_ap_changes':differences,'positive_seeds':sum(v>0 for v in differences),'bootstrap':interval})
        for labels in cfg['experiments']['label_regimes']:
            for recipe in cfg['experiments']['recipes']:
                values=[r['ap'] for r in partrows if r['condition']=='raw_seed' and r['labels']==labels and r['recipe']==recipe]
                ablations.append({'partition':partition,'labels':labels,'recipe':recipe,'hidden':selected['raw_seed']['hidden'],
                                  'ap_mean':float(np.mean(values)),'ap_sample_sd':float(np.std(values,ddof=1))})
    historical=next(r for r in contrasts if r['control']=='prior_ensemble')
    replicates=[r for r in contrasts if r['partition'] in cfg['experiments']['replication_partitions']]
    strong=historical['positive_seeds']==len(seeds) and historical['bootstrap']['lower']>0 and all(r['mean']>0 for r in replicates)
    report={'status':'completed','finding':'stronger_internal_improvement' if strong else 'observed_gain_not_confirmed' if historical['mean']>0 else 'no_additional_improvement',
            'selection_sha256':digest(suite/'selection.json'),'primary_condition':'raw_seed','partition_metrics':partition_metrics,
            'paired_contrasts':contrasts,'factorial_ablations':ablations,'per_seed':rows,'checkpoint_replays':len(rows),
            'limits':['previously inspected original test; exploratory internal follow-up','new partitions reuse corpus and overlapping source studies',
                      'mean seed metrics and query-group intervals do not create independent datasets','more labels and simulated cold queries are established training ideas; no global novelty claim']}
    write_json(suite/'verified_results.json',report);write_json(suite/'summary.json',{'status':'completed','finding':report['finding'],'new_test_scored':True,'checkpoint_replays':len(rows)});return report


def run_batch(cfg: dict[str,Any],config_path: str,jobs: list[dict[str,Any]],stage: str) -> None:
    """Assign each idle GPU an independent smoke-to-full pipeline."""
    suite=suite_path(cfg);pending=list(jobs);active=[];finished=[]
    while pending or active:
        for a in active[:]:
            code=a['process'].poll()
            if code is None:continue
            a['handle'].close();finished.append({'job':a['job'],'gpu':a['gpu'],'exit_code':code});active.remove(a)
        free=[g for g in idle_gpus(cfg['execution']['gpus']) if g not in {a['gpu'] for a in active}]
        for gpu,job in zip(free,pending[:]):
            handle=(suite/(job_path(cfg,job).name+'.log')).open('a')
            command=[sys.executable,'-u','scripts/run_rna_cold_training.py','--config',config_path,'--action','train','--job',json.dumps(job)]
            env={**os.environ,'CUDA_VISIBLE_DEVICES':str(gpu),'OMP_NUM_THREADS':str(cfg['training']['threads']),'MKL_NUM_THREADS':str(cfg['training']['threads'])}
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=handle,stderr=subprocess.STDOUT)
            active.append({'job':job,'gpu':gpu,'pid':process.pid,'process':process,'handle':handle});pending.remove(job)
        write_json(suite/'queue_status.json',{'stage':stage,'pending':pending,'active':[{k:v for k,v in a.items() if k not in {'process','handle'}} for a in active],'finished':finished})
        if active or pending:time.sleep(cfg['execution']['poll_seconds'])
    if any(r['exit_code'] for r in finished):raise RuntimeError(f'{stage} training failures retained in queue_status.json')


def queue(cfg: dict[str,Any],config_path: str) -> None:
    """Complete development, frozen replication and final verification in order."""
    import fcntl
    suite=suite_path(cfg);lock=(suite/'queue.lock').open('a');fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan=json.loads((suite/'plan.json').read_text());check_plan(plan)
    if not (suite/'selection.json').exists():run_batch(cfg,config_path,plan['development_jobs'],'development')
    decision=select(cfg)
    if not decision['proceed_to_test']:LOG.info('Validation gate failed; development stopped without new test scoring');return
    run_batch(cfg,config_path,decision['replication_jobs'],'replication')
    free=idle_gpus(cfg['execution']['gpus'])
    while not free:time.sleep(5);free=idle_gpus(cfg['execution']['gpus'])
    with (suite/'evaluation.log').open('a') as log:
        subprocess.run([sys.executable,'-u','scripts/run_rna_cold_training.py','--config',config_path,'--action','evaluate'],
                       cwd=ROOT,env={**os.environ,'CUDA_VISIBLE_DEVICES':str(free[0])},stdout=log,stderr=subprocess.STDOUT,check=True)


def main() -> None:
    """Run only configuration-defined experiments; preserve every failed attempt."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--action',choices=['prepare','train','queue','evaluate'],required=True);parser.add_argument('--job');args=parser.parse_args()
    path=ROOT/args.config;cfg=yaml.safe_load(path.read_text());set_seed(cfg['seed']);torch.set_num_threads(cfg['training']['threads'])
    suite=suite_path(cfg);suite.mkdir(parents=True,exist_ok=True);setup_logging('INFO',log_file=suite/(args.action+'.log'))
    try:
        if args.action=='prepare':prepare(cfg,path)
        elif args.action=='train':
            job=json.loads(args.job)
            for smoke in [True,False]:train(cfg,job,smoke)
        elif args.action=='queue':queue(cfg,args.config)
        else:evaluate(cfg)
    except Exception as exc:
        if args.action=='train':
            run=job_path(cfg,json.loads(args.job),smoke);run.mkdir(parents=True,exist_ok=True)
            previous=json.loads((run/'summary.json').read_text()) if (run/'summary.json').exists() else {}
            write_json(run/'summary.json',{**previous,'status':'failed','error':str(exc),'traceback':traceback.format_exc()})
        else:write_json(suite/'failure.json',{'status':'failed','action':args.action,'error':str(exc),'traceback':traceback.format_exc()})
        raise
    print(json.dumps({'status':'completed','action':args.action}))


if __name__=='__main__':main()
