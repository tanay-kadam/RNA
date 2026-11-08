"""Training contexts and ontology features must not incorporate held-out labels."""
import numpy as np

from src.graph.integrated_protocol import encoder_protocol,ontology_features
from src.graph.publication_paths import WitnessPath
from src.models.publication_disease import PublicationDiseaseModel
import torch


def test_ontology_features_use_only_ancestry() -> None:
    features=ontology_features(['d1','d2'],{'d1':['root'],'d2':['root'],'root':[]},64)
    assert features.shape==(2,64)
    np.testing.assert_allclose(np.linalg.norm(features,axis=1),1,atol=1e-6)
    np.testing.assert_array_equal(features,ontology_features(['d1','d2'],{'d1':['root'],'d2':['root'],'root':[]},64))


def test_sequence_groups_and_message_labels_are_separate() -> None:
    edges=np.array([(i,j) for i in range(20) for j in range(i+1,20) if (i+j)%4==0])
    interactions=[dict(a=int(a),b=int(b),relation='rna_rna',publications=['10001']) for a,b in edges]
    groups=np.array([str(i//2) for i in range(20)])
    p=encoder_protocol(interactions,{i:i for i in range(20)},groups,edges,np.array(['ncRNA']*20),set(),.2,.3,23)
    assert not set(groups[p['warm_nodes']])&set(groups[p['validation_nodes']])
    assert not np.isin(p['message'],p['validation_nodes']).any()
    positives={tuple(sorted(map(int,r))) for r in p['train_pairs'][p['train_labels']==1]}
    assert not positives&{tuple(r) for r in p['message']}


def test_path_scores_are_batch_independent() -> None:
    torch.manual_seed(11)
    model=PublicationDiseaseModel(3,2,4,8,0.).eval()
    z=model.encode(torch.randn(3,3),torch.randn(1,2),torch.randn(1,4))
    groups=[(WitnessPath((0,1,4),(0,2),('10001','10002')),WitnessPath((0,2,4),(0,2),('10001','10003'))),()]
    pairs=torch.tensor([[0,0],[1,0]])
    for budget in [False,True]:
        batched=model.score_batch(z,pairs,4,groups,budget)
        single=torch.stack([model.score(z,int(p[0]),4,paths,budget) for p,paths in zip(pairs,groups)])
        torch.testing.assert_close(batched,single)
