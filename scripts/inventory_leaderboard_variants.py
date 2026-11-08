"""Freeze every leaderboard entry and materialize bounded author source trees."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def parse_entries(page: str) -> list[dict]:
    """Retain every table row and its dataset, references and published values."""
    soup = BeautifulSoup(page, "html.parser")
    entries = []
    for heading in soup.find_all("h3"):
        if "Leaderboard for" not in heading.get_text():
            continue
        table = heading.find_next("table")
        if table is None:
            continue
        headers = [cell.get_text(" ", strip=True) for cell in table.find_all("th")]
        for index, tr in enumerate(table.find_all("tr")):
            cells = tr.find_all("td")
            if len(cells) < 6:
                continue
            raw = cells[1].get_text(" ", strip=True)
            name = raw.strip()
            if name.startswith("**") and name.endswith("**"):
                name = name[2:-2].strip()
            name = re.sub(r"\s+", " ", name)
            dataset = heading.get_text(" ", strip=True).removeprefix("Leaderboard for ")
            refs = [{"label": a.get_text(" ", strip=True), "url": a.get("href")} for a in tr.find_all("a") if a.get("href")]
            values = [cell.get_text(" ", strip=True) for cell in cells]
            identity = hashlib.sha256((dataset + "|" + str(index) + "|" + "|".join(values)).encode()).hexdigest()[:16]
            entries.append({"entry_id": identity, "dataset": dataset, "row_index": index, "method": name, "method_raw": raw,
                            "columns": dict(zip(headers, values)), "references": refs, "row_text": tr.get_text(" ", strip=True),
                            "status": "pending", "project_runs": [], "official_ogb_reproduction": False})
    return entries


def repository_url(url: str) -> tuple[str, str] | None:
    """Resolve a GitHub file/tree link to its immutable repository boundary."""
    match = re.match(r"https://github\.com/([^/]+)/([^/#?]+)", url)
    if match is None:
        return None
    owner, name = match.groups()
    name = name.removesuffix(".git")
    return f"https://github.com/{owner}/{name}.git", f"{owner}__{name}"


def materialize(url: str, folder: Path, cfg: dict) -> dict:
    """Fetch repository metadata and selected code files without datasets/weights."""
    started = time.time()
    timeout = cfg["timeout_seconds"]
    record = {"url": url, "path": str(folder), "status": "fetching"}
    try:
        if not (folder / ".git").exists():
            process = subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--no-checkout", url, str(folder)], capture_output=True, text=True, timeout=timeout)
            if process.returncode:
                raise RuntimeError(process.stderr[-4000:])
        commit = subprocess.check_output(["git", "-C", str(folder), "rev-parse", "HEAD"], text=True, timeout=30).strip()
        paths = subprocess.check_output(["git", "-C", str(folder), "ls-tree", "-r", "--name-only", "HEAD"], text=True, timeout=30).splitlines()
        selected = [p for p in paths if Path(p).suffix.lower() in cfg["materialize_suffixes"] or Path(p).name in cfg["materialize_names"]]
        for start in range(0, len(selected), 100):
            process = subprocess.run(["git", "-C", str(folder), "checkout", "HEAD", "--", *selected[start:start + 100]], capture_output=True, text=True, timeout=timeout)
            if process.returncode:
                raise RuntimeError(process.stderr[-4000:])
        hashes = {p: hashlib.sha256((folder / p).read_bytes()).hexdigest() for p in selected if (folder / p).is_file()}
        record.update(status="source_ready", commit=commit, tree_paths=paths, materialized_files=hashes)
    except Exception as exc:
        record.update(status="source_fetch_failed", error=str(exc))
    record["elapsed_seconds"] = time.time() - started
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--inventory-only", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / "results/runs" / cfg["run_name"]
    suite.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=suite / "inventory.log")
    page_path = suite / "leaderboard.html"
    if not page_path.exists():
        response = requests.get(cfg["leaderboard_url"], timeout=60)
        response.raise_for_status()
        page_path.write_text(response.text)
    entries = parse_entries(page_path.read_text())
    if not entries:
        raise RuntimeError("no leaderboard rows parsed")
    grouped = {}
    repos = {}
    for entry in entries:
        group = grouped.setdefault(entry["method"], {"method": entry["method"], "entry_ids": [], "code_urls": [], "status": "pending"})
        group["entry_ids"].append(entry["entry_id"])
        for ref in entry["references"]:
            if ref["label"].lower() == "code":
                group["code_urls"].append(ref["url"])
                repo = repository_url(ref["url"])
                if repo:
                    repos[repo[0]] = repo[1]
    for group in grouped.values():
        group["code_urls"] = sorted(set(group["code_urls"]))
    inventory = {"run_name": cfg["run_name"], "snapshot_utc": datetime.now(timezone.utc).isoformat(), "url": cfg["leaderboard_url"],
                 "snapshot_sha256": hashlib.sha256(page_path.read_bytes()).hexdigest(), "entry_count": len(entries), "named_variant_count": len(grouped),
                 "repository_count": len(repos), "entries": entries, "variants": list(grouped.values())}
    (suite / "inventory.json").write_text(json.dumps(inventory, indent=2))
    (suite / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    (suite / "links_report.txt").write_text(f"{len(entries)} leaderboard rows; {len(grouped)} named variants; {len(repos)} source repositories.\n")
    LOG.info("Frozen %d entries, %d named variants, %d source repositories", len(entries), len(grouped), len(repos))
    sources_path = suite / "author_sources.json"
    sources = json.loads(sources_path.read_text()) if sources_path.exists() else {}
    if not args.inventory_only:
        with ThreadPoolExecutor(max_workers=cfg["sources"]["workers"]) as pool:
            jobs = {pool.submit(materialize, url, ROOT / cfg["sources"]["directory"] / name, cfg["sources"]): url for url, name in repos.items()
                    if sources.get(url, {}).get("status") != "source_ready"}
            for future in as_completed(jobs):
                url = jobs[future]
                sources[url] = future.result()
                sources_path.write_text(json.dumps(sources, indent=2))
                LOG.info("%s: %s (%d/%d source records)", url, sources[url]["status"], len(sources), len(repos))
    summary = {"run_name": cfg["run_name"], "status": "in_progress", "entry_count": len(entries), "named_variant_count": len(grouped),
               "source_repositories_ready": sum(r["status"] == "source_ready" for r in sources.values()), "source_repository_total": len(repos),
               "variants_completed": 0, "note": "Source collection is not model testing; model training/evaluation coverage is recorded separately."}
    (suite / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
