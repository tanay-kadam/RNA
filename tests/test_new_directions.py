"""Guard assay parsing, graph invariants and scanning probability flow."""
import numpy as np
import pytest
import torch

from src.models.new_directions import (TranslationPredictor, aug_events, connected_components,
    layout_signature, measured_adjacency, normalized_sequence, parse_rdat, structure_pairs,
    translation_tensors)


def test_sequence_validation_and_real_stop_frame() -> None:
    assert normalized_sequence('augc') == 'ATGC'
    with pytest.raises(ValueError):
        normalized_sequence('AN')
    assert aug_events('ATGAAATAA')[0] == (0, 9, 0)
    assert aug_events('ATGATAA')[0][1] == 10
    assert layout_signature('CCCCCC') == 'none'


def test_measured_graph_excludes_missing_intermediates() -> None:
    graph = measured_adjacency(['AAAA', 'AAAT', 'AATT', 'GGGG'])
    assert [sorted(neighbors) for neighbors in graph] == [[1], [0, 2], [1], []]
    assert connected_components(graph) == [[0, 1, 2], [3]]
    with pytest.raises(ValueError):
        measured_adjacency(['AAAA', 'AAAA'])


def test_rdat_multiple_constructs_annotations_and_offsets() -> None:
    text = '''RDAT_VERSION 0.34
NAME first
SEQUENCE GCAAGC
STRUCTURE ((..))
OFFSET -3
SEQPOS -2 -1 0 1 2 3
ANNOTATION sequenceSource:PDB:1ABC
ANNOTATION_DATA:1 mutation:WT
ANNOTATION_DATA:2 mutation:G-2C
ANNOTATION_DATA:2 warning:badQuality
REACTIVITY:1 0 0 1 1 0 0
REACTIVITY:2 1 0 1 1 0 1
NAME second
SEQUENCE AU
STRUCTURE ..
REACTIVITY:1 0.1 0.2
'''
    assays = parse_rdat(text)
    assert len(assays) == 2
    assert assays[0].offset == -3 and assays[0].positions[0] == -2
    assert 'badQuality' in assays[0].annotations[2]
    np.testing.assert_array_equal(assays[0].profiles[1], [0, 0, 1, 1, 0, 0])
    assert structure_pairs(assays[0].structure) == {(0, 5), (1, 4)}
    assert structure_pairs('([)]') == {(0, 2), (1, 3)}
    with pytest.raises(ValueError):
        structure_pairs('(..')


@pytest.mark.parametrize('mode', ['features', 'cnn', 'framepool', 'scan', 'no_reinit'])
def test_translation_gradients_and_probability_bounds(mode: str) -> None:
    arrays = translation_tensors(['CCCCCC', 'ATGAAATAACCCATGCCC', 'ATGCCC'], 30, 8)
    batch = {key: torch.from_numpy(value) for key, value in arrays.items()}
    model = TranslationPredictor(arrays['features'].shape[1], 8, mode)
    mass = model.scanning_mass(batch)
    assert mass[0].item() == pytest.approx(1)
    assert torch.all((mass >= 0) & (mass <= 1.000001))
    if mode == 'no_reinit':
        model.mode = 'scan'
        assert torch.all(model.scanning_mass(batch) >= mass - 1e-6)
        model.mode = mode
    output = model(batch)
    assert output.shape == (3,) and torch.isfinite(output).all()
    output.square().mean().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())
    assert arrays['mask'].sum(axis=1).tolist() == [6, 18, 6]


def test_event_graph_has_only_forward_destinations() -> None:
    arrays = translation_tensors(['ATGATGTAACCCATG'], 30, 8)
    valid = np.flatnonzero(arrays['present'][0])
    assert all(arrays['destination'][0, i] > i for i in valid)
    with pytest.raises(ValueError):
        translation_tensors(['ATGATG'], 30, 1)
