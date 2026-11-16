"""Matched-context CasRx difference pilot using baseline expression and gene structure."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
import re
from typing import Any
import zipfile

import numpy as np
from sklearn.decomposition import PCA
from sklearn.linear_model import Ridge
import torch
from torch import nn
import torch.nn.functional as F

from src.models.one_week import parse_structure, transcript_accessions
from src.utils import get_logger, set_seed

LOG=get_logger(__name__)


def parse_casrx_tables(tables: dict[str,list[dict[str,str]]], cfg: dict) -> dict[str,Any]:
    """Match quantitative primary-screen rows to validated structure/expression records."""
    cc=cfg['casrx'];structures={};rejected=0
    for row in tables['structure']:
        try:structures[row['LncRNA_family_ID']]=parse_structure(row)
        except (ValueError,KeyError):rejected+=1
    mapping={r['LncRNA_family_ID']:r for r in tables['mapping']}
    expression={r['gene_name']:r for r in tables['expression']}
    outcomes={};duplicates=set()
    for row in tables['outcomes']:
        if row['Type']!=cc['type'] or row['library']!=cc['library']:continue
        key=row['Gene_ID']
        if key in outcomes:duplicates.add(key)
        outcomes[key]=row
    genes=[];features=[];values=[];gene_expression=[];conservation=[]
    for key,row in sorted(outcomes.items()):
        if key in duplicates or key not in structures or key not in expression:continue
        try:
            y=np.array([float(row[c+'.LFC']) for c in cc['contexts']])
            exp=np.array([np.mean([float(expression[key][c+s]) for s in cc['expression_suffixes']]) for c in cc['expression_contexts']])
        except (ValueError,KeyError):continue
        if not np.isfinite(y).all() or not np.isfinite(exp).all() or (exp<0).any():continue
        conserved=float(mapping.get(key,{}).get('evolutionary_conserved?')=='yes')
        genes.append(key);features.append(structures[key]+[conserved]);values.append(y);gene_expression.append(exp);conservation.append(conserved)
    # Context descriptors use measured parental protein-coding expression, excluding screen outcomes.
    coding=[]
    for key,row in expression.items():
        if not key.startswith('ENSG'):continue
        try:exp=np.array([np.mean([float(row[c+s]) for s in cc['expression_suffixes']]) for c in cc['expression_contexts']])
        except (ValueError,KeyError):continue
        if np.isfinite(exp).all() and np.all(exp>=0):coding.append(np.log1p(exp))
    if not coding:raise ValueError('no baseline context expression descriptors')
    return {'genes':genes,'gene_features':np.array(features,dtype=np.float32),'outcomes':np.array(values,dtype=np.float32),
        'expression':np.log1p(np.array(gene_expression,dtype=np.float32)),'context_expression':np.array(coding,dtype=np.float32).T,
        'mapping':mapping,'invalid_structures':rejected,'duplicate_genes_excluded':len(duplicates),
        'raw_outcome_rows':len(tables['outcomes']),'context_descriptor_genes':len(coding)}


def difference_design(gene: np.ndarray, expression: np.ndarray, context: np.ndarray,
                      indexes: np.ndarray, pairs: list[tuple[int,int]], mode: str) -> tuple[np.ndarray,np.ndarray]:
    """Antisymmetric context differences with optional gene-context interactions."""
    parts=[];ids=[]
    for a,b in pairs:
        delta=np.repeat((context[a]-context[b])[None],len(indexes),0)
        feature=np.c_[delta,expression[indexes,a]-expression[indexes,b]]
        if mode=='bilinear':feature=np.c_[feature,(gene[indexes,:,None]*delta[:,None,:]).reshape(len(indexes),-1)]
        parts.append(feature);ids.extend((int(i),a,b) for i in indexes)
    return np.concatenate(parts).astype(np.float32),np.array(ids,dtype=np.int64)


def context_features(gene: np.ndarray, expression: np.ndarray, context: np.ndarray,
                     indexes: np.ndarray, cells: list[int]) -> tuple[np.ndarray,np.ndarray]:
    """Pre-outcome features for an RNA in one measured context."""
    features=[];ids=[]
    for cell in cells:
        c=np.repeat(context[cell:cell+1],len(indexes),0)
        g=gene[indexes]
        features.append(np.c_[g,expression[indexes,cell],c,(g[:,:,None]*c[:,None,:]).reshape(len(indexes),-1)])
        ids.extend((int(i),cell) for i in indexes)
    return np.concatenate(features).astype(np.float32),np.array(ids,dtype=np.int64)


def casrx_task(cfg: dict, folder: Path) -> None:
    """Hold out both genes and cell contexts, comparing absolute and contrast learning."""
    from scripts.run_one_week_tests import ROOT,digest,write_json,fit_model
    cc=cfg['casrx'];tc=cfg['training'];device=torch.device(tc['device'])
    with zipfile.ZipFile(ROOT/cfg['inputs']['casrx_zip']) as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read(cfg['inputs']['casrx_inner']))) as inner:
            tables={}
            for kind,name in cc['tables'].items():
                text=inner.read(cfg['inputs']['casrx_prefix']+name).decode('utf-8',errors='replace')
                tables[kind]=list(csv.DictReader(io.StringIO(text),delimiter='\t' if name.endswith('.tsv') else ','))
    parsed=parse_casrx_tables(tables,cfg);n=len(parsed['genes'])
    if n<cc['minimum_genes']:
        write_json(folder/'summary.json',{'status':'data_gated','eligible_genes':n,'reason':'insufficient matched quantitative genes'});return
    rng=np.random.default_rng(cfg['seed']);order=rng.permutation(n)
    cut=int(n*cc['genes_train_fraction']);cut2=cut+int(n*cc['genes_validation_fraction'])
    partitions={'train':order[:cut],'val':order[cut:cut2],'test':order[cut2:]}
    np.savez_compressed(folder/'gene_partitions.npz',**partitions)
    nodes=list(csv.DictReader((ROOT/cfg['inputs']['original_nodes']).open(),delimiter='\t'))
    graph_ids={v for row in nodes for v in transcript_accessions(row['node_id']+' '+row['name'])}
    mapped=[g for g in parsed['genes'] if transcript_accessions(parsed['mapping'].get(g,{}).get('Transcript_ID',''))&graph_ids]
    write_json(folder/'eligibility.json',{'eligible_genes':n,'invalid_structures':parsed['invalid_structures'],
        'duplicate_genes_excluded':parsed['duplicate_genes_excluded'],'raw_outcome_rows':parsed['raw_outcome_rows'],
        'context_descriptor_genes':parsed['context_descriptor_genes'],'graph_identifier_mapped_genes':len(mapped),
        'mapped_fraction':len(mapped)/n,'features':'gene structure/conservation and parental Pool expression; no outcome-derived input',
        'context_names':cc['contexts'],'training_genes':len(partitions['train']),'validation_genes':len(partitions['val']),'test_genes':len(partitions['test'])})
    y=parsed['outcomes'];g=parsed['gene_features'];mean=g[partitions['train']].mean(0);sd=g[partitions['train']].std(0);sd[sd<1e-6]=1;g=(g-mean)/sd
    records=[];results=[];predictions={};all_arrays={};valcell=cc['contexts'].index(cc['validation_context'])
    for testname in cc['test_contexts']:
        testcell=cc['contexts'].index(testname);traincells=[c for c in range(len(cc['contexts'])) if c not in [valcell,testcell]]
        raw=parsed['context_expression'];cm=raw[traincells].mean(0);cs=raw[traincells].std(0);cs[cs<1e-6]=1
        context=PCA(n_components=min(cc['context_pca'],len(traincells)-1),random_state=cfg['seed']).fit((raw[traincells]-cm)/cs).transform((raw-cm)/cs).astype(np.float32)
        context/=np.maximum(1,context[traincells].std(0))
        expression=parsed['expression'];em=expression[partitions['train']][:,traincells].mean();es=expression[partitions['train']][:,traincells].std();expression=(expression-em)/max(float(es),1e-6)
        pairs={'train':[(a,b) for i,a in enumerate(traincells) for b in traincells[i+1:]],
               'val':[(valcell,c) for c in traincells], 'test':[(testcell,c) for c in traincells]}
        designs={};identities={};labels={}
        for mode in ['context_linear','bilinear']:
            designs[mode]={}
            for phase in ['train','val','test']:
                x,ids=difference_design(g,expression,context,partitions[phase],pairs[phase],mode)
                designs[mode][phase]=x;identities[phase]=ids;labels[phase]=y[ids[:,0],ids[:,1]]-y[ids[:,0],ids[:,2]]
            scale=designs[mode]['train'].std(0);scale[scale<1e-6]=1
            designs[mode]={ph:x/scale for ph,x in designs[mode].items()}
        for phase in ['val','test']:
            predictions[f'{testname}_{phase}_labels']=labels[phase];all_arrays[f'{testname}_{phase}_ids']=identities[phase]
        zero={ph:float(np.abs(labels[ph]).mean()) for ph in ['val','test']}
        results.append({'test_context':testname,'mode':'zero','seed':0,'val_mae':zero['val'],'test_mae':zero['test']})
        for mode in ['context_linear','bilinear']:
            candidates=[]
            for alpha in cc['ridges']:
                model=Ridge(alpha=alpha,fit_intercept=False).fit(designs[mode]['train'],labels['train'])
                val=model.predict(designs[mode]['val']);loss=float(np.abs(val-labels['val']).mean())
                candidates.append((loss,alpha,model));records.append({'test_context':testname,'mode':mode,'alpha':alpha,'val_mae':loss})
            loss,alpha,model=min(candidates,key=lambda v:v[0]);row={'test_context':testname,'mode':mode,'seed':0,'alpha':alpha,'val_mae':loss}
            for phase in ['val','test']:
                values=model.predict(designs[mode][phase]);predictions[f'{testname}_{mode}_0_{phase}']=values;row[phase+'_mae']=float(np.abs(values-labels[phase]).mean())
            results.append(row)
        # A shared scalar outcome map makes every predicted difference antisymmetric and cycle-consistent.
        feature_by_phase={};cellids={};absolute_labels={}
        for phase in ['train','val','test']:
            cells=sorted({v for pair in pairs[phase] for v in pair})
            feature_by_phase[phase],cellids[phase]=context_features(g,expression,context,partitions[phase],cells)
            ids=cellids[phase];absolute_labels[phase]=y[ids[:,0],ids[:,1]]
        fm=feature_by_phase['train'].mean(0);fs=feature_by_phase['train'].std(0);fs[fs<1e-6]=1
        tf={ph:torch.as_tensor((x-fm)/fs,device=device) for ph,x in feature_by_phase.items()}
        idx={}
        for phase,ids in cellids.items():
            lookup={tuple(v):i for i,v in enumerate(ids)}
            idx[phase]=torch.as_tensor([[lookup[int(i),int(a)],lookup[int(i),int(b)]] for i,a,b in identities[phase]],device=device)
        for mode in ['neural_absolute','neural_contrast']:
            local=[]
            for decay in tc['weight_decays']:
                for seed in tc['seeds']:
                    set_seed(seed);model=nn.Sequential(nn.Linear(tf['train'].shape[1],tc['hidden']),nn.ReLU(),nn.Dropout(tc['dropout']),nn.Linear(tc['hidden'],1)).to(device)
                    def differences(phase: str) -> torch.Tensor:
                        v=model(tf[phase]).squeeze(-1);return v[idx[phase][:,0]]-v[idx[phase][:,1]]
                    def loss_fn() -> torch.Tensor:
                        if mode=='neural_absolute':return F.smooth_l1_loss(model(tf['train']).squeeze(-1),torch.as_tensor(absolute_labels['train'],device=device))
                        return F.smooth_l1_loss(differences('train'),torch.as_tensor(labels['train'],device=device))
                    state,rec=fit_model(model,{**cfg,'_decay':decay},loss_fn,lambda:-float(np.abs(differences('val').cpu().numpy()-labels['val']).mean()))
                    rec.update(test_context=testname,mode=mode,decay=decay,seed=seed);records.append(rec);local.append(rec)
                    torch.save(state,folder/f'{testname}_{mode}_{decay}_{seed}.pt');write_json(folder/'trials.json',records)
            selected=max(tc['weight_decays'],key=lambda d:np.mean([r['best_validation'] for r in local if r['decay']==d]))
            for seed in tc['seeds']:
                model=nn.Sequential(nn.Linear(tf['train'].shape[1],tc['hidden']),nn.ReLU(),nn.Dropout(tc['dropout']),nn.Linear(tc['hidden'],1)).to(device)
                model.load_state_dict(torch.load(folder/f'{testname}_{mode}_{selected}_{seed}.pt',weights_only=False));model.eval()
                row={'test_context':testname,'mode':mode,'seed':seed,'decay':selected}
                with torch.no_grad():
                    for phase in ['val','test']:
                        v=model(tf[phase]).squeeze(-1);values=(v[idx[phase][:,0]]-v[idx[phase][:,1]]).cpu().numpy()
                        predictions[f'{testname}_{mode}_{seed}_{phase}']=values;row[phase+'_mae']=float(np.abs(values-labels[phase]).mean())
                results.append(row)
            LOG.info('CasRx %s %s completed',testname,mode)
    np.savez_compressed(folder/'predictions.npz',**predictions);np.savez_compressed(folder/'prediction_ids.npz',**all_arrays)
    write_json(folder/'trials.json',records)
    means={m:{ph:float(np.mean([r[ph+'_mae'] for r in results if r['mode']==m])) for ph in ['val','test']} for m in ['zero']+cc['modes']}
    gate=means['neural_contrast']['val']<=(1-cc['relative_gain'])*min(v['val'] for m,v in means.items() if m!='neural_contrast')
    write_json(folder/'summary.json',{'status':'complete','eligible_genes':n,'graph_identifier_mapped_genes':len(mapped),
        'results':results,'mean_mae':means,'validation_gate_passed':gate,'graph_residual_fitted':False,
        'limitation':'six same-study contexts; gene splits are not similarity clusters; tissue/assay transfer and causal selective vulnerability unverified; contextual expression is observed at inference'})
