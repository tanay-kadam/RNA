"""Turn frozen unlabeled predictions into explicitly provisional RNA hypotheses."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_kg_explorer import registry_names
from scripts.run_protein_context_transfer import check_plan
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def pair_key(a: int, b: int) -> tuple[int, int]:
    """Use an unordered key for undirected associations."""
    return (a, b) if a < b else (b, a)


def eligible_pair(a: int, b: int, original: np.ndarray, names: list[str],
                  observed: set[tuple[int, int]], broader: set[tuple[int, int]]) -> str:
    """Return an exclusion reason without treating a missing edge as a true negative."""
    if a == b:
        return "self_pair"
    if names[a].strip().casefold() == names[b].strip().casefold():
        return "same_display_name"
    if pair_key(a, b) in observed:
        return "observed_graph_edge"
    if pair_key(int(original[a]), int(original[b])) in broader:
        return "broader_npinter_edge"
    return "eligible"


def rank_candidates(rows: list[dict[str, Any]], size: int, per_rna: int) -> tuple[list[dict], list[dict]]:
    """Keep a complete ranking and an explicitly diversity-limited reading list."""
    ranked = sorted(rows, key=lambda r: (-r["within_partition_percentile"], -r["score_mean"], r["id_a"], r["id_b"], r["partition"]))
    unique, seen = [], set()
    for row in ranked:
        key = tuple(sorted([row["id_a"], row["id_b"]]))
        if key not in seen:
            unique.append({**row, "rank": len(unique) + 1})
            seen.add(key)
    counts = Counter()
    shortlist = []
    for row in unique:
        if counts[row["id_a"]] < per_rna and counts[row["id_b"]] < per_rna:
            shortlist.append({**row, "shortlist_rank": len(shortlist) + 1})
            counts[row["id_a"]] += 1
            counts[row["id_b"]] += 1
        if len(shortlist) >= size:
            break
    return unique, shortlist


def export(cfg: dict[str, Any], config_path: Path) -> dict[str, Any]:
    """Reuse saved scores, audit identities and expose context without refitting."""
    out = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        raise RuntimeError("preserving completed export; use a new run name")
    source = ROOT / cfg["source_run"]
    check_plan(json.loads((source / "plan.json").read_text()))
    selection = json.loads((source / "selection.json").read_text())
    if selection["status"] != "locked":
        raise ValueError("frozen checkpoint selections required")
    data = dict(np.load(ROOT / cfg["covered_inputs"]))
    with (ROOT / cfg["node_table"]).open() as handle:
        all_nodes = list(csv.DictReader(handle, delimiter="\t"))
    nodes = [all_nodes[int(i)] for i in data["original_ids"]]
    registry = registry_names(ROOT / cfg["rna_registry"], cfg["taxonomy_id"])
    names = [registry.get(row["node_id"], row["name"]) for row in nodes]
    with gzip.open(ROOT / cfg["protein_info"], "rt") as handle:
        proteins = {r.get("#string_protein_id", r.get("protein_external_id", "")): r["preferred_name"] for r in csv.DictReader(handle, delimiter="\t")}
    for i, row in enumerate(nodes):
        if row["node_kind"] == "protein":
            names[i] = proteins.get(row["node_id"], row["name"])
    observed = {pair_key(int(a), int(b)) for a, b in data["rri"]}
    assertions = json.loads((ROOT / cfg["broader_assertions"]).read_text())
    broader = {pair_key(r["a"], r["b"]) for r in assertions if r["relation"] == "rna_rna"}
    neighbors = {"rna": [set() for _ in range(len(data["rna_features"]))],
                 "protein": [set() for _ in range(len(data["rna_features"]))]}
    for a, b in data["rri"]:
        neighbors["rna"][a].add(int(b)); neighbors["rna"][b].add(int(a))
    for a, b in data["rpi"]:
        if a >= len(neighbors["protein"]):
            a, b = b, a
        neighbors["protein"][a].add(int(b))
    files = {p: digest(ROOT / p) for p in [cfg["covered_inputs"], cfg["node_table"], cfg["rna_registry"],
             cfg["broader_assertions"], cfg["protein_info"], cfg["design_file"], str(config_path.relative_to(ROOT))]}
    files[str((source / "selection.json").relative_to(ROOT))] = digest(source / "selection.json")
    exclusions = Counter(); rows = []
    choices = {r["condition"]: r for r in selection["selected"]}
    for partition in cfg["partitions"]:
        protocol_path = source / "partitions" / str(partition) / "protocol.npz"
        p = dict(np.load(protocol_path))
        files[str(protocol_path.relative_to(ROOT))] = digest(protocol_path)
        n = int(p["test_labels"].sum())
        np.testing.assert_array_equal(p["test_labels"], np.r_[np.ones(n), np.zeros(n)])
        scores = {}
        for condition in cfg["conditions"]:
            choice = choices[condition]; vectors = []
            for seed in cfg["init_seeds"]:
                folder = source / "trials" / f"p{partition}_{condition}_{choice['labels']}_{choice['recipe']}_h{choice['hidden']}_s{seed}"
                record = json.loads((folder / "summary.json").read_text())
                if record["status"] != "completed" or not record["verification"]["cpu_reference"]:
                    raise ValueError("verified completed predictions required")
                for name, field in [("checkpoint.pt", "checkpoint_sha256"), ("predictions.npz", "predictions_sha256")]:
                    if digest(folder / name) != record[field]:
                        raise ValueError("checkpoint/prediction drift")
                    files[str((folder / name).relative_to(ROOT))] = record[field]
                vectors.append(np.load(folder / "predictions.npz")["test"][n:])
            scores[condition] = np.stack(vectors)
        mean = scores["raw_seed"].mean(0)
        order = np.argsort(-mean, kind="stable")
        percentile = np.empty(n)
        percentile[order] = 1 - np.arange(n) / max(n - 1, 1)
        for i, (a, b) in enumerate(p["test_pairs"][n:]):
            a, b = int(a), int(b)
            reason = eligible_pair(a, b, data["original_ids"], names, observed, broader)
            exclusions[reason] += 1
            if reason != "eligible":
                continue
            shared_protein = neighbors["protein"][a] & neighbors["protein"][b]
            shared_rna = neighbors["rna"][a] & neighbors["rna"][b]
            examples = sorted(shared_protein, key=lambda k: (names[k], nodes[k]["node_id"]))[:cfg["context_examples"]]
            rows.append({"partition": partition, "node_a": a, "node_b": b,
                "original_a": int(data["original_ids"][a]), "original_b": int(data["original_ids"][b]),
                "id_a": nodes[a]["node_id"], "id_b": nodes[b]["node_id"], "name_a": names[a], "name_b": names[b],
                "legacy_name_a": nodes[a]["name"], "legacy_name_b": nodes[b]["name"],
                "type_a": nodes[a]["node_type"], "type_b": nodes[b]["node_type"],
                "score_mean": float(mean[i]), "score_sample_sd": float(scores["raw_seed"][:, i].std(ddof=1)),
                "score_min": float(scores["raw_seed"][:, i].min()),
                "baseline_mean": float(scores["unary"][:, i].mean()), "shuffled_mean": float(scores["decoy_seed"][:, i].mean()),
                "seed_scores": scores["raw_seed"][:, i].tolist(), "within_partition_percentile": float(percentile[i]),
                "shared_rna_neighbors": len(shared_rna), "shared_protein_neighbors": len(shared_protein),
                "protein_context_examples": [{"id": nodes[k]["node_id"], "name": names[k]} for k in examples],
                "status": "unvalidated_hypothesis", "provenance": "sampled unlabeled held-out candidate pool"})
        LOG.info("Partition %d: %d unlabeled candidates scanned", partition, n)
    ranked, shortlist = rank_candidates(rows, cfg["shortlist_size"], cfg["max_shortlist_pairs_per_rna"])
    write_json(out / "candidate_records.json", rows)
    write_json(out / "ranked_candidates.json", ranked)
    write_json(out / "shortlist.json", shortlist)
    fields = [k for k in shortlist[0] if k not in {"seed_scores", "protein_context_examples"}] if shortlist else []
    if fields:
        with (out / "shortlist.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader()
            writer.writerows({k: r[k] for k in fields} for r in shortlist)
    write_json(out / "manifest.json", {"files_sha256": files, "source_sha256": digest(Path(__file__)),
                                       "source_selection_sha256": digest(source / "selection.json")})
    result = {"status": "completed", "candidate_pool": "evaluation-sampled unlabeled pairs; not an all-pairs screen",
              "counts": dict(exclusions), "unique_ranked_pairs": len(ranked), "shortlisted": len(shortlist),
              "new_biological_interactions_confirmed": 0, "literature_review": "pending"}
    write_json(out / "summary.json", result)
    (out / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    (out / "links_report.txt").write_text("Unvalidated hypotheses only. Source predictions were not refit. Literature/alias checks are pending.\n")
    return result


def main() -> None:
    """Export a configuration-defined pilot without changing completed experiments."""
    parser = argparse.ArgumentParser(); parser.add_argument("--config", required=True); args = parser.parse_args()
    path = ROOT / args.config; cfg = yaml.safe_load(path.read_text()); set_seed(cfg["seed"])
    folder = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]; folder.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=folder / "export.log")
    print(json.dumps(export(cfg, path)))


if __name__ == "__main__":
    main()
