import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from scripts.run_rna_pairing_ensemble_v2 import numerical_ap_check,probability_ap_envelope


def test_numerical_guard_records_scalar_failure_without_claiming_it_passed() -> None:
    labels=np.tile([1,0],500);scores=np.arange(1000,0,-1,dtype=float)/1000
    historical=float(average_precision_score(labels,scores))
    scores[201]=scores[200]+1e-9
    checked=numerical_ap_check(historical,labels,scores,.001)
    assert checked['absolute_difference']>1e-6
    assert not checked['historical_scalar_reproduced_at_1e_6'] and checked['legacy_check']['status']=='failed'
    assert checked['numerical_ap_envelope'][0]<=historical<=checked['numerical_ap_envelope'][1]
    with pytest.raises(AssertionError):numerical_ap_check(.99,labels,scores,.001)


def test_probability_envelope_bounds_all_score_perturbations() -> None:
    labels=np.array([1,0,1,0]);scores=np.array([.5,.500001,.7,.2]);epsilon=np.ones(4)*.00001
    lower,upper=probability_ap_envelope(labels,scores,epsilon)
    rng=np.random.default_rng(1)
    for _ in range(20):
        ap=average_precision_score(labels,scores+rng.uniform(-epsilon,epsilon))
        assert lower<=ap<=upper
