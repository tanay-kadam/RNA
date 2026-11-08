from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import average_precision_score
import torch

import scripts.run_rna_pairing_ensemble as runner
from src.models.protein_context import mean_adjacency
from src.models.rna_pairing import PairingPredictor


def candidates() -> tuple[list, list, dict, np.ndarray]:
    search=[];members=[];logits={};labels=np.array([1,1,1,0,0,0])
    for condition in ['unary','raw_seed','decoy_seed','excess_seed']:
        for i,values in enumerate([[3,3,-1,1,-3,-3],[-1,3,3,-3,-3,1]]):
            config_id=len(search)
            if condition in {'unary','decoy_seed'}:values=[1,1,1,2,2,2]
            search.append({'condition':condition,'hidden':8+i,'dropout':.1,'config_id':config_id,
                           'mean_validation_ap':float(average_precision_score(labels,values))})
            for seed in [11,23]:
                key=f'm{len(members)}';members.append({'config_id':config_id,'seed':seed,'key':key});logits[key]=np.asarray(values)
    return search,members,logits,labels


def test_average_probabilities_is_not_sigmoid_of_average_logit() -> None:
    members=[{'config_id':i,'seed':11,'key':str(i)} for i in [0,1]]
    logits={'0':np.array([0.,-1000.]),'1':np.array([4.,1000.])}
    actual=runner.ensemble_scores(logits,members,[0,1],11)
    np.testing.assert_allclose(actual,[(.5+1/(1+np.exp(-4)))/2,.5])
    assert actual[0]!=pytest.approx(runner.probabilities(np.array([2.]))[0])
    with pytest.raises(ValueError,match='one member'):runner.ensemble_scores(logits,members,[0,1],23)


def test_validation_search_finds_complementary_members_and_equal_control_search() -> None:
    search,members,logits,labels=candidates()
    selected,grid,candidate=runner.choose_ensembles(search,members,logits,labels,[11,23],[1,2])
    assert len(grid)==8 and len(selected)==4 and candidate=='excess_seed'
    assert next(r['k'] for r in selected if r['condition']=='raw_seed')==2
    assert next(r['mean_validation_ap'] for r in selected if r['condition']=='raw_seed')==1.
    assert next(r['k'] for r in selected if r['condition']=='unary')==1
    with pytest.raises(ValueError,match='exceeds'):runner.choose_ensembles(search,members,logits,labels,[11,23],[4])


@pytest.mark.parametrize('version',['v1','v2'])
def test_checkpoint_score_smoke_and_replay(tmp_path: Path,monkeypatch: pytest.MonkeyPatch,version: str) -> None:
    import importlib
    runner=importlib.import_module('scripts.run_rna_pairing_ensemble'+('_v2' if version=='v2' else ''))
    monkeypatch.setattr(runner,'ROOT',tmp_path)
    runner.set_seed(11);x=torch.randn(4,6);adj=mean_adjacency(np.array([[0,1]]),4,torch.device('cpu'))
    flags=torch.ones(4);channels=torch.zeros(4,48);pairs=np.array([[0,1],[0,2],[1,2],[2,3]]);labels=np.array([1,1,0,0])
    model=PairingPredictor(6,8,1,0.);model.eval()
    with torch.no_grad():z=model.encode(x,adj)
    expected=runner.score(model,z,pairs,channels,flags,4)
    run=tmp_path/'trial';run.mkdir();mean=np.zeros(48,dtype=np.float32);std=np.ones(48,dtype=np.float32)
    torch.save({'state_dict':model.state_dict(),'mean':mean,'std':std},run/'checkpoint.pt')
    member={'seed':11,'condition':'raw_seed','run':'trial','checkpoint_sha256':runner.digest(run/'checkpoint.pt'),
            'hidden':8,'dropout':0.,'key':'m0','validation_ap':float(average_precision_score(labels,expected))}
    cfg={'execution':{'device':'cpu','smoke_pairs':2,'score_batch_size':4,'replay_batch_size':1},'verification':{'max_ap_envelope_width':.001}}
    manifest={'source_config':{'training':{'layers':1}},'source':'source'}
    def load(*args: object) -> tuple:
        return {'mean':mean,'std':std,'protocol':{'val_pairs':pairs,'val_labels':labels}},{'x':x.numpy(),'mature_flags':flags.numpy()}, {'x':x,'flags':flags,'val_channels':channels},adj
    monkeypatch.setattr(runner,'load_development',load)
    values,receipt=runner.score_member(cfg,manifest,member,'val')
    np.testing.assert_allclose(values,expected,rtol=2e-5,atol=2e-5)
    assert receipt['replayed'] and receipt['smoke_pairs']==2 and receipt['phase']=='val'
    if version=='v2':assert receipt['primary_vs_cpu_score_agreement'] and receipt['cpu_reference_max_absolute_difference']<1e-5


def test_development_needs_no_test_arrays_and_locks_decision(tmp_path: Path,monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.run_protein_context_transfer as shared
    monkeypatch.setattr(runner,'ROOT',tmp_path);monkeypatch.setattr(shared,'ROOT',tmp_path)
    search,members,logits,labels=candidates();suite=tmp_path/'results/runs/tiny';suite.mkdir(parents=True)
    source=tmp_path/'source';source.mkdir();np.savez(source/'protocol.npz',val_labels=labels)
    cfg={'run_name':'tiny','paths':{'results_dir':'results'},'selection':{'ensemble_sizes':[1,2],
         'min_reference_validation_gain':.002,'min_control_validation_gain':.01}}
    (tmp_path/'config.json').write_text(json.dumps(cfg))
    plan={'config_path':'config.json','config_sha256':runner.digest(tmp_path/'config.json'),'code_sha256':{},'files_sha256':{}}
    runner.write_json(suite/'plan.json',plan)
    manifest={'members':members,'search':search,'seeds':[11,23],'source':'source','reference':{'mean_validation_ap':.7}}
    runner.write_json(suite/'source_manifest.json',manifest);calls=[]
    def infer(cfg: dict,manifest: dict,member: dict,phase: str) -> tuple:
        assert phase=='val';calls.append(member['key']);return logits[member['key']],{'phase':phase}
    monkeypatch.setattr(runner,'score_member',infer)
    selected=runner.develop(cfg,plan)
    assert selected['status']=='locked' and selected['proceed_to_test'] and not selected['new_ensemble_test_scored']
    assert len(calls)==len(members) and not (suite/'test_logits.npz').exists()
    assert runner.develop(cfg,plan)==selected and len(calls)==len(members)
    selected['proceed_to_test']=False;runner.write_json(suite/'selection.json',selected)
    with pytest.raises(ValueError,match='validation improvement gate failed'):runner.evaluate(cfg,plan)


def test_grouped_bootstrap_preserves_paired_blocks_and_is_repeatable() -> None:
    labels=np.array([1,1,0,0]);groups=np.array(['a','b']);predictions={}
    for seed in [11,23]:
        predictions[('raw_seed',seed)]=np.array([.9,.8,.2,.1])
        for c in ['unary','decoy_seed','previous_raw']:predictions[(c,seed)]=np.array([.8,.1,.5,.2])
    args=(labels,groups,predictions,'raw_seed',[11,23],30,19)
    first=runner.paired_intervals(*args)
    assert first==runner.paired_intervals(*args) and len(first)==3
    assert all(r['query_head_clusters']==2 and r['lower']>=0 for r in first)
    with pytest.raises(AssertionError):runner.paired_intervals(labels[::-1],groups,predictions,'raw_seed',[11,23],1,19)
