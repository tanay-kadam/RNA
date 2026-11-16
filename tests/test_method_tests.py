"""Independent checks for edit correspondence, graph constraints and interval sums."""
from __future__ import annotations

from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest
import torch

from src.models.method_tests import (ArmPredictor, EditPredictor, FamilyPredictor, SitePredictor,
    assign_unreported, cap_family_weights, edit_quartets, family_neighborhoods,
    interval_log_partition, interval_predecessors, onehot_local, quartet_contrast, seed_sites)
from src.models.rna_pairing import count_sites, reverse_complement
from src.utils import set_seed


def test_local_padding_preserves_unknown_bases() -> None:
    encoded = onehot_local('AC', 'UGCA', 0, 4, 6, 2).reshape(10, 4)
    np.testing.assert_array_equal(encoded[:4].sum(1), [1, 1, 0, 0])
    np.testing.assert_array_equal(encoded[4:].sum(1), [0, 0, 1, 1, 1, 1])
    with pytest.raises(ValueError): onehot_local('AC', 'UGCA', -1, 4, 6, 2)


def test_nested_seed_classes_are_one_physical_candidate() -> None:
    intervals, features = seed_sites('AUGCAUGCUACGAC', 'GCAUGCAA', 1, 7, 2)
    np.testing.assert_array_equal(intervals, [[0, 8]])
    np.testing.assert_array_equal(features[:, :4], [[0, 0, 0, 1]])
    assert seed_sites('ANNNNNNN', 'UUUUUUUU', 1, 7, 2)[0].shape == (0, 2)


def test_seed_sites_retain_distinct_overlapping_anchors() -> None:
    intervals, features = seed_sites('AAAAAAAA', 'UUUUUUUU', 1, 7, 0)
    assert len(intervals) == 3 and len(features) == 3
    assert np.all(interval_predecessors(intervals) == 0)


def test_predecessors_use_touching_compatible_intervals() -> None:
    np.testing.assert_array_equal(interval_predecessors(np.array([[0, 2], [1, 3], [3, 5], [5, 7]])), [0, 0, 2, 3])
    with pytest.raises(ValueError): interval_predecessors(np.array([[3, 5], [1, 2]]))


def test_interval_partition_matches_independent_subset_enumeration() -> None:
    intervals = np.array([[0, 2], [1, 3], [3, 5], [4, 6]])
    values = np.array([.2, -.5, 1., .7]); total = 0.
    for size in range(len(intervals) + 1):
        for subset in combinations(range(len(intervals)), size):
            if all(intervals[i, 1] <= intervals[j, 0] or intervals[j, 1] <= intervals[i, 0] for i, j in combinations(subset, 2)):
                total += np.exp(values[list(subset)].sum())
    result = interval_log_partition(torch.tensor(values[None]), torch.tensor(interval_predecessors(intervals)[None]), torch.ones(1, 4, dtype=torch.bool))
    assert result.item() == pytest.approx(np.log(total), abs=1e-12)


def test_interval_partition_gradients_and_empty_mask() -> None:
    values = torch.tensor([[.2, -.1, .7]], dtype=torch.float64, requires_grad=True)
    previous = torch.tensor([[0, 0, 2]]); mask = torch.ones(1, 3, dtype=torch.bool)
    assert torch.autograd.gradcheck(lambda v: interval_log_partition(v, previous, mask), (values,))
    assert interval_log_partition(values, previous, ~mask).item() == 0


def test_quartet_contrast_cancels_additive_sequence_terms() -> None:
    guides, targets = [2., -5.], [7., 11.]
    scores = torch.tensor([[guides[0] + targets[0], guides[1] + targets[0], guides[0] + targets[1], guides[1] + targets[1]]])
    assert quartet_contrast(scores).item() == 0
    with pytest.raises(ValueError): quartet_contrast(torch.ones(1, 3))


def test_paired_and_sham_edits_have_verified_full_sequence_motif_counts() -> None:
    guide = 'AUGCUACGUGACCUAGCCAUCGUA'; motif = reverse_complement(guide[1:7])
    target = 'AUAUAAUAAUAU' + motif + 'UAUAAUAAUAUU'
    fc = {'seed_start': 1, 'seed_end': 7, 'local_guide_length': 24, 'local_window': 32, 'local_left': 12}
    arrays, records = edit_quartets(guide, target, fc, 5, 11)
    assert len(arrays) > 0
    for values, record in zip(arrays, records):
        tp, sp = record['target_position'], record['sham_position']
        edited = target[:tp] + record['target_to'] + target[tp + 1:]
        sham = target[:sp] + record['target_to'] + target[sp + 1:]
        assert count_sites(target, record['old_motif']) == count_sites(sham, record['old_motif']) == 1
        assert count_sites(target, record['new_motif']) == count_sites(sham, record['new_motif']) == 0
        assert count_sites(edited, record['old_motif']) == 0 and count_sites(edited, record['new_motif']) == 1
        assert Counter(edited) == Counter(sham)
        assert not record['anchor'] <= sp < record['anchor'] + 6
        np.testing.assert_array_equal(values[0], values[4]); np.testing.assert_array_equal(values[1], values[5])
    second, trace = edit_quartets(guide, target, fc, 5, 11)
    np.testing.assert_array_equal(arrays, second); assert records == trace


def test_nonisolated_site_does_not_generate_rescue_examples() -> None:
    fc = {'seed_start': 1, 'seed_end': 7, 'local_guide_length': 24, 'local_window': 32, 'local_left': 12}
    assert len(edit_quartets('AAAAAAAA', 'UUUUUUUU', fc, 3, 11)[0]) == 0


def test_overlapping_family_caps_conserve_mass_and_have_finite_gradients() -> None:
    weights = torch.tensor([[.4, .3, .2, .1]], requires_grad=True)
    membership = torch.tensor([[[1, 1, 0], [0, 1, 1]]], dtype=torch.bool)
    capped = cap_family_weights(weights, membership, .35)
    torch.testing.assert_close(capped.sum(-1), torch.ones(1))
    assert torch.all((membership * capped[:, None, :-1]).sum(-1) <= .350001)
    assert capped[0, -1] >= weights[0, -1]
    (capped * torch.arange(4)).sum().backward(); assert torch.isfinite(weights.grad).all()
    torch.testing.assert_close(cap_family_weights(weights, membership & False, .35), weights)
    with pytest.raises(ValueError): cap_family_weights(weights, membership, 0)


def test_family_neighborhoods_deduplicate_edges_keep_overlapping_seeds_and_no_cold_neighbors() -> None:
    arms = [[], ['AAAAAAAAC', 'CCCCCCCCA'], ['AAAAAAAAC'], []]
    arrays = family_neighborhoods(np.array([[0, 1], [0, 1], [0, 2]]), arms, 4, 11, 1, 7)
    assert arrays['mask'][0].sum() == 2 and not arrays['mask'][3].any()
    assert arrays['membership'][0].sum() == 3
    assert set(arrays['indices'][arrays['mask']]) == {0, 1, 2}
    with pytest.raises(ValueError): family_neighborhoods(np.array([[0, 9]]), arms, 4, 11, 1, 7)


@pytest.mark.parametrize('mode', ['independent', 'nuisance', 'degree', 'degree_nuisance', 'joint'])
def test_sampling_excludes_known_edges_and_honors_capacity_and_marginals(mode: str) -> None:
    positives = np.array([[0, 3], [1, 4], [2, 5]])
    forbidden = {tuple(v) for v in positives}
    nuisance = np.arange(12).reshape(6, 2) / 12
    sc = {'candidates_per_guide': 10, 'slack_penalty': 20., 'assignment_time_limit': 10.}
    pairs, audit = assign_unreported(positives, forbidden, nuisance, np.array([0, 0, 0, 0, 1, 1]), mode, sc, 11)
    assert len(pairs) == 3 and len(set(map(tuple, pairs))) == 3
    assert all(tuple(sorted(v)) not in forbidden for v in pairs)
    assert Counter(pairs[:, 0]) == Counter(positives[:, 0])
    if mode in {'degree', 'degree_nuisance', 'joint'}:
        assert Counter(pairs[:, 1]) == Counter(positives[:, 1]) and audit['target_marginal_l1'] == 0


def test_assignment_rejects_an_infeasible_distinct_target_pool() -> None:
    with pytest.raises(ValueError):
        assign_unreported(np.array([[0, 1]]), {(0, 1)}, np.zeros((2, 2)), np.zeros(2, dtype=int), 'joint',
                          {'candidates_per_guide': 2, 'slack_penalty': 20., 'assignment_time_limit': 2.}, 11)


def test_alternate_evaluation_candidates_preserve_target_cold_status() -> None:
    from scripts.run_method_tests import alternate_candidates
    positives = np.array([[0, 4], [5, 1]])
    types = np.array(['miRNA', 'lncRNA', 'lncRNA', 'lncRNA', 'lncRNA', 'miRNA', 'lncRNA'])
    pairs = alternate_candidates(positives, np.array([0, 1, 2]), np.array([3, 4, 5, 6]),
                                 {(0, 4), (1, 5)}, types, np.zeros((7, 2)), 11)
    assert pairs[2, 0] == 0 and pairs[2, 1] in {3, 6}
    assert tuple(pairs[3]) == (5, 2)


@pytest.mark.parametrize('mode', ['feature_max', 'legacy_null', 'score_max', 'mean', 'attention', 'null_attention', 'matched_null'])
def test_arm_pooling_is_record_order_invariant_and_has_zero_missing_evidence(mode: str) -> None:
    set_seed(11); model = ArmPredictor(3, 4, 0., mode).eval()
    base = torch.randn(2, 3); raw = torch.randn(2, 3, 48); refs = torch.randn(2, 3, 8, 48)
    null = torch.randn(2, 3, 48); aggregate = torch.randn(2, 48); legacy = torch.randn(2, 48)
    mask = torch.tensor([[1, 1, 1], [0, 0, 0]], dtype=torch.bool)
    a = model(base, raw, refs, null, aggregate, legacy, mask)
    b = model(base, raw.flip(1), refs.flip(1), null.flip(1), aggregate, legacy, mask.flip(1))
    torch.testing.assert_close(a, b); torch.testing.assert_close(a[1], model.base(base).squeeze(-1)[1])
    if mode == 'matched_null':
        swapped = torch.cat([refs[:, :, 4:], refs[:, :, :4]], 2)
        torch.testing.assert_close(a, model(base, raw, swapped, null, aggregate, legacy, mask))


@pytest.mark.parametrize('mode', ['mean', 'attention', 'inverse', 'family_mean', 'cap', 'shuffled_cap'])
def test_family_predictor_is_pair_symmetric(mode: str) -> None:
    set_seed(11); model = FamilyPredictor(3, 4, 2, 0., mode, .35).eval()
    nodes = torch.randn(3, 3); indices = torch.tensor([[1, 2], [0, 0], [0, 0]])
    mask = torch.tensor([[1, 1], [1, 0], [1, 0]], dtype=torch.bool)
    membership = torch.tensor([[[1, 1]], [[1, 0]], [[1, 0]]], dtype=torch.bool)
    known = torch.ones(3, 1, dtype=torch.bool); pair = torch.tensor([[0, 1]]); channels = torch.randn(1, 2)
    a = model(nodes, indices, mask, membership, membership, known, pair, channels)
    b = model(nodes, indices, mask, membership, membership, known, pair.flip(1), channels)
    torch.testing.assert_close(a, b)


@pytest.mark.parametrize('mode', ['counts', 'max', 'lse', 'attention', 'fixed_interval', 'interval', 'shuffled_interval'])
def test_empty_site_bags_return_exact_context_prediction(mode: str) -> None:
    set_seed(11); model = SitePredictor(3, 4, 0., mode, 3.).eval()
    base = torch.randn(2, 3); x = torch.zeros(2, 2, 3, 4, 10)
    prev = torch.zeros(2, 2, 3, 4, dtype=torch.long); mask = torch.zeros_like(prev, dtype=torch.bool)
    values = model(base, x, prev, mask, x, prev, torch.zeros(2, 2, dtype=torch.bool))
    torch.testing.assert_close(values, model.base(base).squeeze(-1))


def test_all_preparers_and_training_objectives_on_explicit_synthetic_fixtures(tmp_path: Path) -> None:
    import json
    import yaml
    from scripts.run_method_tests import (ROOT, TASKS, digest, evaluate, fit, make_model, predict, prepare_arm, prepare_edit,
        prepare_family, prepare_sampling, prepare_sites, tensor_inputs, write_json)
    from scripts.verify_method_tests import verify
    from src.models.rna_pairing import SeedEvidence
    set_seed(11); torch.set_num_threads(1); rng = np.random.default_rng(11)
    cfg = yaml.safe_load((ROOT / 'configs/rna_method_tests_20261112.yaml').read_text())
    cfg['sampling']['minimum_pairs'] = 1; cfg['edit']['minimum_quartets'] = 1
    cfg['features']['decoys'] = 4; cfg['sites']['maximum_sites'] = 8
    cfg['fixture_only'] = True
    cfg['training'].update({'seeds': [11], 'epochs': 2, 'minimum_epochs': 1, 'patience': 1,
                            'settings': cfg['training']['settings'][:1], 'device': 'cpu', 'threads': 1})
    cfg['decision']['bootstrap_replicates'] = 3
    guides = [''.join(rng.choice(list('ACGU'), 24)) for _ in range(6)]
    targets = [''.join(rng.choice(list('ACGU'), 12)) + reverse_complement(g[1:7]) + ''.join(rng.choice(list('ACGU'), 20)) for g in guides]
    saved = {'sequences': guides + targets, 'arms': [[g] for g in guides] + [[] for _ in targets]}
    bank = SeedEvidence(saved['sequences'], saved['arms'], 1022, 4, 11)
    protocol = {'warm_nodes': np.array([0, 1, 6, 7]), 'message_rri': np.array([[0, 1], [6, 7]])}
    common = {'nodes': rng.normal(size=(12, 3)).astype(np.float32)}
    for phase, offset in [('train', 0), ('val', 2), ('test', 4)]:
        protocol[phase + '_pairs'] = np.array([[offset, offset + 6], [offset + 1, offset + 7], [offset, offset + 7], [offset + 1, offset + 6]])
        protocol[phase + '_labels'] = np.array([1, 1, 0, 0], dtype=np.float32)
        common[phase + '_base'] = rng.normal(size=(4, 16)).astype(np.float32)
        if phase != 'train': protocol[phase + '_nodes'] = np.array([offset, offset + 1, offset + 6, offset + 7])
    graph_file = tmp_path / 'graph.npz'
    np.savez_compressed(graph_file, rri=np.array([[g, g + 6] for g in range(6)]),
                        subtypes=np.array(['miRNA'] * 6 + ['lncRNA'] * 6 + ['protein'] * 3))
    cfg['inputs']['graph'] = str(graph_file)
    transforms = {'base_mean': np.zeros(16, dtype=np.float32), 'base_std': np.ones(16, dtype=np.float32)}
    representations = rng.normal(size=(12, 2)).astype(np.float32)
    for task in TASKS:
        folder = tmp_path / task; folder.mkdir()
        if task == 'edit': prepare_edit(cfg, common, protocol, saved, folder)
        elif task == 'arm': prepare_arm(cfg, common, protocol, saved, bank, folder)
        elif task == 'family': prepare_family(cfg, common, protocol, saved, folder)
        elif task == 'sampling': prepare_sampling(cfg, common, protocol, saved, bank, representations, folder, transforms)
        else: prepare_sites(cfg, common, protocol, saved, bank, folder)
        arrays = dict(np.load(folder / 'inputs.npz')); tensors = tensor_inputs(arrays, torch.device('cpu'))
        for mode in cfg[task]['modes']:
            model = make_model(task, mode, arrays, cfg)
            values = predict(model, task, mode, tensors, 'train')
            labels = tensors[mode + '_train_labels'] if task == 'sampling' else tensors['train_labels']
            loss = torch.nn.functional.binary_cross_entropy_with_logits(values, labels)
            if task == 'edit': loss = loss + .1 * model.penalty(tensors['train_quartets'], .5)
            loss.backward()
            assert torch.isfinite(loss) and all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)
            model.eval()
            with torch.no_grad():
                for phase in ['val', 'test']:
                    assert torch.isfinite(predict(model, task, mode, tensors, phase)).all()
    protocol_file, groups_file, bank_file = tmp_path / 'protocol.npz', tmp_path / 'groups.npz', tmp_path / 'bank.json'
    np.savez_compressed(protocol_file, **protocol)
    np.savez_compressed(groups_file, combined_groups=np.arange(12))
    bank_file.write_text(json.dumps(saved))
    cfg['inputs'].update({'protocol': str(protocol_file), 'groups': str(groups_file), 'sequence_bank': str(bank_file)})
    write_json(tmp_path / 'source_manifest.json', {'sha256': {}, 'fixture_only': True})
    write_json(tmp_path / 'prepared.json', {'fixture_only': True, 'input_sha256': {},
        'prepared_sha256': {task: digest(tmp_path / task / 'inputs.npz') for task in TASKS}})
    for task in TASKS: fit(cfg, tmp_path, task)
    evaluate(cfg, tmp_path)
    receipt = verify(cfg, tmp_path)
    assert receipt['selected_checkpoints_replayed'] == sum(len(cfg[t]['modes']) for t in TASKS)
    assert json.loads((tmp_path / 'summary.json').read_text())['fixture_only'] is True
