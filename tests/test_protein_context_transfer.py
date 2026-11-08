from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import torch

from src.graph.protein_context import (build_transfer_protocol, exact_sequence_groups,
    induce_covered_graph, partition_sequence_groups, shuffle_bridges)
from src.models.protein_context import (ContextTeacher, SequenceStudent,
    bernoulli_distillation, context_structure, mean_adjacency)


def fixture_data() -> dict[str, np.ndarray]:
    rri = np.array([(i, (i + j) % 60) for i in range(60) for j in [1, 3]], dtype=np.int64)
    rri = np.unique(np.sort(rri, axis=1), axis=0)
    return {"rri": rri, "rpi": np.array([(i, 60 + i % 12) for i in range(60)]),
            "ppi": np.array([(60 + i, 60 + (i + 1) % 12) for i in range(12)]),
            "types": np.array([0] * 60 + [1] * 12), "subtypes": np.array(["rna"] * 60 + ["protein"] * 12)}


def experimental_config() -> dict:
    return {"train_frac": .75, "val_frac": .1, "cold_val_frac": .1, "cold_test_frac": .15,
            "message_passing_fraction": .7, "degree_bins": 2, "ranking_queries": 8,
            "ranking_negatives": 2, "ranking_degree_bins": 2, "bridge_swap_multiplier": 2}


def test_covered_induced_graph_remaps_domains_and_retains_isolates() -> None:
    data = {"rri": np.array([[0, 1], [1, 2]]), "rpi": np.array([[0, 3], [1, 4]]),
            "ppi": np.array([[3, 4]]), "types": np.array([0, 0, 0, 1, 1]),
            "subtypes": np.array(["rna"] * 3 + ["protein"] * 2)}
    result, ids = induce_covered_graph(data, np.array([True, False, True]), np.array([True, True]))
    np.testing.assert_array_equal(ids, [0, 2, 3, 4])
    assert result["rri"].shape == (0, 2)
    np.testing.assert_array_equal(result["rpi"], [[0, 2]])
    np.testing.assert_array_equal(result["ppi"], [[2, 3]])
    assert len(result["types"]) == 4


@pytest.mark.parametrize("fault", ["duplicate", "domain", "bounds", "mask"])
def test_induced_graph_rejects_invalid_input(fault: str) -> None:
    data = fixture_data()
    rmask, pmask = np.ones(60, dtype=bool), np.ones(12, dtype=bool)
    if fault == "duplicate":
        data["rri"] = np.concatenate([data["rri"], data["rri"][:1, ::-1]])
    elif fault == "domain":
        data["rpi"][0] = [0, 1]
    elif fault == "bounds":
        data["ppi"][0, 1] = 500
    else:
        rmask = rmask.astype(int)
    with pytest.raises(ValueError):
        induce_covered_graph(data, rmask, pmask)


def test_sequence_normalization_groups_duplicates_and_rejects_missing() -> None:
    resolved = {"0": {"sequence": " a c t\n"}, "3": {"sequence": "ACU"}, "7": {"sequence": "CGG"}}
    groups = exact_sequence_groups(resolved, np.array([0, 3, 7]))
    assert groups[0] == groups[1] != groups[2]
    inputs = exact_sequence_groups({"0": {"sequence": "ACUG"}, "1": {"sequence": "ACUA"}}, np.array([0, 1]), 3)
    assert inputs[0] == inputs[1]
    with pytest.raises(ValueError, match="no resolved sequence"):
        exact_sequence_groups(resolved, np.array([8]))


def test_identical_sequence_groups_never_cross_cold_partitions() -> None:
    data = fixture_data()
    groups = np.array([f"g{i // 2}" for i in range(60)])
    part = partition_sequence_groups(data["rri"], groups, 17, .1, .15)
    val, test = set(groups[part.val_nodes]), set(groups[part.test_nodes])
    warm = np.setdiff1d(np.arange(60), np.concatenate([part.val_nodes, part.test_nodes]))
    assert not val & test and not (val | test) & set(groups[warm])
    assert not np.isin(data["rri"][part.train], np.concatenate([part.val_nodes, part.test_nodes])).any()
    assert len(part.train) + len(part.val) + len(part.test) + len(part.dropped) == len(data["rri"])


def test_bridge_shuffle_changes_assignment_preserving_both_degree_sequences() -> None:
    edges = fixture_data()["rpi"]
    shuffled = shuffle_bridges(edges, 17, 2)
    for col in [0, 1]:
        np.testing.assert_array_equal(np.sort(edges[:, col]), np.sort(shuffled[:, col]))
    assert not np.array_equal(edges, shuffled)
    assert len(np.unique(shuffled, axis=0)) == len(edges)
    np.testing.assert_array_equal(shuffled, shuffle_bridges(edges, 17, 2))


@pytest.mark.parametrize("split", ["random", "cold_sequence"])
def test_full_protocol_disjointness_and_cold_auxiliary_exclusion(split: str) -> None:
    from scripts.run_protein_context_transfer import audit_protocol
    data = fixture_data()
    groups = np.array([f"g{i // 2}" for i in range(60)])
    arrays, metadata = build_transfer_protocol(data, groups, experimental_config(), split, 17)
    audit_protocol({**data, "sequence_groups": groups}, arrays)
    assert metadata["candidates"]["train"]["retained"] > 0
    again, _ = build_transfer_protocol(data, groups, experimental_config(), split, 17)
    for key in arrays:
        np.testing.assert_array_equal(arrays[key], again[key])


def test_mean_adjacency_direction_and_isolates() -> None:
    edges = np.array([[0, 2], [0, 3]])
    adj = mean_adjacency(edges, 4, torch.device("cpu"), directed=True)
    x = torch.tensor([[0.], [0.], [2.], [4.]])
    torch.testing.assert_close(torch.sparse.mm(adj, x), torch.tensor([[3.], [0.], [0.], [0.]]))


def test_gate_masks_absent_views_and_cold_nodes_get_only_sequence() -> None:
    protocol = {"message_rri": np.array([[0, 1]]), "message_rpi": np.array([[0, 3]]),
                "shuffled_rpi": np.array([[1, 3]]), "message_ppi": np.empty((0, 2), dtype=int)}
    structure = context_structure(protocol, 4, 3, torch.device("cpu"))
    model = ContextTeacher(5, 4, 8, 2, 0.).eval()
    rna, protein = torch.randn(3, 5), torch.randn(1, 4)
    z, weights = model.encode(rna, protein, structure)
    torch.testing.assert_close(weights[2], torch.tensor([1., 0., 0.]), rtol=0, atol=0)
    assert weights[1, 2] == 0
    torch.testing.assert_close(z[2], torch.relu(model.rna_projection(rna))[2])
    no_protein = ContextTeacher(5, 4, 8, 2, 0., protein_view=False).eval()
    no_protein.load_state_dict(model.state_dict())
    out_a, _ = no_protein.encode(rna, protein, structure)
    out_b, _ = no_protein.encode(rna, protein * 1000, structure)
    torch.testing.assert_close(out_a, out_b, rtol=0, atol=0)


def test_sequence_student_is_graph_free_symmetric_and_batch_independent() -> None:
    model = SequenceStudent(5, 8, 0.).eval()
    z = model.encode(torch.randn(6, 5))
    pairs = torch.tensor([[0, 1], [2, 5], [1, 4]])
    out = model.decoder(z, pairs)
    torch.testing.assert_close(out, model.decoder(z, pairs.flip(1)))
    torch.testing.assert_close(out, torch.cat([model.decoder(z, row[None]) for row in pairs]))
    with pytest.raises(TypeError):
        model.encode(torch.randn(6, 5), object())


def test_distillation_kl_matches_reference_and_detaches_teacher() -> None:
    student = torch.tensor([-3., 0., 2.], requires_grad=True)
    teacher = torch.tensor([2., -1., .5], requires_grad=True)
    t = 2.
    loss = bernoulli_distillation(student, teacher, t)
    reference = torch.distributions.kl_divergence(torch.distributions.Bernoulli(logits=teacher.detach() / t),
        torch.distributions.Bernoulli(logits=student / t)).mean() * t ** 2
    torch.testing.assert_close(loss, reference)
    loss.backward()
    assert teacher.grad is None
    assert student.grad is not None and torch.isfinite(student.grad).all()
    torch.testing.assert_close(bernoulli_distillation(student, student, t), torch.tensor(0.), atol=1e-6, rtol=0)


def test_protein_context_branch_receives_supervised_gradients() -> None:
    protocol = {"message_rri": np.array([[0, 1]]), "message_rpi": np.array([[0, 3], [1, 4]]),
                "shuffled_rpi": np.array([[0, 4], [1, 3]]), "message_ppi": np.array([[3, 4]])}
    model = ContextTeacher(5, 4, 12, 2, 0.)
    z, _ = model.encode(torch.randn(3, 5), torch.randn(2, 4), context_structure(protocol, 5, 3, torch.device("cpu")))
    loss = torch.nn.functional.binary_cross_entropy_with_logits(model.decoder(z, torch.tensor([[0, 1], [0, 2]])), torch.tensor([1., 0.]))
    loss.backward()
    assert model.protein_projection.weight.grad is not None
    assert model.protein_projection.weight.grad.abs().sum() > 0
    assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters())


def test_rna_scaling_does_not_fit_held_out_features() -> None:
    from scripts.run_protein_context_transfer import standardized_features
    data = {"rna_features": np.array([[0., 2.], [2., 4.], [1000., 2000.]], dtype=np.float32),
            "protein_features": np.array([[0., 2.], [2., 4.]], dtype=np.float32)}
    protocol = {"warm_nodes": np.array([0, 1]), "subtype_ids": np.array([0, 0, 0, 1, 1])}
    rna, _, record = standardized_features(data, protocol)
    np.testing.assert_allclose(rna[:2, :2], [[-1, -1], [1, 1]])
    assert record["rna_scaler_fit_nodes"] == 2


def test_validation_threshold_and_average_rank_metrics() -> None:
    from scripts.run_protein_context_transfer import prediction_metrics
    protocol = {"val_labels": np.array([1., 0.]), "test_labels": np.array([1., 0.]), "test_nodes": np.array([], dtype=int)}
    predictions = {"validation": np.array([.8, .2]), "test": np.array([.9, .1]),
                   "ranking_positive": np.array([1.]), "ranking_negative": np.array([[1., 1.]])}
    metrics = prediction_metrics(protocol, predictions)
    assert metrics["threshold"] == .8
    assert metrics["test"]["average_precision"] == 1.
    assert metrics["ranking"]["mrr"] == .5


def test_tiny_training_checkpoint_replay_includes_distilled_student(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.run_protein_context_transfer as runner
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    data = fixture_data()
    groups = np.array([f"g{i // 2}" for i in range(60)])
    arrays, metadata = build_transfer_protocol(data, groups, experimental_config(), "cold_sequence", 17)
    data["rna_features"] = np.random.default_rng(0).normal(size=(60, 5)).astype(np.float32)
    data["protein_features"] = np.random.default_rng(1).normal(size=(12, 4)).astype(np.float32)
    metadata["protocol_sha256"] = "test-only"
    cfg = {"run_name": "tiny", "paths": {"results_dir": "results"}, "design_file": "test-design",
        "training": {"device": "cpu", "hidden_dim": 8, "layers": 1, "dropout": .1, "lr": .001,
                     "epochs": 2, "min_epochs": 1, "patience": 1, "score_batch_size": 8, "train_pairs_per_epoch": 16},
        "smoke": {"epochs": 2, "validation_pairs_per_class": 2, "train_pairs_per_epoch": 8},
        "distillation": {"weight": .5, "temperature": 2.}}
    plan = {"config_sha256": "tiny-config", "code_sha256": {}}
    for name in ["fusion_gate", "student_protein"]:
        record = runner.train_one(cfg, plan, data, arrays, metadata, "cold_sequence", 17, name, False)
        assert record["status"] == "trained", record
        run = runner.run_directory(cfg, "cold_sequence", 17, name)
        assert not (run / "predictions.npz").exists()
        checkpoint = torch.load(run / "checkpoint.pt", weights_only=False)
        assert checkpoint["selected_by"] == "validation AP"
        assert record["best_epoch"] in {1, 2}


def test_final_verification_recomputes_all_metrics_and_predeclared_contrasts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    import scripts.run_protein_context_transfer as runner
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    data = fixture_data()
    data["sequence_groups"] = np.array([f"g{i // 2}" for i in range(60)])
    data["rna_features"] = np.random.default_rng(0).normal(size=(60, 5)).astype(np.float32)
    data["protein_features"] = np.random.default_rng(1).normal(size=(12, 4)).astype(np.float32)
    names = ["sequence_mlp", "rna_sage", "joint_sage", "fusion_mean", "fusion_gate", "fusion_no_protein",
             "fusion_shuffled", "student_rna", "student_protein", "student_shuffled"]
    cfg = {"run_name": "tiny_matrix", "paths": {"results_dir": "results"}, "design_file": "test-design",
        "training": {"device": "cpu", "hidden_dim": 8, "layers": 1, "dropout": .1, "lr": .001,
                     "epochs": 2, "min_epochs": 1, "patience": 1, "score_batch_size": 8, "train_pairs_per_epoch": 16},
        "distillation": {"weight": .5, "temperature": 2.},
        "experiments": {"models": names, "splits": ["cold_sequence"], "seeds": [17, 29]}}
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(cfg))
    plan = {"config_sha256": runner.digest(config_path), "config_path": "config.json",
            "code_sha256": {}, "files_sha256": {}, "jobs": []}
    suite = tmp_path / "results/runs/tiny_matrix"
    suite.mkdir(parents=True)
    np.savez_compressed(suite / "covered_inputs.npz", **data)
    for seed in cfg["experiments"]["seeds"]:
        arrays, metadata = build_transfer_protocol(data, data["sequence_groups"], experimental_config(), "cold_sequence", seed)
        folder = suite / "protocols" / f"cold_sequence_seed{seed}"
        folder.mkdir(parents=True)
        np.savez_compressed(folder / "protocol.npz", **arrays)
        metadata["protocol_sha256"] = runner.digest(folder / "protocol.npz")
        runner.write_json(folder / "protocol.json", metadata)
        for name in names:
            record = runner.train_one(cfg, plan, data, arrays, metadata, "cold_sequence", seed, name, False)
            assert record["status"] == "trained", record
            plan["jobs"].append({"split": "cold_sequence", "seed": seed, "model": name,
                                 "run": str(runner.run_directory(cfg, "cold_sequence", seed, name).relative_to(tmp_path))})
    report = runner.verify_all(cfg, plan, suite)
    assert report["status"] == "completed" and report["verification"] == "passed"
    assert report["full_runs"] == 20 and report["checkpoint_replays"] == 20
    assert len(report["paired_contrasts"]) == 5
    assert len(report["aggregates"]) == 10
    assert len(report["per_seed"]) == 20
