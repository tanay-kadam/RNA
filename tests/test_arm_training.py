"""Independent stress-search, gradient and actual-GNN correspondence checks."""
import numpy as np
import json
import pytest
import torch

from src.models.arm_training import TorchArmCurve, hinge_ranking, pairing_curve, worst_mixture
from src.models.rna_pairing import PairingPredictor
from scripts.run_arm_training import build_query_cohort, select, trial_name


def example(offset: torch.Tensor | None = None) -> TorchArmCurve:
    a = torch.tensor([[0., 0.], [0., -.4]], dtype=torch.double) if offset is None else offset
    return TorchArmCurve(torch.zeros(2, dtype=torch.double), a,
                         torch.tensor([[0., 0.], [1., 1.]], dtype=torch.double),
                         torch.tensor([[0., 0.], [1., -2.]], dtype=torch.double))


def test_interior_worst_exceeds_endpoints() -> None:
    curve = example(); labels = torch.tensor([True, False])
    loss, receipt = worst_mixture(curve, labels)
    assert receipt['mixture'] == pytest.approx(.4)
    assert loss.item() == pytest.approx(1.4)
    assert loss > hinge_ranking(curve.evaluate(torch.tensor([0., 1.])), labels).max()


def test_random_curves_dominate_dense_grid_and_order_bounds() -> None:
    rng = np.random.default_rng(8); labels = torch.tensor([True, True, False, False])
    for _ in range(12):
        curve = TorchArmCurve(*[torch.tensor(v, dtype=torch.double) for v in
            [rng.normal(size=4), rng.normal(size=(4, 3)), rng.normal(size=(4, 3)), rng.normal(size=(4, 3))]])
        exact, _ = worst_mixture(curve, labels)
        grid, _ = worst_mixture(curve, labels, 'grid')
        independent, _ = worst_mixture(curve, labels, 'independent')
        dense = hinge_ranking(curve.evaluate(torch.linspace(0, 1, 10001, dtype=torch.double)), labels).max()
        assert exact >= dense - 1e-12
        assert independent >= exact - 1e-12 >= grid - 1e-12


def test_moving_interior_boundary_gradient() -> None:
    a = torch.tensor([[0., 0.], [0., -.4]], dtype=torch.double, requires_grad=True)
    def objective(value: torch.Tensor) -> torch.Tensor:
        return worst_mixture(example(value), torch.tensor([True, False]))[0]
    assert torch.autograd.gradcheck(objective, (a,), eps=1e-6, atol=1e-5)
    assert torch.autograd.grad(objective(a), a)[0][1, 1] == pytest.approx(-1.)


def test_shared_is_stricter_than_independent_parameter_choice() -> None:
    curve = TorchArmCurve(torch.zeros(3, dtype=torch.double), torch.zeros((3, 1), dtype=torch.double),
        torch.ones((3, 1), dtype=torch.double), torch.tensor([[0.], [1.], [-1.]], dtype=torch.double))
    labels = torch.tensor([True, False, False])
    shared, _ = worst_mixture(curve, labels)
    independent, _ = worst_mixture(curve, labels, 'independent')
    assert independent.item() > shared.item()


def test_arm_swap_and_identical_arm_invariance() -> None:
    curve = example(); labels = torch.tensor([True, False])
    reverse = TorchArmCurve(curve.base, curve.offset + curve.slope, -curve.slope, curve.weight)
    assert worst_mixture(curve, labels)[0] == pytest.approx(worst_mixture(reverse, labels)[0])
    flat = TorchArmCurve(curve.base, curve.offset, torch.zeros_like(curve.slope), curve.weight)
    for mode in ['exact', 'grid', 'independent', 'random']:
        assert worst_mixture(flat, labels, mode, random_point=.3)[0] == pytest.approx(1.)


def test_curve_matches_actual_gnn_and_all_parameter_gradients() -> None:
    torch.manual_seed(6)
    model = PairingPredictor(5, 4, 2, 0.).double()
    z = torch.randn(5, 4, dtype=torch.double)
    pairs = torch.tensor([[0, 1], [0, 2], [0, 3]])
    flags = torch.tensor([1., 0., 0., 0., 0.], dtype=torch.double)
    a, b = torch.randn(3, 48, dtype=torch.double), torch.randn(3, 48, dtype=torch.double)
    curve = pairing_curve(model, z, pairs, a, b, flags)
    for p in [0., .37, 1.]:
        torch.testing.assert_close(curve.evaluate(torch.tensor(p))[0], model.score(z, pairs, a + p*(b-a), flags))
    loss, _ = worst_mixture(curve, torch.tensor([True, False, False]))
    loss.backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for name,p in model.named_parameters()
               if name.startswith(('decoder', 'evidence', 'gate')))


def test_invalid_requests_and_dropout_rejected() -> None:
    with pytest.raises(ValueError): worst_mixture(example(), torch.tensor([True, True]))
    with pytest.raises(ValueError): worst_mixture(example(), torch.tensor([True, False]), 'random')
    with pytest.raises(ValueError): pairing_curve(PairingPredictor(5, 4, 2, .1),
        torch.zeros(2, 4), torch.tensor([[0, 1]]), torch.zeros(1, 48), torch.zeros(1, 48), torch.ones(2))


def test_cohort_enforces_query_partition_warm_targets_and_caps() -> None:
    protocol = {'warm_nodes':np.array([0,1,2,3,4]),'val_nodes':np.array([5]),'test_nodes':np.array([6])}
    for phase,q in [('train',0),('val',5),('test',6)]:
        protocol[phase+'_pairs']=np.array([[q,1],[q,2],[q,3],[q,4],[0,5]])
        protocol[phase+'_labels']=np.array([1,1,0,0,1])
    arms=[['AA','CC'],[],[],[],[],['AA','GG'],['CC','GG']]
    cfg={'seed':7,'cohort':{'query_arms':2,'target_arms':0,'maximum_per_class':1},'features':{'minimum_target_length':1}}
    cohort,receipt=build_query_cohort(protocol,arms,['ACGU']*7,cfg)
    assert [cohort[p][0]['query'] for p in ['train','val','test']]==[0,5,6]
    assert all(v['eligible_queries']==1 and v['capped_targets']==2 for v in receipt.values())
    assert all(r['labels']==[1,0] for rows in cohort.values() for r in rows)
    again,_=build_query_cohort(protocol,arms,['ACGU']*7,cfg)
    assert again==cohort
    protocol['train_labels'][-1]=0
    protocol['train_pairs']=np.r_[protocol['train_pairs'],[[0,1]]]
    protocol['train_labels']=np.r_[protocol['train_labels'],[0]]
    with pytest.raises(ValueError,match='conflicting'): build_query_cohort(protocol,arms,['ACGU']*7,cfg)


def test_selection_serializes_numpy_comparisons_and_locks_controls(tmp_path) -> None:
    modes=['ordinary','random','independent','grid','exact','no_pairing']
    cfg={'training':{'seeds':[11,23,37],'weights':[.03,.1],'modes':modes},
         'evaluation':{'maximum_ap_loss':.005,'minimum_relative_loss_gain':.1}}
    for mode in modes:
        for weight in ([0] if mode in {'ordinary','no_pairing'} else [.03,.1]):
            for seed in cfg['training']['seeds']:
                path=tmp_path/'trials'/trial_name(mode,weight,seed);path.mkdir(parents=True)
                row={'mode':mode,'weight':weight,'seed':seed,'eligible':True,'checkpoint_sha256':'fake',
                     'validation':{'ap':.7,'stress_loss':.5 if mode=='exact' else .6}}
                (path/'summary.json').write_text(json.dumps(row))
    select(cfg,tmp_path)
    result=json.loads((tmp_path/'selection.json').read_text())
    assert result['validation_gate_passed'] is True
    assert result['strongest_control']!='exact'
    assert len(result['trial_checkpoint_sha256'])==30
    with pytest.raises(FileExistsError): select(cfg,tmp_path)
