"""Inspect remote experiment prerequisites without launching training."""
from __future__ import annotations

import concurrent.futures
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys

import requests


def inspect_url(url: str) -> dict:
    try:
        with requests.get(url, stream=True, timeout=30) as response:
            first = next(response.iter_content(256), b"")
            return {"url": url, "status": response.status_code,
                    "size": response.headers.get("Content-Length"),
                    "type": response.headers.get("Content-Type"),
                    "magic": first[:10].hex()}
    except Exception as exc:
        return {"url": url, "error": str(exc)}


def main() -> None:
    import torch
    root = Path("/home/tkadam/rna_remote")
    sys.path.insert(0, str(root))
    from src.utils import set_seed
    set_seed(0)
    report = {"python": sys.version, "host": platform.node(),
              "torch": torch.__version__, "cuda": torch.cuda.is_available(),
              "packages": {name: importlib.util.find_spec(name) is not None
                           for name in ["ogb", "torch_geometric", "fm", "pytest", "yaml"]},
              "files": {}, "legacy_runs": []}
    for p in (root / "data").rglob("*"):
        if p.is_file():
            report["files"][str(p.relative_to(root))] = {
                "bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    for p in (root / "results/runs").glob("*/train_kg_summary.json"):
        record = json.loads(p.read_text())
        report["legacy_runs"].append({
            "path": str(p), "seed": record["seed"], "split": record["split"],
            "models": {name: result.get("test@degree_and_type_matched")
                       for name, result in record["results"].items()}})
    report["cached_rnafm"] = [str(p) for p in Path("/tmp/utrmar_rnafm_cache").rglob("*.pth")]
    urls = [
        "https://raw.githubusercontent.com/snap-stanford/ogb/master/ogb/linkproppred/master.csv",
        "https://ogb.stanford.edu/docs/leader_linkprop/",
        "https://www.mirbase.org/download/mature.fa.gz",
        "https://www.mirbase.org/download/hairpin.fa.gz",
        "http://bigdata.ibp.ac.cn/npinter5/download/file/lncRNA_interaction.txt.gz",
        "https://bigdata.ibp.ac.cn/npinter5/download/file/lncRNA_interaction.txt.gz",
        "https://stringdb-downloads.org/download/protein.links.v12.0/9606.protein.links.v12.0.txt.gz",
        "https://stringdb-downloads.org/download/protein.physical.links.v12.0/9606.protein.physical.links.v12.0.txt.gz",
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        report["network"] = list(pool.map(inspect_url, urls))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
