"""Tiny on-disk cache for expensive idempotent computations.

We cache two things heavily:
    1. RNA sequences fetched from external APIs (keyed by canonical ID).
    2. RNA-FM and BioBERT embeddings (keyed by canonical ID + encoder config).

The cache is a flat directory of pickle files for simplicity and portability.
"""
from __future__ import annotations

import hashlib
import pickle
from pathlib import Path
from typing import Any, Optional


def save_pickle(obj: Any, path: Path | str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)


def load_pickle(path: Path | str) -> Any:
    with open(path, "rb") as f:
        return pickle.load(f)


class DiskCache:
    """A simple key-value cache that persists each entry as a pickle file.

    Keys are sha1-hashed strings; values are any picklable Python object.
    """

    def __init__(self, root: Path | str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
        return self.root / f"{digest}.pkl"

    def has(self, key: str) -> bool:
        return self._path(key).exists()

    def get(self, key: str, default: Any = None) -> Any:
        p = self._path(key)
        if not p.exists():
            return default
        try:
            return load_pickle(p)
        except Exception:
            return default

    def put(self, key: str, value: Any) -> None:
        save_pickle(value, self._path(key))

    def get_or_compute(self, key: str, compute_fn) -> Any:
        if self.has(key):
            return self.get(key)
        value = compute_fn()
        self.put(key, value)
        return value
