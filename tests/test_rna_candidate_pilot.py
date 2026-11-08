"""Candidate hypotheses must exclude known associations and preserve provenance."""
import numpy as np

from scripts.export_rna_candidate_pilot import eligible_pair, pair_key, rank_candidates


def test_known_edges_and_same_name_aliases_are_excluded() -> None:
    original = np.array([10, 20, 30, 40])
    names = ["RNA1", "RNA2", " rna1 ", "RNA4"]
    observed = {pair_key(0, 1)}
    broader = {pair_key(20, 40)}
    assert eligible_pair(0, 0, original, names, observed, broader) == "self_pair"
    assert eligible_pair(0, 2, original, names, observed, broader) == "same_display_name"
    assert eligible_pair(1, 0, original, names, observed, broader) == "observed_graph_edge"
    assert eligible_pair(3, 1, original, names, observed, broader) == "broader_npinter_edge"
    assert eligible_pair(0, 3, original, names, observed, broader) == "eligible"


def test_shortlist_deduplicates_pairs_and_limits_hub_dominance() -> None:
    rows = [{"id_a": a, "id_b": b, "within_partition_percentile": p,
             "score_mean": .9, "partition": partition}
            for a, b, p, partition in [("A", "B", 1., 1), ("B", "A", .99, 2),
                                        ("A", "C", .98, 1), ("C", "D", .97, 1)]]
    ranked, shortlist = rank_candidates(rows, 2, 1)
    assert len(ranked) == 3
    assert [(r["id_a"], r["id_b"]) for r in shortlist] == [("A", "B"), ("C", "D")]
    assert [r["shortlist_rank"] for r in shortlist] == [1, 2]
