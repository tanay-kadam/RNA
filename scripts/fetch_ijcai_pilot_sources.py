"""Fetch bounded public inputs for the November 9 five-idea falsification pilots."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urljoin

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def fetch(url: str, destination: Path, timeout: int, limit: int) -> dict:
    """Download with a hard byte bound and preserve content hashes, including errors."""
    record = {"url": url, "path": str(destination.relative_to(ROOT))}
    try:
        with requests.get(url, timeout=timeout, stream=True) as response:
            record.update(status=response.status_code, content_type=response.headers.get("Content-Type"), final_url=response.url)
            response.raise_for_status()
            payload = bytearray()
            for chunk in response.iter_content(65536):
                payload.extend(chunk)
                if len(payload) > limit:
                    raise ValueError("download exceeds configured byte bound")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        record.update(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(), magic=bytes(payload[:8]).hex(), downloaded=True)
    except Exception as exc:
        record.update(downloaded=False, error=f"{type(exc).__name__}: {exc}")
    LOG.info("source %s: status=%s bytes=%s", destination.name, record.get("status"), record.get("bytes"))
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/rna_ijcai_pilots_20261109.yaml")
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg["seed"])
    out = ROOT / cfg["paths"]["results_dir"]
    raw = ROOT / cfg["paths"]["raw_dir"]
    out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", out / "fetch.log")
    source = cfg["sources"]
    receipts = []

    def get(name: str, url: str) -> dict:
        receipt = fetch(url, raw / name, source["timeout"], source["max_bytes"])
        receipts.append(receipt)
        (out / "source_receipts.json").write_text(json.dumps(receipts, indent=2) + "\n")
        return receipt

    for key, filename in [("bprna_new", "bpRNAnew.tar.gz"), ("archive_ii", "archiveII.tar.gz"),
                          ("intarna_tree", "intarna_tree.json"), ("chemistry_page", "chemistry_download.html"),
                          ("toehold_supplements", "toehold_supplements.zip")]:
        get(filename, source[key])
    tree_path = raw / "intarna_tree.json"
    if tree_path.exists():
        tree = json.loads(tree_path.read_text())
        for row in tree.get("tree", []):
            name = row["path"]
            if row.get("type") == "blob" and name.startswith("input/") and name.endswith((".fasta", ".fa", "info.txt")):
                get("intarna/" + name, source["intarna_base"] + name)
    chemistry = raw / "chemistry_download.html"
    links = []
    if chemistry.exists():
        for link in re.findall(r'(?:href|src)=["\x27]([^"\x27]+)', chemistry.read_text(errors="replace")):
            if re.search(r"\.(?:xlsx?|csv|tsv|zip|txt)(?:\?|$)", link, re.I):
                url = urljoin(source["chemistry_page"], link)
                links.append(url)
                get("chemistry/" + url.split("?")[0].rsplit("/", 1)[-1], url)
    (out / "chemistry_links.json").write_text(json.dumps(links, indent=2) + "\n")
    for filename in source["toehold_files"]:
        get("toehold/" + filename, source["toehold_base"] + filename)
    (out / "links_report.txt").write_text("\n".join(r["url"] for r in receipts) + "\n")
    print(json.dumps({"receipts": len(receipts), "downloaded": sum(r["downloaded"] for r in receipts)}))


if __name__ == "__main__":
    main()
