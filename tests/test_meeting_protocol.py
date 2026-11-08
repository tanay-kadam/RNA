from __future__ import annotations

from pathlib import Path

import numpy as np

from scripts.run_meeting_benchmark import evaluate, feature_matrix, prepare_target, structural_cache, training_graph


def ring(start: int, size: int) -> np.ndarray:
    ids = np.arange(start, start + size)
    return np.stack([ids, np.roll(ids, 1)], axis=1)


def test_saved_protocol_cold_training_and_auxiliary_structure_exclude_held_nodes(tmp_path: Path) -> None:
    data = {"rri": ring(0, 40), "ppi": ring(40, 40), "rpi": np.stack([np.arange(40), np.arange(40, 80)], axis=1),
            "types": np.array([0] * 40 + [1] * 40), "subtypes": np.array(["rna"] * 40 + ["protein"] * 40)}
    cfg = {"experiments": {"train_frac": .85, "val_frac": .05, "cold_val_frac": .1, "cold_test_frac": .1,
                          "degree_bins": 5, "ranking_queries": 5, "ranking_negatives": 2, "ranking_degree_bins": 2}}
    protocol = prepare_target(cfg, data, "rri", "cold_node", 0, tmp_path)
    held = set(protocol["val_nodes"]) | set(protocol["test_nodes"])
    assert not held.intersection(protocol["train_pairs"].ravel())
    assert not set(protocol["test_nodes"]).intersection(protocol["val_pairs"].ravel())
    assert not set(protocol["val_nodes"]).intersection(protocol["test_pairs"].ravel())
    joint, _ = training_graph(data, "rri", "joint", protocol)
    assert not held.intersection(joint.ravel())
    no_bridge, rel = training_graph(data, "rri", "joint_no_bridge", protocol)
    assert 1 not in rel
    assert len(no_bridge) < len(joint)
    cache = structural_cache(data, protocol)
    import hashlib
    score = lambda pairs: cache[hashlib.sha256(pairs.tobytes()).hexdigest()]["common_neighbor"]
    result = evaluate(score, protocol, tmp_path)
    assert result["test_matched"]["auroc"] == .5
    assert result["ranking"]["mrr"] == .5
    assert (tmp_path / "predictions.npz").exists()


def test_scaler_does_not_fit_held_out_rna_features() -> None:
    raw = np.array([[0., 2.], [2., 4.], [100., 500.]], dtype=np.float32)
    data = {"types": np.array([0, 0, 0, 1])}
    protocol = {"train_positive": np.array([[0, 1]]), "types": np.array([0, 0, 0, 1]), "metadata": {"target": "rri"}}
    x, record = feature_matrix(raw, np.ones(3, dtype=bool), data, protocol)
    np.testing.assert_allclose(x[:2, :2], [[-1, -1], [1, 1]])
    assert record["scaler_fit_rna_nodes"] == 2


def test_scaler_does_not_fit_held_out_protein_features() -> None:
    raw = np.array([[0., 2.], [2., 4.], [4., 6.]], dtype=np.float32)
    data = {"types": np.array([0, 0, 0, 1, 1, 1]),
            "protein_features": np.array([[0., 2.], [2., 4.], [10000., 50000.]], dtype=np.float32),
            "protein_mask": np.ones(3, dtype=bool)}
    protocol = {"train_positive": np.array([[3, 4]]), "types": np.array([0, 0, 0, 1, 1, 1]), "metadata": {"target": "ppi"}}
    x, record = feature_matrix(raw, np.ones(3, dtype=bool), data, protocol)
    np.testing.assert_allclose(x[3:5, 2:4], [[-1, -1], [1, 1]])
    assert record["scaler_fit_protein_nodes"] == 2
