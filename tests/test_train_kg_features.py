"""Tests for prepare_features: per-column standardization, has_sequence /
subtype wiring, and the norm-matched noRNAFM / structureOnly ablations.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.train_kg import (  # noqa: E402
    Bundle,
    _coverage_strata,
    _has_sequence_global,
    _permute_real_rows,
    _standardize_columns,
    _stratified_binary_metrics,
    prepare_features,
)


def test_standardize_columns_fits_only_on_masked_rows():
    x = np.array(
        [
            [0.0, 10.0],
            [2.0, 20.0],
            [4.0, 30.0],
            [100.0, -100.0],  # e.g. a no-sequence row; must not skew the fit
        ],
        dtype=np.float32,
    )
    mask = np.array([True, True, True, False])
    out = _standardize_columns(x, mask)
    assert np.allclose(out[mask].mean(axis=0), 0.0, atol=1e-5)
    assert np.allclose(out[mask].std(axis=0), 1.0, atol=1e-5)
    # the fit ignores row 3; confirm it's not simply the all-rows z-score
    all_rows_std = _standardize_columns(x, None)
    assert not np.allclose(out[mask], all_rows_std[mask])


def test_standardize_columns_guards_zero_variance_columns():
    x = np.ones((5, 3), dtype=np.float32)
    out = _standardize_columns(x, None)
    assert np.all(np.isfinite(out))


def test_permute_real_rows_preserves_norm_distribution_exactly():
    rng = np.random.default_rng(0)
    x = rng.standard_normal((10, 6)).astype(np.float32)
    mask = np.zeros(10, dtype=bool)
    mask[:6] = True
    real_norms_before = np.sort(np.linalg.norm(x[mask], axis=1))

    out = _permute_real_rows(x, mask, np.random.default_rng(1))

    real_norms_after = np.sort(np.linalg.norm(out[mask], axis=1))
    assert np.allclose(real_norms_before, real_norms_after)  # exact: same rows, reordered
    assert np.array_equal(out[~mask], x[~mask])  # no-sequence rows untouched


def _bundle_with_sequences(tmp_path: Path, rng: np.random.Generator) -> Bundle:
    integ = tmp_path / "integrated"
    integ.mkdir()
    subtypes = ["miRNA", "miRNA", "lncRNA", "lncRNA", "lncRNA", "miRNA"]
    lines = ["node_id\tname\tnode_kind\tnode_type\tfeat_row\tdegree\n"]
    for i, t in enumerate(subtypes):
        lines.append(f"r{i}\tr{i}\trna\t{t}\t{i}\t1\n")
    (integ / "nodes.tsv").write_text("".join(lines), encoding="utf-8")

    edge_lines = ["node_a\tnode_b\tedge_kind\trelation_id\trelation_index\tinteraction_class\n"]
    for i in range(len(subtypes) - 1):
        edge_lines.append(f"r{i}\tr{i+1}\trna_rna\tbinding\t0\tRNA-RNA interaction\n")
    (integ / "edges.tsv").write_text("".join(edge_lines), encoding="utf-8")

    rna_dim = 8
    features = rng.standard_normal((len(subtypes), rna_dim)).astype(np.float32) * 12.0
    has_sequence = np.array([1, 0, 1, 1, 0, 1], dtype=np.float32)
    features[has_sequence == 0] = 0.0
    np.save(integ / "rna_features.npy", features)
    np.save(integ / "rna_has_sequence.npy", has_sequence)
    np.save(integ / "relation_embeddings.npy", np.zeros((1, 4), dtype=np.float32))
    return Bundle(integ), rna_dim, has_sequence


def test_prepare_features_wires_has_sequence_and_subtype(tmp_path: Path):
    rng = np.random.default_rng(0)
    bundle, rna_dim, has_sequence = _bundle_with_sequences(tmp_path, rng)

    x_by_type, type_index, node_type, type_dims, rna_has_seq, rna_subtype = prepare_features(
        bundle, ablation="none", seed=0, device=torch.device("cpu")
    )

    assert type_dims["rna"] == rna_dim + 1
    assert x_by_type["rna"].shape == (len(has_sequence), rna_dim)
    assert torch.allclose(rna_has_seq, torch.tensor(has_sequence))
    no_seq_rows = ~has_sequence.astype(bool)
    assert torch.allclose(x_by_type["rna"][no_seq_rows], torch.zeros(no_seq_rows.sum(), rna_dim))
    # real rows are standardized (mean ~0, std ~1 across the real subset)
    real_rows = x_by_type["rna"][has_sequence.astype(bool)].numpy()
    assert np.allclose(real_rows.mean(axis=0), 0.0, atol=1e-4)
    assert np.allclose(real_rows.std(axis=0), 1.0, atol=1e-4)
    assert rna_subtype.shape == (len(has_sequence),)


def test_prepare_features_structure_only_zeroes_has_sequence(tmp_path: Path):
    rng = np.random.default_rng(1)
    bundle, rna_dim, _ = _bundle_with_sequences(tmp_path, rng)

    _, _, _, _, rna_has_seq, _ = prepare_features(
        bundle, ablation="structureOnly", seed=0, device=torch.device("cpu")
    )
    assert torch.count_nonzero(rna_has_seq).item() == 0


def test_prepare_features_no_rnafm_is_norm_matched(tmp_path: Path):
    rng = np.random.default_rng(2)
    bundle, rna_dim, has_sequence = _bundle_with_sequences(tmp_path, rng)

    x_none, *_ = prepare_features(bundle, ablation="none", seed=0, device=torch.device("cpu"))
    x_ablated, *_ = prepare_features(bundle, ablation="noRNAFM", seed=0, device=torch.device("cpu"))

    real_mask = has_sequence.astype(bool)
    real_norms = torch.linalg.norm(x_none["rna"][real_mask], dim=1)
    ablated_norms = torch.linalg.norm(x_ablated["rna"][real_mask], dim=1)

    real_mean, real_std = real_norms.mean().item(), real_norms.std().item()
    abl_mean, abl_std = ablated_norms.mean().item(), ablated_norms.std().item()
    assert abs(abl_mean - real_mean) / max(real_mean, 1e-8) < 0.10
    assert abs(abl_std - real_std) / max(real_std, 1e-8) < 0.10


def test_has_sequence_global_maps_feat_rows_to_global_node_ids(tmp_path: Path):
    rng = np.random.default_rng(3)
    bundle, _, has_sequence = _bundle_with_sequences(tmp_path, rng)
    out = _has_sequence_global(bundle)
    assert out.shape == (bundle.n,)
    # global node i's rna feat_row is i (by construction in _bundle_with_sequences).
    assert np.array_equal(out, has_sequence)


def test_coverage_strata_partitions_edges_by_endpoint_coverage():
    has_seq = np.array([1.0, 1.0, 0.0, 0.0], dtype=np.float32)
    u = np.array([0, 0, 2, 1], dtype=np.int64)
    v = np.array([1, 2, 3, 2], dtype=np.int64)
    strata = _coverage_strata(has_seq, u, v)
    assert strata["both_encoded"].tolist() == [True, False, False, False]
    assert strata["neither_encoded"].tolist() == [False, False, True, False]
    assert strata["exactly_one_encoded"].tolist() == [False, True, False, True]
    # every edge belongs to exactly one stratum
    stacked = np.stack(list(strata.values()))
    assert np.all(stacked.sum(axis=0) == 1)


def test_stratified_binary_metrics_reports_n_and_handles_empty_stratum():
    y = np.array([1, 0, 1, 0], dtype=np.float32)
    scores = np.array([0.9, 0.1, 0.8, 0.2], dtype=np.float32)
    strata = {
        "both_encoded": np.array([True, True, False, False]),
        "neither_encoded": np.array([False, False, False, False]),
    }
    out = _stratified_binary_metrics(y, scores, strata)
    assert out["both_encoded"]["n"] == 2
    assert out["both_encoded"]["auroc"] is not None
    assert out["neither_encoded"] == {"auroc": None, "auprc": None, "f1": None, "n": 0}
