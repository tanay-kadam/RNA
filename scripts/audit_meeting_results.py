"""Recompute saved scores, check partitions, and aggregate the meeting suite."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys

import networkx as nx
import numpy as np
from scipy.stats import rankdata
from sklearn.metrics import average_precision_score, f1_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from src.utils import get_logger, set_seed, setup_logging
from scripts.run_meeting_benchmark import HEURISTICS, TARGETS, digest, feature_matrix, load_inputs, training_graph, write_json

LOG = get_logger(__name__)


def pairs_set(pairs: np.ndarray) -> set[tuple[int, int]]:
    """Canonicalize undirected queries independently of their scored orientation."""
    return set(map(tuple, np.sort(pairs.reshape(-1, 2), axis=1).tolist()))


def independent_auc(labels: np.ndarray, scores: np.ndarray) -> float:
    """Compute Mann-Whitney AUROC with averaged ranks for score ties."""
    positive = labels == 1
    npos = int(positive.sum())
    nneg = len(labels) - npos
    return float((rankdata(scores)[positive].sum() - npos * (npos + 1) / 2) / (npos * nneg))


def independent_threshold(labels: np.ndarray, scores: np.ndarray) -> float:
    """Search every unique validation threshold using cumulative label counts."""
    order = np.argsort(scores, kind="stable")
    values, first = np.unique(scores[order], return_index=True)
    positive_before = np.concatenate([[0.], np.cumsum(labels[order])])[first]
    tp = labels.sum() - positive_before
    fp = len(labels) - first - tp
    fn = labels.sum() - tp
    f1 = 2 * tp / np.maximum(2 * tp + fp + fn, 1)
    return float(values[np.argmax(f1)])


def recompute(protocol: dict, saved: dict, recorded: dict) -> dict:
    """Verify every reported metric against the persisted prediction arrays."""
    optimum = independent_threshold(protocol["val_labels"], saved["validation"])
    threshold = recorded["threshold"]
    assert threshold in saved["validation"]
    assert np.isclose(f1_score(protocol["val_labels"], saved["validation"] >= optimum),
                      f1_score(protocol["val_labels"], saved["validation"] >= threshold), atol=1e-12)
    result = {}
    for key, labels in [("validation", protocol["val_labels"]), ("test_matched", protocol["test_labels"]), ("test_uniform", protocol["test_labels"])]:
        scores = saved[key]
        assert scores.shape == labels.shape and np.isfinite(scores).all()
        values = {"auroc": independent_auc(labels, scores),
                  "average_precision": float(average_precision_score(labels, scores)),
                  "f1_validation_threshold": float(f1_score(labels, scores >= threshold))}
        for metric, value in values.items():
            assert np.isclose(value, recorded[key][metric], atol=1e-10), (key, metric, value, recorded[key][metric])
        result[key] = values
    pos, neg = saved["ranking_positive"], saved["ranking_negative"]
    assert len(pos) == len(protocol["ranking_positive"])
    assert neg.shape == protocol["ranking_negative"].shape[:2]
    if len(pos):
        ranks = 1 + (neg > pos[:, None]).sum(1) + .5 * (neg == pos[:, None]).sum(1)
        ranking = {"mrr": float(np.mean(1 / ranks)), "hits_at_1": float(np.mean(ranks <= 1)), "hits_at_10": float(np.mean(ranks <= 10))}
        for metric, value in ranking.items():
            assert np.isclose(value, recorded["ranking"][metric], atol=1e-10)
        result["ranking"] = ranking
    return result


def audit_protocol(path: Path, data: dict) -> tuple[dict, dict]:
    """Check split disjointness, known positives, cold roles and candidate types."""
    metadata = json.loads((path / "protocol.json").read_text())
    p = dict(np.load(path / "candidates.npz"))
    assert digest(path / "candidates.npz") == metadata["candidates_sha256"]
    target = metadata["target"]
    known = pairs_set(data[target])
    positive_sets, negative_sets = {}, {}
    for group in ["train", "val", "test"]:
        pos = p[f"{group}_pairs"][p[f"{group}_labels"] == 1]
        neg = p[f"{group}_pairs"][p[f"{group}_labels"] == 0]
        positive_sets[group], negative_sets[group] = pairs_set(pos), pairs_set(neg)
        assert positive_sets[group] <= known
        assert not negative_sets[group] & known
        assert not np.any(neg[:, 0] == neg[:, 1])
        assert len(pos) == len(neg)
        assert np.array_equal(pos[:, 0], neg[:, 0])
        assert np.array_equal(p["types"][pos[:, 1]], p["types"][neg[:, 1]])
    for a, b in [("train", "val"), ("train", "test"), ("val", "test")]:
        assert not positive_sets[a] & positive_sets[b]
        assert not negative_sets[a] & negative_sets[b]
    train = pairs_set(p["train_positive"])
    dropped = pairs_set(p["dropped_positive"])
    assert not train & dropped
    assert len(p["train_positive"]) == len(train)
    assert not train & (positive_sets["val"] | positive_sets["test"])
    ranking = p["ranking_negative"]
    assert not pairs_set(ranking) & known
    assert np.all(ranking[:, :, 0] == p["ranking_positive"][:, 0, None])
    assert all(len(np.unique(row[:, 1])) == len(row) for row in ranking)
    assert not np.any(ranking[:, :, 0] == ranking[:, :, 1])
    assert np.all(p["types"][ranking[:, :, 1]] == p["types"][p["ranking_positive"][:, 1, None]])
    uniform_neg = p["uniform_pairs"][len(p["test_labels"]) // 2:]
    assert not pairs_set(uniform_neg) & known
    held = np.concatenate([p["val_nodes"], p["test_nodes"]])
    if len(held):
        assert not set(p["val_nodes"]) & set(p["test_nodes"])
        assert not np.isin(p["train_positive"], held).any()
        assert not np.isin(p["train_pairs"], held).any()
        for group, other in [("val", "test"), ("test", "val")]:
            assert not np.isin(p[f"{group}_pairs"], p[f"{other}_nodes"]).any()
            assert np.isin(p[f"{group}_pairs"], p[f"{group}_nodes"]).any(axis=1).all()
        assert not np.isin(ranking, p["val_nodes"]).any()
        for context in ["target_only", "joint", "joint_no_bridge"]:
            graph, _ = training_graph(data, target, context, p)
            assert not np.isin(graph, held).any()
    p["metadata"] = metadata
    result = {"protocol": path.name, "status": "passed", **metadata}
    return p, result


def checkpoint_check(record: dict, folder: Path) -> dict:
    """Ensure selected checkpoints match the first maximum in validation history."""
    if record["model"] in HEURISTICS:
        assert record["checkpoint"] is None
        return {"selection": "fixed heuristic"}
    checkpoint = Path(record["checkpoint"])
    assert checkpoint.is_file()
    history = json.loads((folder / "history.json").read_text())
    if checkpoint.suffix == ".npy":
        assert np.isfinite(np.load(checkpoint)).all()
        assert history["selection"] == "prespecified budget; no test selection"
        return {"selection": "fixed walk budget", "sha256": digest(checkpoint)}
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    unified = record["target"] == "multitask"
    metric = "macro_validation_auroc" if unified else "validation_auroc"
    scores = [r[metric] for r in history["epochs"]]
    best_epoch = int(np.argmax(scores)) + 1
    selection = record["model_selection"] if unified else record["metrics"]["model_selection"]
    assert best_epoch == saved["best_epoch"] == selection["best_epoch"]
    assert len(scores) == selection["stopped_epoch"]
    assert all(torch.isfinite(v).all() for v in saved["state_dict"].values() if v.is_floating_point())
    return {"selection": "validation maximum verified", "epoch": best_epoch, "sha256": digest(checkpoint)}


def aggregate(rows: list[dict], keys: list[str]) -> list[dict]:
    """Report all seeds with sample standard deviations, retaining raw values."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[k] for k in keys)].append(row)
    result = []
    measures = ["validation_auroc", "auroc", "average_precision", "f1", "uniform_auroc", "mrr", "hits_at_10", "elapsed_seconds"]
    for group, records in sorted(grouped.items()):
        assert sorted(r["seed"] for r in records) == [0, 1, 2]
        values = {metric: {"mean": float(np.mean([r[metric] for r in records])), "sd": float(np.std([r[metric] for r in records], ddof=1)),
                           "seeds": [float(r[metric]) for r in sorted(records, key=lambda r: r["seed"])]} for metric in measures}
        result.append({**dict(zip(keys, group)), "n": len(records), "metrics": values})
    return result


def flatten(record: dict, target: str, metrics: dict) -> dict:
    """Preserve run provenance beside each metric row."""
    return {"run_name": record["run_name"], "target": target, "split": record["split"], "context": record.get("context", "unified"),
            "model": record["model"], "seed": record["seed"], "validation_auroc": metrics["validation"]["auroc"],
            "auroc": metrics["test_matched"]["auroc"], "average_precision": metrics["test_matched"]["average_precision"],
            "f1": metrics["test_matched"]["f1_validation_threshold"], "uniform_auroc": metrics["test_uniform"]["auroc"],
            "mrr": metrics["ranking"]["mrr"], "hits_at_10": metrics["ranking"]["hits_at_10"], "elapsed_seconds": record["elapsed_seconds"]}


def graph_details(data: dict, cfg: dict) -> dict:
    """Describe PPI topology and the connected component gained from bridges."""
    nrna = int((data["types"] == 0).sum())
    result = {}
    for context, edges in [("rri", data["rri"]), ("ppi", data["ppi"]), ("disconnected_union", np.concatenate([data["rri"], data["ppi"]])),
                           ("joint", np.concatenate([data[k] for k in TARGETS]))]:
        graph = nx.Graph()
        graph.add_nodes_from(range(nrna) if context == "rri" else range(nrna, len(data["types"])) if context == "ppi" else range(len(data["types"])))
        graph.add_edges_from(edges)
        sizes = sorted(map(len, nx.connected_components(graph)), reverse=True)
        degrees = np.array([d for _, d in graph.degree()])
        result[context] = {"nodes": graph.number_of_nodes(), "edges": graph.number_of_edges(), "components": len(sizes),
                           "largest_component": sizes[0], "largest_component_fraction": sizes[0] / graph.number_of_nodes(),
                           "degree_quantiles": dict(zip(["min", "p25", "median", "p75", "p90", "p99", "max"], np.quantile(degrees, [0, .25, .5, .75, .9, .99, 1]).tolist())),
                           "mean_degree": float(degrees.mean()), "density": nx.density(graph)}
    with (ROOT / cfg["paths"]["processed_dir"] / "nodes.tsv").open() as handle:
        nodes = list(csv.DictReader(handle, delimiter="\t"))
    import gzip
    with gzip.open(ROOT / cfg["paths"]["raw_dir"] / "string/9606.protein.info.v12.0.txt.gz", "rt") as handle:
        names = {row["#string_protein_id"]: row["preferred_name"] for row in csv.DictReader(handle, delimiter="\t")}
    degree = Counter(data["ppi"].ravel().tolist())
    result["ppi"]["highest_degree_proteins"] = [{"id": nodes[i]["node_id"], "name": names.get(nodes[i]["node_id"], nodes[i]["node_id"]), "degree": int(d)} for i, d in degree.most_common(10)]
    result["rna_subtypes"] = dict(Counter(data["subtypes"][:nrna].tolist()))
    return result


def replay(record: dict, protocols: dict, data: dict, raw: np.ndarray, mask: np.ndarray, device: torch.device) -> dict:
    """Reload a selected checkpoint and independently reproduce saved logits."""
    from src.models.meeting_linkpred import MeetingPredictor, normalized_adjacency, structural_scores
    from src.models.author_linkpred import AuthorNCN, AuthorSketch
    import scipy.sparse as sp
    cfg = record["config"]
    t = cfg["training"]
    name = record["model"]
    target, split, seed = record["target"], record["split"], record["seed"]
    p = protocols[f"{target}_{split}_seed{seed}"]
    graph, relation = training_graph(data, target, record["context"], p)
    selected = [("validation", "val_pairs"), ("test_matched", "test_pairs"), ("ranking_positive", "ranking_positive")]
    saved = dict(np.load(record["predictions"]))
    if name in HEURISTICS:
        row, col = np.concatenate([graph[:, 0], graph[:, 1]]), np.concatenate([graph[:, 1], graph[:, 0]])
        adj = sp.csr_matrix((np.ones(len(row), dtype=np.float32), (row, col)), shape=(len(data["types"]), len(data["types"])))
        scores = {k: structural_scores(adj, p[key])[name] for k, key in selected}
    elif name in {"deepwalk", "node2vec"}:
        z = np.load(record["checkpoint"])
        scores = {k: (z[p[key][:, 0]] * z[p[key][:, 1]]).sum(1) for k, key in selected}
    else:
        x, _ = feature_matrix(raw, mask, data, p)
        xt = torch.as_tensor(x, device=device)
        ei = torch.as_tensor(np.concatenate([graph.T, graph[:, ::-1].T], axis=1), device=device)
        et = torch.as_tensor(np.concatenate([relation, relation]), device=device)
        nt = torch.as_tensor(p["types"], device=device)
        adj = normalized_adjacency(graph, len(x), device) if name == "gcn" else None
        if name == "ncn":
            model = AuthorNCN(ROOT, x.shape[1], t["hidden_dim"], t["layers"], t["dropout"]).to(device)
        elif name in {"buddy", "elph"}:
            known = np.concatenate([p[key].reshape(-1, 2) for key in ["train_pairs", "val_pairs", "test_pairs", "uniform_pairs", "ranking_positive", "ranking_negative"]])
            model = AuthorSketch(ROOT, name, xt, ei, known, t["hidden_dim"], t["dropout"], cfg["sketches"]).to(device)
        else:
            model = MeetingPredictor(name, len(x), x.shape[1], t["hidden_dim"], t["layers"], t["dropout"], 3, int(nt.max()) + 1).to(device)
        model.load_state_dict(torch.load(record["checkpoint"], map_location=device, weights_only=True)["state_dict"])
        model.eval()
        with torch.no_grad():
            z = model.encode(xt, ei, et, nt, adj)
            scores = {}
            for k, key in selected:
                scores[k] = np.concatenate([model.score(z, torch.as_tensor(p[key][start:start + t["batch_size"]], device=device), TARGETS[target]).cpu().numpy()
                                            for start in range(0, len(p[key]), t["batch_size"])])
    differences = {key: float(np.max(np.abs(score - saved[key]))) for key, score in scores.items()}
    assert all(np.allclose(scores[key], saved[key], atol=2e-5, rtol=2e-5) for key in scores), differences
    return {"run_name": record["run_name"], "status": "passed", "maximum_absolute_error": differences}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--replay-gpu", type=int, default=0)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(4)
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "audit.log")
    data, raw, mask = load_inputs(cfg)
    protocols, protocol_checks = {}, []
    for path in sorted((suite / "protocols").iterdir()):
        protocols[path.name], result = audit_protocol(path, data)
        protocol_checks.append(result)
    LOG.info("all %d protocols passed split/candidate checks", len(protocols))
    ex = cfg["experiments"]
    expected = set()
    for target in ["rri", "ppi"]:
        for split in ex["splits"]:
            for seed in ex["seeds"]:
                for context in ex["contexts"]:
                    for model in ex["models"] if context == "target_only" else ex["joint_models"]:
                        expected.add(f"{cfg['run_name']}_{target}_{split}_{context}_{model}_seed{seed}")
    for model in cfg["multitask"]["models"]:
        for seed in ex["seeds"]:
            expected.add(f"{cfg['run_name']}_multitask_random_{model}_seed{seed}")
    present = {p.parent.name for p in suite.parent.glob(cfg["run_name"] + "_*/summary.json") if not p.parent.name.endswith("_smoke")}
    assert present == expected, {"missing": sorted(expected - present), "extra": sorted(present - expected)}
    rows, records, checkpoints = [], [], []
    source_checks = set()
    for i, name in enumerate(sorted(expected)):
        folder = suite.parent / name
        r = json.loads((folder / "summary.json").read_text())
        assert r["status"] == "completed" and not r["smoke"]
        for artifact in ["links_report.txt", "train.log", "resolved_config.yaml"]:
            assert (folder / artifact).is_file()
        assert r["config"]["input_provenance"] == cfg["input_provenance"]
        for path, sha in r["code_sha256"].items():
            if (path, sha) not in source_checks:
                assert digest(ROOT / path) == sha, (path, "source changed since training")
                source_checks.add((path, sha))
        if r["target"] == "multitask":
            edges = np.concatenate([protocols[f"{target}_random_seed{r['seed']}"]["train_positive"] for target in TARGETS])
            relation = np.concatenate([np.full(len(protocols[f"{target}_random_seed{r['seed']}"]["train_positive"]), TARGETS[target]) for target in TARGETS])
            assert hashlib.sha256(edges.tobytes() + relation.tobytes()).hexdigest() == r["graph_sha256"]
            for target, metric in r["metrics"].items():
                p = protocols[f"{target}_random_seed{r['seed']}"]
                assert r["protocols"][target]["sha256"] == p["metadata"]["candidates_sha256"]
                file = Path(r["predictions"][target]["path"])
                assert digest(file) == r["predictions"][target]["sha256"]
                recompute(p, dict(np.load(file)), metric)
                rows.append(flatten(r, target, metric))
            assert np.isclose(r["macro_test_auroc"], np.mean([m["test_matched"]["auroc"] for m in r["metrics"].values()]))
        else:
            p = protocols[f"{r['target']}_{r['split']}_seed{r['seed']}"]
            assert r["protocol_sha256"] == p["metadata"]["candidates_sha256"]
            graph, relation = training_graph(data, r["target"], r["context"], p)
            assert hashlib.sha256(graph.tobytes() + relation.tobytes()).hexdigest() == r["graph_sha256"]
            assert digest(Path(r["predictions"])) == r["predictions_sha256"]
            recompute(p, dict(np.load(r["predictions"])), r["metrics"])
            rows.append(flatten(r, r["target"], r["metrics"]))
        checkpoints.append({"run_name": name, **checkpoint_check(r, folder)})
        records.append(r)
        if (i + 1) % 50 == 0:
            LOG.info("verified metrics/artifacts for %d/%d runs", i + 1, len(expected))
    aggregates = aggregate(rows, ["target", "split", "context", "model"])
    lookup = {(r["target"], r["split"], r["context"], r["model"], r["seed"]): r for r in rows}
    deltas = []
    for target in ["rri", "ppi"]:
        for split in ex["splits"]:
            for model in ex["joint_models"]:
                for base in ["target_only", "joint_no_bridge"]:
                    delta = {metric: [lookup[target, split, "joint", model, seed][metric] - lookup[target, split, base, model, seed][metric] for seed in ex["seeds"]]
                             for metric in ["auroc", "average_precision", "mrr"]}
                    deltas.append({"target": target, "split": split, "model": model, "contrast": "joint minus " + base,
                                   "metrics": {metric: {"mean": float(np.mean(v)), "sd": float(np.std(v, ddof=1)), "seeds": v} for metric, v in delta.items()}})
    device = torch.device(f"cuda:{args.replay_gpu}")
    replays = []
    for target, split in [("rri", "random"), ("ppi", "cold_node")]:
        for model in ex["models"]:
            r = next(r for r in records if r["target"] == target and r["split"] == split and r.get("context") == "target_only" and r["seed"] == 0 and r["model"] == model)
            replays.append(replay(r, protocols, data, raw, mask, device))
        for context in ["joint", "joint_no_bridge"]:
            for model in ["gcn", "sage", "rgcn", "hgt"]:
                r = next(r for r in records if r["target"] == target and r["split"] == split and r.get("context") == context and r["seed"] == 0 and r["model"] == model)
                replays.append(replay(r, protocols, data, raw, mask, device))
        LOG.info("checkpoint replay passed for %s/%s", target, split)
    winners = []
    for target in ["rri", "ppi"]:
        for split in ex["splits"]:
            candidates = [r for r in aggregates if r["target"] == target and r["split"] == split and r["context"] == "target_only"]
            winners.append(max(candidates, key=lambda r: r["metrics"]["validation_auroc"]["mean"]))
    output = {"suite": cfg["run_name"], "status": "passed", "completed_runs": len(records), "controlled_runs": 456, "unified_runs": 12,
              "prediction_task_records": len(rows), "protocol_checks": protocol_checks, "checkpoint_checks": checkpoints, "checkpoint_replays": replays,
              "source_checks": [dict(path=p, sha256=s) for p, s in sorted(source_checks)], "graph": graph_details(data, cfg),
              "aggregation": aggregates, "paired_deltas": deltas, "validation_selected_target_only_models": winners,
              "audit_scope": "All saved metrics recomputed; 15 protocols checked; 56 representative checkpoints/scorers replayed. This is an artifact audit by the implementing agent, not an independent scientific review."}
    write_json(suite / "audited_results.json", output)
    with (suite / "per_seed_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(suite / "audit_summary.json", {k: output[k] for k in ["suite", "status", "completed_runs", "controlled_runs", "unified_runs", "prediction_task_records", "audit_scope"]})
    LOG.info("PASSED: %d completed runs; %d task records; %d checkpoint/scorer replays", len(records), len(rows), len(replays))
    print(json.dumps(json.loads((suite / "audit_summary.json").read_text())))


if __name__ == "__main__":
    main()
