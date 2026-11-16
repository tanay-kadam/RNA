"""Independent enumeration and invariance checks for the deadline projects."""
from __future__ import annotations

from itertools import combinations, product

import numpy as np
import pytest

from src.models.deadline_projects import (BASES, MotifIndex, MutationIndex, affected_windows,
    canonical_motifs, enumerate_partition, exhaustive_motif_edit, greedy_motif_edit, group_metrics,
    group_weights, histogram_kl, local_mutation_delta, merge_histograms, minimum_motif_edit,
    mixture_certificates, motif_seed_score, mutate_sequence, normalize_rna, optimal_partition,
    reconstruct_merged, segment_costs, valid_edit)


def test_dictionary_keeps_all_four_canonical_classes_without_alias_copies() -> None:
    guide = 'ACUGCUGAGCUAGCACUUCCCG'
    assert canonical_motifs([guide, guide.replace('U', 'T')]) == ['CAGCAG', 'CAGCAGA', 'UCAGCAG', 'UCAGCAGA']


@pytest.mark.parametrize('value', ['', 'ACNG', 'AC-G'])
def test_normalization_rejects_missing_or_ambiguous_bases(value: str) -> None:
    with pytest.raises(ValueError):
        normalize_rna(value)


def test_automaton_matches_independent_find_for_nested_overlapping_suffixes() -> None:
    motifs = ['AA', 'AAA', 'CAA', 'AAC', 'ACAA']
    index = MotifIndex(motifs)
    for letters in product('AC', repeat=7):
        text = ''.join(letters)
        expected = {(p, j) for j, motif in enumerate(index.motifs)
                    for p in range(len(text) - len(motif) + 1) if text.startswith(motif, p)}
        assert index.scan(text) == expected == index.windows(text)


@pytest.mark.parametrize('protected', [[], [0], [1, 2], [0, 1, 2, 3, 4]])
def test_edit_shortest_path_matches_full_string_enumeration(protected: list[int]) -> None:
    original = 'AACAA'; index = MotifIndex(['AA', 'AC', 'CA', 'GU'])
    editable = sorted(set(range(len(original))) - set(protected))
    result = minimum_motif_edit(original, editable, 'AA', index)
    possible = []
    for letters in product(BASES, repeat=len(editable)):
        candidate = list(original)
        for p, letter in zip(editable, letters):
            candidate[p] = letter
        edited = ''.join(candidate)
        if valid_edit(original, edited, editable, 'AA', index):
            possible.append(sum(a != b for a, b in zip(original, edited)))
    assert result['feasible'] == bool(possible)
    assert result['cost'] == (min(possible) if possible else None)
    other = exhaustive_motif_edit(original, editable, 'AA', index)
    assert other['cost'] == result['cost']


def test_exact_edit_can_cross_two_overlapping_original_sites() -> None:
    index = MotifIndex(['AA', 'CC'])
    result = minimum_motif_edit('AAA', [1], 'AA', index)
    assert result['cost'] == 1
    assert valid_edit('AAA', result['sequence'], [1], 'AA', index)


def test_edit_constraints_forbid_new_sites_and_protected_changes() -> None:
    index = MotifIndex(['AA', 'CC', 'CU'])
    assert not valid_edit('AAAC', 'ACCC', [1, 2], 'AA', index)
    assert not valid_edit('AAAA', 'CGUG', [1, 2], 'AA', index)
    assert not minimum_motif_edit('AAAA', [], 'AA', index)['feasible']


@pytest.mark.parametrize('rule', ['coverage', 'preserve', 'adjacent'])
def test_greedy_edits_satisfy_complete_constraints_when_feasible(rule: str) -> None:
    index = MotifIndex(['AA', 'CC', 'GU'])
    result = greedy_motif_edit('AAAAAC', list(range(5)), 'AA', index, rule)
    assert result['feasible']
    assert valid_edit('AAAAAC', result['sequence'], range(5), 'AA', index)


def test_seed_score_has_one_strongest_class_per_anchor() -> None:
    guide = 'ACUGCUGAGCUAGCACUUCCCG'
    assert motif_seed_score(guide, 'UCAGCAGA', [1, 2, 2, 4]) == 4
    assert motif_seed_score(guide, 'CAGCAG', [1, 2, 2, 4]) == 1
    assert motif_seed_score(guide, 'CAGCAGA', [1, 2, 2, 4]) == 2


def test_shared_mixture_can_certify_where_independent_intervals_cannot() -> None:
    scores = np.array([[3., 1.], [2., 0.]])
    result = mixture_certificates(scores, (0., 1.), 1)
    np.testing.assert_array_equal(result['guaranteed'], [True, False])
    assert not result['independent_guaranteed'].any()


def test_topk_boundary_ties_are_pessimistic_and_not_arbitrary_id_winners() -> None:
    scores = np.array([[2., 0.], [0., 2.]])
    result = mixture_certificates(scores, (.2, .8), 1)
    assert not result['guaranteed'].any()
    np.testing.assert_array_equal(result['maximum_rank'], [2, 2])
    tied = mixture_certificates(np.ones((4, 2)), (0., 1.), 2)
    assert not tied['guaranteed'].any()


@pytest.mark.parametrize('seed', [11, 23, 37])
def test_mixture_maximum_rank_matches_individual_line_crossing_enumeration(seed: int) -> None:
    rng = np.random.default_rng(seed)
    scores = rng.integers(0, 20, size=(13, 2)).astype(float)
    result = mixture_certificates(scores, (.1, .9), 3)
    for i in range(len(scores)):
        intercept = scores[:, 1] - scores[i, 1]
        slope = scores[:, 0] - scores[:, 1] - scores[i, 0] + scores[i, 1]
        probes = [.1, .9]
        for j in range(len(scores)):
            if slope[j] != 0:
                cross = -intercept[j] / slope[j]
                if .1 < cross < .9:
                    probes.append(float(cross))
        probes = sorted(set(probes))
        probes += [(a + b) / 2 for a, b in zip(probes[:-1], probes[1:])]
        maximum = max(int((intercept + p * slope >= -1e-9).sum()) for p in probes)
        assert result['maximum_rank'][i] == maximum


def test_group_weighting_and_metrics_do_not_count_large_groups_twice() -> None:
    groups = np.array(['a', 'a', 'a', 'b'])
    weight = group_weights(groups)
    assert weight[:3].sum() == pytest.approx(weight[-1])
    result = group_metrics(np.array([0., 0., 0., 2.]), groups)
    assert result['mean'] == 1 and result['worst'] == 2


@pytest.mark.parametrize('objective', ['mean', 'minimax'])
@pytest.mark.parametrize('budget', [1, 2, 3, 5])
def test_partition_solver_matches_independent_complete_cut_search(objective: str, budget: int) -> None:
    rng = np.random.default_rng(42)
    raw = rng.dirichlet(np.ones(5), size=18)
    groups = np.repeat(['a', 'b', 'c'], 6)
    template, edges, costs = segment_costs(raw, groups, 1e-5)
    result = optimal_partition(edges, costs, 5, budget, objective)
    expected = enumerate_partition(edges, costs, 5, budget, objective)
    assert result['optimal']
    assert result['objective'] == pytest.approx(expected['objective'], abs=1e-8)
    prediction = reconstruct_merged(merge_histograms(raw, result['cuts']), template, result['cuts'])
    np.testing.assert_allclose(prediction.sum(1), 1)
    actual = group_metrics(histogram_kl(raw, prediction), groups)
    assert actual['mean' if objective == 'mean' else 'worst'] == pytest.approx(result['objective'], abs=1e-8)


def test_reconstruction_uses_no_hidden_within_segment_counts() -> None:
    first = np.array([[.1, .3, .6, 0.]])
    second = np.array([[.3, .1, 0., .6]])
    template = np.array([.1, .2, .3, .4])
    cuts = [0, 2, 4]
    np.testing.assert_allclose(reconstruct_merged(merge_histograms(first, cuts), template, cuts),
                               reconstruct_merged(merge_histograms(second, cuts), template, cuts))


def test_segment_template_is_group_balanced_and_has_zero_safe_costs() -> None:
    raw = np.array([[1., 0., 0.], [1., 0., 0.], [0., 0., 1.]])
    template, _, costs = segment_costs(raw, np.array(['a', 'a', 'b']), 1e-5)
    assert template[0] == pytest.approx(template[2])
    assert np.isfinite(costs).all() and (costs >= 0).all()


@pytest.mark.parametrize('positions', [[], [0], [7], [1, 2], [0, 3, 7]])
def test_affected_windows_exactly_cover_intersections(positions: list[int]) -> None:
    actual = set(affected_windows(8, positions, [2, 3]))
    expected = {(a, length) for length in [2, 3] for a in range(8 - length + 1)
                if any(a <= p < a + length for p in positions)}
    assert actual == expected


@pytest.mark.parametrize('changes', [{}, {0: 'U'}, {6: 'C'}, {1: 'C', 2: 'U'}, {0: 'A', 3: 'C', 6: 'G'}])
def test_incremental_update_matches_full_independent_scan(changes: dict[int, str]) -> None:
    original = 'AAACAAA'; index = MotifIndex(['AA', 'AAA', 'AC', 'CC', 'UG', 'UCA'])
    indexed = MutationIndex(original, index)
    edited = mutate_sequence(original, changes)
    before, after = index.windows(original), index.windows(edited)
    expected = (before - after, after - before)
    assert indexed.delta(edited, changes) == expected
    assert local_mutation_delta(original, edited, changes, index) == expected


def test_action_oof_folds_keep_groups_disjoint_and_cover_each_row_once() -> None:
    from scripts.run_deadline_tests import group_folds
    groups = np.repeat(np.array(['a', 'b', 'c', 'd', 'e', 'f']), [3, 4, 5, 2, 7, 6])
    counts = np.zeros(len(groups), dtype=int)
    for train, val in group_folds(groups, 3, 11):
        assert not set(groups[train]) & set(groups[val])
        counts[val] += 1
    np.testing.assert_array_equal(counts, 1)


def test_invalid_positions_and_partitions_fail_explicitly() -> None:
    with pytest.raises(ValueError):
        affected_windows(4, [-1], [2])
    with pytest.raises(ValueError):
        mutate_sequence('ACGU', {4: 'A'})
    with pytest.raises(ValueError):
        merge_histograms(np.ones((1, 4)) / 4, [0, 2, 2, 4])
    with pytest.raises(ValueError):
        minimum_motif_edit('AAAA', [4], 'AA', MotifIndex(['AA']))
