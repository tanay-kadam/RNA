"""Independent exact references for source failures and observation decisions."""
from itertools import combinations
import json
from pathlib import Path
import zipfile

import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from src.graph.five_ideas import (acquire_shared_nodes, assay_design, canonical_pair,
    common_neighbor_bounds, enumerate_failure_scores, maximin_shortlist,
    mutation_inventory, reference_average_precision, witness_adjacency)


def test_alternative_witness_survives_source_deletion() -> None:
    support = {(0, 1): frozenset({'x', 'y'}), (1, 2): frozenset({'x'})}
    adjacency = witness_adjacency(support, frozenset({'x'}))
    assert adjacency == {0: {1}, 1: {0}}
    lower, upper = common_neighbor_bounds(support, np.array([[0, 2]]))
    assert lower.tolist() == [0] and upper.tolist() == [1]


@pytest.mark.parametrize('budget', [0, 1, 2])
def test_source_bounds_against_all_graphs_and_failure_sets(budget: int) -> None:
    for seed in range(5):
        rng = np.random.default_rng(seed)
        support = {p: frozenset(rng.choice(['a', 'b', 'c'], int(rng.integers(1, 4)), replace=False))
                   for p in combinations(range(7), 2) if rng.random() < .5}
        pairs = np.array(list(combinations(range(7), 2)))
        lower, upper = common_neighbor_bounds(support, pairs, budget)
        _, exact = enumerate_failure_scores(support, pairs, budget)
        assert np.all(lower <= exact.min(0)) and np.all(upper >= exact.max(0))
        if budget <= 1:
            np.testing.assert_array_equal(lower, exact.min(0))


def test_common_neighbor_bound_is_duplicate_invariant() -> None:
    support = {canonical_pair(0, 1): frozenset(['a'] * 20),
               canonical_pair(1, 2): frozenset(['b'] * 20)}
    assert common_neighbor_bounds(support, np.array([[0, 2]]))[0][0] == 0
    with pytest.raises(ValueError, match='witness'):
        witness_adjacency({(0, 1): frozenset()})


def test_maximin_matches_independent_exhaustive_selection() -> None:
    worlds = np.array([[.9, .1, .5, .4], [.1, .9, .5, .4]])
    chosen, receipt = maximin_shortlist(worlds, 2)
    exact = max(worlds[:, list(c)].sum(1).min() for c in combinations(range(4), 2))
    assert worlds[:, chosen].sum(1).min() == pytest.approx(exact)
    assert receipt['mip_gap'] == 0


def test_rectangular_uncertainty_reduces_to_lower_bound_sorting() -> None:
    lower = np.array([.1, .5, .3, .4])
    worlds = np.vstack([lower, lower + .1])
    chosen, _ = maximin_shortlist(worlds, 2)
    assert set(chosen) == {1, 3}


def test_observationally_equivalent_worlds_reverse_true_ranking() -> None:
    q = np.array([.2, .2])
    first = np.array([.25, .5])
    second = first[::-1]
    np.testing.assert_allclose(first * (q / first), second * (q / second))
    assert np.argmax(first) != np.argmax(second)


def test_acquisition_requires_both_endpoints_and_pays_cache_once() -> None:
    pairs = np.array([[1, 2], [1, 3], [1, 4]])
    scores = np.zeros(3)
    acquired, visible = acquire_shared_nodes(pairs, scores, 2, 'group_size', 11)
    assert len(acquired) == len(set(acquired)) == 2
    np.testing.assert_array_equal(visible, np.isin(pairs, acquired).all(1))
    assert visible.sum() == 1
    assert not acquire_shared_nodes(pairs, scores, 1, 'uncertainty', 11)[1].any()


def test_assay_rank_distinguishes_confounded_and_crossed_designs() -> None:
    confounded = assay_design([('a', 'x'), ('b', 'y')])
    crossed = assay_design([('a', 'x'), ('a', 'y'), ('b', 'x'), ('b', 'y')])
    assert confounded['connected_components'] == 2
    assert confounded['additive_design_rank'] == 2
    assert crossed['connected_components'] == 1
    assert crossed['additive_design_rank'] == 3
    assert crossed['crossed_rectangles'] == 1


def test_mutation_parser_does_not_turn_successful_designs_into_response_truth() -> None:
    xml = '<article><table-wrap id="A1"><caption><p>Single-nucleotide CoMs from literature.</p></caption><table><thead><tr><th>RNA-1</th><th>RNA-2</th><th>Mutation</th><th>Source</th></tr></thead><tbody><tr><td>MicA_NC_1</td><td>target</td><td>C7G&amp;G8C</td><td>18</td></tr></tbody></table></table-wrap></article>'
    result = mutation_inventory(xml)
    assert result['designs'] == result['parent_pairs'] == 1
    assert not result['measured_four_state_response_columns_in_design_tables']
    with pytest.raises(ValueError, match='not found'):
        mutation_inventory('<article/>')


def test_ap_matches_independent_library_including_ties() -> None:
    y, s = np.array([1, 0, 1, 0, 1]), np.array([.5, .5, .2, .1, .1])
    assert reference_average_precision(y, s) == pytest.approx(average_precision_score(y, s))


def test_npinter_zip_suffix_does_not_trust_member_paths(tmp_path: Path) -> None:
    from scripts.test_five_research_ideas import unpack_source
    archive = tmp_path / 'table.txt.gz'
    with zipfile.ZipFile(archive, 'w') as writer:
        writer.writestr('../../outside.txt', 'safe table content')
    result = unpack_source(archive)
    assert result == tmp_path / 'table.txt'
    assert result.read_text() == 'safe table content'
    assert not (tmp_path.parent / 'outside.txt').exists()


def test_source_preparation_deduplicates_witnesses_and_preserves_known_exclusions(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import test_five_research_ideas as study
    from src.utils.integrated_artifacts import digest
    monkeypatch.setattr(study, 'ROOT', tmp_path)
    raw = tmp_path / 'raw'
    raw.mkdir()
    fields = ['ncRI-1', 'A', 'ID_A', 'lncRNA', 'B', 'ID_B', 'miRNA', '',
              'reporter', '123456', 'Homo sapiens', 'HeLa', 'RNA-RNA', 'binding',
              'RNA-RNA', 'Literature Mining']
    other = fields.copy()
    other[0], other[5], other[15] = 'ncRI-2', 'ID_C', 'TargetScan'
    foreign = fields.copy()
    foreign[10] = 'Mus musculus'
    archive = raw / 'table.txt.gz'
    with zipfile.ZipFile(archive, 'w') as writer:
        writer.writestr('table.txt', '\n'.join('\t'.join(f) for f in [fields, fields, other, foreign]))
    archive.with_suffix('.gz.receipt.json').write_text(json.dumps({'sha256': digest(archive)}))
    cfg = {'paths': {'raw_dir': 'raw'}, 'sources': {'npinter_files': ['table.txt.gz']},
           'data': {'organism': 'Homo sapiens', 'allowed_types': ['lncRNA', 'miRNA'],
                    'quarantine': [], 'evidence_tiers': ['experimental_direct', 'literature_curated']}}
    run = tmp_path / 'run'
    run.mkdir()
    result = study.prepare_sources(cfg, run)
    assert result['inventory']['counts']['raw_rows'] == 4
    assert len(result['rows']) == len(result['forbidden']) == 2
    assert len(result['primary']) == 1
    assert result['primary'][0]['raw_rows'] == 2
    assert result['primary'][0]['eligible_publications'] == ['123456']
