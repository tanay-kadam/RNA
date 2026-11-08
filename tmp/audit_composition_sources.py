"""Download a bounded source inventory; this is not a model experiment."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger
from src.utils.seed import set_seed

LOG = get_logger(__name__)


def main() -> None:
    config_path = ROOT / sys.argv[1]
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    set_seed(config["seed"])
    run = ROOT / "results" / "runs" / config["run_name"]
    run.mkdir(parents=True, exist_ok=False)
    raw = ROOT / config["raw_directory"]
    raw.mkdir(parents=True, exist_ok=True)
    (run / "resolved_config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    records = []
    links = [("GSE174715.soft.txt", config["metadata_url"])] + [
        (name, config["file_base_url"] + name) for name in config["files"]
    ]
    with (run / "source_audit.log").open("w", encoding="utf-8") as log:
        for name, url in links:
            record = {"name": name, "url": url, "retrieved_utc": datetime.now(timezone.utc).isoformat()}
            try:
                with urllib.request.urlopen(url, timeout=config["timeout_seconds"]) as response:
                    payload = response.read(config["maximum_bytes_per_file"] + 1)
                if len(payload) > config["maximum_bytes_per_file"]:
                    raise ValueError("File exceeded configured download bound")
                (raw / name).write_bytes(payload)
                record.update(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(), status="downloaded")
                if name.endswith(".gz"):
                    decoded = gzip.decompress(payload).decode("utf-8-sig")
                    rows = list(csv.reader(io.StringIO(decoded), delimiter="\t"))
                    record.update(nonempty_lines=sum(bool(row) for row in rows), first_row=rows[0], row_widths=sorted({len(row) for row in rows}))
                else:
                    decoded = payload.decode("utf-8")
                    record.update(sample_records=sum(line.startswith("!Series_sample_id") for line in decoded.splitlines()), supplementary_files=sum(line.startswith("!Series_supplementary_file") for line in decoded.splitlines()))
                LOG.info("Downloaded %s (%s bytes)", name, len(payload))
            except Exception as error:
                record.update(status="failed", error=str(error))
                LOG.warning("Source unavailable: %s: %s", name, error)
            records.append(record)
            log.write(json.dumps(record) + "\n")
            log.flush()
    summary = {
        "status": "completed_source_inventory" if all(r["status"] == "downloaded" for r in records) else "partial_source_inventory",
        "scope": "File availability, hashes and tabular shape only; no target fitting, model evaluation or quality eligibility filtering.",
        "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "command": sys.argv,
        "python": sys.version,
        "sources": records,
    }
    (run / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (run / "links_report.txt").write_text("\n".join(url for _, url in links), encoding="utf-8")
    print(json.dumps({"status": summary["status"], "files": len(records), "run": str(run)}))


if __name__ == "__main__":
    main()
