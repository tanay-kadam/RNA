"""Check a real RNA-FM forward on a downloaded reference RNA before extraction."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.build_meeting_bundle import fasta_records
from src.models.rna_encoder import RNAFMEncoder
from src.utils import set_seed, setup_logging


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["training"]["threads"])
    run = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    setup_logging("INFO", log_file=run / "feature_model_smoke.log")
    identifier, sequence = next(fasta_records(ROOT / cfg["paths"]["raw_dir"] / "rnacentral/mirbase.fasta.gz"))
    encoder = RNAFMEncoder(max_len=cfg["features"]["max_length"], batch_size=1, device="cuda",
                           checkpoint=ROOT / cfg["sources"]["rna_fm"]["checkpoint"])
    values = encoder.encode([identifier], [sequence])
    record = {"rna_fm_used": not encoder._load_failed, "encoded": bool(encoder.encoded_mask[0]),
              "source_identifier": identifier, "sequence_sha256": hashlib.sha256(sequence.encode()).hexdigest(),
              "shape": list(values.shape), "norm": float((values * values).sum() ** .5),
              "gpu": torch.cuda.get_device_name(0)}
    (run / "feature_model_smoke.json").write_text(json.dumps(record, indent=2))
    if not record["encoded"]:
        raise RuntimeError(f"RNA-FM smoke failed: {record}")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
