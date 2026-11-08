from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from src.graph.cold_training import expanded_protocol,isolate_heads,sample_cold_heads
from src.graph.protein_context import build_transfer_protocol


def fixture() -> tuple[dict,dict,dict,np.ndarray]:
    spec=importlib.util.spec_from_file_location('cold_fixture',Path(__file__).with_name('test_protein_context_transfer.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    data=module.fixture_data();ex=module.experimental_config();groups=np.array([f'g{i//2}' for i in range(60)])
    p,_=build_transfer_protocol(data,groups,ex,'cold_sequence',17)
    return data,p,ex,groups


def test_label_expansion_preserves_candidates_and_excludes_all_supervised_message_edges() -> None:
    data,p,ex,groups=fixture()
    from scripts.run_protein_context_transfer import audit_protocol
    data['sequence_groups']=groups
    cohort={tuple(map(int,r)) for r in data['rri']}
    expanded,counts=expanded_protocol(data,p,cohort,19,ex['degree_bins'])
    assert counts['expanded_positives']>counts['legacy_positives']
    np.testing.assert_array_equal(expanded['legacy_train_pairs'],p['train_pairs'])
    for phase in ['val','test']:
        np.testing.assert_array_equal(expanded[phase+'_pairs'],p[phase+'_pairs'])
        np.testing.assert_array_equal(expanded[phase+'_labels'],p[phase+'_labels'])
    assert len(expanded['message_rri'])==0
    for regime in ['legacy','expanded']:
        checked={**expanded,'train_pairs':expanded[regime+'_train_pairs'],'train_labels':expanded[regime+'_train_labels']}
        audit_protocol(data,checked)
    n=int(expanded['expanded_train_labels'].sum());neg=expanded['expanded_train_pairs'][n:]
    original_n=int(p['train_labels'].sum())
    assert len({tuple(sorted(r)) for r in neg})==len(neg)
    np.testing.assert_array_equal(expanded['expanded_train_pairs'][:original_n],p['train_pairs'][:original_n])
    np.testing.assert_array_equal(neg[:original_n],p['train_pairs'][original_n:])
    again,_=expanded_protocol(data,p,cohort,19,ex['degree_bins'])
    np.testing.assert_array_equal(again['expanded_train_pairs'],expanded['expanded_train_pairs'])


def test_head_sampler_preserves_query_blocks_and_masks_only_training_nodes() -> None:
    pairs=np.array([[0,1],[2,3],[0,4],[2,5]])
    mask,ids=sample_cold_heads(pairs,np.arange(6),.00001,np.random.default_rng(1))
    assert len(ids)>0 and len(ids)%2==0
    assert np.isin(pairs[ids,0],mask).all()
    np.testing.assert_array_equal(pairs[ids[:len(ids)//2],0],pairs[ids[len(ids)//2:],0])
    edges=np.array([[0,1],[2,3],[4,5]])
    clean=isolate_heads(edges,mask)
    assert not np.isin(clean,mask).any()
    for value in [0.,1.1]:
        with pytest.raises(ValueError):sample_cold_heads(pairs,np.arange(6),value,np.random.default_rng(1))
    with pytest.raises(AssertionError):sample_cold_heads(pairs[[0,1,3,2]],np.arange(6),.5,np.random.default_rng(1))


def test_training_selection_replication_and_checkpoint_replay_end_to_end(tmp_path: Path,monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.run_rna_cold_training as runner
    import scripts.run_protein_context_transfer as shared
    from scripts.develop_rna_pairing import filter_primary_pairs
    from src.models.rna_pairing import SeedEvidence
    monkeypatch.setattr(runner,'ROOT',tmp_path);monkeypatch.setattr(shared,'ROOT',tmp_path)
    data,base,ex,groups=fixture();data['sequence_groups']=groups
    cfg={'run_name':'tiny_cold','seed':17,'prior_ensemble':'prior','design_file':'tiny',
        'paths':{'results_dir':'results'},'experiments':{'development_partition':17,'replication_partitions':[19],
            'init_seeds':[11,23],'conditions':['unary','raw_seed','decoy_seed'],'label_regimes':['legacy','expanded'],
            'recipes':['intact','masked'],'hidden_grid':[8],'dropout':0.,'min_prior_validation_gain':.002,'min_control_validation_gain':.01},
        'training':{'device':'cpu','layers':1,'lr':.001,'epochs':2,'min_epochs':1,'patience':1,'head_fraction':.25,'score_batch_size':16,'replay_batch_size':5},
        'smoke':{'epochs':1,'validation_pairs_per_class':2},'evaluation':{'bootstrap_replicates':5,'bootstrap_seed':19}}
    suite=runner.suite_path(cfg);suite.mkdir(parents=True);(tmp_path/'config.json').write_text(json.dumps(cfg))
    source=tmp_path/'old';source.mkdir();datafolder=tmp_path/'data_source';datafolder.mkdir();np.savez_compressed(datafolder/'inputs.npz',**data)
    flags=np.array([i%3==0 for i in range(60)],dtype=np.float32);sequences=['ACGUACGU' if f else 'UUUUCGUACGAGG' for f in flags];arms=[['ACGUACGU'] if f else [] for f in flags]
    runner.write_json(source/'sequence_bank.json',{'sequences':sequences,'arms':arms})
    scfg={'source_suite':'data_source','features':{'prefix_length':4,'decoys':3},'seed':17}
    bank=SeedEvidence(sequences,arms,4,3,34);cohort={tuple(map(int,r)) for r in data['rri']}
    for partition in [17,19]:
        p,_=build_transfer_protocol(data,groups,ex,'cold_sequence',partition)
        p=filter_primary_pairs(p,cohort);expanded,_=expanded_protocol(data,p,cohort,partition+910,2)
        folder=suite/'partitions'/str(partition);folder.mkdir(parents=True)
        np.savez_compressed(folder/'protocol.npz',**expanded)
        np.savez_compressed(folder/'inputs.npz',x=np.random.default_rng(0).normal(size=(60,10)).astype(np.float32),mature_flags=flags)
        features={}
        for phase in ['legacy','expanded','val']:
            pairs=expanded[phase+'_train_pairs'] if phase!='val' else expanded['val_pairs']
            features[phase+'_observed'],features[phase+'_decoys']=bank.features(pairs)
        np.savez_compressed(folder/'development_features.npz',**features)
    plan={'config_path':'config.json','config_sha256':runner.digest(tmp_path/'config.json'),'config':cfg,
        'source_config':scfg,'source_suite':'old','code_sha256':{},'files_sha256':{},'development_jobs':runner.development_jobs(cfg),'prior_raw_validation_ap':.7}
    runner.write_json(suite/'plan.json',plan)
    first=plan['development_jobs'][0];assert runner.train(cfg,first,True)['status']=='smoke_passed'
    for job in plan['development_jobs']:assert runner.train(cfg,job,False)['status']=='trained'
    decision=runner.select(cfg);assert decision['status']=='locked' and len(decision['replication_jobs'])==12
    assert not list(suite.glob('partitions/*/test_features.npz'))
    with pytest.raises(ValueError,match='selection locked'):runner.train(cfg,first,False)
    # Synthetic data does not support the scientific gate; force only the execution path.
    if not decision['proceed_to_test']:
        with pytest.raises(ValueError,match='locked passing selection'):runner.evaluate(cfg)
    decision['proceed_to_test']=True;runner.write_json(suite/'selection.json',decision)
    with pytest.raises(FileNotFoundError):runner.evaluate(cfg)
    for job in decision['replication_jobs']:runner.train(cfg,job,False)
    p=np.load(suite/'partitions/17/protocol.npz');size=len(p['test_labels']);prior=tmp_path/'prior';prior.mkdir()
    np.savez_compressed(prior/'ensemble_predictions.npz',**{f'raw_seed_seed{s}':np.linspace(0,1,size) for s in [11,23]})
    old_runs=[]
    for seed in [11,23]:
        run=tmp_path/f'old_seed{seed}';run.mkdir();np.savez_compressed(run/'predictions.npz',test=np.linspace(0,1,size));old_runs.append({'run':run.name})
    runner.write_json(source/'family_selection.json',{'selected':[{'condition':'raw_seed','runs':old_runs}]})
    result=runner.evaluate(cfg)
    assert result['status']=='completed' and result['checkpoint_replays']==24
    assert len(result['factorial_ablations'])==8 and len(result['partition_metrics'])==6
    assert len(result['paired_contrasts'])==6
    assert all(json.loads((runner.job_path(cfg,j)/'summary.json').read_text())['verification']['cpu_reference'] for j in decision['final_jobs'])
    with pytest.raises(RuntimeError,match='completed final results'):runner.evaluate(cfg)
