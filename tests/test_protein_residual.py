from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import torch

from src.models.protein_residual import (ProteinPaths, ProteinResidual, context_inputs,
    degree_preserving_shuffle, read_cdhit_clusters)


def test_cdhit_parser_and_exact_input_union(tmp_path: Path) -> None:
    path = tmp_path / "clusters.clstr"
    path.write_text(">Cluster 0\n0 30nt, >rna_0... *\n1 30nt, >rna_1... at 98%\n>Cluster 1\n0 30nt, >rna_2... *\n>Cluster 2\n0 30nt, >rna_3... *\n")
    groups = read_cdhit_clusters(path, 4, np.array(["x", "y", "z", "x"]))
    assert groups[0] == groups[1] == groups[3] and groups[0] != groups[2]
    with pytest.raises(ValueError, match="missing"):
        read_cdhit_clusters(path, 5, np.array(["x"] * 5))


def test_fast_shuffle_preserves_degrees_and_is_reproducible() -> None:
    edges = np.array([(i, 20 + i % 8) for i in range(20)])
    out = degree_preserving_shuffle(edges, 17, 2)
    assert not np.array_equal(out, edges)
    for c in [0, 1]:
        np.testing.assert_array_equal(np.sort(out[:, c]), np.sort(edges[:, c]))
    np.testing.assert_array_equal(out, degree_preserving_shuffle(edges, 17, 2))
    assert len(np.unique(out, axis=0)) == len(edges)


def test_protein_path_features_match_hand_calculation_and_are_symmetric() -> None:
    bridges = np.array([[0, 3], [0, 4], [1, 4], [2, 5]])
    ppi = np.array([[3, 4], [4, 5]])
    feature = ProteinPaths(bridges, ppi, 3, 3)
    pairs = np.array([[0, 1], [0, 2], [1, 2]])
    value, available = feature.features(pairs, 2)
    np.testing.assert_allclose(value[0, 0], np.log(2), rtol=1e-6)
    np.testing.assert_allclose(value[0, 1], np.log1p(.5), rtol=1e-6)
    assert value[1, 2] > 0 and available.all()
    reverse, _ = feature.features(pairs[:, ::-1], 1)
    np.testing.assert_allclose(value, reverse, rtol=1e-6)


def test_missing_protein_neighbors_have_no_path_mass() -> None:
    paths = ProteinPaths(np.array([[0, 2]]), np.empty((0, 2), dtype=int), 2, 1)
    x, available = paths.features(np.array([[0, 1]]), 1)
    np.testing.assert_array_equal(x, 0)
    np.testing.assert_array_equal(available, 0)


def test_null_normalization_and_reused_moments() -> None:
    observed = np.array([[4., 2., 0.]])
    null = np.array([[[1., 1., 0.]], [[3., 1., 0.]]])
    x, controls = context_inputs(observed, null, .1, 10.)
    np.testing.assert_allclose(x[0, 9:], [2 / np.sqrt(2), 10., 0.])
    np.testing.assert_allclose(controls[:, 0, 9], [-1 / np.sqrt(2), 1 / np.sqrt(2)])
    assert x.shape == (1, 12) and controls.shape == (2, 1, 12)
    with pytest.raises(ValueError):
        context_inputs(observed, null[:1], .1, 10.)


def test_residual_zero_initialization_and_exact_availability_fallback() -> None:
    model = ProteinResidual(5, 12, 8, 0.)
    base = torch.tensor([.5, -.5], requires_grad=True)
    pair = torch.randn(2, 5, requires_grad=True)
    context = torch.randn(2, 12)
    available = torch.tensor([1., 0.])
    torch.testing.assert_close(model(base, pair, context, available), base)
    with torch.no_grad():
        model.network[-1].bias.fill_(1.)
    output = model(base, pair, context, available)
    torch.testing.assert_close(output, torch.tensor([1.5, -.5]))
    output.sum().backward()
    assert base.grad is None and pair.grad is None
    assert model.network[-1].bias.grad.item() == 1.


def test_null_penalty_has_finite_parameter_gradients() -> None:
    model = ProteinResidual(5, 12, 8, .1)
    with torch.no_grad():
        model.network[-1].weight.fill_(.1)
    loss = model.correction(torch.randn(4, 5), torch.randn(4, 12), torch.ones(4)).square().mean()
    loss.backward()
    assert loss > 0 and all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters())


def test_known_partner_inference_never_imports_other_cold_group() -> None:
    from scripts.run_protein_residual import inference_protocol
    data = {"rpi": np.array([[0, 4], [1, 4], [2, 5], [3, 5]])}
    p = {"message_rpi": np.array([[0, 4], [1, 4]]), "val_nodes": np.array([2]), "test_nodes": np.array([3])}
    val = inference_protocol(p, data, "known_partners", "val")
    assert 2 in val["message_rpi"][:, 0] and 3 not in val["message_rpi"][:, 0]
    test = inference_protocol(p, data, "known_partners", "test")
    assert 3 in test["message_rpi"][:, 0] and 2 not in test["message_rpi"][:, 0]
    for phase in ["train", "val", "test"]:
        np.testing.assert_array_equal(inference_protocol(p, data, "isolated", phase)["message_rpi"], p["message_rpi"])


def test_tiny_complete_residual_matrix(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util
    import scripts.run_protein_residual as runner
    import scripts.run_protein_context_transfer as old
    from src.graph.protein_context import build_transfer_protocol
    spec = importlib.util.spec_from_file_location("transfer_fixture", Path(__file__).with_name("test_protein_context_transfer.py"))
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(old, "ROOT", tmp_path)
    data = fixture.fixture_data()
    data["rna_features"] = np.random.default_rng(0).normal(size=(60, 5)).astype(np.float32)
    data["protein_features"] = np.random.default_rng(1).normal(size=(12, 4)).astype(np.float32)
    data["sequence_groups"] = np.array([f"g{i // 2}" for i in range(60)])
    names = ["rna_sage", "joint_sage", "fusion_gate", "raw_residual", "null_features", "null_regularized", "shuffled_residual", "path_linear"]
    cfg = {"run_name": "tiny_residual", "paths": {"results_dir": "results"}, "design_file": "tiny",
        "experiments": {**fixture.experimental_config(), "seeds": [17, 29], "regimes": ["known_partners", "isolated"], "models": names},
        "training": {"device": "cpu", "threads": 1, "hidden_dim": 8, "layers": 1, "dropout": .1, "lr": .001,
                     "epochs": 2, "min_epochs": 1, "patience": 1, "train_pairs_per_epoch": 16, "score_batch_size": 8},
        "null_model": {"samples": 2, "penalty": 1., "sd_floor": .1, "clip": 10., "feature_batch_size": 8}}
    config = tmp_path / "config.json"
    config.write_text(json.dumps(cfg))
    suite = runner.suite_path(cfg)
    suite.mkdir(parents=True)
    np.savez_compressed(suite / "inputs.npz", **data)
    plan = {"config_path": "config.json", "config_sha256": runner.digest(config), "code_sha256": {}, "files_sha256": {}, "jobs": []}
    runner.write_json(suite / "plan.json", plan)
    for seed in [17, 29]:
        runner.prepare_seed(cfg, seed)
        for regime in cfg["experiments"]["regimes"]:
            for name in names:
                result = runner.train(cfg, regime, seed, name, False)
                assert result["status"] == "trained", result
                plan["jobs"].append({"seed": seed, "regime": regime, "model": name,
                    "run": str(runner.run_path(cfg, regime, seed, name).relative_to(tmp_path))})
    runner.write_json(suite / "plan.json", plan)
    report = runner.verify(cfg)
    assert report["full_runs"] == 32 and report["checkpoint_replays"] == 32
    for regime in ["isolated"]:
        rows = [r for r in report["per_seed"] if r["regime"] == regime]
        for seed in [17, 29]:
            base = next(r["ap"] for r in rows if r["seed"] == seed and r["model"] == "rna_sage")
            assert all(r["ap"] == base for r in rows if r["seed"] == seed and r["model"] not in {"joint_sage", "fusion_gate"})
