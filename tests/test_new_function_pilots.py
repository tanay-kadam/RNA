"""Validate custom source coordinates, hidden-label isolation and shared energies."""
import numpy as np
import pytest
import torch
import json
import zipfile

from src.models.new_function_pilots import FunctionalRegressor, choose_path_query, parse_valve_modules, widest_path


def test_author_json_archive_with_misleading_member_suffix(tmp_path) -> None:
    from scripts.run_new_function_pilots import zipped_frame
    path = tmp_path / 'author.zip'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('/author/data/table.json.zip', json.dumps({'sequence': {'0': 'ACGU'}, 'outcome': {'0': 1.2}}))
    frame = zipped_frame(path)
    assert frame.loc['0', 'sequence'] == 'ACGU' and frame.loc['0', 'outcome'] == pytest.approx(1.2)


def test_valve_module_inclusive_coordinates_and_aliases() -> None:
    gff = 'v\tcustom\tgene\t1\t3\t.\t+\t.\tName=C18\nv\tcustom\tinsulator\t4\t5\t.\t+\t.\tName=I15\nv\tcustom\tterminator\t6\t8\t.\t+\t.\tName=T10'
    assert parse_valve_modules('>v\nACGTACGT\n', gff) == {'S18': 'ACG', 'M15': 'TA', 'T10': 'CGT'}
    with pytest.raises(ValueError):
        parse_valve_modules('>v\nAAA', gff)
    empty = 'v\tcustom\tgene\t3\t2\t.\t+\t.\tName=S00\nv\tcustom\tinsulator\t3\t2\t.\t+\t.\tName=M00'
    assert parse_valve_modules('>v\nACGT\n', empty) == {'S00': '', 'M00': ''}


def test_widest_path_observed_induced_subgraph_and_no_path() -> None:
    graph = [[1, 2], [0, 3], [0, 3], [1, 2], []]
    route, bottleneck = widest_path(graph, np.array([1., 0.2, 0.8, 1., 1.]), 0, 3)
    assert route == [0, 2, 3] and bottleneck == pytest.approx(0.8)
    route, bottleneck = widest_path(graph, np.array([1., 0.2, -np.inf, 1., 1.]), 0, 3)
    assert route == [0, 1, 3] and bottleneck == pytest.approx(0.2)
    assert widest_path(graph, np.ones(5), 0, 4)[0] == []


def test_shared_energy_no_coupling_preserves_physical_ratio() -> None:
    model = FunctionalRegressor([6], 8, 'switch_shared_only')
    states = torch.tensor([[2., 1., 0.5, -1.], [3., 2., 1., 0.]])
    batch = {'features': torch.randn(2, 6), 'states': states, 'bonus': torch.tensor([2., 3.]), 'reference': torch.ones(2)}
    output = model(batch)
    expected = torch.logaddexp(states[:, 0], batch['bonus'] + states[:, 2]) - torch.logaddexp(states[:, 1], batch['bonus'] + states[:, 3]) - (states[:, 0] - states[:, 1])
    torch.testing.assert_close(output[:, 1] - output[:, 0], expected)
    output.square().mean().backward()
    assert model.net[0].weight.grad is not None


@pytest.mark.parametrize('mode', ['random', 'uncertainty', 'optimistic', 'thompson', 'frontier'])
def test_path_acquisition_uses_only_purchased_labels(mode: str) -> None:
    features = np.array([[1., 0.], [1., 1.], [1., -1.], [1., 0.5]])
    chosen = choose_path_query(features, np.eye(2), np.zeros(2), {0: 1., 3: 1.},
                               [[1, 2], [0, 3], [0, 3], [1, 2]], 0, 3, mode, np.random.default_rng(11), 2.)
    assert chosen in {1, 2}
