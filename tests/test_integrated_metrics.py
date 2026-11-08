"""Independent AP agrees at ties, and paired uncertainty preserves disease pairing."""
import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from src.utils.integrated_metrics import average_precision,paired_interval


@pytest.mark.parametrize('scores',[[.9,.8,.7,.1],[.5,.5,.5,.5],[.9,.5,.5,.1]])
def test_independent_ap(scores: list[float]) -> None:
    labels=np.array([1,0,1,0]);scores=np.array(scores)
    assert average_precision(labels,scores)==pytest.approx(average_precision_score(labels,scores))


def test_paired_constant_difference() -> None:
    assert paired_interval(np.full((5,20),.02),100,23)==pytest.approx([.02,.02])
