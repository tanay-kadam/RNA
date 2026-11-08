"""Encoder swaps must preserve row identity, training-only scaling and replay."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from scripts.run_rna_encoder_comparison import align_rows, replace_encoder


def test_shards_recover_node_order() -> None:
    expected = np.arange(15, dtype=np.float32).reshape(5, 3)
    actual = align_rows([(np.array([4, 0, 2]), expected[[4, 0, 2]]),
                         (np.array([3, 1]), expected[[3, 1]])], 5)
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize("ids", [[0, 0, 2], [0, 1], [0, 1, 3]])
def test_invalid_embedding_coverage_fails(ids: list[int]) -> None:
    with pytest.raises(ValueError, match="missing, duplicate or out of range"):
        align_rows([(np.array(ids), np.ones((len(ids), 2)))], 3)


def test_nonfinite_embeddings_fail() -> None:
    with pytest.raises(ValueError, match="invalid embedding"):
        align_rows([(np.arange(2), np.array([[1., 2.], [np.nan, 3.]]))], 2)


def test_scaling_ignores_heldout_values_and_preserves_unary_columns() -> None:
    original = np.arange(20, dtype=np.float32).reshape(4, 5)
    embeddings = np.array([[1., 7.], [3., 7.], [100., 9.], [-100., 12.]], dtype=np.float32)
    x, mean, std = replace_encoder(original, embeddings, np.array([0, 1]), 3)
    np.testing.assert_array_equal(mean, [2., 7.])
    np.testing.assert_array_equal(std, [1., 1.])
    np.testing.assert_array_equal(x[:, 2:], original[:, 3:])
    embeddings[2:] *= 100
    _, new_mean, new_std = replace_encoder(original, embeddings, np.array([0, 1]), 3)
    np.testing.assert_array_equal(mean, new_mean)
    np.testing.assert_array_equal(std, new_std)


@pytest.mark.parametrize("scores", [[.9, .5, .5, .1], [.5, .5, .5, .5], [.1, .2, .3, .4]])
def test_reference_ap_handles_tied_thresholds(scores: list[float]) -> None:
    from scripts.report_rna_encoder_comparison import reference_ap
    from sklearn.metrics import average_precision_score
    labels = np.array([1, 0, 1, 0])
    np.testing.assert_allclose(reference_ap(labels, np.array(scores)), average_precision_score(labels, scores), atol=1e-14)


def test_matched_training_selection_and_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import run_rna_encoder_comparison as runner
    from scripts import run_rna_cold_training as cold
    from scripts import run_protein_context_transfer as shared
    from scripts.develop_rna_pairing import filter_primary_pairs
    from src.graph.cold_training import expanded_protocol
    from src.graph.protein_context import build_transfer_protocol
    from src.models.rna_pairing import SeedEvidence
    import importlib.util

    spec = importlib.util.spec_from_file_location("comparison_fixture", Path(__file__).with_name("test_cold_training.py"))
    fixture_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture_module)
    data, _, ex, groups = fixture_module.fixture()
    data["sequence_groups"] = groups
    for module in [runner, cold, shared]:
        monkeypatch.setattr(module, "ROOT", tmp_path)
    cfg = {"run_name": "compare", "seed": 17, "source_run": "source", "covered_inputs": "covered.npz",
           "design_file": "design", "paths": {"results_dir": "results"}, "encoders": {"rna_fm": 1, "other": 1},
           "treatments": ["prefix"], "partitions": [17], "init_seeds": [11, 23],
           "experiments": {"dropout": 0.},
           "training": {"device": "cpu", "hidden": 8, "layers": 1, "lr": .001, "epochs": 2,
                        "min_epochs": 1, "patience": 1, "head_fraction": .25,
                        "score_batch_size": 16, "replay_batch_size": 5},
           "smoke": {"epochs": 1, "validation_pairs_per_class": 2},
           "evaluation": {"bootstrap_replicates": 5, "bootstrap_seed": 19}}
    (tmp_path / "config.json").write_text(json.dumps(cfg))
    np.savez_compressed(tmp_path / "covered.npz", **data)
    flags = np.array([i % 3 == 0 for i in range(60)], dtype=np.float32)
    sequences = ["ACGUACGU" if f else "UUUUCGUACGAGG" for f in flags]
    arms = [["ACGUACGU"] if f else [] for f in flags]
    bank = SeedEvidence(sequences, arms, 4, 3, 34)
    cohort = {tuple(map(int, r)) for r in data["rri"]}
    p, _ = build_transfer_protocol(data, groups, ex, "cold_sequence", 17)
    p = filter_primary_pairs(p, cohort)
    p, _ = expanded_protocol(data, p, cohort, 927, 2)
    features = {}
    for phase in ["legacy", "expanded", "val"]:
        pairs = p[phase + "_train_pairs"] if phase != "val" else p["val_pairs"]
        features[phase + "_observed"], features[phase + "_decoys"] = bank.features(pairs)
    source = tmp_path / "source/partitions/17"
    source.mkdir(parents=True)
    np.savez_compressed(source / "protocol.npz", **p)
    observed, decoys = bank.features(p["test_pairs"])
    np.savez_compressed(source / "test_features.npz", observed=observed, decoys=decoys)
    jobs = []
    for encoder, dim in [("rna_fm", 10), ("other", 12)]:
        ccfg = runner.child_config(cfg, encoder, "prefix")
        folder = runner.suite_path(ccfg) / "partitions/17"
        folder.mkdir(parents=True)
        np.savez_compressed(folder / "protocol.npz", **p)
        np.savez_compressed(folder / "inputs.npz", x=np.random.default_rng(0).normal(size=(60, dim)).astype(np.float32), mature_flags=flags)
        np.savez_compressed(folder / "development_features.npz", **features)
        development = [runner.trial_job(cfg, 17, s) for s in cfg["init_seeds"]]
        plan = {"config_path": "config.json", "config_sha256": runner.digest(tmp_path / "config.json"),
                "code_sha256": {}, "files_sha256": {}, "development_jobs": development}
        runner.write_json(runner.suite_path(ccfg) / "plan.json", plan)
        for job in development:
            item = {"encoder": encoder, "treatment": "prefix", "trial": job}
            runner.train_one(cfg, item)
            jobs.append(item)
    suite = runner.suite_path(cfg)
    plan = {"jobs": jobs}
    runner.write_json(suite / "plan.json", plan)
    historical = [{**runner.trial_job(cfg, 17, s), "ap": .5} for s in cfg["init_seeds"]]
    runner.write_json(tmp_path / "source/verified_results.json", {"per_seed": historical})
    result = runner.evaluate(cfg, plan)
    assert result["checkpoint_replays"] == 4
    assert len(result["paired_contrasts"]) == 1
    assert len(result["historical_baseline_reproduction"]) == 2
    selection = json.loads((suite / "selection.json").read_text())
    assert len(selection["checkpoints"]) == 4
    for item in jobs:
        folder = cold.job_path(runner.child_config(cfg, item["encoder"], "prefix"), item["trial"])
        summary = json.loads((folder / "summary.json").read_text())
        assert summary["verification"]["cpu_reference"]
        assert summary["test_evaluated"]
