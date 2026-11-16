"""Fetch bounded source inventories for the November 11 RNA pilots."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def fetch_source(name: str, url: str, raw: Path, policy: dict[str, Any]) -> dict[str, Any]:
    """Save a bounded response and its provenance, including failed attempts."""
    path = raw / name
    receipt: dict[str, Any] = {"name": name, "url": url, "path": str(path.relative_to(ROOT))}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(url, timeout=policy["timeout"], stream=True) as response:
            receipt.update(status=response.status_code, final_url=response.url)
            response.raise_for_status()
            size = 0
            digest = hashlib.sha256()
            with path.open("wb") as handle:
                for chunk in response.iter_content(1 << 20):
                    size += len(chunk)
                    if size > policy["maximum_file_bytes"]:
                        raise ValueError("configured source byte limit exceeded")
                    handle.write(chunk)
                    digest.update(chunk)
        receipt.update(downloaded=True, bytes=size, sha256=digest.hexdigest())
    except Exception as exc:
        receipt.update(downloaded=False, error=f"{type(exc).__name__}: {exc}")
    LOG.info("%s downloaded=%s bytes=%s", name, receipt["downloaded"], receipt.get("bytes"))
    return receipt


def main() -> None:
    """Download configured metadata and preserve the frozen plan/config."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/rna_followup_pilots_20261111.yaml")
    parser.add_argument("--phase", choices=["metadata", "data", "audit_data", "audit_more"], default="metadata")
    args = parser.parse_args()
    config_path = ROOT / args.config
    cfg = yaml.safe_load(config_path.read_text())
    set_seed(cfg["seed"])
    out = ROOT / cfg["results_dir"] / cfg["run_name"]
    raw = ROOT / cfg["raw_dir"]
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", out / "fetch.log")
    (out / f"resolved_config_{args.phase}.yaml").write_text(config_path.read_text())
    (out / "frozen_plan.md").write_text((ROOT / "docs/followup_pilots_plan_20261111.md").read_text())
    sources = cfg["fetch"][args.phase]
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(pool.map(lambda item: fetch_source(*item, raw, cfg["fetch"]), sources.items()))
    (out / f"source_receipts_{args.phase}.json").write_text(json.dumps(receipts, indent=2) + "\n")
    with (out / "links_report.txt").open("a") as handle:
        handle.write("\n".join(sources.values()) + "\n")
    summary = {"stage": "source_inventory", "files": len(receipts), "downloaded": sum(r["downloaded"] for r in receipts)}
    (out / f"fetch_{args.phase}_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    LOG.info("source inventory complete: %s", summary)


if __name__ == "__main__":
    main()
