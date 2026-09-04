"""Minimal YAML config loader with 'defaults' composition.

We deliberately avoid a Hydra dependency to keep installation simple.  The
semantics we support are:

    defaults:
      data: data.yaml
      model: model.yaml
    <rest of the file>

When encountered, each file listed under `defaults` is loaded relative to the
current file's directory and merged (deep-merge) beneath the current file.
`model_override:` entries are deep-merged on top of `model:` if present.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Dict

import yaml


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = deepcopy(base)
    for k, v in override.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = deepcopy(v)
    return out


def merge_configs(*cfgs: Dict[str, Any]) -> Dict[str, Any]:
    merged: Dict[str, Any] = {}
    for c in cfgs:
        merged = _deep_merge(merged, c or {})
    return merged


def load_config(path: Path | str) -> Dict[str, Any]:
    """Load a YAML config, resolving `defaults:` by loading sibling files."""
    path = Path(path)
    with open(path, "r", encoding="utf-8") as f:
        raw: Dict[str, Any] = yaml.safe_load(f) or {}

    resolved: Dict[str, Any] = {}
    defaults = raw.pop("defaults", {}) or {}
    for key, fname in defaults.items():
        child_path = path.parent / fname
        resolved[key] = load_config(child_path)

    overrides = {k: v for k, v in raw.items() if not k.endswith("_override")}
    resolved = _deep_merge(resolved, overrides)

    override = raw.get("model_override")
    if override and "model" in resolved:
        resolved["model"] = _deep_merge(resolved["model"], override)

    return resolved
