"""Versioned numerical verification with an additional independent CPU backend."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
import traceback
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.develop_rna_pairing import load_development, score, suite_path as source_suite_path
from scripts.report_rna_pairing import validation_threshold
from scripts.run_protein_context_transfer import audit_protocol, check_plan, digest, write_json
from scripts.verify_protein_context_transfer_v3 import validate_validation_ap as legacy_ap_check
from src.models.rna_pairing import PairingPredictor, pairing_channels
from src.utils import get_logger, set_seed, setup_logging

LOG=get_logger(__name__)


def numerical_ap_check(expected: float, labels: np.ndarray, scores: np.ndarray,
                       maximum_envelope_width: float) -> dict[str, Any]:
    """Distinguish exact scalar reproduction from score-compatible near-tie drift."""
    actual=float(average_precision_score(labels,scores));epsilon=2e-5+2e-5*np.abs(scores)
    direction=np.where(labels==1,1.,-1.)
    lower=float(average_precision_score(labels,scores-direction*epsilon))
    upper=float(average_precision_score(labels,scores+direction*epsilon))
    if expected<lower-1e-12 or expected>upper+1e-12 or upper-lower>maximum_envelope_width:
        raise AssertionError('historical validation AP incompatible with bounded numerical score ambiguity')
    try:
        legacy=legacy_ap_check(expected,labels,scores);reproduced=True
    except AssertionError as exc:
        legacy={'status':'failed','reason':str(exc)};reproduced=False
    return {'historical_scalar_reproduced_at_1e_6':reproduced,'legacy_check':legacy,
            'historical_ap':expected,'new_canonical_ap':actual,'absolute_difference':abs(actual-expected),
            'numerical_ap_envelope':[lower,upper],'maximum_envelope_width':maximum_envelope_width,
            'interpretation':'numerically compatible, not a claim of exact historical scalar reproduction'}


def probability_ap_envelope(labels: np.ndarray, values: np.ndarray, epsilon: np.ndarray) -> list[float]:
    """Propagate constituent score tolerance into a conservative AP interval."""
    direction=np.where(labels==1,1.,-1.)
    return [float(average_precision_score(labels,values-direction*epsilon)),
            float(average_precision_score(labels,values+direction*epsilon))]


def suite_path(cfg: dict[str, Any]) -> Path:
    """Resolve a new immutable follow-up directory."""
    return ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']


def probabilities(logits: np.ndarray) -> np.ndarray:
    """Apply a stable sigmoid, before any averaging across constituent models."""
    return np.exp(-np.logaddexp(0.,-np.asarray(logits,dtype=np.float64)))


def ensemble_scores(logits: dict[str, np.ndarray], members: list[dict[str, Any]],
                    config_ids: list[int], seed: int) -> np.ndarray:
    """Average probabilities within a seed without mixing different query orders."""
    selected=[m for m in members if m['config_id'] in config_ids and m['seed']==seed]
    if len(selected)!=len(config_ids) or not selected:raise ValueError('one member per chosen configuration and seed required')
    values=[probabilities(logits[m['key']]) for m in selected]
    if len({v.shape for v in values})!=1:raise ValueError('unaligned ensemble vectors')
    return np.mean(values,axis=0)


def choose_ensembles(search: list[dict[str, Any]], members: list[dict[str, Any]], logits: dict[str, np.ndarray],
                     labels: np.ndarray, seeds: list[int], sizes: list[int]) -> tuple[list[dict[str, Any]],list[dict[str, Any]],str]:
    """Use only validation predictions/labels to rank configurations and choose K."""
    if any(k<1 for k in sizes) or len(sizes)!=len(set(sizes)):raise ValueError('unique positive ensemble sizes required')
    candidates=[];selected=[]
    conditions=sorted({r['condition'] for r in search})
    for condition in conditions:
        configs=sorted([r for r in search if r['condition']==condition],key=lambda r:(-r['mean_validation_ap'],r['hidden'],r['dropout']))
        if max(sizes)>len(configs):raise ValueError('ensemble size exceeds available configurations')
        local=[]
        for size in sizes:
            ids=[r['config_id'] for r in configs[:size]]
            values=[float(average_precision_score(labels,ensemble_scores(logits,members,ids,seed))) for seed in seeds]
            local.append({'condition':condition,'k':size,'config_ids':ids,'validation_ap_by_seed':values,'mean_validation_ap':float(np.mean(values))})
        candidates.extend(local);selected.append(sorted(local,key=lambda r:(-r['mean_validation_ap'],r['k']))[0])
    genuine=sorted([r for r in selected if r['condition'] in {'raw_seed','excess_seed'}],key=lambda r:(-r['mean_validation_ap'],r['condition']))
    return selected,candidates,genuine[0]['condition']


def prepare(cfg: dict[str, Any], config_path: Path) -> dict[str, Any]:
    """Freeze the follow-up, all old checkpoints and the unchanged source protocol."""
    suite=suite_path(cfg);suite.mkdir(parents=True,exist_ok=True)
    if (suite/'plan.json').exists():
        plan=json.loads((suite/'plan.json').read_text());check_plan(plan);return plan
    scfg=yaml.safe_load((ROOT/cfg['source_config']).read_text());source=source_suite_path(scfg)
    original=json.loads((source/'plan.json').read_text());check_plan(original)
    earlier=ROOT/scfg['source_suite'];check_plan(json.loads((earlier/'plan.json').read_text()))
    coverage=ROOT/scfg['features']['out_dir']/'feature_coverage.json'
    if json.loads(coverage.read_text()).get('rna_fm_used') is not True:raise ValueError('genuine RNA-FM prerequisite failed')
    selection=json.loads((source/'family_selection.json').read_text())
    if selection['code_sha256']!=digest(ROOT/'scripts/rna_pairing_families.py'):raise ValueError('original family implementation changed')
    if json.loads((source/'family_verified_results.json').read_text())['selection_sha256']!=digest(source/'family_selection.json'):raise ValueError('original selection/result mismatch')
    if selection['candidate_condition']!='raw_seed':raise ValueError('this follow-up prespecifies the prior raw-pairing reference')
    members=[];search=[]
    for candidate in selection['search']:
        if candidate['family']!='neural':continue
        i=len(search);search.append({k:candidate[k] for k in ['condition','hidden','dropout','mean_validation_ap']}|{'config_id':i})
        for saved in candidate['runs']:
            run=ROOT/saved['run'];record=json.loads((run/'summary.json').read_text())
            if record['status'] not in {'trained','completed'}:raise ValueError('source trial incomplete')
            if digest(run/'checkpoint.pt')!=saved['checkpoint_sha256']:raise ValueError('source checkpoint changed')
            members.append({**saved,'condition':candidate['condition'],'hidden':candidate['hidden'],'dropout':candidate['dropout'],
                            'config_id':i,'key':f'm{len(members):03d}'})
    reference=next(r for r in selection['selected'] if r['condition']=='raw_seed')
    manifest={'source':str(source.relative_to(ROOT)),'source_config':scfg,'members':members,'search':search,
              'seeds':scfg['experiments']['init_seeds'],'reference':reference}
    write_json(suite/'source_manifest.json',manifest)
    files=dict(original['files_sha256'])
    for path in [suite/'source_manifest.json',source/'plan.json',source/'family_selection.json',source/'family_verified_results.json',source/'test_features.npz',coverage,earlier/'plan.json',earlier/'inputs.npz']:
        files[str(path.relative_to(ROOT))]=digest(path)
    for member in members:files[member['run']+'/checkpoint.pt']=member['checkpoint_sha256']
    for saved in reference['runs']:
        path=ROOT/saved['run']/'predictions.npz';files[str(path.relative_to(ROOT))]=digest(path)
    code={**original['code_sha256'],**{p:digest(ROOT/p) for p in ['scripts/run_rna_pairing_ensemble.py','scripts/run_rna_pairing_ensemble_v2.py','scripts/report_rna_pairing.py',cfg['design_file'],'docs/rna_pairing_ensemble_plan.md']}}
    plan={'config_path':str(config_path.relative_to(ROOT)),'config_sha256':digest(config_path),'config':cfg,'code_sha256':code,'files_sha256':files,
          'created_at_utc':datetime.now(timezone.utc).isoformat(),'original_test_previously_inspected':True,
          'command':sys.argv,'gpu_visibility':os.environ.get('CUDA_VISIBLE_DEVICES'),'python':sys.version}
    write_json(suite/'plan.json',plan);write_json(suite/'summary.json',{'status':'prepared','new_ensemble_test_scored':False})
    (suite/'resolved_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
    (suite/'links_report.txt').write_text(f"Design: {cfg['design_file']}\nSource: {source}\nExploratory reuse of previously inspected test split.\n")
    return plan


def score_member(cfg: dict[str, Any], manifest: dict[str, Any], member: dict[str, Any], phase: str,
                 replay: bool=True) -> tuple[np.ndarray,dict[str, Any]]:
    """Reload a frozen estimator and replay its scores on the explicitly named phase."""
    scfg=manifest['source_config'];source=ROOT/manifest['source'];device=torch.device(cfg['execution']['device'])
    set_seed(member['seed']);info,inputs,tensors,adj=load_development(scfg,member['condition'],device)
    checkpoint=ROOT/member['run']/'checkpoint.pt'
    if digest(checkpoint)!=member['checkpoint_sha256']:raise ValueError('frozen constituent changed')
    state=torch.load(checkpoint,map_location=device,weights_only=False)
    np.testing.assert_array_equal(info['mean'],state['mean']);np.testing.assert_array_equal(info['std'],state['std'])
    p=info['protocol'];pairs=p[phase+'_pairs']
    if phase=='val':channels=tensors['val_channels']
    elif phase=='test':
        frozen=np.load(source/'test_features.npz')
        channels=torch.as_tensor((pairing_channels(frozen['observed'],frozen['decoys'],member['condition'])-state['mean'])/state['std'],device=device)
    else:raise ValueError('only val/test are valid inference phases')
    def load() -> PairingPredictor:
        model=PairingPredictor(inputs['x'].shape[1],member['hidden'],scfg['training']['layers'],member['dropout']).to(device)
        model.load_state_dict(torch.load(checkpoint,map_location=device,weights_only=False)['state_dict']);model.eval();return model
    model=load()
    with torch.no_grad():z=model.encode(tensors['x'],adj)
    smoke=min(cfg['execution']['smoke_pairs'],len(pairs))
    tiny=score(model,z,pairs[:smoke],channels[:smoke],tensors['flags'],smoke)
    if not np.isfinite(tiny).all():raise ValueError('nonfinite constituent smoke')
    values=score(model,z,pairs,channels,tensors['flags'],cfg['execution']['score_batch_size'])
    np.testing.assert_allclose(tiny,values[:smoke],rtol=2e-5,atol=2e-5)
    if replay:
        second=load()
        with torch.no_grad():rz=second.encode(tensors['x'],adj)
        repeated=score(second,rz,pairs,channels,tensors['flags'],cfg['execution']['replay_batch_size'])
        np.testing.assert_allclose(values,repeated,rtol=2e-5,atol=2e-5)
    cpu=PairingPredictor(inputs['x'].shape[1],member['hidden'],scfg['training']['layers'],member['dropout'])
    cpu.load_state_dict({k:v.detach().cpu() for k,v in state['state_dict'].items()});cpu.eval()
    cpu_x=torch.as_tensor(inputs['x']);cpu_flags=torch.as_tensor(inputs['mature_flags'])
    with torch.no_grad():cz=cpu.encode(cpu_x,adj.cpu())
    cpu_scores=score(cpu,cz,pairs,channels.cpu(),cpu_flags,cfg['execution']['replay_batch_size'])
    np.testing.assert_allclose(values,cpu_scores,rtol=2e-5,atol=2e-5)
    receipt={'key':member['key'],'checkpoint_sha256':digest(checkpoint),'phase':phase,'replayed':replay,'smoke_pairs':smoke,
             'device':torch.cuda.get_device_name(0) if device.type=='cuda' else 'explicit synthetic CPU'}
    receipt['cpu_reference_max_absolute_difference']=float(np.max(np.abs(values-cpu_scores)))
    receipt['primary_vs_cpu_score_agreement']=True
    if phase=='val':receipt['validation_ap_check']=numerical_ap_check(member['validation_ap'],p['val_labels'],values,cfg['verification']['max_ap_envelope_width'])
    return values,receipt


def develop(cfg: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    """Reproduce validation scores and freeze a single equal-effort ensemble search."""
    suite=suite_path(cfg);check_plan(plan)
    if (suite/'selection.json').exists():return json.loads((suite/'selection.json').read_text())
    manifest=json.loads((suite/'source_manifest.json').read_text());validation={};receipts=[]
    for member in manifest['members']:
        values,receipt=score_member(cfg,manifest,member,'val');validation[member['key']]=values;receipts.append(receipt)
    np.savez_compressed(suite/'validation_logits.npz',**validation);write_json(suite/'validation_replays.json',receipts)
    p=np.load(ROOT/manifest['source']/'protocol.npz')
    selected,search,candidate=choose_ensembles(manifest['search'],manifest['members'],validation,p['val_labels'],manifest['seeds'],cfg['selection']['ensemble_sizes'])
    c=next(r['mean_validation_ap'] for r in selected if r['condition']==candidate)
    controls=[r['mean_validation_ap'] for r in selected if r['condition'] in {'unary','decoy_seed'}]
    bounds={}
    for chosen in selected:
        intervals=[]
        for seed in manifest['seeds']:
            vector=ensemble_scores(validation,manifest['members'],chosen['config_ids'],seed)
            keys=[m['key'] for m in manifest['members'] if m['config_id'] in chosen['config_ids'] and m['seed']==seed]
            error=np.mean([.25*(2e-5+2e-5*np.abs(validation[k])) for k in keys],axis=0)
            intervals.append(probability_ap_envelope(p['val_labels'],vector,error))
        bounds[chosen['condition']]=np.mean(intervals,axis=0).tolist()
    reference_bounds=[]
    for saved in manifest['reference']['runs']:
        old=np.load(ROOT/saved['run']/'predictions.npz')['validation']
        reference_bounds.append(probability_ap_envelope(p['val_labels'],probabilities(old),.25*(2e-5+2e-5*np.abs(old))))
    reference_upper=float(np.mean(reference_bounds,axis=0)[1])
    conservative_gate=bounds[candidate][0]>reference_upper+cfg['selection']['min_reference_validation_gain'] and bounds[candidate][0]>max(bounds[k][1] for k in ['unary','decoy_seed'])+cfg['selection']['min_control_validation_gain']
    decision={'status':'locked','selected':selected,'search':search,'candidate_condition':candidate,
        'proceed_to_test':conservative_gate,
        'validation_numerical_bounds':bounds,'reference_validation_upper_bound':reference_upper,
        'reference_validation_ap':manifest['reference']['mean_validation_ap'],'plan_sha256':digest(suite/'plan.json'),
        'validation_sha256':digest(suite/'validation_logits.npz'),'locked_at_utc':datetime.now(timezone.utc).isoformat(),
        'new_ensemble_test_scored':False,'original_test_previously_inspected':True}
    write_json(suite/'selection.json',decision)
    write_json(suite/'summary.json',{'status':'selection_locked' if decision['proceed_to_test'] else 'development_stopped',
                                    'new_ensemble_test_scored':False,'gate_passed':decision['proceed_to_test']})
    return decision


def paired_intervals(labels: np.ndarray, groups: np.ndarray, predictions: dict[tuple[str,int],np.ndarray],
                     candidate: str, seeds: list[int], replicates: int, seed: int) -> list[dict[str, Any]]:
    """Resample observed-query clusters with saved positive/negative blocks together."""
    n=len(groups)
    np.testing.assert_array_equal(labels,np.r_[np.ones(n),np.zeros(n)])
    indexes=[np.flatnonzero(groups==group) for group in np.unique(groups)]
    rng=np.random.default_rng(seed);values={c:[] for c in ['unary','decoy_seed','previous_raw']}
    for _ in range(replicates):
        ids=np.concatenate([indexes[i] for i in rng.integers(len(indexes),size=len(indexes))]);ids=np.r_[ids,ids+n]
        for control in values:
            changes=[average_precision_score(labels[ids],predictions[(candidate,s)][ids])-average_precision_score(labels[ids],predictions[(control,s)][ids]) for s in seeds]
            values[control].append(float(np.mean(changes)))
    return [{'control':c,'lower':float(np.quantile(v,.025)),'upper':float(np.quantile(v,.975)),
             'replicates':replicates,'query_head_clusters':len(indexes),'seed':seed,'scope':'descriptive; previously inspected internal split'} for c,v in values.items()]


def evaluate(cfg: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    """Score the frozen selection once and retain every paired comparison."""
    suite=suite_path(cfg);check_plan(plan);selection=json.loads((suite/'selection.json').read_text())
    if selection['status']!='locked' or not selection['proceed_to_test']:raise ValueError('validation improvement gate failed')
    if selection['plan_sha256']!=digest(suite/'plan.json') or selection['validation_sha256']!=digest(suite/'validation_logits.npz'):raise ValueError('locked plan or validation cache changed')
    if (suite/'verified_results.json').exists():raise RuntimeError('final ensemble evaluation already retained')
    selection_sha=digest(suite/'selection.json');manifest=json.loads((suite/'source_manifest.json').read_text())
    needed={i for r in selection['selected'] for i in r['config_ids']};individual={};receipts=[]
    for member in manifest['members']:
        if member['config_id'] not in needed:continue
        values,receipt=score_member(cfg,manifest,member,'test');individual[member['key']]=values;receipts.append(receipt)
    np.savez_compressed(suite/'test_logits.npz',**individual);write_json(suite/'test_replays.json',receipts)
    protocol=dict(np.load(ROOT/manifest['source']/'protocol.npz'));scfg=manifest['source_config']
    data=dict(np.load(ROOT/scfg['source_suite']/'inputs.npz'));audit_protocol(data,protocol)
    np.testing.assert_array_equal(protocol['test_pairs'][:int(protocol['test_labels'].sum()),0],protocol['test_pairs'][int(protocol['test_labels'].sum()):,0])
    validation=dict(np.load(suite/'validation_logits.npz'));predictions={};saved_scores={};rows=[]
    for chosen in selection['selected']:
        condition=chosen['condition']
        for seed in manifest['seeds']:
            val=ensemble_scores(validation,manifest['members'],chosen['config_ids'],seed)
            test=ensemble_scores(individual,manifest['members'],chosen['config_ids'],seed)
            predictions[(condition,seed)]=test;saved_scores[condition+f'_seed{seed}']=test;saved_scores[condition+f'_seed{seed}_validation']=val
            threshold=validation_threshold(protocol['val_labels'],val)
            rows.append({'condition':condition,'seed':seed,'members':chosen['k'],
                         'ap':float(average_precision_score(protocol['test_labels'],test)),
                         'auroc':float(roc_auc_score(protocol['test_labels'],test)),
                         'validation_f1_threshold':threshold,'f1':float(f1_score(protocol['test_labels'],test>=threshold))})
    for saved in manifest['reference']['runs']:
        old=np.load(ROOT/saved['run']/'predictions.npz')['test'];predictions[('previous_raw',saved['seed'])]=old
        saved_scores[f'previous_raw_seed{saved["seed"]}']=old
    np.savez_compressed(suite/'ensemble_predictions.npz',**saved_scores)
    aggregates=[{'condition':c,'members_per_seed':next(r['k'] for r in selection['selected'] if r['condition']==c),
                 **{key:{'mean':float(np.mean([r[key] for r in rows if r['condition']==c])),
                         'sample_sd':float(np.std([r[key] for r in rows if r['condition']==c],ddof=1))} for key in ['ap','auroc','f1']}}
                for c in sorted({r['condition'] for r in rows})]
    candidate=selection['candidate_condition'];contrasts=[]
    for control in ['unary','decoy_seed','previous_raw']:
        changes=[float(average_precision_score(protocol['test_labels'],predictions[(candidate,s)]))-float(average_precision_score(protocol['test_labels'],predictions[(control,s)])) for s in manifest['seeds']]
        contrasts.append({'control':control,'mean':float(np.mean(changes)),'sample_sd':float(np.std(changes,ddof=1)),
                          'paired_ap_changes':changes,'positive_seeds':sum(v>0 for v in changes)})
    n=int(protocol['test_labels'].sum());groups=data['sequence_groups'][protocol['test_pairs'][:n,0]]
    intervals=paired_intervals(protocol['test_labels'],groups,predictions,candidate,manifest['seeds'],cfg['evaluation']['bootstrap_replicates'],cfg['evaluation']['bootstrap_seed'])
    pooled=[]
    for condition in sorted({r['condition'] for r in rows}):
        values=np.mean([predictions[(condition,s)] for s in manifest['seeds']],axis=0)
        pooled.append({'condition':condition,'neural_members':next(r['k'] for r in selection['selected'] if r['condition']==condition)*len(manifest['seeds']),
                       'ap':float(average_precision_score(protocol['test_labels'],values)),'auroc':float(roc_auc_score(protocol['test_labels'],values)),
                       'interpretation':'one fixed pooled predictor, not three independent replicates'})
    robust=all(c['positive_seeds']==len(manifest['seeds']) and c['mean']>0 for c in contrasts) and all(c['lower']>0 for c in intervals)
    observed=next(c['mean'] for c in contrasts if c['control']=='previous_raw')>0
    result={'status':'completed','finding':'robust_exploratory_improvement' if robust else 'observed_gain_not_robust' if observed else 'no_additional_improvement',
            'candidate_condition':candidate,'selection_sha256':selection_sha,'checkpoint_replays':len(receipts),
            'validation_checkpoint_replays':len(manifest['members']),'aggregates':aggregates,'per_seed':rows,
            'paired_contrasts':contrasts,'bootstrap_intervals':intervals,'pooled_secondary':pooled,
            'limits':['previously inspected internal test; exploratory follow-up, not independent confirmation',
                      'versioned numerical verification after a preserved historical validation AP scalar drift; CPU/GPU scores checked and validation gate uses conservative bounds',
                      'no new biological method or calibrated probability claim',
                      'shared split, correlated ensemble members, query-head bootstrap omits some graph/source dependence',
                      'additional inference cost; count members rather than treating an ensemble as one model']}
    write_json(suite/'verified_results.json',result);write_json(suite/'summary.json',{'status':'completed','finding':result['finding'],'new_ensemble_test_scored':True})
    return result


def main() -> None:
    """Execute a bounded validation-then-evaluation pipeline with immutable receipts."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--action',choices=['develop','evaluate','pipeline'],default='pipeline');args=parser.parse_args()
    path=ROOT/args.config;cfg=yaml.safe_load(path.read_text());set_seed(cfg['seed']);torch.set_num_threads(cfg['execution']['threads'])
    suite=suite_path(cfg);suite.mkdir(parents=True,exist_ok=True);setup_logging('INFO',log_file=suite/'pipeline.log');started=time.time()
    if cfg['execution']['device']=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA required; no silent CPU fallback')
    try:
        plan=prepare(cfg,path)
        if args.action in {'develop','pipeline'}:
            decision=develop(cfg,plan);LOG.info('Validation selection: %s',decision)
        if args.action=='evaluate' or args.action=='pipeline' and decision['proceed_to_test']:
            result=evaluate(cfg,plan);LOG.info('Result: %s',result['finding'])
        LOG.info('Completed action=%s seconds=%.2f',args.action,time.time()-started)
    except Exception as exc:
        write_json(suite/'failure.json',{'status':'failed','error':str(exc),'traceback':traceback.format_exc(),'command':sys.argv})
        previous=json.loads((suite/'summary.json').read_text()) if (suite/'summary.json').exists() else {}
        write_json(suite/'summary.json',{'status':'failed','error':str(exc),'last_phase_record':previous});raise
    print(json.dumps({'status':'completed','action':args.action,'suite':str(suite)}))


if __name__=='__main__':main()
