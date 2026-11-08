"""Publication constraints, direct-answer exclusion and envelope gradients."""
import numpy as np
import pytest
import torch

from src.graph.publication_paths import PublicationPaths,WitnessPath,budget_weights,publication_incidence
from src.models.publication_disease import PublicationDiseaseModel


def test_shared_publication_has_one_budget() -> None:
    paths=(WitnessPath((0,1,4),(0,2),('10001','10002')),
           WitnessPath((0,2,4),(0,2),('10001','10003')),
           WitnessPath((0,3,4),(0,2),('10004','10005')))
    incidence=publication_incidence(paths);scores=np.array([2.,1.,3.])
    alpha=budget_weights(scores,incidence)
    assert scores@alpha==pytest.approx(5.)
    assert np.all(incidence@alpha<=1+1e-8)


def test_query_removes_answer_and_preserves_independent_witness() -> None:
    interactions=[{'a':0,'b':1,'relation':'rna_rna','publications':['10001','10002']},
        {'a':0,'b':2,'relation':'rna_protein','publications':['10003']},
        {'a':1,'b':2,'relation':'rna_protein','publications':['10004']}]
    associations=[{'rna':0,'disease':0,'publications':['10001'],'split':'train'},
        {'rna':1,'disease':0,'publications':['10005'],'split':'train'}]
    idx=PublicationPaths(interactions,associations,{0:0,1:1,2:2},2,1,{str(i) for i in range(10001,10006)},128)
    paths=idx.query(0,0,frozenset(['10001']))
    assert len(paths)==2
    assert all('10001' not in p.publications for p in paths)
    assert all(len(p.nodes)==len(set(p.nodes)) for p in paths)
    assert len(idx.query(0,0,include_protein=False))==2
    assert len(idx.query(0,0,frozenset(['10005'])))==0
    doubled=PublicationPaths(interactions*2,associations*2,{0:0,1:1,2:2},2,1,{str(i) for i in range(10001,10006)},128)
    assert idx.query(0,0)==doubled.query(0,0)


def test_budget_envelope_gradient_and_no_path() -> None:
    model=PublicationDiseaseModel(3,2,4,8,0.).double()
    rna=torch.randn(3,3,dtype=torch.double);protein=torch.randn(1,2,dtype=torch.double);disease=torch.randn(1,4,dtype=torch.double)
    z=model.encode(rna,protein,disease)
    base=model.score(z,0,4,(),True)
    torch.testing.assert_close(base,model.base(torch.cat([z[0],z[4]])).squeeze(-1))
    paths=(WitnessPath((0,1,4),(0,2),('10001','10002')),WitnessPath((0,2,4),(0,2),('10001','10003')))
    value=model.score(z,0,4,paths,True);value.backward()
    parameter=model.path[-1].bias
    analytic=float(parameter.grad.item());epsilon=1e-5
    with torch.no_grad():
        parameter.add_(epsilon);plus=float(model.score(z,0,4,paths,True))
        parameter.sub_(2*epsilon);minus=float(model.score(z,0,4,paths,True));parameter.add_(epsilon)
    assert analytic==pytest.approx((plus-minus)/(2*epsilon),rel=1e-4)


def test_publication_missing_is_an_error() -> None:
    with pytest.raises(ValueError,match='at least one'):
        budget_weights(np.array([1.]),np.zeros((1,1)))
