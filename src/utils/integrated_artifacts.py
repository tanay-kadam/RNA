"""Immutable manifests and bounded source retrieval for versioned studies."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import time
from typing import Any
import urllib.error
import urllib.request


def digest(path: Path) -> str:
    """Hash a file without loading large artifacts into memory."""
    value = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Atomically publish a complete JSON status document."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def disk_precheck(root: Path, minimum_gb: float) -> None:
    """Refuse allocations when the shared volume falls below the configured reserve."""
    free = shutil.disk_usage(root).free / 1e9
    if free < minimum_gb:
        raise RuntimeError(f"insufficient storage: {free:.2f} GB free, reserve {minimum_gb} GB")


def download_source(url: str, target: Path, timeout: int, minimum_gb: float) -> dict:
    """Retrieve a TLS-verified source and record cache-busting retries explicitly."""
    target.parent.mkdir(parents=True, exist_ok=True)
    receipt = target.with_suffix(target.suffix + ".receipt.json")
    if target.exists():
        if not receipt.exists():
            raise RuntimeError(f"unreceipted source exists: {target}")
        record = json.loads(receipt.read_text())
        if digest(target) != record["sha256"]:
            raise RuntimeError(f"source hash changed: {target}")
        return record
    disk_precheck(target.parent, minimum_gb)
    errors = []
    for attempt in range(4):
        effective = url if attempt == 0 else url + ("&" if "?" in url else "?") + f"retrieval={time.time_ns()}"
        headers = {"User-Agent": "ncRNA-KG-research/1.0", "Accept-Encoding": "identity"}
        if attempt % 2:
            headers["Range"] = "bytes=0-"
        try:
            request = urllib.request.Request(effective, headers=headers)
            partial = target.with_suffix(target.suffix + ".partial")
            with urllib.request.urlopen(request, timeout=timeout) as response, partial.open("wb") as handle:
                content_range = response.headers.get("Content-Range", "")
                if response.status == 206 and not content_range.startswith("bytes 0-"):
                    raise ValueError(f"partial source begins after zero: {content_range}")
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    disk_precheck(target.parent, minimum_gb)
                    handle.write(chunk)
                record = {"url": url, "effective_url": effective, "http_status": response.status,
                          "content_range": content_range, "content_type": response.headers.get("Content-Type"),
                          "retrieved_utc": datetime.now(timezone.utc).isoformat(), "prior_errors": errors}
            if not partial.stat().st_size:
                raise ValueError("empty download")
            if content_range:
                total = content_range.rsplit("/", 1)[-1]
                if total.isdigit() and partial.stat().st_size != int(total):
                    raise ValueError("incomplete ranged source")
            partial.replace(target)
            record.update(sha256=digest(target), bytes=target.stat().st_size)
            write_json(receipt, record)
            return record
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
    raise RuntimeError(f"source retrieval failed: {url}: {errors}")
