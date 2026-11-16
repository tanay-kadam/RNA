"""Independent parsing, graph, split and prediction invariance tests for deadline pilots."""
from __future__ import annotations

import numpy as np
import pytest
import torch

from src.models.one_week import (binding_intervals,interval_overlap,specificity_blocks,block_difference,
    relation_components,parse_structure,transcript_accessions,region_neighborhoods,SupportPredictor,RegionPredictor)
from src.models.protein_context import mean_adjacency


def test_binding_intervals_keep_overlaps_and_remove_duplicates() -> None:
    assert binding_intervals('UUUUUUUU',['AAAAAAA','AAAAAAA'],1,7)==[(0,6),(1,7),(2,8)]
    assert binding_intervals('UUUUUUUU',['ANAAAAA'],1,7)==[]
    with pytest.raises(ValueError):binding_intervals('A',['A'],1,1)


def test_interval_overlap_independent_calculation() -> None:
    assert interval_overlap([(0,6)],[(3,9)])==pytest.approx(1/3)
    assert interval_overlap([],[(0,6)])==0


def test_swaps_exclude_known_edges_and_preserve_endpoint_types() -> None:
    positives=np.array([[0,1],[2,3],[4,5],[6,7]])
    types=np.array([0,1,0,1,0,1,0,1]);forbidden={(0,1),(2,3),(4,5),(6,7),(0,3)}
    blocks=specificity_blocks(positives,types,forbidden,20,100,7)
    assert len(blocks)>0
    for block in blocks:
        assert len(set(block[:2].ravel()))==4
        assert not any(tuple(sorted(v)) in forbidden for v in block[2:])
        assert np.all(types[block[:,0]]==0) and np.all(types[block[:,1]]==1)


def test_endpoint_additive_scores_cancel_for_every_block() -> None:
    values=np.array([2.,-8.,3.,10.]);pairs=np.array([[0,1],[2,3],[0,3],[2,1]])
    scores=values[pairs].sum(1)[None]
    np.testing.assert_array_equal(block_difference(scores),[0])
    with pytest.raises(ValueError):block_difference(np.ones((2,3)))


def test_components_are_transitive_and_do_not_merge_unrelated_nodes() -> None:
    g=relation_components(5,[(0,2),(2,4),(1,3)])
    assert g[0]==g[2]==g[4] and g[1]==g[3] and g[0]!=g[1]
    with pytest.raises(ValueError):relation_components(2,[(0,2)])


def test_structure_requires_consistent_exon_annotations() -> None:
    row={'n_exons':'2','exon_length':'3,4','start':'10','end':'30','strand':'+'}
    out=parse_structure(row);assert out[1]==pytest.approx(np.log1p(7))
    with pytest.raises(ValueError):parse_structure({**row,'n_exons':'3'})


def test_accession_parser_avoids_locus_substring_matches() -> None:
    assert transcript_accessions('ENSG000001_ENST000003%URS00ABC_9606')=={'ENSG000001','ENST000003','URS00ABC'}
    assert transcript_accessions('human_lncrna_fused_3')==set()


def test_region_neighborhood_uses_only_given_graph_and_masks_padding() -> None:
    seq=['AAAAAAA','UUUUUUUU','AAAAAAA','GGGGGGG'];arms=[['AAAAAAA'],[],['AAAAAAA'],[]]
    arrays,counts=region_neighborhoods(np.array([[0,1]]),np.array([[1,2]]),seq,arms,3,1,7,11)
    assert arrays['neighbor_mask'].sum()==1
    assert arrays['neighbors'][0,0,0]==2 and arrays['overlap'][0,0,0]==1
    assert counts['with_region_overlap']==1


@pytest.mark.parametrize('mode',['mean','nearest','shrinkage','attention','reliable'])
def test_no_support_returns_exact_prior(mode: str) -> None:
    model=SupportPredictor(6,4,mode);prior=torch.tensor([1.3,-2.]);s=torch.ones(2,5,6);mask=torch.zeros(2,5,dtype=torch.bool)
    torch.testing.assert_close(model(prior,s,mask),prior,rtol=0,atol=0)


def test_region_model_is_pair_orientation_invariant() -> None:
    torch.manual_seed(8);model=RegionPredictor(3,4,2,0,'region',.01);model.eval()
    x=torch.randn(4,3);adj=mean_adjacency(np.array([[0,2],[1,3]]),4,torch.device('cpu'))
    pair=torch.tensor([[0,1]]);channels=torch.ones(1,2);neighbors=torch.tensor([[[3,0],[2,0]]]);mask=torch.tensor([[[True,False],[True,False]]]);loc=torch.ones(1,2,2)
    a=model(x,adj,pair,channels,neighbors,mask,loc,loc)
    b=model(x,adj,pair.flip(1),channels,neighbors.flip(1),mask.flip(1),loc.flip(1),loc.flip(1))
    torch.testing.assert_close(a,b)


def test_context_difference_design_is_antisymmetric() -> None:
    from scripts.run_one_week_casrx import difference_design
    g=np.array([[1.,2.],[2.,3.]]);exp=np.array([[2.,3.],[4.,1.]]);c=np.array([[1.,2.],[-1.,2.]])
    x,_=difference_design(g,exp,c,np.array([0,1]),[(0,1)],'bilinear')
    y,_=difference_design(g,exp,c,np.array([0,1]),[(1,0)],'bilinear')
    np.testing.assert_allclose(x,-y)


def test_casrx_parser_uses_primary_library_and_no_outcome_features() -> None:
    from scripts.run_one_week_casrx import parse_casrx_tables
    cc={'type':'lncRNA_gRNA','library':'main','contexts':['A','B'],
        'expression_contexts':['A','B'],'expression_suffixes':[' Pool Rep1',' Pool Rep2']}
    expression={'gene_name':'g','A Pool Rep1':'1','A Pool Rep2':'3','B Pool Rep1':'4','B Pool Rep2':'6'}
    tables={'structure':[{'LncRNA_family_ID':'g','n_exons':'1','exon_length':'10','start':'0','end':'10','strand':'+'}],
        'mapping':[{'LncRNA_family_ID':'g','Transcript_ID':'URS000001','evolutionary_conserved?':'yes'}],
        'expression':[expression,{**expression,'gene_name':'ENSG000001'}],
        'outcomes':[{'Gene_ID':'g','Type':'lncRNA_gRNA','library':'main','A.LFC':'-1','B.LFC':'2'},
                    {'Gene_ID':'ignored','Type':'lncRNA_gRNA','library':'other','A.LFC':'99','B.LFC':'99'}]}
    one=parse_casrx_tables(tables,{'casrx':cc})
    assert one['genes']==['g']
    tables['outcomes'][0]['A.LFC']='99'
    two=parse_casrx_tables(tables,{'casrx':cc})
    np.testing.assert_array_equal(one['gene_features'],two['gene_features'])
    np.testing.assert_array_equal(one['expression'],two['expression'])
    assert one['outcomes'][0,0]!=two['outcomes'][0,0]
    tables['outcomes'].append(tables['outcomes'][0].copy())
    assert parse_casrx_tables(tables,{'casrx':cc})['genes']==[]
