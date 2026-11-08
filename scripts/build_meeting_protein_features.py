"""Encode retained STRING proteins with the published ESM-2 8M model."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.prepare_meeting import download
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["training"]["threads"])
    if not torch.cuda.is_available():
        raise RuntimeError("ESM-2 extraction requires CUDA")
    run = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    setup_logging("INFO", log_file=run / "protein_features.log")
    esm_cfg = cfg["sources"]["esm2"]
    checkpoint = ROOT / esm_cfg["checkpoint"]
    fasta = ROOT / cfg["paths"]["raw_dir"] / "string/9606.protein.sequences.v12.0.fa.gz"
    sources = [download(esm_cfg["checkpoint_url"], checkpoint),
               download(esm_cfg["regression_url"], checkpoint.with_name(checkpoint.stem + "-contact-regression.pt")),
               download(cfg["sources"]["protein_sequences"]["url"], fasta)]
    (run / "protein_feature_sources.json").write_text(json.dumps(sources, indent=2))
    if any(r["status"] != "downloaded" for r in sources):
        raise RuntimeError("protein sequence/model source download failed")
    with (ROOT / cfg["paths"]["processed_dir"] / "nodes.tsv").open() as handle:
        proteins = [r["node_id"] for r in csv.DictReader(handle, delimiter="\t") if r["node_kind"] == "protein"]
    ids = {p: i for i, p in enumerate(proteins)}
    sequences, name, chunks = {}, "", []
    def retain() -> None:
        if name in ids:
            sequences[name] = "".join(chunks)
    with gzip.open(fasta, "rt") as handle:
        for line in handle:
            if line.startswith(">"):
                retain()
                name, chunks = line[1:].split()[0], []
            else:
                chunks.append(line.strip())
    retain()
    import esm
    model, alphabet = esm.pretrained.load_model_and_alphabet_local(str(checkpoint))
    model = model.eval().cuda()
    convert = alphabet.get_batch_converter()
    order = sorted(sequences, key=lambda key: min(len(sequences[key]), esm_cfg["max_length"]))
    values = np.zeros((len(proteins), 320), dtype=np.float32)
    mask = np.zeros(len(proteins), dtype=bool)
    batch_size = esm_cfg["batch_size"]
    for start in range(0, len(order), batch_size):
        keys = order[start:start + batch_size]
        data = [(key, sequences[key][:esm_cfg["max_length"]]) for key in keys]
        _, _, tokens = convert(data)
        with torch.no_grad():
            reps = model(tokens.cuda(), repr_layers=[6], return_contacts=False)["representations"][6]
        for i, (key, sequence) in enumerate(data):
            if sequence:
                values[ids[key]] = reps[i, 1:len(sequence) + 1].mean(dim=0).cpu().numpy()
                mask[ids[key]] = True
        if start == 0 or (start // batch_size + 1) % 50 == 0:
            LOG.info("ESM-2 encoded %d/%d proteins on %s", min(start + batch_size, len(order)), len(order), torch.cuda.get_device_name(0))
    out = ROOT / cfg["features"]["out_dir"]
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / "protein_features.npy", values)
    np.save(out / "protein_has_sequence.npy", mask)
    report = {"esm2_used": True, "model": "esm2_t6_8M_UR50D", "dimension": 320,
              "encoded": int(mask.sum()), "proteins": len(proteins), "coverage_fraction": float(mask.mean()),
              "max_length": esm_cfg["max_length"], "truncated": sum(len(s) > esm_cfg["max_length"] for s in sequences.values()),
              "features_sha256": hashlib.sha256((out / "protein_features.npy").read_bytes()).hexdigest(),
              "checkpoint_sha256": sources[0]["sha256"], "gpu": torch.cuda.get_device_name(0)}
    (out / "protein_feature_coverage.json").write_text(json.dumps(report, indent=2))
    (run / "protein_feature_coverage.json").write_text(json.dumps(report, indent=2))
    LOG.info("protein features completed: %s", report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
