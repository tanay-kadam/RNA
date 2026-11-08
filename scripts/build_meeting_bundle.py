"""Build the RNA/PPI extension and regenerate RNA-FM provenance independently."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys
from typing import Iterator

import networkx as nx
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from src.graph.joint import read_bridges, read_string_aliases, read_string_physical, unique_aliases
from src.models.rna_encoder import RNAFMEncoder
from src.preprocessing.sequence_retrieval import EnsemblResolver, load_rnacentral_xrefs, looks_like_ensg, looks_like_symbol, noncode_gene_to_transcripts
from src.utils import get_logger, set_seed, setup_logging
from src.preprocessing.reference_sequences import resolve_reference_sequences

LOG = get_logger(__name__)


def read_nodes(path: Path) -> list[dict]:
    with path.open() as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def topology(cfg: dict, run: Path) -> None:
    raw = ROOT / cfg["paths"]["raw_dir"]
    original = ROOT / cfg["graph"]["original_bundle"]
    out = ROOT / cfg["paths"]["processed_dir"]
    out.mkdir(parents=True, exist_ok=True)
    nodes = read_nodes(original / "nodes.tsv")
    rna_ids = {row["node_id"]: i for i, row in enumerate(nodes)}
    rna_aliases = unique_aliases((alias, row["node_id"]) for row in nodes for alias in [row["node_id"], row["name"]])
    ppi = read_string_physical(raw / "string/9606.protein.physical.links.v12.0.txt.gz", cfg["sources"]["string"]["min_score"])
    proteins = sorted({p for edge in ppi for p in edge})
    LOG.info("STRING retained %d proteins and %d high-confidence physical pairs", len(proteins), len(ppi))
    protein_aliases = read_string_aliases(raw / "string/9606.protein.info.v12.0.txt.gz", raw / "string/9606.protein.aliases.v12.0.txt.gz", set(proteins))
    bridges, bridge_report = read_bridges(sorted((raw / "npinter").glob("*_interaction.txt")), rna_aliases,
        protein_aliases, set(cfg["graph"]["organisms"]), set(cfg["graph"]["rna_types"]))
    pro_ids = {p: i + len(nodes) for i, p in enumerate(proteins)}
    with (original / "edges.tsv").open() as handle:
        rri = sorted({tuple(sorted((rna_ids[row["node_a"]], rna_ids[row["node_b"]])))
                      for row in csv.DictReader(handle, delimiter="\t") if row["edge_kind"] == "rna_rna"})
    rpi = [(rna_ids[a], pro_ids[b]) for a, b in bridges]
    pp = [(pro_ids[a], pro_ids[b]) for a, b in ppi]
    np.savez_compressed(out / "graph.npz", rri=np.array(rri), rpi=np.array(rpi), ppi=np.array(pp),
                        types=np.array([0] * len(nodes) + [1] * len(proteins)),
                        subtypes=np.array([r["node_type"] for r in nodes] + ["protein"] * len(proteins)))
    with (out / "nodes.tsv").open("w", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["node_id", "name", "node_kind", "node_type"])
        writer.writerows((r["node_id"], r["name"], "rna", r["node_type"]) for r in nodes)
        writer.writerows((p, p, "protein", "protein") for p in proteins)
    graph = nx.Graph()
    graph.add_nodes_from(range(len(nodes) + len(proteins)))
    graph.add_edges_from(rri + rpi + pp)
    comps = sorted(nx.connected_components(graph), key=len, reverse=True)
    report = {"num_nodes": graph.number_of_nodes(), "rna_nodes": len(nodes), "protein_nodes": len(proteins),
              "rna_rna_pairs": len(rri), "rna_protein_pairs": len(rpi), "protein_protein_pairs": len(pp),
              "components": len(comps), "largest_component": len(comps[0]),
              "largest_component_rna": sum(i < len(nodes) for i in comps[0]),
              "largest_component_protein": sum(i >= len(nodes) for i in comps[0]),
              "bridge_mapping": bridge_report, "protein_score_threshold": cfg["sources"]["string"]["min_score"],
              "source_note": "STRING physical associations are not necessarily direct binary binding; NPInter bridges retain mixed source evidence."}
    (run / "graph_summary.json").write_text(json.dumps(report, indent=2))
    (out / "manifest.json").write_text(json.dumps(report, indent=2))
    from bs4 import BeautifulSoup
    soup = BeautifulSoup((raw / "ogb_leaderboard.html").read_text(), "html.parser")
    methods = []
    for heading in soup.find_all("h3"):
        if "Leaderboard for" not in heading.get_text():
            continue
        table = heading.find_next("table")
        if table is None:
            continue
        for tr in table.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) < 6:
                continue
            methods.append({"dataset": heading.get_text(" ", strip=True), "method": cells[1].get_text(" ", strip=True),
                            "references": [{"label": a.get_text(" ", strip=True), "url": a.get("href")} for a in tr.find_all("a")],
                            "row_text": tr.get_text(" ", strip=True), "status": "not_run"})
    (run / "ogb_methods_inventory.json").write_text(json.dumps(methods, indent=2))
    LOG.info("graph: %s; OGB leaderboard rows=%d", report, len(methods))


def fasta_records(path: Path) -> Iterator[tuple[str, str]]:
    """Yield RNAcentral identifiers and sequences from a compressed FASTA."""
    name, chunks = "", []
    with gzip.open(path, "rt") as handle:
        for line in handle:
            if line.startswith(">"):
                if name:
                    yield name, "".join(chunks)
                name, chunks = line[1:].split()[0].split("_")[0], []
            else:
                chunks.append(line.strip())
    if name:
        yield name, "".join(chunks)


def features(cfg: dict, run: Path) -> None:
    import torch
    torch.set_num_threads(int(cfg["training"]["threads"]))
    if not torch.cuda.is_available():
        raise RuntimeError("RNA-FM preparation requires CUDA; CPU fallback is forbidden")
    raw = ROOT / cfg["paths"]["raw_dir"] / "rnacentral"
    out = ROOT / cfg["features"]["out_dir"]
    out.mkdir(parents=True, exist_ok=True)
    nodes = read_nodes(ROOT / cfg["graph"]["original_bundle"] / "nodes.tsv")
    seq_path = out / "resolved_sequences.json"
    if seq_path.exists():
        resolved = json.loads(seq_path.read_text())
    else:
        xref = load_rnacentral_xrefs(*sorted(raw.glob("*.tsv")))
        wanted: dict[str, list[int]] = defaultdict(list)
        bed = ROOT / cfg["paths"]["raw_dir"] / "noncode/NONCODEv6_hg38.lncAndGene.bed"
        gene_map = noncode_gene_to_transcripts(bed) if bed.exists() else {}
        for i, row in enumerate(nodes):
            matched = False
            for key in [row["node_id"], row["name"]]:
                urs = xref.get(key.upper()) or xref.get(key.lower())
                if urs:
                    wanted[urs].append(i)
                    matched = True
                    break
            if not matched:
                gene = row["node_id"].split(".")[0].upper()
                for transcript in gene_map.get(gene, []):
                    urs = xref.get(transcript)
                    if urs:
                        wanted[urs].append(i)
        resolved = {}
        for path in sorted(raw.glob("*.fasta.gz")):
            count = 0
            for urs, sequence in fasta_records(path):
                if urs in wanted:
                    for i in wanted[urs]:
                        if len(sequence) > len(resolved.get(str(i), {}).get("sequence", "")):
                            resolved[str(i)] = {"sequence": sequence, "source": path.name, "urs": urs}
                        count += 1
            LOG.info("%s resolved %d RNA rows", path.name, count)
        reference_paths = [ROOT / item["path"] for item in cfg["features"].get("reference_fastas", [])]
        if reference_paths:
            refs = resolve_reference_sequences(nodes, reference_paths)
            new = {i: value for i, value in refs.items() if i not in resolved}
            resolved.update(new)
            LOG.info("Versioned GENCODE/Ensembl FASTAs added %d RNA sequences", len(new))
        if cfg["features"]["use_ensembl"]:
            items = [(str(i), row["node_id"] if looks_like_ensg(row["node_id"]) else "",
                      row["name"] if looks_like_symbol(row["name"]) else "")
                     for i, row in enumerate(nodes) if str(i) not in resolved]
            result = EnsemblResolver(timeout=20, max_retries=2, workers=cfg["features"]["workers"]).resolve(items)
            resolved.update({i: {"sequence": seq, "source": "Ensembl REST canonical cDNA"} for i, seq in result.items()})
        seq_path.write_text(json.dumps(resolved))
    ids = sorted(resolved, key=lambda i: min(len(resolved[i]["sequence"]), cfg["features"]["max_length"]))
    encoder = RNAFMEncoder(layer=12, max_len=cfg["features"]["max_length"], batch_size=cfg["features"]["batch_size"],
        device="cuda", cache_dir=out / "seq_cache", checkpoint=ROOT / cfg["sources"]["rna_fm"]["checkpoint"])
    values = encoder.encode([nodes[int(i)]["node_id"] for i in ids], [resolved[i]["sequence"] for i in ids])
    if encoder.encoded_mask is None or not encoder.encoded_mask.any():
        raise RuntimeError("No real RNA-FM forwards succeeded; training is blocked")
    matrix = np.zeros((len(nodes), 640), dtype=np.float32)
    mask = np.zeros(len(nodes), dtype=bool)
    for j, i in enumerate(ids):
        matrix[int(i)] = values[j]
        mask[int(i)] = encoder.encoded_mask[j]
    np.save(out / "rna_features.npy", matrix)
    np.save(out / "rna_has_sequence.npy", mask)
    checkpoint = ROOT / cfg["sources"]["rna_fm"]["checkpoint"]
    digest = hashlib.sha256()
    with checkpoint.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    coverage = {"rna_fm_used": True, "encoded": int(mask.sum()), "total_rna": len(nodes),
                "coverage_fraction": float(mask.mean()), "checkpoint_sha256": digest.hexdigest(),
                "rna_features_sha256": hashlib.sha256((out / "rna_features.npy").read_bytes()).hexdigest(),
                "by_source": dict(Counter(resolved[i]["source"] for j, i in enumerate(ids) if encoder.encoded_mask[j])),
                "truncated": sum(len(resolved[i]["sequence"]) > cfg["features"]["max_length"] for i in ids),
                "max_length": cfg["features"]["max_length"], "device": torch.cuda.get_device_name(0),
                "note": "New forward-pass bundle. Existing unverified legacy feature matrix was not reused."}
    (out / "feature_coverage.json").write_text(json.dumps(coverage, indent=2))
    (run / "feature_coverage.json").write_text(json.dumps(coverage, indent=2))
    LOG.info("fresh RNA-FM coverage: %s", coverage)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--stage", choices=["topology", "features"], required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(int(cfg["seed"]))
    run = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    run.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run / f"build_{args.stage}.log")
    {"topology": topology, "features": features}[args.stage](cfg, run)


if __name__ == "__main__":
    main()
