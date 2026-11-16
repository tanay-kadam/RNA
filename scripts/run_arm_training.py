"""Fit and evaluate query-shared mature-arm stress training with locked controls."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
import torch
import torch.nn.functional as F
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.arm_training import TorchArmCurve, hinge_ranking, pairing_curve, worst_mixture
from src.models.protein_context import mean_adjacency
from src.models.rna_pairing import PairingPredictor, SeedEvidence, unary_composition
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def digest(path: Path) -> str:
    """Fingerprint evidence and immutable experiment inputs."""
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''): h.update(block)
    return h.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Write strict, finite experiment receipts."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def build_query_cohort(protocol: dict[str, np.ndarray], arms: list[list[str]],
                       sequences: list[str], cfg: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Orient and deterministically cap eligible queries without using scores."""
    phases, coverage = {}, {}
    warm = set(map(int, protocol['warm_nodes']))
    for phase in ['train', 'val', 'test']:
        allowed = warm if phase == 'train' else set(map(int, protocol[phase + '_nodes']))
        records: dict[int, dict[int, int]] = {}; excluded = Counter()
        for (a, b), label in zip(protocol[phase + '_pairs'], protocol[phase + '_labels']):
            if label not in {0, 1}: raise ValueError('binary labels required')
            for q, t in [(int(a), int(b)), (int(b), int(a))]:
                if q not in allowed: excluded['query_wrong_partition'] += 1; continue
                if len(set(arms[q])) != cfg['cohort']['query_arms']: excluded['query_arm_count'] += 1; continue
                if t not in warm: excluded['target_not_warm'] += 1; continue
                if len(set(arms[t])) != cfg['cohort']['target_arms']: excluded['target_arm_count'] += 1; continue
                if len(sequences[t]) < cfg['features']['minimum_target_length']: excluded['target_length'] += 1; continue
                row = records.setdefault(q, {})
                if t in row and row[t] != int(label): raise ValueError('conflicting query-target labels')
                row[t] = int(label)
        queries = []; dropped, capped = 0, 0
        for q, row in sorted(records.items()):
            if set(row.values()) != {0, 1}: dropped += 1; continue
            targets, labels = [], []
            for label in [1, 0]:
                options = [t for t, y in row.items() if y == label]
                options.sort(key=lambda t: hashlib.sha256(f'{cfg["seed"]}:{phase}:{q}:{label}:{t}'.encode()).hexdigest())
                keep = options[:cfg['cohort']['maximum_per_class']]
                capped += len(options) - len(keep)
                targets.extend(keep); labels.extend([label] * len(keep))
            queries.append({'query': q, 'targets': targets, 'labels': labels})
        phases[phase] = queries
        coverage[phase] = {'eligible_queries': len(queries), 'recorded': sum(sum(v['labels']) for v in queries),
            'unreported': sum(len(v['labels'])-sum(v['labels']) for v in queries),
            'queries_missing_one_class': dropped, 'capped_targets': capped, 'excluded_orientations': dict(excluded)}
    return phases, coverage


def prepare(cfg: dict[str, Any], out: Path, config_path: Path) -> None:
    """Audit split isolation and save training-only-normalized features."""
    if (out/'prepared.json').exists(): raise FileExistsError('preserving prior preparation')
    paths = {k: ROOT/v for k,v in cfg['inputs'].items()}
    if json.loads(paths['feature_coverage'].read_text())['rna_fm_used'] is not True:
        raise ValueError('genuine RNA-FM features required')
    protocol = dict(np.load(paths['protocol'])); bank_data = json.loads(paths['sequence_bank'].read_text())
    groups = np.load(paths['groups'])['combined_groups']
    sets = [set(map(int, protocol[p+'_nodes'])) for p in ['warm', 'val', 'test']]
    components = [set(map(int, groups[list(s)])) for s in sets]
    if any(sets[i]&sets[j] or components[i]&components[j] for i in range(3) for j in range(i)):
        raise ValueError('node/relation-group partition overlap')
    message = {tuple(sorted(map(int, p))) for p in protocol['message_rri']}
    if not set(map(int, protocol['message_rri'].ravel())) <= sets[0]: raise ValueError('cold message node')
    for phase in ['train', 'val', 'test']:
        if message & {tuple(sorted(map(int,p))) for p in protocol[phase+'_pairs']}:
            raise ValueError('supervised pair in message topology')
    cohort, coverage = build_query_cohort(protocol, bank_data['arms'], bank_data['sequences'], cfg)
    write_json(out/'coverage.json', coverage)
    if any(coverage[p]['eligible_queries'] < cfg['cohort']['minimum_queries'][p] for p in cohort):
        write_json(out/'summary.json', {'status':'data_gated','coverage':coverage}); return
    raw = np.load(paths['graph'])['rna_features']; n = len(bank_data['sequences'])
    if len(raw) != n: raise ValueError('RNA feature/bank alignment')
    raw = np.c_[raw, unary_composition(bank_data['sequences'], bank_data['arms'])]
    warm = protocol['warm_nodes']; mean, std = raw[warm].mean(0), raw[warm].std(0); std[std<1e-5] = 1
    arrays = {'x': ((raw-mean)/std).astype(np.float32), 'flags': np.array([bool(v) for v in bank_data['arms']],dtype=np.float32),
              'message_rri': protocol['message_rri'], 'node_mean':mean,'node_std':std}
    bank = SeedEvidence(bank_data['sequences'], bank_data['arms'], cfg['features']['prefix_length'], cfg['features']['decoys'], cfg['seed'])
    observed = {}
    for phase in cohort:
        observed[phase] = bank.features(protocol[phase+'_pairs'])[0]
    mu, sd = observed['train'].mean(0), observed['train'].std(0); sd[sd<1e-5] = 1
    arrays.update(channel_mean=mu, channel_std=sd)
    metadata = {}
    for phase, queries in cohort.items():
        arrays.update({phase+'_pairs':protocol[phase+'_pairs'],phase+'_labels':protocol[phase+'_labels'],
                       phase+'_channels':np.pad((observed[phase]-mu)/sd,((0,0),(0,36))).astype(np.float32)})
        pairs, a, b, labels, offsets = [], [], [], [], [0]
        for record in queries:
            q = record['query']; first, second = sorted(set(bank_data['arms'][q]))
            for t in record['targets']:
                pairs.append([q,t]); a.append(bank.scan(t,first)); b.append(bank.scan(t,second))
            labels.extend(record['labels']); offsets.append(len(pairs))
        arrays[phase+'_query_pairs'] = np.asarray(pairs,dtype=np.int64)
        arrays[phase+'_query_labels'] = np.asarray(labels,dtype=bool)
        arrays[phase+'_offsets'] = np.asarray(offsets,dtype=np.int64)
        for key, values in [('arm_a',a),('arm_b',b)]:
            arrays[phase+'_'+key] = np.pad((np.asarray(values)-mu)/sd,((0,0),(0,36))).astype(np.float32)
        arrays[phase+'_query_groups'] = groups[[r['query'] for r in queries]]
        metadata[phase] = queries
    np.savez_compressed(out/'inputs.npz', **arrays)
    write_json(out/'cohort.json', metadata)
    files = [*paths.values(), config_path, ROOT/cfg['design_file'], ROOT/'src/models/arm_training.py',
             ROOT/'scripts/run_arm_training.py', ROOT/'tests/test_arm_training.py']
    write_json(out/'prepared.json', {'status':'complete','coverage':coverage,'rna_fm_used':True,
        'node_and_group_disjoint':True,'supervised_pairs_absent_from_message_edges':True,
        'input_sha256':{str(p.relative_to(ROOT)):digest(p) for p in files},'prepared_sha256':digest(out/'inputs.npz'),
        'config':cfg,'started_utc':datetime.now(timezone.utc).isoformat()})


def make_model(cfg: dict[str, Any], dim: int) -> PairingPredictor:
    """Create each comparator from the same architecture and initial seed."""
    t = cfg['training']; return PairingPredictor(dim,t['hidden'],t['layers'],t['dropout'])


def phase_curve(model: PairingPredictor, z: torch.Tensor, arrays: dict[str, torch.Tensor],
                 phase: str, mode: str) -> TorchArmCurve:
    """Use zero evidence in both policies for the no-pairing control."""
    a, b = arrays[phase+'_arm_a'], arrays[phase+'_arm_b']
    if mode == 'no_pairing': a, b = torch.zeros_like(a), torch.zeros_like(b)
    return pairing_curve(model,z,arrays[phase+'_query_pairs'],a,b,arrays['flags'])


def query_objective(curve: TorchArmCurve, arrays: dict[str, torch.Tensor], phase: str,
                     mode: str, cfg: dict[str, Any], rng: np.random.Generator | None = None
                     ) -> tuple[torch.Tensor, list[dict[str, Any]]]:
    """Average per-query losses with one mixture shared by its complete candidate list."""
    losses, receipts = [], []; offsets = arrays[phase+'_offsets'].cpu().numpy()
    for lo,hi in zip(offsets[:-1],offsets[1:]):
        sub = TorchArmCurve(*[v[lo:hi] for v in (curve.base,curve.offset,curve.slope,curve.weight)])
        loss, receipt = worst_mixture(sub,arrays[phase+'_query_labels'][lo:hi],mode,
            cfg['training']['grid_points'],cfg['training']['margin'],None if rng is None else float(rng.random()))
        losses.append(loss); receipts.append(receipt)
    return torch.stack(losses), receipts


def evaluate(model: PairingPredictor, arrays: dict[str, torch.Tensor], adj: torch.Tensor,
             phase: str, mode: str, cfg: dict[str, Any]) -> tuple[dict[str, float], dict[str, np.ndarray]]:
    """Evaluate ordinary and midpoint policies plus the exact shared stress objective."""
    model.eval()
    with torch.no_grad():
        z = model.encode(arrays['x'],adj); ch = arrays[phase+'_channels']
        if mode == 'no_pairing': ch = torch.zeros_like(ch)
        score = model.score(z,arrays[phase+'_pairs'],ch,arrays['flags']).cpu().numpy()
        curve = phase_curve(model,z,arrays,phase,mode)
        losses, receipts = query_objective(curve,arrays,phase,'exact',cfg)
        mid = curve.evaluate(curve.base.new_tensor(.5))[0].cpu().numpy()
    labels = arrays[phase+'_labels'].cpu().numpy(); qlabels=arrays[phase+'_query_labels'].cpu().numpy()
    values = {'ap':float(average_precision_score(labels,score)), 'auroc':float(roc_auc_score(labels,score)),
              'stress_loss':float(losses.mean()), 'midpoint_ap':float(average_precision_score(qlabels,mid))}
    saved = {'scores':score,'labels':labels,'query_losses':losses.cpu().numpy(), 'midpoint_scores':mid,
             'mixtures':np.array([r['mixture'] for r in receipts])}
    return values,saved


def trial_name(mode: str, weight: float, seed: int) -> str:
    """Stable file identifier for one prespecified fit."""
    return f'{mode}_w{weight:g}_s{seed}'


def fit(cfg: dict[str, Any], out: Path, mode: str, weight: float, seed: int) -> None:
    """Fit one trial, selecting checkpoints with validation data only."""
    name=trial_name(mode,weight,seed); folder=out/'trials'/name; folder.mkdir(parents=True,exist_ok=True)
    if (folder/'summary.json').exists(): raise FileExistsError('preserving completed trial')
    setup_logging('INFO',log_file=folder/'fit.log'); set_seed(seed)
    tc=cfg['training']; device=torch.device(tc['device']); raw=dict(np.load(out/'inputs.npz'))
    arrays={k:torch.as_tensor(v,device=device) for k,v in raw.items() if not k.endswith(('mean','std'))}
    adj=mean_adjacency(raw['message_rri'],len(raw['x']),device)
    model=make_model(cfg,raw['x'].shape[1]).to(device)
    optimizer=torch.optim.AdamW(model.parameters(),lr=tc['learning_rate'],weight_decay=tc['weight_decay'])
    rng=np.random.default_rng(seed+cfg['seed']); history=[]; best_key=None; best_state=None; stale=0
    reference=None
    if mode not in {'ordinary','no_pairing'}:
        reference=json.loads((out/'trials'/trial_name('ordinary',0,seed)/'summary.json').read_text())['validation']['ap']
    started=time.perf_counter(); best_epoch=0
    for epoch in range(tc['epochs']):
        model.train(); optimizer.zero_grad(); z=model.encode(arrays['x'],adj)
        channels=arrays['train_channels'] if mode!='no_pairing' else torch.zeros_like(arrays['train_channels'])
        logits=model.score(z,arrays['train_pairs'],channels,arrays['flags'])
        bce=F.binary_cross_entropy_with_logits(logits,arrays['train_labels'].float()); loss=bce
        stress_value=0.
        if weight:
            curve=phase_curve(model,z,arrays,'train',mode)
            stress,_=query_objective(curve,arrays,'train',mode,cfg,rng)
            loss=loss+weight*stress.mean(); stress_value=float(stress.detach().mean())
        loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(),tc['gradient_clip']); optimizer.step()
        metrics,_=evaluate(model,arrays,adj,'val',mode,cfg)
        eligible=reference is None or metrics['ap'] >= reference-cfg['evaluation']['maximum_ap_loss']
        key=(metrics['ap'],) if reference is None else ((1.,-metrics['stress_loss'],metrics['ap']) if eligible else (0.,metrics['ap'],-metrics['stress_loss']))
        history.append({'epoch':epoch+1,'bce':float(bce.detach()),'training_stress':stress_value,**metrics,'eligible':eligible})
        if best_key is None or key>best_key:
            best_key=key; best_state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}; best_epoch=epoch+1; stale=0
        else: stale+=1
        if (epoch+1)%10==0: LOG.info('%s epoch=%d ap=%.5f stress=%.5f',name,epoch+1,metrics['ap'],metrics['stress_loss'])
        if epoch+1>=tc['minimum_epochs'] and stale>=tc['patience']: break
    if best_state is None: raise RuntimeError('no checkpoint')
    model.load_state_dict(best_state); validation,scores=evaluate(model,arrays,adj,'val',mode,cfg)
    torch.save({'state_dict':best_state,'mode':mode,'weight':weight,'seed':seed},folder/'checkpoint.pt')
    np.savez_compressed(folder/'validation.npz',**scores)
    record={'mode':mode,'weight':weight,'seed':seed,'validation':validation,'best_epoch':best_epoch,
        'epochs':len(history),'history':history,'elapsed_seconds':time.perf_counter()-started,
        'eligible':reference is None or validation['ap']>=reference-cfg['evaluation']['maximum_ap_loss'],
        'ordinary_validation_ap_reference':reference,'checkpoint_sha256':digest(folder/'checkpoint.pt')}
    write_json(folder/'summary.json',record); LOG.info('completed %s %.1fs',name,record['elapsed_seconds'])


def select(cfg: dict[str, Any], out: Path) -> None:
    """Lock every setting and the strongest validation comparator before test scoring."""
    if (out/'selection.json').exists(): raise FileExistsError('preserving locked selection')
    records=[json.loads(p.read_text()) for p in (out/'trials').glob('*/summary.json')]
    expected=len(cfg['training']['seeds'])*(2+4*len(cfg['training']['weights']))
    if len(records)!=expected: raise ValueError(f'incomplete fits: {len(records)}/{expected}')
    ordinary=np.mean([r['validation']['ap'] for r in records if r['mode']=='ordinary'])
    selected=[]; means={}
    for mode in cfg['training']['modes']:
        options=[]
        for weight in sorted({r['weight'] for r in records if r['mode']==mode}):
            rows=[r for r in records if r['mode']==mode and r['weight']==weight]
            average={k:float(np.mean([r['validation'][k] for r in rows])) for k in rows[0]['validation']}
            eligible=bool(all(r['eligible'] for r in rows) and average['ap']>=ordinary-cfg['evaluation']['maximum_ap_loss'])
            options.append({'mode':mode,'weight':weight,'validation':average,'eligible':eligible,'trials':[trial_name(mode,weight,r['seed']) for r in rows]})
        best=max(options,key=lambda r:(r['eligible'],-r['validation']['stress_loss'] if r['eligible'] else r['validation']['ap']))
        selected.append(best); means[mode]=best
    controls=[r for r in selected if r['mode']!='exact' and r['eligible']]
    control=min(controls,key=lambda r:r['validation']['stress_loss'])
    candidate=means['exact']; gain=1-candidate['validation']['stress_loss']/control['validation']['stress_loss']
    passed=bool(candidate['eligible'] and gain>=cfg['evaluation']['minimum_relative_loss_gain'])
    write_json(out/'selection.json',{'selected':selected,'strongest_control':control['mode'],
        'validation_relative_loss_gain':gain,'validation_gate_passed':passed,
        'frozen_before_test_scoring':True,'created_utc':datetime.now(timezone.utc).isoformat(),
        'trial_checkpoint_sha256':{trial_name(r['mode'],r['weight'],r['seed']):r['checkpoint_sha256'] for r in records}})


def bootstrap_difference(candidate: np.ndarray, control: np.ndarray, groups: np.ndarray,
                         repeats: int, seed: int) -> list[float]:
    """Resample query relation components, pairing the same blocks across all seeds."""
    rng=np.random.default_rng(seed); unique=np.unique(groups); blocks=[np.flatnonzero(groups==g) for g in unique]
    values=[]
    for _ in range(repeats):
        idx=np.concatenate([blocks[i] for i in rng.integers(len(blocks),size=len(blocks))])
        values.append(float((candidate[:,idx]-control[:,idx]).mean()))
    return np.quantile(values,[.025,.975]).tolist()


def finish(cfg: dict[str, Any], out: Path) -> None:
    """Replay locked checkpoints and report every comparator, including failed gates."""
    if (out/'summary.json').exists(): raise FileExistsError('preserving final results')
    selection=json.loads((out/'selection.json').read_text()); raw=dict(np.load(out/'inputs.npz'))
    device=torch.device('cpu'); arrays={k:torch.as_tensor(v) for k,v in raw.items() if not k.endswith(('mean','std'))}
    adj=mean_adjacency(raw['message_rri'],len(raw['x']),device)
    records=[]; predictions={}; query_losses={}; verification={'validation_replays':0,'dense_checks':0,'max_curve_score_error':0.,'witness_replays':0}
    for selected in selection['selected']:
        losses=[]
        for name in sorted(selected['trials']):
            folder=out/'trials'/name; checkpoint=folder/'checkpoint.pt'
            if digest(checkpoint)!=selection['trial_checkpoint_sha256'][name]: raise ValueError('checkpoint hash changed')
            state=torch.load(checkpoint,map_location='cpu',weights_only=False)
            model=make_model(cfg,raw['x'].shape[1]); model.load_state_dict(state['state_dict'])
            val, replay=evaluate(model,arrays,adj,'val',state['mode'],cfg)
            saved=np.load(folder/'validation.npz')
            np.testing.assert_allclose(replay['scores'],saved['scores'],atol=cfg['evaluation']['replay_tolerance'],rtol=cfg['evaluation']['replay_tolerance'])
            np.testing.assert_allclose(replay['query_losses'],saved['query_losses'],atol=cfg['evaluation']['replay_tolerance'],rtol=cfg['evaluation']['replay_tolerance'])
            verification['validation_replays']+=1
            test,scores=evaluate(model,arrays,adj,'test',state['mode'],cfg)
            np.savez_compressed(folder/'test.npz',**scores); losses.append(scores['query_losses'])
            predictions[name]=scores['scores']; predictions[name+'_query_losses']=scores['query_losses']; predictions[name+'_mixtures']=scores['mixtures']
            records.append({'trial':name,'mode':state['mode'],'weight':state['weight'],'seed':state['seed'],'validation':val,'test':test})
            model=model.double(); double={k:v.double() if v.is_floating_point() else v for k,v in arrays.items()}
            with torch.no_grad():
                z=model.encode(double['x'],adj.double()); curve=phase_curve(model,z,double,'test',state['mode'])
                offsets=raw['test_offsets']; labels=double['test_query_labels']
                for qi,(lo,hi) in enumerate(zip(offsets[:-1],offsets[1:])):
                    sub=TorchArmCurve(*[v[lo:hi] for v in (curve.base,curve.offset,curve.slope,curve.weight)])
                    loss,receipt=worst_mixture(sub,labels[lo:hi]); p=receipt['mixture']
                    a,b=double['test_arm_a'][lo:hi],double['test_arm_b'][lo:hi]
                    if state['mode']=='no_pairing': a,b=torch.zeros_like(a),torch.zeros_like(b)
                    direct=model.score(z,double['test_query_pairs'][lo:hi],a+p*(b-a),double['flags'])
                    err=float((direct-sub.evaluate(sub.base.new_tensor(p))[0]).abs().max())
                    verification['max_curve_score_error']=max(err,verification['max_curve_score_error'])
                    if err>1e-10: raise ArithmeticError('actual head differs from analytical curve')
                    np.testing.assert_allclose(float(hinge_ranking(direct[None],labels[lo:hi],cfg['training']['margin'])[0]),float(loss),atol=1e-10)
                    verification['witness_replays']+=1
                    if qi<cfg['evaluation']['verification_queries']:
                        dense=hinge_ranking(sub.evaluate(torch.linspace(0,1,cfg['evaluation']['verification_grid_points'],dtype=torch.double)),labels[lo:hi],cfg['training']['margin']).max()
                        if loss<dense-1e-9: raise ArithmeticError('dense grid exceeds boundary maximum')
                        verification['dense_checks']+=1
        query_losses[selected['mode']]=np.stack(losses)
    means={mode:{phase:{k:float(np.mean([r[phase][k] for r in records if r['mode']==mode])) for k in records[0][phase]} for phase in ['validation','test']} for mode in cfg['training']['modes']}
    control=selection['strongest_control']; comparisons={}
    for mode in cfg['training']['modes']:
        if mode=='exact': continue
        comparisons[mode]={'test_relative_loss_gain':1-means['exact']['test']['stress_loss']/means[mode]['test']['stress_loss'],
            'validation_relative_loss_gain':1-means['exact']['validation']['stress_loss']/means[mode]['validation']['stress_loss'],
            'test_ap_difference':means['exact']['test']['ap']-means[mode]['test']['ap'],
            'test_query_loss_difference_interval':bootstrap_difference(query_losses['exact'],query_losses[mode],raw['test_query_groups'],cfg['evaluation']['bootstrap_replicates'],cfg['seed'])}
    test_pass=selection['validation_gate_passed'] and comparisons[control]['test_relative_loss_gain']>=cfg['evaluation']['minimum_relative_loss_gain'] and means['exact']['test']['ap']>=means['ordinary']['test']['ap']-cfg['evaluation']['maximum_ap_loss']
    np.savez_compressed(out/'predictions.npz',labels=raw['test_labels'],query_groups=raw['test_query_groups'],**predictions)
    summaries=[json.loads(p.read_text()) for p in (out/'trials').glob('*/summary.json')]
    prepared=json.loads((out/'prepared.json').read_text())
    write_json(out/'summary.json',{'status':'complete','coverage':prepared['coverage'],'means':means,'results':records,
        'selection':selection,'comparisons':comparisons,'success_gate_passed':bool(test_pass),'verification':verification,
        'fits':len(summaries),'total_fit_seconds':sum(r['elapsed_seconds'] for r in summaries),
        'predictions_sha256':digest(out/'predictions.npz'),'inputs_sha256':prepared['input_sha256'],
        'limitation':'Reused internal corpus; feature-mixture stress is not measured expression; unreported candidates are uncertain negatives.'})


def main() -> None:
    """Prepare inputs, fit one trial, lock validation selection or evaluate results."""
    parser=argparse.ArgumentParser(); parser.add_argument('--config',default='configs/rna_arm_training.yaml')
    parser.add_argument('action',choices=['prepare','fit','select','finish']); parser.add_argument('--mode',default='ordinary')
    parser.add_argument('--weight',type=float,default=0.); parser.add_argument('--seed',type=int,default=11)
    args=parser.parse_args(); config_path=ROOT/args.config; cfg=yaml.safe_load(config_path.read_text(encoding='utf-8'))
    set_seed(cfg['seed']); torch.set_num_threads(cfg['training']['threads']); out=ROOT/cfg['results_dir']/cfg['run_name']; out.mkdir(parents=True,exist_ok=True)
    setup_logging('INFO',log_file=out/(args.action+'.log'))
    (out/'links_report.txt').write_text('https://github.com/tanay-kadam/RNA\nhttps://proceedings.mlr.press/v80/mirman18b.html\nhttps://www.ecva.net/papers/eccv_2020/papers_ECCV/html/2274_ECCV_2020_paper.php\nhttps://arxiv.org/abs/1908.06214\n')
    if args.action=='prepare': prepare(cfg,out,config_path)
    elif args.action=='fit': fit(cfg,out,args.mode,args.weight,args.seed)
    elif args.action=='select': select(cfg,out)
    else: finish(cfg,out)


if __name__=='__main__': main()
