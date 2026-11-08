from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from scripts.build_kg_explorer import collect_rna_evidence, make_graph_data, registry_names


def test_evidence_join_keeps_distinct_identifiers_and_combines_relations(tmp_path: Path) -> None:
    path = tmp_path / "edges.tsv"
    path.write_text("node_a\tnode_b\tedge_kind\trelation_id\tinteraction_class\nA\tB\trna_rna\tbinding__curated\tbinding\nB\tA\trna_rna\tregulatory__supported\tregulatory\nX\tA\trna_rna\tother\tother\n")
    result = collect_rna_evidence(path, {"A": 0, "B": 1})
    assert len(result) == 1 and len(result[(0, 1)]) == 2
    path.write_text("bad\tcolumns\n")
    with pytest.raises(ValueError):
        collect_rna_evidence(path, {"A": 0})


def test_graph_export_preserves_aliases_counts_and_actual_annotations() -> None:
    data = {"original_ids": np.array([0, 1, 2]), "types": np.array([0, 0, 1]),
            "rri": np.array([[0, 1]]), "rpi": np.array([[0, 2]]), "ppi": np.empty((0, 2), dtype=int)}
    rows = [{"node_id": "rna1", "name": "NAME", "node_kind": "rna", "node_type": "lncRNA"},
            {"node_id": "rna2", "name": "NAME", "node_kind": "rna", "node_type": "lncRNA"},
            {"node_id": "protein1", "name": "protein1", "node_kind": "protein", "node_type": "protein"}]
    graph = make_graph_data(data, rows, {(0, 1): ["binding__literature_curated"]}, {"protein1": "RBP"}, ["NAME"])
    assert graph["counts"]["nodes"] == 3 and graph["counts"]["edges"] == 2
    assert graph["nodes"][0]["id"] != graph["nodes"][1]["id"]
    assert graph["nodes"][2]["name"] == "RBP"
    assert graph["cases"] == [0]
    assert graph["annotations"][graph["edges"][0][3]] == ["binding__literature_curated"]


def test_registry_names_are_organism_matched_and_ambiguity_is_rejected(tmp_path: Path) -> None:
    p = tmp_path / "mirbase.tsv"
    p.write_text("URS1\tMIRBASE\tMI1\t9606\tpre_miRNA\thsa-mir-1\nURS2\tMIRBASE\tMI1\t10090\tpre_miRNA\tmmu-mir-1\nURS3\tMIRBASE\tMI2\t9606\tpre_miRNA\thsa-a\nURS4\tMIRBASE\tMI2\t9606\tpre_miRNA\thsa-b\n")
    assert registry_names(p, 9606) == {"MI1": "hsa-mir-1"}
