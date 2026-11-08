"""Window treatment must preserve nucleotide mass independently of overlap."""
import numpy as np
import pytest

from src.models.rna_representations import pool_sequence,sequence_windows


@pytest.mark.parametrize('length',[1,1022,1023,1800,3001])
def test_complete_window_coverage(length: int) -> None:
    bounds=sequence_windows(length,1022,768,'windows');covered=np.zeros(length)
    for start,end in bounds:
        covered[start:end]+=1
        assert 0<end-start<=1022
    assert np.all(covered>0)
    assert bounds[-1][1]==length
    assert len(bounds)==len(set(bounds))


def test_overlap_does_not_duplicate_mass() -> None:
    seq='ACGUACGUACG';codes={c:i for i,c in enumerate('ACGU')}
    def forward(s: str) -> np.ndarray:
        return np.array([[codes[c],1] for c in s],dtype=np.float32)
    expected=forward(seq).mean(0)
    np.testing.assert_allclose(pool_sequence(seq,sequence_windows(len(seq),5,3,'windows'),forward),expected)
    np.testing.assert_allclose(pool_sequence(seq,sequence_windows(len(seq),5,3,'prefix'),forward),forward(seq[:5]).mean(0))


def test_wrong_token_alignment_fails() -> None:
    with pytest.raises(ValueError,match='invalid nucleotide'):
        pool_sequence('ACGU',[(0,4)],lambda s:np.ones((3,2)))
