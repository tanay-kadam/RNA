"""Export an offline, identifier-aware browser of the verified sequence-covered KG."""
from __future__ import annotations

import argparse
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
from scripts.run_protein_context_transfer import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def registry_names(path: Path, taxonomy_id: int) -> dict[str, str]:
    """Use only unambiguous same-organism accession/name registry matches."""
    values: dict[str, set[str]] = {}
    with path.open(encoding="utf-8") as handle:
        for row in csv.reader(handle, delimiter="\t"):
            if len(row) >= 6 and row[3] == str(taxonomy_id) and row[5]:
                values.setdefault(row[2], set()).add(row[5])
    return {key: next(iter(names)) for key, names in values.items() if len(names) == 1}


def collect_rna_evidence(path: Path, identifiers: dict[str, int]) -> dict[tuple[int, int], list[str]]:
    """Join actual exported relation/evidence annotations by stable node IDs."""
    result: dict[tuple[int, int], set[str]] = {}
    with path.open(encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = {"node_a", "node_b", "edge_kind", "relation_id", "interaction_class"}
        if not required <= set(reader.fieldnames or []):
            raise ValueError("RNA evidence table lacks required columns")
        for row in reader:
            if row["edge_kind"] != "rna_rna" or row["node_a"] not in identifiers or row["node_b"] not in identifiers:
                continue
            pair = tuple(sorted((identifiers[row["node_a"]], identifiers[row["node_b"]])))
            label = " | ".join(v for v in [row["relation_id"], row["interaction_class"]] if v)
            result.setdefault(pair, set()).add(label)
    return {key: sorted(values) for key, values in result.items()}


def make_graph_data(data: dict[str, np.ndarray], rows: list[dict[str, str]], evidence: dict[tuple[int, int], list[str]],
                     protein_names: dict[str, str], cases: list[str], rna_names: dict[str, str] | None = None) -> dict[str, Any]:
    """Keep distinct identifiers separate even when names or sequences coincide."""
    selected = [rows[int(i)] for i in data["original_ids"]]
    rna_names = rna_names or {}
    nodes = [{"id": row["node_id"], "name": (rna_names if row["node_kind"] == "rna" else protein_names).get(row["node_id"], row["name"]),
              "originalName": row["name"], "kind": row["node_kind"], "type": row["node_type"]} for row in selected]
    edges, annotations = [], [[]]
    annotation_ids = {"": 0}
    degrees = np.zeros((len(nodes), 3), dtype=int)
    for relation, key in enumerate(["rri", "rpi", "ppi"]):
        for a, b in data[key]:
            a, b = int(a), int(b)
            value = evidence.get(tuple(sorted((a, b))), []) if key == "rri" else []
            encoded = json.dumps(value, sort_keys=True)
            if value and encoded not in annotation_ids:
                annotation_ids[encoded] = len(annotations)
                annotations.append(value)
            edges.append([a, b, relation, annotation_ids.get(encoded, 0)])
            degrees[a, relation] += 1
            degrees[b, relation] += 1
    for node, counts in zip(nodes, degrees):
        node["degrees"] = counts.tolist()
    chosen = []
    for name in cases:
        candidates = [i for i, node in enumerate(nodes) if node["kind"] == "rna" and node["name"].casefold() == name.casefold()]
        if candidates:
            chosen.append(max(candidates, key=lambda i: sum(nodes[i]["degrees"])))
    return {"nodes": nodes, "edges": edges, "annotations": annotations, "cases": chosen,
            "counts": {"nodes": len(nodes), "rna": int((data["types"] == 0).sum()),
                       "protein": int((data["types"] == 1).sum()), "edges": len(edges),
                       "relations": [len(data[k]) for k in ["rri", "rpi", "ppi"]]}}


def main() -> None:
    """Build a self-contained HTML artifact without downloading browser assets."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    if "experiment_config" in cfg:
        experiment = yaml.safe_load((ROOT / cfg["experiment_config"]).read_text())
        experiment["explorer"] = cfg["explorer"]
        cfg = experiment
    set_seed(cfg["seed"])
    source = ROOT / cfg["source_suite"]
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    out = suite / "explorer"
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=out / "build.log")
    e = cfg["explorer"]
    data = dict(np.load(source / "covered_inputs.npz", allow_pickle=False))
    with (ROOT / e["node_table"]).open() as handle:
        nodes = list(csv.DictReader(handle, delimiter="\t"))
    if len(nodes) <= int(data["original_ids"].max()):
        raise ValueError("node metadata does not cover saved original indices")
    identifiers = {nodes[int(old)]["node_id"]: new for new, old in enumerate(data["original_ids"])}
    evidence = collect_rna_evidence(ROOT / e["original_edges"], identifiers)
    names = {}
    with gzip.open(ROOT / e["protein_info"], "rt") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            names[row.get("#string_protein_id", row.get("protein_external_id", ""))] = row["preferred_name"]
    rna_names = registry_names(ROOT / e["rna_registry"], e["taxonomy_id"]) if "rna_registry" in e else {}
    graph = make_graph_data(data, nodes, evidence, names, e["case_names"], rna_names)
    graph["defaultNeighbors"] = e["default_neighbors"]
    graph["evaluation"] = None
    if (suite / "verified_results.json").exists():
        results = json.loads((suite / "verified_results.json").read_text())
        graph["evaluation"] = {"primaryFinding": results["primary_finding"], "fullRuns": results["full_runs"],
                               "aggregates": results["aggregates"], "limits": results["limits"]}
    text = (ROOT / e["template"]).read_text(encoding="utf-8")
    token = "__GRAPH_PAYLOAD__"
    if text.count(token) != 1:
        raise ValueError("template must contain exactly one data token")
    payload = json.dumps(graph, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")
    (out / "index.html").write_text(text.replace(token, payload), encoding="utf-8")
    case_rows = []
    for index in graph["cases"]:
        links = [edge for edge in graph["edges"] if index in edge[:2]]
        neighbors = []
        for a, b, relation, annotation in sorted(links, key=lambda edge: (edge[2], edge[1])):
            other = b if a == index else a
            neighbors.append({"node": graph["nodes"][other], "relation": ["RNA-RNA", "RNA-protein", "protein-protein"][relation],
                              "evidence": graph["annotations"][annotation]})
        case_rows.append({"node": graph["nodes"][index], "neighbors": neighbors})
    write_json(out / "case_studies.json", {"cases": case_rows, "note": "Observed database neighborhoods; not proof of direct binding or a new biological discovery. Per-edge PubMed IDs are absent in the integrated export."})
    record = {"status": "completed", "counts": graph["counts"], "cases": [c["node"] for c in case_rows],
              "registry_display_name_changes": sum(node["kind"] == "rna" and node["name"] != node["originalName"] for node in graph["nodes"]),
              "rna_pairs_with_exported_annotations": len(evidence), "html_sha256": digest(out / "index.html"),
              "source_covered_bundle_sha256": digest(source / "covered_inputs.npz"), "template_sha256": digest(ROOT / e["template"]),
              "explorer_config_sha256": digest(ROOT / args.config)}
    write_json(out / "summary.json", record)
    (out / "links_report.txt").write_text("Open index.html locally; no server or network needed.\nRaw graph artifact: keep outside Git.\n")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
