"""Source witnesses and publication splits must survive database duplication."""
from pathlib import Path

import pytest

from src.datasets.evidence import EvidenceRecord, assertion_witnesses, iter_rnadisease, publication_ids, publication_split


def test_experimental_parser_filters_species_and_types(tmp_path: Path) -> None:
    path = tmp_path / "experimental.tsv"
    path.write_text("RDID\tRNA Symbol\tRNA Type\tDisease Name\tDO ID\tSpecies\tPMID\n"
        "1\tMALAT1\tlncRNA\tlung cancer\t1324\tHomo sapiens\t123456;234567\n"
        "2\tX\tmRNA\tlung cancer\t1324\tHomo sapiens\t123456\n"
        "3\tY\tlncRNA\tlung cancer\t1324\tMus musculus\t123456\n")
    rows = list(iter_rnadisease(path, "Homo sapiens", ["lncRNA"]))
    assert len(rows) == 1
    assert rows[0].object == "DOID:1324"
    assert rows[0].publications == ("123456", "234567")
    assert rows[0].source_row.startswith("experimental.tsv:2:")


def test_unknown_schema_is_not_silently_empty(tmp_path: Path) -> None:
    path = tmp_path / "bad.tsv"
    path.write_text("error\tmessage\n1\tdenied\n")
    with pytest.raises(ValueError, match="schema"):
        list(iter_rnadisease(path, "Homo sapiens", ["ncRNA"]))


def test_publication_parsing_and_duplicate_ingestion() -> None:
    assert publication_ids("PMID:123456;234567|NA doi:10.1234/a") == ("123456", "234567")
    rows = [EvidenceRecord("a", "b", "rna_rna", "db", "1", ("123456",)),
            EvidenceRecord("b", "a", "rna_rna", "other", "2", ("123456", "234567"))]
    assert assertion_witnesses(rows) == assertion_witnesses(rows * 3)
    assert assertion_witnesses(rows)[("a", "b", "rna_rna")] == ("123456", "234567")


def test_all_answer_publications_stay_in_one_partition() -> None:
    assertions = {(str(i), "d"): (str(10000 + i),) for i in range(100)}
    assertions[("a", "d")] = ("10001", "10002")
    assertions[("b", "d")] = ("10002", "10003")
    split, report = publication_split(assertions, [.8, .1, .1], 23)
    assert split["10001"] == split["10002"] == split["10003"]
    assert split == publication_split(assertions, [.8, .1, .1], 23)[0]
    assert set(split.values()) == {"train", "validation", "test"}
    assert report["largest_component_assertions"] == 5


def test_official_misspelled_species_header(tmp_path: Path) -> None:
    path=tmp_path/'official.tsv'
    path.write_text('RDID\tspecise\tRNA Symbol\tRNA Type\tDisease Name\tDO ID\tPMID\n'
                    'RD-1\tHomo sapiens\tMALAT1\tlncRNA\tlung cancer\tDOID:1324\t123456\n')
    assert len(list(iter_rnadisease(path,'Homo sapiens',['lncRNA'])))==1
