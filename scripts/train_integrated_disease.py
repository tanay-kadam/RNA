"""Publication-controlled disease-model development and frozen confirmation."""
from __future__ import annotations

import argparse
from collections import OrderedDict
import copy
import gzip
import json
import os
from pathlib import Path
import pickle
import sys
import time

import numpy as np
from sklearn.metrics import average_precision_score
import torch
from torch.nn import functional as F
import yaml

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.prepare_integrated_study import load_path_index
from src.graph.integrated_protocol import mean_adjacency
from src.graph.publication_paths import WitnessPath
from src.models.publication_disease import PublicationDiseaseModel,RelationalDiseaseGNN
from src.utils import get_logger,set_seed,setup_logging
from src.utils.integrated_artifacts import digest,write_json

LOG=get_logger(__name__)


def trial_name(job: dict) -> str:
    """Use one stable identity per condition, width and initialization."""
    return f"{job['condition']}_h{job['hidden']}_seed{job['seed']}"


def adjacency(index: object,forbidden: frozenset[tuple[int,int]],device: str) -> list[torch.Tensor]:
    """Use precisely the same permitted witness graph as the path extractor."""
    edges=[[],[],[]]
    for (a,b),(_,kind) in index.edges.items():
        if kind==2 and (a,b-index.disease_offset) in forbidden:continue
        edges[kind].append((a,b))
    n=max((max(pair) for pair in index.edges),default=index.disease_offset-1)+1
    n=max(n,index.disease_offset+index.num_diseases)
    return [mean_adjacency(np.asarray(p,dtype=np.int64).reshape(-1,2),n,device) for p in edges]


def load_features(cfg: dict,run: Path,data: dict,associations: list[dict],device: str,normalization: dict | None=None) -> tuple[list[torch.Tensor],dict]:
    """Fit normalization only on permitted training RNA/protein feature rows."""
    selection=json.loads((run/'encoder_selection.json').read_text())
    x=np.load(ROOT/cfg['paths']['embeddings_dir']/selection['encoder']/(selection['treatment']+'.npy'))
    protein=data['protein_features'];disease=np.load(run/'disease_features.npy')
    if normalization is None:
        ids=np.unique([r['rna'] for r in associations if r['split']=='train'])
        mean=x[ids].mean(0);std=x[ids].std(0);std[std<1e-6]=1
        pm=protein.mean(0);ps=protein.std(0);ps[ps<1e-6]=1
        normalization={'rna_mean':mean,'rna_std':std,'protein_mean':pm,'protein_std':ps}
    features=[torch.tensor((x-normalization['rna_mean'])/normalization['rna_std'],device=device),
        torch.tensor((protein-normalization['protein_mean'])/normalization['protein_std'],device=device),torch.tensor(disease,device=device)]
    return features,normalization


def evaluate(model: object,condition: str,features: list[torch.Tensor],index: object,cfg: dict,run: Path,
             associations: list[dict],eligible: np.ndarray,phase: str,seed: int,smoke: bool=False) -> tuple[dict,np.ndarray]:
    """Rank all covered RNAs and filter only training associations, never hidden answers."""
    model.eval();device=str(features[0].device)
    context=adjacency(index,frozenset(),device) if condition=='rgcn' else None
    with torch.no_grad():z=model.encode(*features,context) if condition=='rgcn' else model.encode(*features)
    if smoke:eligible=eligible[:1]
    scores=np.zeros((len(eligible),index.nrna),dtype=np.float32);metrics=[]
    for row,disease in enumerate(eligible):
        disease=int(disease)
        if condition not in {'features','rgcn'}:
            pathfile=run/'candidate_paths'/f'disease{disease}.pkl.gz'
            with gzip.open(pathfile,'rb') as handle:paths=pickle.load(handle)
            if condition=='no_protein':paths=[tuple(p for p in group if len(p.nodes)==3) for group in paths]
        else:paths=[()]*index.nrna
        limit=min(index.nrna,64) if smoke else index.nrna
        with torch.no_grad():
            for begin in range(0,limit,cfg['training']['batch_size']):
                end=min(begin+cfg['training']['batch_size'],limit)
                pairs=torch.tensor(np.column_stack([np.arange(begin,end),np.full(end-begin,disease)]),device=device)
                if condition=='rgcn':value=model.score(z,pairs,index.disease_offset)
                else:value=model.score_batch(z,pairs,index.disease_offset,paths[begin:end],condition in {'budget','combined','shuffled','no_protein','random_exclusion'},seed if condition=='shuffled' else None)
                scores[row,begin:end]=value.sigmoid().cpu().numpy()
        known={r['rna'] for r in associations if r['disease']==disease and r['split']=='train'}
        positives={r['rna'] for r in associations if r['disease']==disease and r['split']==phase}
        candidates=np.array([i for i in range(limit) if i not in known],dtype=np.int64)
        labels=np.isin(candidates,list(positives)).astype(int)
        if not labels.any():
            if smoke:continue
            raise ValueError(f'no {phase} positives for disease {disease}')
        ap=float(average_precision_score(labels,scores[row,candidates]));ranks=[]
        neg=scores[row,candidates[labels==0]]
        for node in candidates[labels==1]:
            score=scores[row,node];ranks.append(1+np.sum(neg>score)+.5*np.sum(neg==score))
        metrics.append({'disease':disease,'ap':ap,'mrr':float(np.mean(1/np.asarray(ranks))),'hits10':float(np.mean(np.asarray(ranks)<=10)),
            'positives':int(labels.sum()),'candidates':len(candidates)})
    return {'macro_ap':float(np.mean([r['ap'] for r in metrics])) if metrics else 0.,'macro_mrr':float(np.mean([r['mrr'] for r in metrics])) if metrics else 0.,'per_disease':metrics},scores


def train(cfg: dict,protocol: dict,job: dict,smoke: bool) -> dict:
    """Sample fixed matched blocks, excluding identical direct assertions for all methods."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];folder=run/('disease_smokes' if smoke else 'disease_trials')/trial_name(job);folder.mkdir(parents=True,exist_ok=True)
    if (folder/'summary.json').exists():
        record=json.loads((folder/'summary.json').read_text())
        if record.get('status') in {'completed','smoke_passed'} and digest(folder/'checkpoint.pt')==record['checkpoint_sha256']:return record
        raise RuntimeError('existing incomplete disease trial retained')
    set_seed(job['seed']);torch.set_num_threads(cfg['training']['threads']);setup_logging('INFO',log_file=folder/'train.log')
    if not torch.cuda.is_available():raise RuntimeError('CUDA required')
    index,data=load_path_index(cfg);associations=json.loads((run/'disease_assertions.json').read_text());index.num_diseases=len(json.loads((run/'diseases.json').read_text()))
    p=dict(np.load(run/'disease_protocol.npz'));features,normal=load_features(cfg,run,data,associations,'cuda')
    condition=job['condition'];cls=RelationalDiseaseGNN if condition=='rgcn' else PublicationDiseaseModel
    model=cls(*(f.shape[1] for f in features),job['hidden'],cfg['training']['dropout']).cuda();optimizer=torch.optim.Adam(model.parameters(),lr=cfg['training']['lr'])
    started=time.time();best=-1.;state=None;best_epoch=0;history=[];rng=np.random.default_rng(job['seed']);cache=OrderedDict()
    max_cache=protocol['disease']['path_cache_max_entries'];blocks=np.unique(p['block_ids']);block_count=max(1,protocol['disease']['training_examples_per_epoch']//cfg['training']['batch_size'])
    record={'status':'running','job':job,'device':torch.cuda.get_device_name(0),'gpu':os.environ.get('CUDA_VISIBLE_DEVICES'),
        'command':sys.argv,'test_evaluated':False,'source_sha256':digest(Path(__file__)),'protocol_sha256':digest(run/'disease_protocol.npz'),
        'encoder_selection_sha256':digest(run/'encoder_selection.json'),'parameters':sum(v.numel() for v in model.parameters())}
    write_json(folder/'summary.json',record);(folder/'links_report.txt').write_text('Publication-controlled disease development; test not evaluated.\n')
    max_epoch=cfg['smoke']['epochs'] if smoke else cfg['training']['epochs']
    for epoch in range(1,max_epoch+1):
        if time.time()-started>protocol['disease']['max_wall_seconds_per_trial']:raise TimeoutError('trial wall-clock budget exceeded; no completion claimed')
        model.train();losses=[]
        chosen=rng.permutation(blocks)[:1 if smoke else block_count]
        for block in chosen:
            ids=np.flatnonzero(p['block_ids']==block)
            if smoke:ids=ids[:max(1,cfg['smoke']['examples']//2)]
            pos=p['positive'][ids];neg=p['negative'][ids]
            forbidden=frozenset(tuple(map(int,pair)) for pair in pos)
            pairs=np.concatenate([pos,neg]);pair_tensor=torch.tensor(pairs,device='cuda');labels=torch.cat([torch.ones(len(pos)),torch.zeros(len(pos))]).cuda()
            optimizer.zero_grad()
            if condition=='rgcn':
                z=model.encode(*features,adjacency(index,forbidden,'cuda'));logits=model.score(z,pair_tensor,index.disease_offset)
            else:
                z=model.encode(*features);paths=[]
                for i,(a,d) in enumerate(pairs):
                    positive=tuple(map(int,pos[i%len(pos)]));excluded=frozenset(index.answer_publications.get(positive,set())) if condition in {'exclusion','combined','shuffled','no_protein','random_exclusion'} else frozenset()
                    key=(int(a),int(d),int(block),excluded,condition=='no_protein',condition=='random_exclusion')
                    if condition=='features':group=()
                    elif key in cache:group=cache[key];cache.move_to_end(key)
                    else:
                        if condition=='random_exclusion':
                            # Match the number of removed witness occurrences, not the number of PMID labels.
                            original_edges=index.edges
                            removal_count=sum(sum(p in excluded for p in pubs) for pubs,_ in original_edges.values())
                            occurrences=[(edge,pub) for edge,(pubs,_) in sorted(original_edges.items()) for pub in pubs]
                            local=np.random.default_rng(cfg['seed']+positive[0]*100003+positive[1]);removed=set(int(v) for v in local.choice(len(occurrences),min(removal_count,len(occurrences)),replace=False))
                            chosen_removals={occurrences[v] for v in removed};index.edges={edge:(tuple(p for p in pubs if (edge,p) not in chosen_removals),kind) for edge,(pubs,kind) in original_edges.items()}
                            group=index.query(int(a),int(d),include_protein=True,forbidden_associations=forbidden);index.edges=original_edges
                        else:group=index.query(int(a),int(d),excluded,condition!='no_protein',forbidden)
                        cache[key]=group
                        while len(cache)>max_cache:cache.popitem(last=False)
                    paths.append(group)
                logits=model.score_batch(z,pair_tensor,index.disease_offset,paths,condition in {'budget','combined','shuffled','no_protein','random_exclusion'},job['seed'] if condition=='shuffled' else None)
            loss=F.binary_cross_entropy_with_logits(logits,labels)
            if not torch.isfinite(loss):raise ValueError('nonfinite disease loss')
            loss.backward()
            if any(v.grad is not None and not torch.isfinite(v.grad).all() for v in model.parameters()):raise ValueError('nonfinite disease gradient')
            optimizer.step();losses.append(float(loss))
        if smoke or epoch==1 or epoch%protocol['disease']['evaluate_every_epochs']==0:
            metrics,scores=evaluate(model,condition,features,index,cfg,run,associations,p['eligible_diseases'],'validation',job['seed'],smoke)
            ap=metrics['macro_ap'];history.append({'epoch':epoch,'loss':float(np.mean(losses)),'validation_macro_ap':ap,'elapsed_seconds':time.time()-started})
            LOG.info('epoch %d validation macro AP %.6f elapsed %.1fs',epoch,ap,time.time()-started)
            if ap>best:
                best=ap;best_epoch=epoch;state=copy.deepcopy({k:v.detach().cpu() for k,v in model.state_dict().items()});best_scores=scores.copy();best_metrics=metrics
            write_json(folder/'progress.json',{'epoch':epoch,'best_epoch':best_epoch,'validation_macro_ap':best,'elapsed_seconds':time.time()-started})
            if not smoke and epoch>=cfg['training']['min_epochs'] and epoch-best_epoch>=cfg['training']['patience']:break
    torch.save({'state_dict':state,'job':job,'normalization':normal,'feature_dims':[f.shape[1] for f in features]},folder/'checkpoint.pt')
    np.savez_compressed(folder/'validation_predictions.npz',scores=best_scores,diseases=p['eligible_diseases'][:1] if smoke else p['eligible_diseases'])
    write_json(folder/'validation_metrics.json',best_metrics);write_json(folder/'history.json',history)
    record.update(status='smoke_passed' if smoke else 'completed',validation_macro_ap=best,best_epoch=best_epoch,epochs=epoch,elapsed_seconds=time.time()-started,checkpoint_sha256=digest(folder/'checkpoint.pt'))
    write_json(folder/'summary.json',record);return record


def confirmation(cfg: dict,job: dict,device: str='cuda') -> dict:
    """Open test only for the frozen selected configurations, with checkpoint replay."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];selection=json.loads((run/'disease_selection.json').read_text())
    if selection['widths'].get(job['condition'])!=job['hidden'] or job['seed'] not in cfg['training']['confirmation_seeds']:raise ValueError('test job outside locked selection')
    folder=run/'disease_trials'/trial_name(job);summary=json.loads((folder/'summary.json').read_text())
    if summary['status']!='completed' or digest(folder/'checkpoint.pt')!=summary['checkpoint_sha256']:raise RuntimeError('incomplete or changed checkpoint')
    index,data=load_path_index(cfg);associations=json.loads((run/'disease_assertions.json').read_text());index.num_diseases=len(json.loads((run/'diseases.json').read_text()))
    checkpoint=torch.load(folder/'checkpoint.pt',map_location='cpu',weights_only=False);features,_=load_features(cfg,run,data,associations,device,checkpoint['normalization'])
    cls=RelationalDiseaseGNN if job['condition']=='rgcn' else PublicationDiseaseModel
    model=cls(*checkpoint['feature_dims'],job['hidden'],cfg['training']['dropout']).to(device);model.load_state_dict(checkpoint['state_dict'],strict=True)
    eligible=np.load(run/'disease_protocol.npz')['eligible_diseases']
    if device=='cuda':
        val,val_scores=evaluate(model,job['condition'],features,index,cfg,run,associations,eligible,'validation',job['seed'])
        saved=np.load(folder/'validation_predictions.npz')['scores'];np.testing.assert_allclose(val_scores,saved,atol=2e-5,rtol=2e-5)
        metrics,scores=evaluate(model,job['condition'],features,index,cfg,run,associations,eligible,'test',job['seed'])
        np.savez_compressed(folder/'test_predictions.npz',scores=scores,diseases=eligible);write_json(folder/'test_metrics.json',metrics)
        result={'status':'test_completed','job':job,'checkpoint_sha256':digest(folder/'checkpoint.pt'),'test_macro_ap':metrics['macro_ap'],
                'predictions_sha256':digest(folder/'test_predictions.npz'),'validation_replay_max_error':float(np.max(np.abs(val_scores-saved)))}
        write_json(folder/'confirmation.json',result);return result
    metrics,scores=evaluate(model,job['condition'],features,index,cfg,run,associations,eligible,'test',job['seed'])
    saved=np.load(folder/'test_predictions.npz')['scores'];np.testing.assert_allclose(scores,saved,atol=2e-5,rtol=2e-5)
    result={'status':'cpu_replay_passed','max_error':float(np.max(np.abs(scores-saved))),'job':job}
    write_json(folder/'cpu_replay.json',result);return result


def main() -> None:
    """Train or confirm one explicit, device-bound experiment."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--job',required=True);parser.add_argument('--protocol',default='configs/integrated_study_protocol.yaml');parser.add_argument('--smoke',action='store_true');parser.add_argument('--stage',choices=['train','test','replay'],default='train');args=parser.parse_args()
    cfg=yaml.safe_load(Path(args.config).read_text());job=json.loads(args.job);set_seed(job['seed']);torch.set_num_threads(cfg['training']['threads'])
    record=train(cfg,yaml.safe_load(Path(args.protocol).read_text()),job,args.smoke) if args.stage=='train' else confirmation(cfg,job,'cpu' if args.stage=='replay' else 'cuda')
    print(json.dumps(record))


if __name__=='__main__':main()
