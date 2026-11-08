from __future__ import annotations

import gzip
from pathlib import Path

import pytest

from src.preprocessing.reference_sequences import compressed_fasta, reference_keys, resolve_reference_sequences


def test_reference_headers() -> None:
    assert reference_keys("ENST1.2|ENSG1.3|-|-|Gene-201|GENE|20|lncRNA|") == ("ENSG1", ["ENSG1", "ENST1", "GENE"])
    assert reference_keys("ENST2.1 ncrna gene:ENSG2.4 gene_symbol:ABC description:test") == ("ENSG2", ["ENSG2", "ENST2", "ABC"])
    with pytest.raises(ValueError):
        reference_keys("ENST2.1 malformed")


def test_reference_resolution_longest_transcript_ambiguity_and_circular_exclusion(tmp_path: Path) -> None:
    p = tmp_path / "ref.fa.gz"
    with gzip.open(p, "wt") as handle:
        handle.write(">ENST1.1 ncrna gene:ENSG1.1 gene_symbol:GENE\nAC\n"
                     ">ENST2.1 ncrna gene:ENSG1.1 gene_symbol:GENE\nACGU\n"
                     ">ENST3.1 ncrna gene:ENSG2.1 gene_symbol:AMBIG\nCC\n"
                     ">ENST4.1 ncrna gene:ENSG3.1 gene_symbol:AMBIG\nGG\n")
    nodes = [{"node_id": "ENSG1.2", "name": "GENE", "node_type": "lncRNA"},
             {"node_id": "other", "name": "AMBIG", "node_type": "lncRNA"},
             {"node_id": "circ", "name": "GENE", "node_type": "circRNA"}]
    result = resolve_reference_sequences(nodes, [p])
    assert set(result) == {"0"}
    assert result["0"]["sequence"] == "ACGU"
    assert len(list(compressed_fasta(p))) == 4
