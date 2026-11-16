"""Small exact checks for the additional project controls."""
from __future__ import annotations

import pytest

from scripts.check_deadline_controls import bounded_enumeration, lookahead_edit
from src.models.deadline_projects import MotifIndex, minimum_motif_edit, valid_edit


@pytest.mark.parametrize('original,positions', [('AAAA', [0, 1, 2, 3]), ('AACAA', [0, 1, 2, 3, 4]), ('AAAA', [])])
def test_bounded_generic_search_agrees_with_complete_dp_when_budget_is_exhaustive(original: str, positions: list[int]) -> None:
    motifs = MotifIndex(['AA', 'CC', 'AC'])
    expected = minimum_motif_edit(original, positions, 'AA', motifs)
    actual = bounded_enumeration(original, positions, 'AA', motifs, len(positions), 10.)
    assert actual['status'] == ('optimal' if expected['feasible'] else 'infeasible')
    assert actual['cost'] == expected['cost']


def test_two_step_control_checks_joint_output_instead_of_intermediate_string() -> None:
    motifs = MotifIndex(['AA', 'CU', 'UU', 'UC', 'CC'])
    actual = lookahead_edit('AAAA', [0, 1, 2, 3], 'AA', motifs, 2)
    assert actual['status'] == 'feasible'
    assert valid_edit('AAAA', actual['sequence'], [0, 1, 2, 3], 'AA', motifs)
