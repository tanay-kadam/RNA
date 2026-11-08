"""Recompute every completed expansion result without training or selecting tests."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import torch
import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.audit_meeting_results import recompute
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def audit_native_embedding(record: dict, protocol: dict) -> dict:
    """Verify every native budget and replay all saved prediction groups."""
    from sklearn.metrics import roc_auc_score
    checkpoint = Path(record["embedding_checkpoint"])
    assert digest(checkpoint) == record["embedding_sha256"]
    assert digest(Path(record["binary"])) == record["binary_sha256"]
    assert digest(Path(record["build_manifest"])) == record["build_manifest_sha256"]
    embeddings = np.load(checkpoint)
    assert np.isfinite(embeddings).all()
    if record.get("projection_sha256"):
        file = checkpoint.parent / "feature_projection.npz"
        assert digest(file) == record["projection_sha256"]
        saved = np.load(file)
        assert np.array_equal(saved["warm_nodes"], np.unique(protocol["train_positive"]))
    trials = record["native_trials"]
    values = []
    for trial in trials:
        assert trial["exit_code"] == 0
        file = Path(trial["embedding"])
        assert digest(file) == trial["embedding_sha256"]
        z = np.load(file)
        pairs = protocol["val_pairs"]
        scores = np.sum(z[pairs[:, 0]] * z[pairs[:, 1]], axis=1)
        value = float(roc_auc_score(protocol["val_labels"], scores))
        assert np.isclose(value, trial["validation_auroc"], atol=1e-12, rtol=0)
        values.append(value)
    selected = trials[int(np.argmax(values))]
    assert record["model_selection"]["selected_sample_millions"] == selected["sample_millions"]
    assert np.array_equal(embeddings, np.load(selected["embedding"]))
    predictions = dict(np.load(record["predictions"]))
    groups = {"validation": "val_pairs", "test_matched": "test_pairs", "test_uniform": "uniform_pairs",
              "ranking_positive": "ranking_positive", "ranking_negative": "ranking_negative"}
    for key, pair_key in groups.items():
        pairs = protocol[pair_key].reshape(-1, 2)
        actual = np.sum(embeddings[pairs[:, 0]] * embeddings[pairs[:, 1]], axis=1)
        assert np.array_equal(actual, predictions[key].reshape(-1)), (record["run_name"], key)
    return {"embedding_checkpoint_sha256": record["embedding_sha256"], "native_budgets_verified": len(trials),
            "prediction_groups_replayed": len(groups), "selected_sample_millions": selected["sample_millions"]}


def audit_ensemble(record: dict, protocol: dict) -> dict:
    """Recompute validation selection and all ensemble scores from frozen experts."""
    from sklearn.metrics import roc_auc_score
    file = Path(record["weights_checkpoint"])
    assert digest(file) == record["weights_sha256"]
    saved = np.load(file)
    weights = saved["weights"]
    trials_file = file.parent / "weight_trials.json"
    assert digest(trials_file) == record["trials_sha256"]
    trials = json.loads(trials_file.read_text())["trials"]
    assert len(trials) == record["adapter"]["trials"]
    selected = int(np.argmax([trial["validation_auroc"] for trial in trials]))
    assert selected + 1 == record["model_selection"]["best_trial"]
    assert np.array_equal(weights, trials[selected]["weights"])
    experts = []
    for expert in record["expert_artifacts"]:
        assert digest(Path(expert["summary"])) == expert["summary_sha256"]
        assert digest(Path(expert["predictions"])) == expert["predictions_sha256"]
        experts.append(dict(np.load(expert["predictions"])))
    if record["adapter"].get("expert_transform") == "sigmoid":
        from scipy.special import expit
        experts = [{key: expit(value) for key,value in expert.items()} for expert in experts]
    validation = np.stack([expert["validation"].reshape(-1) for expert in experts])
    assert np.array_equal(validation, saved["validation_reference"])
    if record["adapter"]["kind"] == "hyperf":
        from sklearn.metrics.pairwise import cosine_distances
        incidence = np.zeros((3, 2))
        for column, mask in enumerate([protocol["val_labels"] == 1, protocol["val_labels"] == 0]):
            distances = cosine_distances(validation[:,mask])
            for pair in np.argwhere((distances > 0) & (distances < .1)):
                incidence[pair, column] = 1
        assert np.array_equal(incidence, trials[0]["validation_incidence"])
        assert np.array_equal(weights, (incidence @ incidence.T).sum(axis=0))
    def ranked(reference, scores):
        reference = np.sort(reference)
        return 1 - (np.searchsorted(reference, scores, side="left") + np.searchsorted(reference, scores, side="right")) / (2 * len(reference))
    def combine(values, trial_weights):
        if record["adapter"]["kind"] == "relens":
            ranks = np.stack([ranked(reference, scores) for reference, scores in zip(validation, values)])
            return -np.average(ranks, weights=trial_weights, axis=0)
        return trial_weights @ values
    maximum_precision_difference = 0.
    for trial in trials:
        if record["adapter"]["kind"] == "elgnn":
            trial_weights = trial["weights"]
            objective_scores = trial_weights[0] * validation[0] + trial_weights[1] * validation[1] + trial_weights[2] * validation[2]
        else:
            objective_scores = combine(validation, np.asarray(trial["weights"]))
        value = roc_auc_score(protocol["val_labels"], objective_scores)
        assert np.isclose(value, trial["validation_auroc"], atol=1e-12, rtol=0)
        prediction_value = roc_auc_score(protocol["val_labels"], combine(validation, np.asarray(trial["weights"])))
        maximum_precision_difference = max(maximum_precision_difference, abs(value - prediction_value))
    groups = {"validation": "val_pairs", "test_matched": "test_pairs", "test_uniform": "uniform_pairs",
              "ranking_positive": "ranking_positive", "ranking_negative": "ranking_negative"}
    codes, scores = [], []
    n = len(protocol["types"])
    for key, pair_key in groups.items():
        codes.append(np.sort(protocol[pair_key].reshape(-1, 2), axis=1) @ np.array([n, 1]))
        scores.append(combine(np.stack([expert[key].reshape(-1) for expert in experts]), weights))
    unique, indexes = np.unique(np.concatenate(codes), return_index=True)
    canonical = np.concatenate(scores)[indexes]
    expected = dict(np.load(record["predictions"]))
    for (key, _), query_codes in zip(groups.items(), codes):
        actual = canonical[np.searchsorted(unique, query_codes)]
        assert np.allclose(actual, expected[key].reshape(-1), atol=1e-12, rtol=1e-12)
    return {"ensemble_weights_sha256": record["weights_sha256"], "validation_trials_verified": len(trials),
            "expert_predictions_verified": len(experts), "prediction_groups_replayed": len(groups),
            "maximum_selection_prediction_precision_auroc_difference": maximum_precision_difference,
            "precision_note": "ELGNN native search uses Python scalar times float32 expert arrays; stored mixtures use float64 weight-dot-products. Both computations are independently replayed."}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(4)
    suite = ROOT / "results/runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "audit.log")
    protocols = {}
    for folder in (ROOT / cfg["previous_suite"] / "protocols").iterdir():
        protocols[str(folder)] = dict(np.load(folder / "candidates.npz"))
        metadata = json.loads((folder / "protocol.json").read_text())
        assert digest(folder / "candidates.npz") == metadata["candidates_sha256"]
    paths = sorted(suite.parent.glob(cfg["run_name"] + "_*/summary.json"))
    records, checked_sources = [], set()
    for path in paths:
        r = json.loads(path.read_text())
        if r["status"] != "completed" or r["smoke"]:
            continue
        for name in ["links_report.txt", "resolved_config.yaml", "train.log"]:
            assert (path.parent / name).is_file()
        for file, sha in r["code_sha256"].items():
            if (file, sha) not in checked_sources:
                assert digest(ROOT / file) == sha, (r["run_name"], file)
                checked_sources.add((file, sha))
        metadata = json.loads((Path(r["protocol"]) / "protocol.json").read_text())
        assert r["protocol_sha256"] == metadata["candidates_sha256"]
        predictions = Path(r["predictions"])
        assert digest(predictions) == r["predictions_sha256"]
        recompute(protocols[r["protocol"]], dict(np.load(predictions)), r["metrics"])
        check = {"run_name": r["run_name"], "variant": r["variant"], "status": "passed", "summary_sha256": digest(path),
                 "predictions_sha256": r["predictions_sha256"], "protocol_sha256": r["protocol_sha256"]}
        if r.get("checkpoint"):
            checkpoint = Path(r["checkpoint"])
            assert digest(checkpoint) == r["checkpoint_sha256"]
            saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
            epochs = json.loads((path.parent / "history.json").read_text())["epochs"]
            best = int(np.argmax([e["validation_auroc"] for e in epochs])) + 1
            assert best == saved["best_epoch"] == r["model_selection"]["best_epoch"]
            assert len(epochs) == r["model_selection"]["stopped_epoch"]
            assert all(torch.isfinite(t).all() for t in saved["state_dict"].values() if t.is_floating_point())
            check["checkpoint_sha256"] = r["checkpoint_sha256"]
            check["validation_checkpoint_epoch"] = best
        if r.get("pretraining"):
            pretraining = r["pretraining"]
            assert digest(Path(pretraining["checkpoint"])) == pretraining["checkpoint_sha256"]
            assert digest(path.parent / "smtp_history.json") == pretraining["history_sha256"]
            history = json.loads((path.parent / "smtp_history.json").read_text())["steps"]
            assert len(history) == pretraining["steps"] == r["adapter"]["pretrain_steps"]
            assert all(np.isfinite(step["loss"]) for step in history)
            assert hashlib.sha256(protocols[r["protocol"]]["train_positive"].tobytes()).hexdigest() == pretraining["training_positive_pairs_sha256"]
            check["pretraining_steps_verified"] = len(history)
        if r.get("embedding_checkpoint"):
            check.update(audit_native_embedding(r, protocols[r["protocol"]]))
        if r.get("weights_checkpoint"):
            check.update(audit_ensemble(r, protocols[r["protocol"]]))
        records.append(check)
        if len(records) % 50 == 0:
            LOG.info("recomputed and verified %d completed runs", len(records))
    result = {"status": "passed_for_completed_snapshot", "completed_runs_verified": len(records), "records": records,
              "scope": "Recomputed all saved metrics and checked source/input protocol/prediction hashes and validation checkpoint selection. This snapshot does not claim unstarted variants are complete.",
              "checkpoint_replay_status": "pending_expansion_replays"}
    write_json(suite / "audit_snapshot.json", result)
    LOG.info("verified snapshot: %d completed full runs", len(records))
    print(json.dumps({k: result[k] for k in result if k != "records"}))


if __name__ == "__main__":
    main()
