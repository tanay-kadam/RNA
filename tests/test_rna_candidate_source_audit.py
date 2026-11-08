"""Raw-source novelty checks must catch accession versions without corrupting names."""
from scripts.audit_rna_candidate_sources import alias_index, endpoint_matches, identifier_keys


def test_identifier_versions_do_not_strip_clone_name_suffixes() -> None:
    prefixes = ["NONHSAG", "NONHSAT", "ENSG", "ENST"]
    assert identifier_keys("NONHSAG016771.2", prefixes) == {"nonhsag016771", "nonhsag016771.2"}
    assert identifier_keys("CTD-2651B20.6", prefixes) == {"ctd-2651b20.6"}
    assert identifier_keys("-", prefixes) == set()


def test_raw_unversioned_identifier_matches_versioned_candidate() -> None:
    nodes = [{"node_id": "NONHSAG016771.2", "name": "CTD-2651B20.6"},
             {"node_id": "MI0000113", "name": "hsa-miR-106a-3p"}]
    prefixes = ["NONHSAG"]
    aliases = alias_index(nodes, {"MI0000113": "hsa-mir-106a"}, prefixes)
    assert endpoint_matches("NONHSAG016771", "CTD-2651B20.6", aliases, prefixes) == {0}
    assert endpoint_matches("MI0000113", "hsa-miR-106a-3p", aliases, prefixes) == {1}
    assert endpoint_matches("", "hsa-mir-106a", aliases, prefixes) == {1}


def test_alias_ambiguity_is_retained_for_conservative_screening() -> None:
    nodes = [{"node_id": "NONHSAG1.1", "name": "A"}, {"node_id": "NONHSAG1.2", "name": "B"}]
    aliases = alias_index(nodes, {}, ["NONHSAG"])
    assert endpoint_matches("NONHSAG1", "", aliases, ["NONHSAG"]) == {0, 1}
