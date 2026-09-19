"""Guards for RNA-RNA training entrypoints (missing bundle / invalid cold splits)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.train_kg import Bundle, _require_bundle, build_split  # noqa: E402


def test_require_bundle_missing_dir(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="integrated bundle not found"):
        _require_bundle(tmp_path / "missing")


def test_require_bundle_incomplete(tmp_path: Path) -> None:
    integ = tmp_path / "integrated"
    integ.mkdir()
    (integ / "nodes.tsv").write_text("node_id\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="incomplete"):
        _require_bundle(integ)


def _mini_rna_bundle(tmp_path: Path) -> Bundle:
    integ = tmp_path / "integrated"
    integ.mkdir()
    (integ / "nodes.tsv").write_text(
        "node_id\tname\tnode_kind\tnode_type\tfeat_row\tdegree\n"
        "r1\tr1\trna\tmiRNA\t0\t1\n"
        "r2\tr2\trna\tmiRNA\t1\t1\n",
        encoding="utf-8",
    )
    (integ / "edges.tsv").write_text(
        "node_a\tnode_b\tedge_kind\trelation_id\trelation_index\tinteraction_class\n"
        "r1\tr2\trna_rna\tbinding\t0\tRNA-RNA interaction\n",
        encoding="utf-8",
    )
    np.save(integ / "rna_features.npy", np.zeros((2, 4), dtype=np.float32))
    np.save(integ / "relation_embeddings.npy", np.zeros((1, 4), dtype=np.float32))
    return Bundle(integ)


def test_cold_disease_rejected_on_rna_only_bundle(tmp_path: Path) -> None:
    bundle = _mini_rna_bundle(tmp_path)
    with pytest.raises(SystemExit, match="requires disease nodes"):
        build_split(bundle, "rna_rna", {"split": "cold_disease"}, seed=0)


def test_random_split_ok_on_rna_only_bundle(tmp_path: Path) -> None:
    bundle = _mini_rna_bundle(tmp_path)
    split, setting = build_split(
        bundle, "rna_rna",
        {"split": "random", "train_frac": 0.5, "val_frac": 0.25},
        seed=0,
    )
    assert setting == "random"
    assert len(split.train) + len(split.val) + len(split.test) == 1
