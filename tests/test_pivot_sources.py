from src.datasets.pivot_sources import annotated_rna_identity, article_media, parse_geo_metadata, parse_sprite_cluster, sample_characteristics
import pytest


def test_geo_repeated_characteristics_and_table_are_separate() -> None:
    records = parse_geo_metadata('^SERIES = GSE1\n!Series_sample_id = GSM1\n^SAMPLE = GSM1\n!Sample_characteristics_ch1 = treatment: ASO1\n!Sample_characteristics_ch1 = dose: 1 uM\n!Sample_characteristics_ch1 = dose: 2 uM\n!sample_table_begin\nname\tcount\na\t3\n!sample_table_end\n')
    assert len(records) == 2
    assert records[0]['metadata']['Series_sample_id'] == ['GSM1']
    assert sample_characteristics(records[1]) == {'treatment':['ASO1'], 'dose':['1 uM','2 uM']}
    assert 'a' not in records[1]['metadata']


def test_jats_media_deduplicates_and_keeps_official_path() -> None:
    text = '<article xmlns:xlink="http://www.w3.org/1999/xlink"><media xlink:href="data.xlsx"><?cloudpmc-path aa/123/hash/data.xlsx?><label>Data</label></media><media xlink:href="data.xlsx"><label>Data</label></media></article>'
    assert article_media(text) == [{'name':'data.xlsx','label':'Data','cdn_url':'https://cdn.ncbi.nlm.nih.gov/pmc/blobs/aa/123/hash/data.xlsx'}]


def test_cluster_members_stay_together_and_deduplicate() -> None:
    assert parse_sprite_cluster('barcode\tRNA1\tRNA2\tRNA1\n') == ('barcode',('RNA1','RNA2'))
    with pytest.raises(ValueError):
        parse_sprite_cluster('barcode')


def test_ambiguous_rna_annotations_are_excluded() -> None:
    assert annotated_rna_identity('RPM[U2.snRNA.repeat;+]_chr1:1-20',{'snRNA'}) == 'U2'
    assert annotated_rna_identity('RPM[A.lincRNA.exon;A.lincRNA.intron;-]_chr1:1-20',{'lincRNA'}) == 'A'
    assert annotated_rna_identity('RPM[A.protein_coding.exon;U2.snRNA.repeat;+]_chr1:1-20',{'snRNA'}) is None
    assert annotated_rna_identity('DPM[+]_chr1:1-20',{'snRNA'}) is None
