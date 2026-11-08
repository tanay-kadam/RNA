"""Download versioned meeting sources; preserve source failures and hashes."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import zipfile

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def download(url: str, path: Path, verify_tls: bool = True) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"url": url, "path": str(path), "tls_verified": verify_tls,
              "retrieved_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    try:
        if path.exists() and "npinter" in path.parts:
            with zipfile.ZipFile(path) as archive:
                bad_member = archive.testzip()
                if bad_member:
                    raise ValueError(f"existing archive CRC failed: {bad_member}")
        if not path.exists():
            temporary = path.with_suffix(path.suffix + f".{os.getpid()}.part")
            with requests.get(url, stream=True, timeout=(20, 90), verify=verify_tls) as response:
                response.raise_for_status()
                record["response_url"] = response.url
                with temporary.open("wb") as handle:
                    for chunk in response.iter_content(1024 * 1024):
                        handle.write(chunk)
            if "npinter" in path.parts:
                with zipfile.ZipFile(temporary) as archive:
                    bad_member = archive.testzip()
                    if bad_member:
                        raise ValueError(f"archive CRC failed: {bad_member}")
            temporary.rename(path)
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        record.update(status="downloaded", bytes=path.stat().st_size, sha256=digest.hexdigest())
        LOG.info("downloaded %s (%d bytes)", path.name, record["bytes"])
    except Exception as exc:
        record.update(status="failed", error=str(exc))
        LOG.error("source unavailable: %s: %s", url, exc)
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(int(cfg["seed"]))
    run = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    run.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=run / "prepare_meeting.log")
    (run / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    raw = ROOT / cfg["paths"]["raw_dir"]
    tasks = []
    for filename in cfg["sources"]["npinter"]["files"]:
        tasks.append((cfg["sources"]["npinter"]["base_url"] + "/" + filename, raw / "npinter" / filename))
    for key in ["physical_url", "info_url", "aliases_url"]:
        url = cfg["sources"]["string"][key]
        tasks.append((url, raw / "string" / url.rsplit("/", 1)[-1]))
    for url in cfg["sources"]["mirbase"]["urls"]:
        tasks.append((url, raw / "mirbase" / url.rsplit("/", 1)[-1]))
    tasks.append((cfg["sources"]["rna_fm"]["checkpoint_url"], ROOT / cfg["sources"]["rna_fm"]["checkpoint"]))
    tasks.append(("https://ogb.stanford.edu/docs/leader_linkprop/", raw / "ogb_leaderboard.html"))
    tasks.append(("https://raw.githubusercontent.com/snap-stanford/ogb/master/ogb/linkproppred/master.csv", raw / "ogb_master.csv"))
    with ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(lambda pair: download(*pair), tasks))
    for record in records:
        path = Path(record["path"])
        if record["status"] == "downloaded" and "npinter" in path.parts:
            try:
                with zipfile.ZipFile(path) as archive:
                    filename = next(name for name in archive.namelist() if name.endswith(".txt"))
                    out = path.parent / Path(filename).name
                    if not out.exists():
                        temporary = out.with_suffix(out.suffix + f".{os.getpid()}.part")
                        with archive.open(filename) as source, temporary.open("wb") as target:
                            while chunk := source.read(1024 * 1024):
                                target.write(chunk)
                        temporary.rename(out)
                    record["extracted_path"] = str(out)
            except Exception as exc:
                record["extraction_error"] = str(exc)
    (run / "sources.json").write_text(json.dumps(records, indent=2))
    (run / "links_report.txt").write_text("\n".join(f"{r['status']}: {r['url']}" for r in records) + "\n")
    (run / "summary.json").write_text(json.dumps({"status": "sources_prepared", "sources": records}, indent=2))
    print(json.dumps({"downloaded": sum(r["status"] == "downloaded" for r in records), "failed": sum(r["status"] == "failed" for r in records)}))


if __name__ == "__main__":
    main()
