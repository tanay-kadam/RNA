"""Check lazy selectors, purchased-label certificates and posterior-free baselines."""
import numpy as np
import pytest
import pyarrow as pa
import pyarrow.parquet as pq

from scripts.check_path_controls import endpoint_pairs, load_activity_table

from src.models.path_controls import (choose_control_query, observed_safe_path, optimistic_shortest_path,
    safe_boundary, topology_distances, viability_probabilities)


def test_paths_distinguish_unknown_and_observed_safe_nodes() -> None:
    neighbors = [[1, 2], [0, 3], [0, 3], [1, 2], []]
    assert optimistic_shortest_path(neighbors, {0: 1., 3: 1.}, 0, 3) == [0, 1, 3]
    assert observed_safe_path(neighbors, {0: 1., 3: 1.}, 0, 3) == []
    assert optimistic_shortest_path(neighbors, {0: 1., 1: -1., 3: 1.}, 0, 3) == [0, 2, 3]
    assert observed_safe_path(neighbors, {0: 1., 1: 0., 3: 1.}, 0, 3) == [0, 1, 3]
    assert optimistic_shortest_path(neighbors, {0: -1., 3: 1.}, 0, 3) == []
    assert optimistic_shortest_path(neighbors, {}, 0, 4) == []
    assert np.isinf(topology_distances(neighbors, 0)[4])


def test_weighted_route_prefers_more_likely_viable_path() -> None:
    graph = [[1, 2], [0, 4], [0, 3], [2, 4], [1, 3]]
    costs = np.array([0., 10., 0.1, 0.1, 0.])
    assert optimistic_shortest_path(graph, {0: 1., 4: 1.}, 0, 4, costs) == [0, 2, 3, 4]


@pytest.mark.parametrize('mode,expected', [('lazy_forward', 1), ('lazy_backward', 5), ('lazy_alternate', 1), ('lazy_bisection', 3)])
def test_lazy_selectors_on_one_path(mode: str, expected: int) -> None:
    graph = [[1], [0, 2], [1, 3], [2, 4], [3, 5], [4, 6], [5]]
    assert choose_control_query(graph, {0: 1., 6: 1.}, 0, 6, mode) == expected
    if mode == 'lazy_alternate':
        assert choose_control_query(graph, {0: 1., 1: 1., 6: 1.}, 0, 6, mode) == 5


@pytest.mark.parametrize('mode', ['bidirectional_bfs', 'bidirectional_goal', 'lazy_forward', 'lazy_backward', 'lazy_alternate', 'lazy_bisection'])
def test_model_free_selectors_ignore_posterior_inputs(mode: str) -> None:
    graph = [[1, 2], [0, 3], [0, 3], [1, 2]]
    distances = (topology_distances(graph, 0), topology_distances(graph, 3))
    first = choose_control_query(graph, {0: 1., 3: 1.}, 0, 3, mode, np.array([1., .01, .99, 1.]), distances)
    second = choose_control_query(graph, {0: 1., 3: 1.}, 0, 3, mode, np.array([1., .99, .01, 1.]), distances)
    assert first == second and first in {1, 2}


def test_failfast_uses_lowest_viability_and_does_not_requery() -> None:
    graph = [[1], [0, 2], [1, 3], [2, 4], [3]]
    p = np.array([1., .8, .1, .9, 1.])
    assert choose_control_query(graph, {0: 1., 4: 1.}, 0, 4, 'lazy_failfast', p) == 2
    assert choose_control_query(graph, {0: 1., 2: 1., 4: 1.}, 0, 4, 'lazy_failfast', p) == 1
    assert safe_boundary(graph, {0: 1., 1: -1., 4: 1.}, 0) == {}


def test_predictive_viability_overrides_purchased_labels() -> None:
    x = np.eye(3)
    probabilities = viability_probabilities(x, np.eye(3), np.zeros(3), 1., {0: -1., 2: 0.})
    np.testing.assert_allclose(probabilities, [0., .5, 1.])


def test_activity_parquet_handles_duplicate_unused_columns(tmp_path) -> None:
    table = pa.Table.from_arrays([pa.array(['ACGU', 'AAAA']), pa.array(['0.5', 'missing']), pa.array(['', '']), pa.array(['', ''])],
                                 names=['sequence', 'dms_score', '', ''])
    path = tmp_path / 'assay.parquet'
    pq.write_table(table, path)
    frame = load_activity_table(path)
    assert frame.iloc[0]['activity'] == pytest.approx(.5) and np.isnan(frame.iloc[1]['activity'])
    pq.write_table(pa.table({'sequence': ['ACGU'], 'other': [1]}), path)
    with pytest.raises(ValueError):
        load_activity_table(path)


def test_endpoint_selection_uses_only_sequence_and_topology() -> None:
    cfg = {'endpoints': {'minimum_component': 2, 'minimum_distance': 2, 'pairs_per_assay': 1}}
    sequences = ['AAAA', 'AAAT', 'AATT']
    graph = [[1], [0, 2], [1]]
    pairs = endpoint_pairs(sequences, graph, cfg)
    assert len(pairs) == 1 and pairs[0][2] == 2
