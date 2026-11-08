"""Retrieve RNA sequence references for a fresh, auditable RNA-FM bundle."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import gzip
from pathlib import Path
import sys
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.prepare_meeting import download
from src.utils import set_seed, setup_logging


def main() -> None:
    set_seed(0)
    run = ROOT / "results/runs/meeting_linkpred_20261022"
    setup_logging("INFO", log_file=run / "sequence_sources.log")
    raw = ROOT / "data/raw/meeting_20261022"
    cfg = yaml.safe_load((ROOT / "configs/meeting_linkpred.yaml").read_text())
    urls = [(url, raw / "rnacentral" / url.rsplit("/", 1)[-1])
            for key in ["sequence_sources", "xref_sources"] for url in cfg["features"][key]]
    urls.extend((item["url"], ROOT / item["path"]) for item in cfg["features"].get("reference_fastas", []))
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(lambda pair: download(*pair), urls))
    mapping = cfg["features"]["noncode_gene_mapping"]
    bed = ROOT / mapping["path"]
    record = download(mapping["url"], bed.with_suffix(bed.suffix + ".gz"),
                      verify_tls=not mapping["tls_certificate_expired_at_retrieval"])
    records.append(record)
    if record["status"] == "downloaded" and not bed.exists():
        bed.write_bytes(gzip.decompress(Path(record["path"]).read_bytes()))
    (run / "sequence_sources.json").write_text(json.dumps(records, indent=2))
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
