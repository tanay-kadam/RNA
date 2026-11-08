import numpy as np
import torch
from src.models.pivot_diagnostics import binary_state_features, conditional_log_prob
from scripts.prepare_rna_pivot_diagnostics import partition, read_profile


def test_exact_normalization_conditions_on_cardinality() -> None:
    states,features=binary_state_features(4,3)
    assert features.shape==(16,14)
    sizes=torch.tensor(states.sum(1),dtype=torch.long)
    energy=torch.arange(32,dtype=torch.float64).reshape(2,16)/10
    logp=conditional_log_prob(energy,sizes)
    for k in range(5):
        torch.testing.assert_close(logp[:,sizes==k].exp().sum(1),torch.ones(2,dtype=torch.float64))


def test_cluster_partitions_ignore_contents_and_are_stable() -> None:
    assert partition('barcode',[.6,.2,.2],7)==partition('barcode',[.6,.2,.2],7)
    assert set(partition(str(i),[.6,.2,.2],7) for i in range(100))=={0,1,2}


def test_profile_qc_excludes_low_depth_and_nonfinite() -> None:
    text='Nucleotide\tSequence\tHQ_profile\tModified_effective_depth\tUntreated_effective_depth\n1\tA\t0.01\t1001\t1000\n2\tT\tnan\t2000\t2000\n3\tG\t0.02\t100\t2000\n4\tC\t0.2\t2000\t2000\n'
    assert read_profile(text,1000,.1)=={1:(.01,'A')}
