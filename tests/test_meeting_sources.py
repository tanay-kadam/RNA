from __future__ import annotations

import gzip
from pathlib import Path

from scripts.build_meeting_bundle import fasta_records
from src.graph.joint import read_bridges


def test_compressed_rnacentral_fasta_preserves_sequence_and_urs(tmp_path: Path) -> None:
    path = tmp_path / "rna.fasta.gz"
    with gzip.open(path, "wt") as handle:
        handle.write(">URS1_9606 Homo sapiens\nACG\nTUU\n>URS2_9606\nGG\n")
    assert list(fasta_records(path)) == [("URS1", "ACGTUU"), ("URS2", "GG")]


def test_npinter_bridges_filter_species_reject_conflicts_and_deduplicate(tmp_path: Path) -> None:
    def row(aid: str, aname: str, atype: str, bid: str, bname: str, btype: str, organism: str) -> str:
        return "\t".join(["ncRI-1", aname, aid, atype, bname, bid, btype, "", "", "1", organism, "", "binding", "binding", "RNA-Protein", "Literature"])
    rows = [row("r1", "rna", "lncRNA", "p1", "protein", "protein", "Homo sapiens"),
            row("p1", "protein", "protein", "r1", "rna", "lncRNA", "Homo sapiens"),
            row("r1", "rna", "lncRNA", "p1", "protein", "protein", "Mus musculus"),
            row("r1", "rna", "lncRNA", "p1", "conflicting", "protein", "Homo sapiens")]
    path = tmp_path / "lncRNA_interaction.txt"
    path.write_text("\n".join(rows) + "\n")
    pairs, report = read_bridges([path], {"r1": "rna1", "rna": "rna1"},
        {"p1": "protein1", "protein": "protein1", "conflicting": "protein2"}, {"Homo sapiens"}, {"lncRNA"})
    assert pairs == [("rna1", "protein1")]
    assert report["source_rna_protein_rows"] == 3
    assert report["mapped_rows"] == 2
    assert report["unresolved_or_conflicting_protein"] == 1
