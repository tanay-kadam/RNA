"""Independent small oracles for graph repair, score bounds and folding parsers."""
from __future__ import annotations

import math
import numpy as np
import pytest

from src.models.ijcai_pilots import (bounded_windows, fast_bounded_windows, filtered_windows, chemical_tokens, conformal_quantile,
    enumerate_folds, exhaustive_windows, feasible_pairs, fold_max_marginals, fold_weights,
    graph_design, parse_bpseq, parse_modifications, repair_ridge, ridge_solution, rna_windows,
    score_windows, structure_records, window_bound, zero_failure_panels)
from scripts.run_ijcai_pilots import fasta_records


def test_bpseq_reciprocity_and_grammar_exclusions() -> None:
    sequence, pairs = parse_bpseq("1 G 6\n2 A 0\n3 A 0\n4 A 0\n5 A 0\n6 C 1\n")
    assert sequence == "GAAAAC" and pairs == ((0, 5),)
    assert feasible_pairs(sequence, pairs, 3)
    with pytest.raises(ValueError, match="nonreciprocal"):
        parse_bpseq("1 G 2\n2 C 0")
    assert not feasible_pairs("GAGACC", ((0, 4), (2, 5)), 0)


def test_fasta_reader_keeps_ids_multiline_and_rejects_headerless_input(tmp_path) -> None:
    path = tmp_path / "example.fa"
    path.write_text(">first sequence\nACG\nTT\n>second\nUUUU\n")
    assert fasta_records(path) == [("first sequence", "ACGUU"), ("second", "UUUU")]
    path.write_text("ACGU\n")
    with pytest.raises(ValueError, match="header"):
        fasta_records(path)


def test_fold_inside_outside_matches_enumeration() -> None:
    for sequence in ["GCGAAACGC", "AUGCAUAGCU", "AAAAAA"]:
        weights = fold_weights(sequence, 2)
        folds = enumerate_folds(sequence, 2)
        scores = np.array([sum(weights[i, j] for i, j in fold) for fold in folds])
        best, marginal, _ = fold_max_marginals(weights, 2)
        assert best == scores.max()
        for i in range(len(sequence)):
            for j in range(i + 1, len(sequence)):
                expected = max((score for score, fold in zip(scores, folds) if (i, j) in fold), default=-math.inf)
                assert marginal[i, j] == expected


def test_conformal_finite_sample_infinite_quantile() -> None:
    assert math.isinf(conformal_quantile(np.arange(3), .1))
    assert conformal_quantile(np.arange(9), .1) == 8
    assert zero_failure_panels(.1, .05) == 29


def test_repair_exactly_matches_rebuilt_objective() -> None:
    rng = np.random.default_rng(7)
    old = rng.normal(size=(50, 9)); labels = rng.normal(size=50)
    new = old.copy(); new[3:8] = rng.normal(size=(5, 9))
    _, gram, rhs = ridge_solution(old, labels, .5)
    repaired = repair_ridge(gram, rhs, old[3:8], labels[3:8], new[3:8], labels[3:8])
    rebuilt, _, _ = ridge_solution(new, labels, .5)
    np.testing.assert_allclose(repaired, rebuilt, atol=1e-10)


def test_identity_merge_changes_neighbors_and_collapses_examples() -> None:
    edges = np.array([[0, 1], [2, 3]])
    candidates = np.array([[0, 1], [2, 1], [2, 3]])
    features = np.eye(4)
    original, _ = graph_design(edges, candidates, features, np.arange(4))
    merged, inverse = graph_design(edges, candidates, features, np.array([0, 1, 0, 3]))
    assert len(merged) == 2 and inverse[0] == inverse[1]
    assert not np.array_equal(original[0], merged[0])


def test_score_bound_and_search_match_exhaustive_adversarial_cases() -> None:
    rng = np.random.default_rng(23)
    for left, right in [("AAAAAAA", "UUUUUUU"), ("GCGCAUAG", "UGCGCAUC"), ("UACGACGU", "CGUACGCA")]:
        a, b = rna_windows(left, 3), rna_windows(right, 3)
        table = rng.normal(size=(4, 4))
        w1 = rng.normal(size=(24, 5)); w2 = rng.normal(size=5)
        truth = exhaustive_windows(a, b, table, w1, w2, .5)
        assert window_bound(a, b, table, .5) >= truth
        result, evaluated, _ = bounded_windows(a, b, table, w1, w2, .5, 4)
        assert result == pytest.approx(truth, abs=1e-12)
        assert evaluated <= len(a) * len(b)
        optimized, _, _ = fast_bounded_windows(a, b, table, w1, w2, .5, 4, 4)
        assert optimized == pytest.approx(truth, abs=1e-12)
        filtered, _, _ = filtered_windows(a, b, table, w1, w2, .5)
        assert filtered == pytest.approx(truth, abs=1e-12)
    with pytest.raises(ValueError):
        rna_windows("ACGN", 3)


def test_chemical_annotations_preserve_positional_and_terminal_tokens() -> None:
    mods = parse_modifications("1*2'-Fluorouridine || 3*2'-O-Methyladenosine || L10", 4)
    assert mods == ((0, "2'-Fluorouridine"), (2, "2'-O-Methyladenosine"), (-1, "terminal:L10"))
    assert chemical_tokens("UCAA", mods, "anti", False) != chemical_tokens("UCAA", mods, "anti", True)
    with pytest.raises(ValueError, match="position"):
        parse_modifications("5*fluoro", 4)


def test_bad_archive_record_is_logged_without_discarding_valid_records(tmp_path) -> None:
    import io
    import tarfile
    path = tmp_path / "structures.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name, text in [("bad.bpseq", "1 X 0\n"), ("good.bpseq", "1 A 0\n")]:
            payload = text.encode(); member = tarfile.TarInfo(name); member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
    errors = []
    assert list(structure_records(path, errors)) == [("good.bpseq", "A", ())]
    assert len(errors) == 1 and errors[0]["member"] == "bad.bpseq"
