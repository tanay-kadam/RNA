"""Run the five deadline-constrained RNA pilots without modifying historical runs."""
from __future__ import annotations

import argparse
from collections import defaultdict
import copy
import csv
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any, Callable

import numpy as np
from scipy.special import expit
from sklearn.decomposition import PCA
from sklearn.metrics import average_precision_score, roc_auc_score
import torch
import torch.nn.functional as F
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.develop_rna_pairing import cohort_pairs, filter_primary_pairs
from src.graph.cold_training import expanded_protocol
from src.graph.protein_context import build_transfer_protocol
from src.models.one_week import (PairScorer, RegionPredictor, SupportPredictor, binding_intervals,
    block_difference, region_neighborhoods, relation_components, specificity_blocks)
from src.models.protein_context import mean_adjacency
from src.models.rna_pairing import SeedEvidence
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def digest(path: Path) -> str:
    """Hash an input without loading it into memory."""
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for part in iter(lambda: handle.read(1 << 20), b''): h.update(part)
    return h.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Persist readable machine results, rejecting nonfinite JSON numbers."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def metrics(labels: np.ndarray, scores: np.ndarray) -> dict[str, float]:
    """Recomputable weak-label classification metrics from unscaled logits."""
    return {'ap': float(average_precision_score(labels, scores)),
            'auroc': float(roc_auc_score(labels, scores))}


def task_directory(cfg: dict[str, Any], task: str) -> Path:
    """Create a fresh task record while preserving every completed attempt."""
    folder = ROOT / cfg['results_dir'] / cfg['run_name'] / task
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / 'summary.json').exists(): raise RuntimeError(f'preserving existing task {folder}')
    setup_logging('INFO', log_file=folder / 'run.log')
    (folder / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    (folder / 'links_report.txt').write_text(f"Design: {cfg['design_file']}\nProposal: docs/one_week_research_shortlist.md\nRestricted internal pilot.\n")
    files = [Path(__file__), ROOT / 'src/models/one_week.py', ROOT / 'scripts/run_one_week_casrx.py',
             ROOT / cfg['design_file'], ROOT / cfg['_config_path']]
    write_json(folder / 'manifest.json', {'code_sha256': {str(p.relative_to(ROOT)): digest(p) for p in files},
        'inputs_sha256': {k: digest(ROOT / v) for k, v in cfg['inputs'].items() if (ROOT / v).is_file()},
        'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'torch': torch.__version__, 'device': torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'})
    write_json(folder / 'status.json', {'status': 'running', 'task': task})
    return folder


def load_shared(cfg: dict[str, Any]) -> tuple[dict, dict, dict, dict]:
    """Read immutable covered-graph and mature-arm inputs, with RNA-FM verification."""
    coverage = json.loads((ROOT / cfg['inputs']['feature_coverage']).read_text())
    if coverage.get('rna_fm_used') is not True: raise ValueError('real RNA-FM required')
    data = dict(np.load(ROOT / cfg['inputs']['graph']))
    saved = json.loads((ROOT / cfg['inputs']['pairing_suite'] / 'sequence_bank.json').read_text())
    base = ROOT / cfg['inputs']['cold_suite'] / 'partitions' / str(cfg['region']['partition'])
    p = dict(np.load(base / 'protocol.npz')); x = dict(np.load(base / 'inputs.npz'))
    p['train_pairs'] = p['expanded_train_pairs']; p['train_labels'] = p['expanded_train_labels']
    return data, saved, p, x


def reduced_features(data: dict, warm: np.ndarray, components: int, seed: int) -> np.ndarray:
    """Fit sequence compression on warm RNAs only."""
    raw = data['rna_features']; mean = raw[warm].mean(0); std = raw[warm].std(0); std[std < 1e-6] = 1
    pca = PCA(n_components=components, random_state=seed)
    pca.fit((raw[warm] - mean) / std)
    z = pca.transform((raw - mean) / std).astype(np.float32)
    scale = z[warm].std(0); scale[scale < 1e-6] = 1
    return z / scale


def pair_features(z: np.ndarray, pairs: np.ndarray, bank: SeedEvidence) -> np.ndarray:
    """Symmetric sequence interaction and mature-arm counts; no entity IDs."""
    a, b = z[pairs[:, 0]], z[pairs[:, 1]]
    observed, _ = bank.features(pairs)
    return np.concatenate([a * b, np.abs(a - b), observed], 1).astype(np.float32)


def normalize(train: np.ndarray, arrays: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Apply a training-only feature transform to all phases."""
    mean, std = train.mean(0), train.std(0); std[std < 1e-6] = 1
    return {k: ((v - mean) / std).astype(np.float32) for k, v in arrays.items()}


def fit_model(model: torch.nn.Module, cfg: dict, loss_fn: Callable[[], torch.Tensor],
              val_fn: Callable[[], float]) -> tuple[dict, dict]:
    """Select epochs using validation only under a fixed optimization budget."""
    tc = cfg['training']; optimizer = torch.optim.Adam(model.parameters(), lr=tc['learning_rate'], weight_decay=cfg['_decay'])
    best, epoch_best, state, history = -float('inf'), -1, None, []
    for epoch in range(tc['epochs']):
        model.train(); optimizer.zero_grad(); loss = loss_fn()
        if not torch.isfinite(loss): raise ValueError('nonfinite loss')
        loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 5); optimizer.step()
        model.eval()
        with torch.no_grad(): value = val_fn()
        history.append([epoch + 1, float(loss.detach()), value])
        if value > best + 1e-8:
            best, epoch_best = value, epoch
            state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        if epoch + 1 >= tc['minimum_epochs'] and epoch - epoch_best >= tc['patience']: break
    if state is None: raise RuntimeError('no finite validation checkpoint')
    model.load_state_dict(state); model.eval()
    return state, {'best_validation': best, 'epoch': epoch_best + 1, 'history': history}


def select_trials(records: list[dict], mode: str) -> float:
    """Select a regularization setting by mean validation, before test scoring."""
    decays = sorted({r['decay'] for r in records if r['mode'] == mode})
    return max(decays, key=lambda d: np.mean([r['best_validation'] for r in records if r['mode'] == mode and r['decay'] == d]))


def region_task(cfg: dict, folder: Path) -> None:
    """Compare site-routed and pooled graph messages on the same saved cohort."""
    data, saved, p, inputs = load_shared(cfg); rc = cfg['region']; device = torch.device(cfg['training']['device'])
    bank = SeedEvidence(saved['sequences'], saved['arms'], 1022, 3, cfg['seed'])
    channels, neighborhoods, coverage = {}, {}, {}
    for phase in ['train', 'val', 'test']:
        channels[phase] = bank.features(p[phase + '_pairs'])[0]
        neighborhoods[phase], coverage[phase] = region_neighborhoods(p[phase + '_pairs'], p['message_rri'],
            saved['sequences'], saved['arms'], rc['neighbors'], rc['seed_start'], rc['seed_end'], cfg['seed'])
    channels = normalize(channels['train'], channels)
    write_json(folder / 'coverage.json', coverage)
    np.savez_compressed(folder / 'cohort.npz', **{k: p[k] for k in ['train_pairs','train_labels','val_pairs','val_labels','test_pairs','test_labels','message_rri']})
    x = torch.as_tensor(inputs['x'], device=device); adj = mean_adjacency(p['message_rri'], len(x), device)
    tensors = {phase: [torch.as_tensor(p[phase + '_pairs'], device=device), torch.as_tensor(channels[phase], device=device)] +
        [torch.as_tensor(neighborhoods[phase][k], device=device) for k in ['neighbors','neighbor_mask','overlap','shuffled']]
        for phase in ['train','val','test']}
    labels = torch.as_tensor(p['train_labels'], device=device); records = []
    for mode in rc['modes']:
        for decay in cfg['training']['weight_decays']:
            for seed in cfg['training']['seeds']:
                set_seed(seed); model = RegionPredictor(x.shape[1], cfg['training']['hidden'], 12, cfg['training']['dropout'], mode, rc['overlap_floor']).to(device)
                state, rec = fit_model(model, {**cfg, '_decay': decay},
                    lambda: F.binary_cross_entropy_with_logits(model(x, adj, *tensors['train']), labels),
                    lambda: float(average_precision_score(p['val_labels'], model(x, adj, *tensors['val']).cpu().numpy())))
                rec.update(mode=mode, decay=decay, seed=seed)
                torch.save({'state': state, 'record': rec}, folder / f'{mode}_{decay}_{seed}.pt'); records.append(rec)
                write_json(folder / 'trials.json', records); LOG.info('region %s decay=%s seed=%d val=%.5f', mode, decay, seed, rec['best_validation'])
    selection = {mode: select_trials(records, mode) for mode in rc['modes']}; write_json(folder / 'selection.json', selection)
    results = []; predictions = {'test_labels': p['test_labels'], 'val_labels': p['val_labels']}
    for mode, decay in selection.items():
        for seed in cfg['training']['seeds']:
            model = RegionPredictor(x.shape[1], cfg['training']['hidden'], 12, cfg['training']['dropout'], mode, rc['overlap_floor']).to(device)
            model.load_state_dict(torch.load(folder / f'{mode}_{decay}_{seed}.pt', weights_only=False)['state']); model.eval()
            row = {'mode': mode, 'seed': seed, 'decay': decay}
            with torch.no_grad():
                for phase in ['val','test']:
                    s = model(x, adj, *tensors[phase]).cpu().numpy(); predictions[f'{mode}_{seed}_{phase}'] = s
                    row[phase] = metrics(p[phase + '_labels'], s)
            results.append(row)
    np.savez_compressed(folder / 'predictions.npz', **predictions)
    means = {mode: {ph: float(np.mean([r[ph]['ap'] for r in results if r['mode'] == mode])) for ph in ['val','test']} for mode in rc['modes']}
    passed = means['region']['val'] >= max(means[m]['val'] for m in ['pooled','attention']) + rc['validation_gain'] and means['region']['val'] > means['shuffled']['val']
    write_json(folder / 'summary.json', {'status':'complete','coverage':coverage,'results':results,'mean_ap':means,'validation_gate_passed':passed,
        'limitation':'historical internal cohort; exact candidate seeds, capped one-hop support, no localization truth; no cold-mask training'})


def specificity_task(cfg: dict, folder: Path) -> None:
    """Train ordinary/conditional linear and neural scorers on fixed swap blocks."""
    data, saved, p, _ = load_shared(cfg); sc = cfg['specificity']; tc = cfg['training']; device = torch.device(tc['device'])
    bank = SeedEvidence(saved['sequences'], saved['arms'], 1022, 3, cfg['seed']); z = reduced_features(data, p['warm_nodes'], tc['pca_components'], cfg['seed'])
    _, types = np.unique(data['subtypes'][:len(z)], return_inverse=True)
    forbidden = {tuple(sorted(map(int, r))) for r in data['rri']}
    blocks, raw, candidate = {}, {}, {}
    for i, phase in enumerate(['train','val','test']):
        positives = p[phase + '_pairs'][p[phase + '_labels'] == 1]
        blocks[phase] = specificity_blocks(positives, types, forbidden, sc['max_blocks'], sc['attempts_per_block'], cfg['seed'] + i)
        if len(blocks[phase]) < 10: raise ValueError(f'insufficient specificity blocks {phase}')
        raw[phase] = pair_features(z, blocks[phase].reshape(-1,2), bank)
        candidate[phase] = pair_features(z, p[phase + '_pairs'], bank)
    normalized = normalize(raw['train'], {**raw, **{'candidate_' + k:v for k,v in candidate.items()}})
    tensors = {k: torch.as_tensor(v, device=device) for k,v in normalized.items()}
    np.savez_compressed(folder / 'blocks.npz', **blocks)
    y = torch.tensor(np.tile([1,1,0,0], len(blocks['train'])), dtype=torch.float32, device=device)
    records = []
    for mode in sc['conditions']:
        for decay in tc['weight_decays']:
            for seed in tc['seeds']:
                set_seed(seed); model = PairScorer(raw['train'].shape[1], tc['hidden'], tc['dropout'], mode.endswith('linear')).to(device)
                def loss() -> torch.Tensor:
                    scores = model(tensors['train'])
                    if mode.startswith('conditional'):
                        scores = scores.reshape(-1,4); d = scores[:,0]+scores[:,1]-scores[:,2]-scores[:,3]
                        return F.softplus(-d).mean()
                    return F.binary_cross_entropy_with_logits(scores, y)
                def validation() -> float:
                    scores = model(tensors['val']).cpu().numpy().reshape(-1,4)
                    d = block_difference(scores)
                    return float((d > 0).mean() + .5 * (d == 0).mean())
                state, rec = fit_model(model, {**cfg,'_decay':decay}, loss, validation)
                rec.update(mode=mode,decay=decay,seed=seed); records.append(rec)
                torch.save({'state':state,'record':rec},folder/f'{mode}_{decay}_{seed}.pt')
                write_json(folder/'trials.json',records); LOG.info('specificity %s seed=%d val=%.4f',mode,seed,rec['best_validation'])
    selection = {mode:select_trials(records,mode) for mode in sc['conditions']}; write_json(folder/'selection.json',selection)
    rows, predictions = [], {'test_labels':p['test_labels']}
    for mode, decay in selection.items():
        for seed in tc['seeds']:
            model = PairScorer(raw['train'].shape[1],tc['hidden'],tc['dropout'],mode.endswith('linear')).to(device)
            model.load_state_dict(torch.load(folder/f'{mode}_{decay}_{seed}.pt',weights_only=False)['state']);model.eval()
            row = {'mode':mode,'seed':seed}
            with torch.no_grad():
                for phase in ['val','test']:
                    s=model(tensors[phase]).cpu().numpy().reshape(-1,4); d=block_difference(s)
                    c=model(tensors['candidate_'+phase]).cpu().numpy()
                    row[phase]={'block_accuracy':float((d>0).mean()+.5*(d==0).mean()),**metrics(p[phase+'_labels'],c)}
                    predictions[f'{mode}_{seed}_{phase}_blocks']=s;predictions[f'{mode}_{seed}_{phase}_candidates']=c
            rows.append(row)
    np.savez_compressed(folder/'predictions.npz',**predictions)
    means={m:{ph:float(np.mean([r[ph]['block_accuracy'] for r in rows if r['mode']==m])) for ph in ['val','test']} for m in sc['conditions']}
    gate=means['conditional_neural']['val'] >= max(means[m]['val'] for m in sc['conditions'] if m!='conditional_neural')+sc['validation_gain']
    write_json(folder/'summary.json',{'status':'complete','blocks':{k:len(v) for k,v in blocks.items()},'results':rows,'mean_block_accuracy':means,
        'validation_gate_passed':gate,'endpoint_additive_accuracy':0.5,'limitation':'swapped pairs are unreported, not confirmed negative; blocks share RNAs and are dependent'})


def episode_cohort(p: dict, data: dict, cfg: dict) -> dict[str, list[dict]]:
    """Build head-disjoint few-shot episodes with warm-only support/query partners."""
    warm=set(map(int,p['warm_nodes']));forbidden={tuple(sorted(map(int,r))) for r in data['rri']}
    tc=cfg['fewshot']; max_budget=max(tc['budgets']);rng=np.random.default_rng(cfg['seed'])
    subtypes=data['subtypes'];type_pools={t:np.array([v for v in warm if subtypes[v]==t]) for t in set(subtypes[:len(data['rna_features'])])}
    output={}
    for phase, heads in [('train',p['warm_nodes']),('val',p['val_nodes']),('test',p['test_nodes'])]:
        allowed=set(map(int,heads)); links:dict[int,list[int]]=defaultdict(list)
        edges=p['train_pairs'][p['train_labels']==1] if phase=='train' else p[phase+'_pairs'][p[phase+'_labels']==1]
        for a,b in edges:
            a,b=int(a),int(b)
            if a in allowed and b in warm:links[a].append(b)
            if b in allowed and a in warm:links[b].append(a)
        episodes=[]
        for head in sorted(links):
            partners=np.array(sorted(set(links[head])));partners=rng.permutation(partners)
            if len(partners)<max_budget+tc['min_query_positives']:continue
            support=partners[:max_budget];queries=partners[max_budget:max_budget+tc['max_query_positives']]
            negatives=[]
            for partner in queries:
                pool=type_pools[subtypes[partner]]
                valid=[int(v) for v in pool if v!=head and tuple(sorted((head,int(v)))) not in forbidden]
                if not valid:break
                negatives.append(int(rng.choice(valid)))
            if len(negatives)!=len(queries):continue
            episodes.append({'head':head,'support':support.tolist(),'query':queries.tolist()+negatives,'labels':[1]*len(queries)+[0]*len(negatives)})
        if len(episodes)>tc['max_heads']:
            episodes=[episodes[i] for i in sorted(rng.choice(len(episodes),tc['max_heads'],replace=False))]
        output[phase]=episodes
    return output


def fewshot_task(cfg: dict, folder: Path) -> None:
    """Evaluate same-cohort support budgets and bounded reliability adaptation."""
    data,saved,p,_=load_shared(cfg);tc=cfg['training'];fc=cfg['fewshot'];device=torch.device(tc['device'])
    episodes=episode_cohort(p,data,cfg);write_json(folder/'episodes.json',episodes)
    sizes={k:len(v) for k,v in episodes.items()}
    if min(sizes.values())<2:
        write_json(folder/'summary.json',{'status':'data_gated','eligible_heads':sizes,'reason':'fewer than two heads in a split have six distinct recorded partners'});return
    bank=SeedEvidence(saved['sequences'],saved['arms'],1022,3,cfg['seed']);z=reduced_features(data,p['warm_nodes'],tc['pca_components'],cfg['seed'])
    raw={ph:pair_features(z,p[ph+'_pairs'],bank) for ph in ['train','val']}
    norm=normalize(raw['train'],raw);t={k:torch.as_tensor(v,device=device) for k,v in norm.items()}
    prior_records=[]
    for decay in tc['weight_decays']:
        set_seed(tc['seeds'][0]);prior=PairScorer(raw['train'].shape[1],tc['hidden'],tc['dropout']).to(device)
        state,record=fit_model(prior,{**cfg,'_decay':decay},lambda:F.binary_cross_entropy_with_logits(prior(t['train']),torch.as_tensor(p['train_labels'],device=device)),
            lambda:float(average_precision_score(p['val_labels'],prior(t['val']).cpu().numpy())))
        prior_records.append((record['best_validation'],decay,state))
    _,decay,state=max(prior_records,key=lambda v:v[0]);prior.load_state_dict(state);prior.eval();torch.save(state,folder/'prior.pt')
    mean,std=raw['train'].mean(0),raw['train'].std(0);std[std<1e-6]=1
    datasets={};saved_arrays={}
    for phase,items in episodes.items():
        pairs=np.array([[e['head'],v] for e in items for v in e['query']],dtype=np.int64)
        labels=np.array([v for e in items for v in e['labels']],dtype=np.float32)
        heads=np.array([e['head'] for e in items for _ in e['query']])
        support=np.array([e['support'] for e in items for _ in e['query']],dtype=np.int64)
        features=pair_features(z,pairs,bank)
        with torch.no_grad():base=prior(torch.as_tensor((features-mean)/std,device=device)).cpu().numpy()
        a=z[pairs[:,1]];b=z[support];cos=(a[:,None]*b).sum(-1)/(np.linalg.norm(a,axis=-1)[:,None]*np.linalg.norm(b,axis=-1)).clip(1e-6)
        distances=np.abs(a[:,None]-b).mean(-1);sq=np.array([[h,int(s)] for h,ss in zip(heads,support) for s in ss])
        with torch.no_grad():supportprior=prior(torch.as_tensor((pair_features(z,sq,bank)-mean)/std,device=device)).cpu().numpy().reshape(len(pairs),-1)
        supportcounts=bank.features(sq)[0].reshape(len(pairs),support.shape[1],12)
        qcounts=bank.features(pairs)[0]
        signals=np.stack([cos,np.exp(-distances),expit(supportprior),
            np.tanh(np.abs(supportcounts[:,:,:4]-qcounts[:,None,:4]).mean(-1)),
            np.tanh(supportcounts[:,:,:4].mean(-1)),np.ones_like(cos)],-1).astype(np.float32)
        datasets[phase]={'prior':torch.as_tensor(base,device=device),'support':torch.as_tensor(signals,device=device),
            'labels':torch.as_tensor(labels,device=device),'heads':heads}
        saved_arrays[phase+'_labels']=labels;saved_arrays[phase+'_heads']=heads;saved_arrays[phase+'_prior']=base
    rows=[];predictions={**saved_arrays};records=[]
    for budget in fc['budgets']:
        masks={ph:torch.arange(max(fc['budgets']),device=device).unsqueeze(0).expand(len(d['prior']),-1)<budget for ph,d in datasets.items()}
        if budget==0:
            for ph in ['val','test']:predictions[f'prior_0_0_{ph}']=saved_arrays[ph+'_prior']
            rows.append({'mode':'prior','budget':0,'seed':0,**{ph:metrics(saved_arrays[ph+'_labels'],saved_arrays[ph+'_prior']) for ph in ['val','test']}});continue
        for mode in fc['modes']:
            for decay in tc['weight_decays']:
                for seed in tc['seeds']:
                    set_seed(seed);model=SupportPredictor(6,1 if mode=='shrinkage' else tc['hidden'],mode).to(device)
                    def predict(ph: str, mask: torch.Tensor|None=None) -> torch.Tensor:
                        d=datasets[ph];return model(d['prior'],d['support'],masks[ph] if mask is None else mask)
                    def loss() -> torch.Tensor:
                        scores=predict('train');value=F.binary_cross_entropy_with_logits(scores,datasets['train']['labels'])
                        if mode=='reliable' and budget>1:
                            subset=masks['train'].clone();subset[:,budget//2:]=False
                            value=value+fc['consistency_weight']*(torch.sigmoid(scores)-torch.sigmoid(predict('train',subset))).square().mean()
                        return value
                    state,rec=fit_model(model,{**cfg,'_decay':decay},loss,lambda:float(average_precision_score(saved_arrays['val_labels'],predict('val').cpu().numpy())))
                    rec.update(mode=mode,budget=budget,decay=decay,seed=seed);records.append(rec)
                    torch.save(state,folder/f'{mode}_{budget}_{decay}_{seed}.pt');write_json(folder/'trials.json',records)
            candidates=[r for r in records if r['mode']==mode and r['budget']==budget]
            selected=select_trials(candidates,mode)
            for seed in tc['seeds']:
                model=SupportPredictor(6,1 if mode=='shrinkage' else tc['hidden'],mode).to(device)
                model.load_state_dict(torch.load(folder/f'{mode}_{budget}_{selected}_{seed}.pt',weights_only=False));model.eval()
                row={'mode':mode,'budget':budget,'seed':seed,'decay':selected}
                with torch.no_grad():
                    for ph in ['val','test']:
                        d=datasets[ph];s=model(d['prior'],d['support'],masks[ph]).cpu().numpy()
                        predictions[f'{mode}_{budget}_{seed}_{ph}']=s;row[ph]=metrics(saved_arrays[ph+'_labels'],s)
                        zero=model(d['prior'],d['support'],torch.zeros_like(masks[ph])).cpu().numpy()
                        np.testing.assert_array_equal(zero,saved_arrays[ph+'_prior'])
                rows.append(row)
            LOG.info('fewshot budget=%d mode=%s completed',budget,mode)
    np.savez_compressed(folder/'predictions.npz',**predictions)
    means={str(b):{m:{ph:float(np.mean([r[ph]['ap'] for r in rows if r['mode']==m and r['budget']==b])) for ph in ['val','test']} for m in fc['modes']} for b in fc['budgets'] if b}
    gates={b:v['reliable']['val']>=max(v[m]['val'] for m in fc['modes'] if m!='reliable')+fc['validation_gain'] for b,v in means.items()}
    write_json(folder/'summary.json',{'status':'complete','eligible_heads':sizes,'results':rows,'means':means,'validation_gates':gates,
        'limitation':'few heads may qualify; positive-only support; simulated corruption not performed in this primary clean-support screen; bounded residual common to all modes'})


def leakage_relations(saved: dict, data: dict, cfg: dict) -> tuple[dict,dict]:
    """Find explicit identity/processing relations plus approximate alignment candidates."""
    from Bio.Align import PairwiseAligner
    lc=cfg['leakage'];sequences=saved['sequences'];relations={k:[] for k in ['prefix','full_exact','processing','seed','full_alignment']}
    groups={}
    for name,keys in [('prefix',data['sequence_groups']),('full_exact',sequences)]:
        bucket={}
        for i,key in enumerate(keys):
            if key in bucket:relations[name].append((bucket[key],i))
            else:bucket[key]=i
    for name,keyfunc in [('processing',lambda a:a),('seed',lambda a:a[cfg['region']['seed_start']:cfg['region']['seed_end']])]:
        bucket={}
        for i,arms in enumerate(saved['arms']):
            for arm in arms:
                key=keyfunc(arm)
                if not key:continue
                if key in bucket and bucket[key]!=i:relations[name].append((bucket[key],i))
                else:bucket[key]=i
        relations[name]=sorted(set(relations[name]))
    index:dict[int,list[int]]=defaultdict(list);counts:dict[tuple[int,int],int]=defaultdict(int)
    for i,sequence in enumerate(sequences):
        kmers={int.from_bytes(hashlib.blake2b(sequence[j:j+lc['kmer']].encode(),digest_size=8).digest(),'little') for j in range(max(0,len(sequence)-lc['kmer']+1))}
        for key in sorted(kmers)[:lc['sketch_size']]:index[key].append(i)
    frequent=0
    for postings in index.values():
        if len(postings)>lc['maximum_kmer_postings']:frequent+=1;continue
        for j,b in enumerate(postings):
            for a in postings[:j]:
                if min(len(sequences[a]),len(sequences[b]))/max(len(sequences[a]),len(sequences[b]))>=lc['minimum_length_ratio']:counts[a,b]+=1
    candidates=sorted(((-v,a,b) for (a,b),v in counts.items() if v>=lc['minimum_shared_sketch']))
    cap=len(candidates)>lc['maximum_candidate_pairs'];candidates=candidates[:lc['maximum_candidate_pairs']]
    aligner=PairwiseAligner();aligner.mode='global';aligner.match_score=1;aligner.mismatch_score=0;aligner.open_gap_score=-1;aligner.extend_gap_score=-1
    length_excluded=0; checked=0
    for _,a,b in candidates:
        sa,sb=sequences[a],sequences[b]
        if len(sa)>lc['maximum_alignment_length'] or len(sb)>lc['maximum_alignment_length']:length_excluded+=1;continue
        if sa==sb:relations['full_alignment'].append((a,b));continue
        # A score threshold is conservative: matches minus penalties cannot exceed matches.
        score=aligner.score(sa,sb);checked+=1
        if score/max(len(sa),len(sb))>=lc['minimum_identity']:relations['full_alignment'].append((a,b))
    for key,values in relations.items():groups[key]=relation_components(len(sequences),values)
    combined=relation_components(len(sequences),[r for values in relations.values() for r in values])
    groups['combined']=combined
    return {'relations':relations,'groups':groups},{'sketch_candidate_pairs':len(candidates),'candidate_cap_reached':cap,'alignments_scored':checked,
        'length_excluded':length_excluded,'frequent_sketch_kmers_excluded':frequent,'definition':'global alignment score (matches minus mismatch/gap penalties) / max length >= threshold; sufficient for identity, conservative with gaps',
        'limitation':'sketch candidate discovery is approximate; not exhaustive all-pairs homology exclusion'}


def leakage_task(cfg: dict, folder: Path) -> None:
    """Audit split crossings and refit shared baselines on original/combined groups."""
    data,saved,original,_=load_shared(cfg);lc=cfg['leakage'];tc=cfg['training'];device=torch.device(tc['device'])
    found,info=leakage_relations(saved,data,cfg);phase=np.zeros(len(saved['sequences']),dtype=int);phase[original['val_nodes']]=1;phase[original['test_nodes']]=2
    audit={}
    for key,rels in found['relations'].items():
        cross=[(a,b) for a,b in rels if phase[a]!=phase[b]]
        audit[key]={'relations':len(rels),'crossing_relations':len(cross),'crossing_nodes':len({v for r in cross for v in r}),
            'components':len(np.unique(found['groups'][key]))}
    write_json(folder/'audit.json',{'relations':audit,**info});np.savez_compressed(folder/'relations.npz',**{k:np.array(v,dtype=np.int64).reshape(-1,2) for k,v in found['relations'].items()},combined_groups=found['groups']['combined'])
    source=yaml.safe_load((ROOT/'configs/rna_pairing.yaml').read_text());ex={**source['experiments'],'cold_val_frac':lc['validation_fraction'],'cold_test_frac':lc['test_fraction'],'ranking_queries':1,'ranking_negatives':1}
    new,metadata=build_transfer_protocol(data,found['groups']['combined'],ex,'cold_sequence',lc['split_seed'])
    cohort=cohort_pairs(source,data);new=filter_primary_pairs(new,cohort);new,counts=expanded_protocol(data,new,cohort,cfg['seed']+910,ex['degree_bins'])
    new['train_pairs']=new['expanded_train_pairs'];new['train_labels']=new['expanded_train_labels']
    write_json(folder/'grouped_protocol.json',{'metadata':metadata,'expanded':counts})
    bank=SeedEvidence(saved['sequences'],saved['arms'],1022,3,cfg['seed']);records=[];rows=[];predictions={}
    for split,p in [('original',original),('combined',new)]:
        np.savez_compressed(folder/f'{split}_protocol.npz',**{k:p[k] for k in ['warm_nodes','val_nodes','test_nodes','train_pairs','train_labels','val_pairs','val_labels','test_pairs','test_labels','message_rri']})
        z=reduced_features(data,p['warm_nodes'],tc['pca_components'],cfg['seed'])
        adj=mean_adjacency(p['message_rri'],len(z),torch.device('cpu'))
        context=torch.sparse.mm(adj,torch.as_tensor(z)).numpy()
        for mode in lc['modes']:
            values={}
            for ph in ['train','val','test']:
                pairs=p[ph+'_pairs'];features=pair_features(z,pairs,bank)
                if mode in {'sequence','graph'}:features[:,-12:]=0
                if mode in {'graph','graph_pairing'}:
                    a,b=context[pairs[:,0]],context[pairs[:,1]];features=np.c_[features,a*b,np.abs(a-b)]
                else:features=np.c_[features,np.zeros((len(features),2*z.shape[1]))]
                values[ph]=features
            values=normalize(values['train'],values);t={ph:torch.as_tensor(v,device=device) for ph,v in values.items()}
            y=torch.as_tensor(p['train_labels'],device=device);local=[]
            for decay in tc['weight_decays']:
                for seed in tc['seeds']:
                    set_seed(seed);model=PairScorer(t['train'].shape[1],tc['hidden'],tc['dropout']).to(device)
                    state,rec=fit_model(model,{**cfg,'_decay':decay},lambda:F.binary_cross_entropy_with_logits(model(t['train']),y),
                        lambda:float(average_precision_score(p['val_labels'],model(t['val']).cpu().numpy())))
                    rec.update(split=split,mode=mode,seed=seed,decay=decay);local.append(rec);records.append(rec)
                    torch.save(state,folder/f'{split}_{mode}_{decay}_{seed}.pt');write_json(folder/'trials.json',records)
            decay=select_trials(local,mode)
            for seed in tc['seeds']:
                model=PairScorer(t['train'].shape[1],tc['hidden'],tc['dropout']).to(device);model.load_state_dict(torch.load(folder/f'{split}_{mode}_{decay}_{seed}.pt',weights_only=False));model.eval()
                row={'split':split,'mode':mode,'seed':seed,'decay':decay}
                with torch.no_grad():
                    for ph in ['val','test']:
                        s=model(t[ph]).cpu().numpy();row[ph]=metrics(p[ph+'_labels'],s);predictions[f'{split}_{mode}_{seed}_{ph}']=s
                rows.append(row)
            LOG.info('leakage refit %s %s completed',split,mode)
        predictions[split+'_test_labels']=p['test_labels'];predictions[split+'_val_labels']=p['val_labels']
    np.savez_compressed(folder/'predictions.npz',**predictions)
    write_json(folder/'summary.json',{'status':'complete','audit':audit,'alignment':info,'results':rows,
        'cohort_sizes':{'original':{ph:len(original[ph+'_pairs']) for ph in ['train','val','test']},'combined':{ph:len(new[ph+'_pairs']) for ph in ['train','val','test']}},
        'common_test_nodes':len(set(original['test_nodes'])&set(new['test_nodes'])),'limitation':'new cohorts differ; AP changes cannot be assigned solely to leakage; original-prefix constraints retained; approximate alignment candidate discovery'})


def main() -> None:
    """Execute one independently logged, immutable pilot task."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--task',choices=['region','specificity','fewshot','leakage','casrx'],required=True)
    args=parser.parse_args();cfg=yaml.safe_load((ROOT/args.config).read_text());cfg['_config_path']=args.config
    set_seed(cfg['seed']);torch.set_num_threads(cfg['training']['threads']);folder=task_directory(cfg,args.task)
    if cfg['training']['device']=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA required')
    if json.loads((ROOT/cfg['inputs']['feature_coverage']).read_text()).get('rna_fm_used') is not True:raise ValueError('RNA-FM receipt missing')
    started=time.time()
    try:
        if args.task=='casrx':
            from scripts.run_one_week_casrx import casrx_task
            casrx_task(cfg,folder)
        else:{'region':region_task,'specificity':specificity_task,'fewshot':fewshot_task,'leakage':leakage_task}[args.task](cfg,folder)
        result=json.loads((folder/'summary.json').read_text());result['elapsed_seconds']=time.time()-started;write_json(folder/'summary.json',result)
        write_json(folder/'status.json',{'status':'complete','seconds':time.time()-started})
    except Exception as exc:
        LOG.exception('task failed');write_json(folder/'status.json',{'status':'failed','error':str(exc)});raise
    print(json.dumps({'task':args.task,'status':result['status'],'seconds':time.time()-started}))


if __name__=='__main__':main()
