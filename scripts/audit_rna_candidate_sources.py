"""Screen discovery candidates against raw source identifiers and conservative aliases."""
from __future__ import annotations

import argparse
from collections import defaultdict, Counter
import csv
import json
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_kg_explorer import registry_names
from scripts.export_rna_candidate_pilot import pair_key, rank_candidates
from src.datasets.evidence import publication_ids
from src.datasets.npinter import iter_npinter_rows
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def identifier_keys(value: str, prefixes: list[str]) -> set[str]:
    """Expand accession versions only; punctuation in biological names stays intact."""
    key = value.strip().casefold()
    if not key or key in {"-", "na", "n/a", "none", "null"}:
        return set()
    keys = {key}
    for prefix in prefixes:
        if re.fullmatch(re.escape(prefix.casefold()) + r"[0-9]+(?:\.[0-9]+)?", key):
            keys.add(re.sub(r"\.[0-9]+$", "", key))
    return keys


def alias_index(nodes: list[dict[str, str]], names: dict[str, str], prefixes: list[str]) -> dict[str, set[int]]:
    """Preserve every possible match; discovery exclusion does not merge graph nodes."""
    aliases: dict[str, set[int]] = defaultdict(set)
    for index, row in enumerate(nodes):
        for value in [row["node_id"], row["name"], names.get(row["node_id"], "")]:
            for key in identifier_keys(value, prefixes):
                aliases[key].add(index)
    return dict(aliases)


def endpoint_matches(identifier: str, name: str, aliases: dict[str, set[int]], prefixes: list[str]) -> set[int]:
    """Conservatively screen all supported accession/name matches for prior evidence."""
    matches: set[int] = set()
    for value in [identifier, name]:
        for key in identifier_keys(value, prefixes):
            matches.update(aliases.get(key, set()))
    return matches


def audit(cfg: dict[str, Any], config_path: Path) -> dict[str, Any]:
    """Create a separate correction report without changing frozen training artifacts."""
    out = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        raise RuntimeError("completed source audit retained; use a new run name")
    pilot = ROOT / cfg["pilot_run"]
    records = json.loads((pilot / "candidate_records.json").read_text())
    with (ROOT / cfg["node_table"]).open() as handle:
        all_nodes = list(csv.DictReader(handle, delimiter="\t"))
    with np.load(ROOT / cfg["covered_inputs"]) as f:
        nodes = [all_nodes[int(i)] for i in f["original_ids"]]
    names = registry_names(ROOT / cfg["rna_registry"], cfg["taxonomy_id"])
    prefixes = cfg["versioned_id_prefixes"]
    aliases = alias_index(nodes, names, prefixes)
    wanted = {pair_key(row["node_a"], row["node_b"]) for row in records}
    witnesses: dict[tuple[int, int], dict[str, dict[str, Any]]] = defaultdict(dict)
    counts = Counter(); inputs = {}
    source_cfg = yaml.safe_load((ROOT / cfg["source_config"]).read_text())
    for filename in source_cfg["graph"]["npinter_files"]:
        path = ROOT / source_cfg["paths"]["npinter_dir"] / filename
        inputs[str(path.relative_to(ROOT))] = digest(path)
        for edge in iter_npinter_rows(path):
            counts["source_rows_scanned"] += 1
            if edge.organism != source_cfg["graph"]["organism"] or edge.pair_category.casefold() != "rna-rna":
                continue
            a = endpoint_matches(edge.mol_a_id, edge.mol_a_name, aliases, prefixes)
            b = endpoint_matches(edge.mol_b_id, edge.mol_b_name, aliases, prefixes)
            for left in a:
                for right in b:
                    key = pair_key(left, right)
                    if key not in wanted:
                        continue
                    w = witnesses[key]
                    if edge.interaction_id not in w and len(w) < cfg["max_witnesses_per_pair"]:
                        w[edge.interaction_id] = {"interaction_id": edge.interaction_id,
                            "raw_id_a": edge.mol_a_id, "raw_name_a": edge.mol_a_name,
                            "raw_id_b": edge.mol_b_id, "raw_name_b": edge.mol_b_name,
                            "pmids": list(publication_ids(edge.pubmed)), "method": edge.methods,
                            "context": edge.tissue_or_cell, "source_file": str(path.relative_to(ROOT)),
                            "mapping_scope": "conservative accession-version/name match; no node merge"}
        LOG.info("Scanned %s; matched %d candidate pairs", filename, len(witnesses))
    by_pair = {}
    retained_records = []
    for row in records:
        key = pair_key(row["node_a"], row["node_b"])
        known = list(witnesses.get(key, {}).values())
        quarantine = [cfg["quarantined_nodes"][i] for i in [row["id_a"], row["id_b"]] if i in cfg["quarantined_nodes"]]
        status = "prior_raw_source_evidence" if known else "identifier_sequence_quarantine" if quarantine else "not_matched_in_checked_raw_sources"
        by_pair.setdefault(key, {"id_a": row["id_a"], "id_b": row["id_b"], "name_a": row["name_a"],
                                "name_b": row["name_b"], "status": status, "witnesses": known, "quarantine_reasons": quarantine})
        if status == "not_matched_in_checked_raw_sources":
            retained_records.append(row)
    remaining, shortlist = rank_candidates(retained_records, cfg["shortlist_size"], cfg["max_shortlist_pairs_per_rna"])
    write_json(out / "pair_classifications.json", list(by_pair.values()))
    write_json(out / "remaining_ranked_candidates.json", remaining)
    write_json(out / "remaining_shortlist.json", shortlist)
    with (out / "pair_classifications.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = ["id_a", "name_a", "id_b", "name_b", "status", "pmids"]
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader()
        for row in by_pair.values():
            writer.writerow({**{k: row[k] for k in fields if k != "pmids"},
                             "pmids": ";".join(sorted({p for w in row["witnesses"] for p in w["pmids"]}))})
    original = json.loads((pilot / "shortlist.json").read_text())
    revised = [{**row, "source_audit": by_pair[pair_key(row["node_a"], row["node_b"]) ]} for row in original]
    write_json(out / "original_shortlist_reviewed.json", revised)
    statuses = Counter(row["status"] for row in by_pair.values())
    result = {"status": "completed", "unique_pilot_pairs": len(by_pair), "pair_status_counts": dict(statuses),
              "source_rows_scanned": counts["source_rows_scanned"], "remaining_shortlist_size": len(shortlist),
              "interpretation": "Source screening only; unmatched pairs are not established novel interactions.",
              "old_metrics_recomputed": False, "frozen_graph_or_training_changed": False}
    write_json(out / "summary.json", result)
    for p in [ROOT / cfg["covered_inputs"], ROOT / cfg["node_table"], ROOT / cfg["rna_registry"],
              ROOT / cfg["source_config"], pilot / "candidate_records.json", config_path, Path(__file__)]:
        inputs[str(p.relative_to(ROOT))] = digest(p)
    write_json(out / "manifest.json", {"files_sha256": inputs})
    (out / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    (out / "links_report.txt").write_text("Conservative raw-source screen; potential known/ambiguous candidates excluded from follow-up shortlist.\nOriginal training inputs, metrics and pilot export preserved.\n")
    return result


def main() -> None:
    """Audit the configured candidate pool against original source records."""
    parser = argparse.ArgumentParser(); parser.add_argument("--config", required=True); args = parser.parse_args()
    path = ROOT / args.config; cfg = yaml.safe_load(path.read_text()); set_seed(cfg["seed"])
    folder = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]; folder.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=folder / "audit.log")
    print(json.dumps(audit(cfg, path)))


if __name__ == "__main__":
    main()
