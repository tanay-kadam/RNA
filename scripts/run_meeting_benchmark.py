"""Run auditable target-only and joint RNA/PPI link-prediction experiments."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback
from typing import Callable

import numpy as np
import scipy.sparse as sp
from sklearn.metrics import average_precision_score, f1_score, precision_recall_curve, roc_auc_score
import torch
from torch import nn
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from src.graph.joint import average_ranks, partition_pairs, sample_candidates
from src.models.meeting_linkpred import MeetingPredictor, normalized_adjacency, structural_scores
from src.models.author_linkpred import AuthorNCN, AuthorSketch
from src.models.node_embeddings import Node2VecConfig, train_node_embeddings
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
TARGETS = {"rri": 0, "rpi": 1, "ppi": 2}
HEURISTICS = {"popularity", "common_neighbor", "adamic_adar", "resource_allocation", "jaccard"}


def digest(path: Path) -> str:
    """Hash files used for provenance and cache invalidation."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def write_json(path: Path, value: dict) -> None:
    """Atomically publish a run record."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False))
    temporary.replace(path)


def uniform_candidates(pos: np.ndarray, pool: np.ndarray, forbidden: set[tuple[int, int]],
                       cold: np.ndarray, seed: int) -> np.ndarray:
    """Draw one filtered random tail in the same node domain and cold role."""
    rng = np.random.default_rng(seed)
    cold_set = set(cold.tolist())
    result = []
    for a, b in pos:
        candidates = pool if not cold_set else pool[np.isin(pool, cold) == (b in cold_set)]
        for _ in range(10000):
            w = int(rng.choice(candidates))
            if w != a and tuple(sorted((int(a), w))) not in forbidden:
                result.append((int(a), w))
                break
        else:
            raise RuntimeError("uniform-negative pool exhausted")
    return np.array(result, dtype=np.int64)


def prepare_target(cfg: dict, data: dict, target: str, split_name: str, seed: int, suite: Path) -> dict:
    """Persist one target split and candidate protocol shared by every method."""
    ex = cfg["experiments"]
    n = len(data["types"])
    edges = data[target]
    pool = np.unique(edges)
    part = partition_pairs(edges, pool, split_name, seed, ex["train_frac"], ex["val_frac"],
                           ex["cold_val_frac"], ex["cold_test_frac"])
    held = np.concatenate([part.val_nodes, part.test_nodes])
    warm = pool[~np.isin(pool, held)]
    train = edges[part.train]
    deg = np.bincount(train.ravel(), minlength=n).astype(float)
    _, types = np.unique(data["subtypes"], return_inverse=True)
    forbidden = {tuple(sorted((int(a), int(b)))) for a, b in edges}
    out = suite / "protocols" / f"{target}_{split_name}_seed{seed}"
    out.mkdir(parents=True, exist_ok=True)
    design = {key: ex[key] for key in ["train_frac", "val_frac", "cold_val_frac", "cold_test_frac", "degree_bins", "ranking_queries", "ranking_negatives", "ranking_degree_bins"]}
    cache_key = hashlib.sha256(edges.tobytes() + data["subtypes"].tobytes() + json.dumps(design, sort_keys=True).encode()
                               + f"{target}/{split_name}/{seed}/protocol-v2".encode()).hexdigest()
    if (out / "protocol.json").exists():
        previous = json.loads((out / "protocol.json").read_text())
        if previous.get("cache_key") == cache_key and digest(out / "candidates.npz") == previous["candidates_sha256"]:
            cached = dict(np.load(out / "candidates.npz"))
            cached.update(part=part, forbidden=forbidden, path=out, metadata=previous)
            return cached
    arrays = {"train_positive": train, "val_nodes": part.val_nodes, "test_nodes": part.test_nodes,
              "dropped_positive": edges[part.dropped], "degree": deg, "types": types}
    metadata = {"target": target, "split": split_name, "seed": seed, "cache_key": cache_key,
                "positive_counts": {"train": len(train), "val": len(part.val), "test": len(part.test), "dropped_cross_cold": len(part.dropped)},
                "cold_node_counts": {"val": len(part.val_nodes), "test": len(part.test_nodes)}, "candidates": {}}
    blocked = set(forbidden)
    negative_sets = {}
    for key, index, cold in [("train", part.train, np.array([], dtype=int)), ("val", part.val, part.val_nodes), ("test", part.test, part.test_nodes)]:
        allowed = warm if key == "train" else np.concatenate([warm, cold]) if split_name == "cold_node" else pool
        pos, negatives, counts = sample_candidates(edges[index], types, deg, blocked, allowed, cold,
            1, seed + {"train": 100, "val": 200, "test": 300}[key], ex["degree_bins"])
        if len(pos) == 0:
            raise RuntimeError(f"No valid classification examples for {target}/{split_name}/{key}")
        arrays[f"{key}_pairs"] = np.concatenate([pos, negatives[:, 0]])
        arrays[f"{key}_labels"] = np.concatenate([np.ones(len(pos)), np.zeros(len(pos))]).astype(np.float32)
        metadata["candidates"][key] = counts
        negative_sets[key] = {tuple(sorted((int(a), int(b)))) for a, b in negatives[:, 0]}
        if key == "test":
            uniform = uniform_candidates(pos, allowed, blocked, cold, seed + 400)
            arrays["uniform_pairs"] = np.concatenate([pos, uniform])
            rng = np.random.default_rng(seed + 500)
            queries = edges[index]
            if len(queries) > ex["ranking_queries"]:
                queries = queries[rng.choice(len(queries), ex["ranking_queries"], replace=False)]
            rp, rn, counts = sample_candidates(queries, types, deg, blocked, allowed, cold,
                ex["ranking_negatives"], seed + 600, ex["ranking_degree_bins"])
            arrays["ranking_positive"], arrays["ranking_negative"] = rp, rn
            metadata["candidates"]["ranking"] = counts
        blocked.update(negative_sets[key])
    metadata["negative_overlap"] = {f"{a}_{b}": len(negative_sets[a] & negative_sets[b])
                                    for a, b in [("train", "val"), ("train", "test"), ("val", "test")]}
    assert not any(metadata["negative_overlap"].values())
    np.savez_compressed(out / "candidates.npz", **arrays)
    metadata["candidates_sha256"] = digest(out / "candidates.npz")
    metadata["degree_bins"] = ex["degree_bins"]
    metadata["ranking_degree_bins"] = ex["ranking_degree_bins"]
    metadata["degree_ties"] = "equal degrees remain in the same bin"
    metadata["ranking_ties"] = "average optimistic/pessimistic rank"
    write_json(out / "protocol.json", metadata)
    arrays.update(part=part, forbidden=forbidden, path=out, metadata=metadata)
    return arrays


def training_graph(data: dict, target: str, context: str, protocol: dict) -> tuple[np.ndarray, np.ndarray]:
    """Assemble structure, excluding every evaluation-cold node from auxiliaries."""
    chunks, relations = [protocol["train_positive"]], [np.full(len(protocol["train_positive"]), TARGETS[target])]
    if context != "target_only":
        held = np.concatenate([protocol["val_nodes"], protocol["test_nodes"]])
        for kind in TARGETS:
            if kind == target or (kind == "rpi" and context == "joint_no_bridge"):
                continue
            edges = data[kind]
            edges = edges[~np.isin(edges, held).any(axis=1)]
            chunks.append(edges)
            relations.append(np.full(len(edges), TARGETS[kind]))
    return np.concatenate(chunks).astype(np.int64), np.concatenate(relations).astype(np.int64)


def feature_matrix(raw: np.ndarray, mask: np.ndarray, data: dict, protocol: dict) -> tuple[np.ndarray, dict]:
    """Fit sequence scaling only on encoded RNA nodes in the target training set."""
    nrna, n = len(raw), len(data["types"])
    observed = np.unique(protocol["train_positive"])
    fit = observed[(observed < nrna)]
    if protocol["metadata"]["target"] == "ppi":
        # All held-out PPI entities are proteins. RNA reference features are
        # available equally in every context, including the isolated control.
        fit = np.arange(nrna)
    fit = fit[mask[fit]]
    mean = raw[fit].mean(axis=0) if len(fit) else np.zeros(raw.shape[1])
    std = raw[fit].std(axis=0) if len(fit) else np.ones(raw.shape[1])
    std[std < 1e-6] = 1.
    protein = data.get("protein_features")
    protein_dim = protein.shape[1] if protein is not None else 0
    type_offset = raw.shape[1] + protein_dim
    x = np.zeros((n, type_offset + int(protocol["types"].max()) + 2 + int(protein is not None)), dtype=np.float32)
    if len(fit):
        x[:nrna, :raw.shape[1]] = (raw - mean) / std
        x[:nrna, :raw.shape[1]][~mask] = 0.
        x[:nrna, -2 if protein is not None else -1] = mask
    protein_fit_count = 0
    if protein is not None:
        protein_mask = data["protein_mask"]
        pfit = observed[observed >= nrna] - nrna if protocol["metadata"]["target"] in {"ppi", "multitask"} else np.arange(len(protein))
        pfit = pfit[protein_mask[pfit]]
        protein_fit_count = len(pfit)
        if len(pfit):
            pmean, pstd = protein[pfit].mean(axis=0), protein[pfit].std(axis=0)
            pstd[pstd < 1e-6] = 1.
            x[nrna:, raw.shape[1]:type_offset] = (protein - pmean) / pstd
            x[nrna:, raw.shape[1]:type_offset][~protein_mask] = 0.
            x[nrna:, -1] = protein_mask
    x[np.arange(n), type_offset + protocol["types"]] = 1.
    return x, {"scaler_fit_rna_nodes": len(fit), "sequence_features_used": bool(len(fit)),
               "scaler_fit_node_sha256": hashlib.sha256(fit.tobytes()).hexdigest(),
               "scaler_fit_protein_nodes": protein_fit_count, "protein_feature_dimension": protein_dim}


def metrics(protocol: dict, val_scores: np.ndarray, test_scores: np.ndarray,
            uniform_scores: np.ndarray, rank_positive: np.ndarray, rank_negative: np.ndarray) -> dict:
    """Select the classification threshold on validation and average ranking ties."""
    precision, recall, thresholds = precision_recall_curve(protocol["val_labels"], val_scores)
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    threshold = float(thresholds[int(np.argmax(f1))]) if len(thresholds) else 0.
    def binary(labels: np.ndarray, scores: np.ndarray) -> dict:
        return {"auroc": float(roc_auc_score(labels, scores)),
                "average_precision": float(average_precision_score(labels, scores)),
                "f1_validation_threshold": float(f1_score(labels, scores >= threshold)),
                "n_positive": int(labels.sum()), "n_negative": int((1 - labels).sum())}
    result = {"validation": binary(protocol["val_labels"], val_scores),
              "test_matched": binary(protocol["test_labels"], test_scores),
              "test_uniform": binary(protocol["test_labels"], uniform_scores), "threshold": threshold}
    if len(rank_positive):
        ranks = average_ranks(rank_positive, rank_negative)
        result["ranking"] = {"mrr": float((1 / ranks).mean()), "hits_at_1": float((ranks <= 1).mean()),
                             "hits_at_10": float((ranks <= 10).mean()), "queries": len(ranks),
                             "negatives_per_query": rank_negative.shape[1], "ties": "average rank"}
    else:
        result["ranking"] = {"status": "no_queries_with_full_candidate_pool"}
    return result


def evaluate(score: Callable[[np.ndarray], np.ndarray], protocol: dict, run: Path) -> dict:
    """Save every score used in the reported test metrics."""
    val = score(protocol["val_pairs"])
    test = score(protocol["test_pairs"])
    uniform = score(protocol["uniform_pairs"])
    rp, rn = protocol["ranking_positive"], protocol["ranking_negative"]
    rank_pos = score(rp) if len(rp) else np.array([])
    rank_neg = score(rn.reshape(-1, 2)).reshape(rn.shape[:2]) if len(rn) else np.empty((0, rn.shape[1]))
    np.savez_compressed(run / "predictions.npz", validation=val, test_matched=test, test_uniform=uniform,
                        ranking_positive=rank_pos, ranking_negative=rank_neg)
    return metrics(protocol, val, test, uniform, rank_pos, rank_neg)


def neural(name: str, cfg: dict, data: dict, protocol: dict, graph: np.ndarray,
           relations: np.ndarray, x: np.ndarray, run: Path, seed: int, smoke: bool) -> dict:
    """Train with fixed validation candidates and restore the selected checkpoint."""
    train_cfg = cfg["training"]
    device = torch.device("cuda")
    n = len(data["types"])
    xt = torch.as_tensor(x, device=device)
    edge_index = torch.as_tensor(np.concatenate([graph.T, graph[:, ::-1].T], axis=1), device=device)
    edge_types = torch.as_tensor(np.concatenate([relations, relations]), device=device)
    node_types = torch.as_tensor(protocol["types"], device=device)
    adjacency = normalized_adjacency(graph, n, device) if name == "gcn" else None
    if name == "ncn":
        model = AuthorNCN(ROOT, x.shape[1], train_cfg["hidden_dim"], train_cfg["layers"], train_cfg["dropout"]).to(device)
    elif name in {"buddy", "elph"}:
        known = np.concatenate([protocol[key].reshape(-1, 2) for key in ["train_pairs", "val_pairs", "test_pairs", "uniform_pairs", "ranking_positive", "ranking_negative"]])
        model = AuthorSketch(ROOT, name, xt, edge_index, known, train_cfg["hidden_dim"], train_cfg["dropout"], cfg["sketches"]).to(device)
    else:
        model = MeetingPredictor(name, n, x.shape[1], train_cfg["hidden_dim"], train_cfg["layers"],
                                 train_cfg["dropout"], 3, int(protocol["types"].max()) + 1).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=train_cfg["lr"])
    rng = np.random.default_rng(seed)
    target_relation = TARGETS[protocol["metadata"]["target"]]
    train_pairs, labels = protocol["train_pairs"], protocol["train_labels"]
    batch_size = train_cfg["batch_size"]
    history, best, state, best_epoch = [], -1., None, -1
    max_epochs = 2 if smoke else train_cfg["epochs"]

    def encode() -> torch.Tensor:
        return model.encode(xt, edge_index, edge_types, node_types, adjacency)

    def scorer(z: torch.Tensor):
        def score(pairs: np.ndarray) -> np.ndarray:
            scores = []
            with torch.no_grad():
                for start in range(0, len(pairs), batch_size):
                    pt = torch.as_tensor(pairs[start:start + batch_size], device=device)
                    scores.append(model.score(z, pt, target_relation).cpu().numpy())
            return np.concatenate(scores) if scores else np.array([], dtype=np.float32)
        return score

    for epoch in range(max_epochs):
        model.train()
        cap = min(len(labels), train_cfg["train_pairs_per_epoch"])
        indexes = rng.choice(len(labels), cap, replace=False)
        if smoke:
            indexes = indexes[:min(2048, len(indexes))]
        if name == "ncn":
            loss_total, steps = 0., 0
            for start in range(0, len(indexes), batch_size):
                batch = indexes[start:start + batch_size]
                pt = torch.as_tensor(train_pairs[batch], device=device)
                yt = torch.as_tensor(labels[batch], device=device)
                blocked = torch.cat([pt[:, 0] * n + pt[:, 1], pt[:, 1] * n + pt[:, 0]])
                keep = ~torch.isin(edge_index[0] * n + edge_index[1], blocked)
                optimizer.zero_grad()
                z = model.encode(xt, edge_index[:, keep], edge_types[keep], node_types, None)
                loss = nn.functional.binary_cross_entropy_with_logits(model.score(z, pt, target_relation), yt)
                loss.backward()
                optimizer.step()
                loss_total += float(loss.detach())
                steps += 1
            loss_value = loss_total / steps
        else:
            pt = torch.as_tensor(train_pairs[indexes], device=device)
            yt = torch.as_tensor(labels[indexes], device=device)
            optimizer.zero_grad()
            z = encode()
            loss = nn.functional.binary_cross_entropy_with_logits(model.score(z, pt, target_relation), yt)
            loss.backward()
            optimizer.step()
            loss_value = float(loss.detach())
        model.eval()
        with torch.no_grad():
            val_z = encode()
        val = float(roc_auc_score(protocol["val_labels"], scorer(val_z)(protocol["val_pairs"])))
        history.append({"epoch": epoch + 1, "train_loss": loss_value, "validation_auroc": val,
                        "optimizer_steps": steps if name == "ncn" else 1})
        if val > best:
            best, best_epoch = val, epoch + 1
            state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
        if epoch == 0 or (epoch + 1) % 10 == 0:
            LOG.info("%s epoch=%d loss=%.5f fixed_val_auroc=%.5f", name, epoch + 1, loss_value, val)
        if not smoke and epoch + 1 >= train_cfg["min_epochs"] and epoch + 1 - best_epoch >= train_cfg["patience"]:
            break
    if state is None:
        raise RuntimeError("training produced no finite validation checkpoint")
    model.load_state_dict(state)
    torch.save({"state_dict": state, "model": name, "best_epoch": best_epoch,
                "selected_by": "fixed validation AUROC", "protocol_sha256": protocol["metadata"]["candidates_sha256"]}, run / "checkpoint.pt")
    write_json(run / "history.json", {"epochs": history})
    model.eval()
    with torch.no_grad():
        z = encode()
    result = evaluate(scorer(z), protocol, run)
    result["model_selection"] = {"best_epoch": best_epoch, "best_validation_auroc": best,
                                 "stopped_epoch": len(history), "maximum_epochs": max_epochs}
    result["parameter_count"] = sum(p.numel() for p in model.parameters())
    return result


def run_one(name: str, cfg: dict, data: dict, protocol: dict, context: str, raw: np.ndarray,
            mask: np.ndarray, suite: Path, seed: int, smoke: bool, structural: dict | None = None) -> dict:
    """Execute one immutable, self-contained run or retain its failure record."""
    target, split_name = protocol["metadata"]["target"], protocol["metadata"]["split"]
    run_name = f"{cfg['run_name']}_{target}_{split_name}_{context}_{name}_seed{seed}" + ("_smoke" if smoke else "")
    run = ROOT / cfg["paths"]["results_dir"] / "runs" / run_name
    run.mkdir(parents=True, exist_ok=True)
    if (run / "summary.json").exists():
        previous = json.loads((run / "summary.json").read_text())
        if (previous.get("status") == "completed" and previous.get("protocol_sha256") == protocol["metadata"]["candidates_sha256"]
            and previous.get("config", {}).get("input_provenance") == cfg.get("input_provenance")):
            return previous
        raise RuntimeError(f"refusing to overwrite existing failed or mismatched run: {run}")
    setup_logging("INFO", log_file=run / "train.log")
    set_seed(seed)
    torch.cuda.reset_peak_memory_stats()
    started = time.time()
    graph, relations = training_graph(data, target, context, protocol)
    record = {"run_name": run_name, "status": "running", "model": name, "target": target, "split": split_name,
              "context": context, "seed": seed, "smoke": smoke, "device": torch.cuda.get_device_name(0),
              "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"), "torch": torch.__version__,
              "command": sys.argv, "host": platform.node(), "protocol": str(protocol["path"]),
              "protocol_sha256": protocol["metadata"]["candidates_sha256"], "graph_pairs": len(graph),
              "graph_sha256": hashlib.sha256(graph.tobytes() + relations.tobytes()).hexdigest(),
              "config": cfg, "checkpoint": None, "predictions": str(run / "predictions.npz"),
              "implementation": "repository adaptation; not an official OGB reproduction",
              "code_sha256": {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__), ROOT / "src/models/meeting_linkpred.py", ROOT / "src/graph/joint.py"]}}
    (run / "resolved_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    if name in {"ncn", "buddy", "elph"}:
        folder = ROOT / "third_party" / ("NeuralCommonNeighbor" if name == "ncn" else "subgraph-sketching")
        record["author_commit"] = subprocess.check_output(["git", "-C", str(folder), "rev-parse", "HEAD"], text=True).strip()
        record["implementation"] = "author implementation with project dataset/protocol adapter; not an OGB score reproduction"
        record["code_sha256"]["src/models/author_linkpred.py"] = digest(ROOT / "src/models/author_linkpred.py")
    (run / "links_report.txt").write_text(f"target={target}\ncontext={context}\ntraining_structure_pairs={len(graph)}\nprotocol={protocol['path']}\n")
    write_json(run / "summary.json", record)
    LOG.info("starting %s on %s; protocol=%s; graph_pairs=%d", run_name, record["device"], record["protocol_sha256"], len(graph))
    try:
        x, feature_record = feature_matrix(raw, mask, data, protocol)
        record["features"] = feature_record
        if name in HEURISTICS:
            if structural is None:
                raise RuntimeError("structural scores must be prepared once per protocol")
            def score(pairs: np.ndarray) -> np.ndarray:
                return structural[hashlib.sha256(pairs.tobytes()).hexdigest()][name]
            result = evaluate(score, protocol, run)
        elif name in {"deepwalk", "node2vec"}:
            t = cfg["training"]
            walk_cfg = Node2VecConfig(dim=t["hidden_dim"], walk_length=t["walk_length"], num_walks=t["num_walks"],
                window_size=t["walk_window"], epochs=1 if smoke else t["walk_epochs"], lr=t["walk_lr"],
                p=1. if name == "deepwalk" else .25, q=1. if name == "deepwalk" else 4., seed=seed,
                batch_size=t["batch_size"])
            active = np.unique(graph)
            local_graph = np.searchsorted(active, graph)
            local_z = train_node_embeddings(list(map(tuple, local_graph)), len(active), walk_cfg, torch.device("cuda"))
            z = np.zeros((len(data["types"]), walk_cfg.dim), dtype=np.float32)
            z[active] = local_z
            np.save(run / "embedding_checkpoint.npy", z)
            record["checkpoint"] = str(run / "embedding_checkpoint.npy")
            record["walk_config"] = walk_cfg.__dict__
            def score(pairs: np.ndarray) -> np.ndarray:
                return (z[pairs[:, 0]] * z[pairs[:, 1]]).sum(axis=1)
            result = evaluate(score, protocol, run)
            write_json(run / "history.json", {"fixed_unsupervised_epochs": walk_cfg.epochs, "selection": "prespecified budget; no test selection"})
        else:
            result = neural(name, cfg, data, protocol, graph, relations, x, run, seed, smoke)
            record["checkpoint"] = str(run / "checkpoint.pt")
        record.update(status="completed", metrics=result, elapsed_seconds=time.time() - started,
                      predictions_sha256=digest(run / "predictions.npz"),
                      peak_gpu_memory_mib=torch.cuda.max_memory_allocated() / (1024 ** 2))
        LOG.info("completed %s: matched AUROC=%.5f", run_name, result["test_matched"]["auroc"])
    except Exception as exc:
        record.update(status="failed", error=str(exc), traceback=traceback.format_exc(), elapsed_seconds=time.time() - started)
        LOG.exception("run failed: %s", run_name)
    finally:
        write_json(run / "summary.json", record)
        torch.cuda.empty_cache()
    return record


def structural_cache(data: dict, protocol: dict, context: str = "target_only") -> dict:
    """Compute exact heuristics on the full declared training context."""
    edges, _ = training_graph(data, protocol["metadata"]["target"], context, protocol)
    n = len(data["types"])
    row, col = np.concatenate([edges[:, 0], edges[:, 1]]), np.concatenate([edges[:, 1], edges[:, 0]])
    adj = sp.csr_matrix((np.ones(len(row), dtype=np.float32), (row, col)), shape=(n, n))
    cache = {}
    for key in ["val_pairs", "test_pairs", "uniform_pairs", "ranking_positive", "ranking_negative"]:
        pairs = protocol[key]
        cache[hashlib.sha256(pairs.tobytes()).hexdigest()] = structural_scores(adj, pairs.reshape(-1, 2))
    return cache


def load_inputs(cfg: dict) -> tuple[dict, np.ndarray, np.ndarray]:
    """Check encoder provenance and load exactly aligned RNA/protein features."""
    feature_dir = ROOT / cfg["features"]["out_dir"]
    coverage = json.loads((feature_dir / "feature_coverage.json").read_text())
    if coverage.get("rna_fm_used") is not True:
        raise SystemExit("verified RNA-FM coverage prerequisite failed")
    if digest(feature_dir / "rna_features.npy") != coverage["rna_features_sha256"]:
        raise SystemExit("RNA-FM feature hash mismatch")
    raw = np.load(feature_dir / "rna_features.npy")
    mask = np.load(feature_dir / "rna_has_sequence.npy")
    data = dict(np.load(ROOT / cfg["paths"]["processed_dir"] / "graph.npz"))
    pcov = json.loads((feature_dir / "protein_feature_coverage.json").read_text())
    if pcov.get("esm2_used") is not True or digest(feature_dir / "protein_features.npy") != pcov["features_sha256"]:
        raise SystemExit("verified protein-feature provenance prerequisite failed")
    data["protein_features"] = np.load(feature_dir / "protein_features.npy")
    data["protein_mask"] = np.load(feature_dir / "protein_has_sequence.npy")
    if len(raw) + len(data["protein_features"]) != len(data["types"]):
        raise SystemExit("RNA/protein feature rows do not match the graph")
    cfg["input_provenance"] = {"rna_features_sha256": coverage["rna_features_sha256"],
        "protein_features_sha256": pcov["features_sha256"],
        "rna_mask_sha256": digest(feature_dir / "rna_has_sequence.npy"),
        "protein_mask_sha256": digest(feature_dir / "protein_has_sequence.npy"),
        "graph_sha256": digest(ROOT / cfg["paths"]["processed_dir"] / "graph.npz")}
    return data, raw, mask


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--models", nargs="+")
    parser.add_argument("--targets", nargs="+", default=["rri", "ppi"], choices=["rri", "ppi"])
    parser.add_argument("--splits", nargs="+", choices=["random", "cold_node"])
    parser.add_argument("--seeds", nargs="+", type=int)
    parser.add_argument("--contexts", nargs="+", choices=["target_only", "joint", "joint_no_bridge"])
    args = parser.parse_args()
    shard_key = hashlib.sha256(json.dumps(vars(args), sort_keys=True).encode()).hexdigest()[:12]
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(int(cfg["seed"]))
    if not torch.cuda.is_available():
        raise SystemExit("CUDA is unavailable; refusing silent CPU fallback")
    torch.set_num_threads(cfg["training"]["threads"])
    data, raw, mask = load_inputs(cfg)
    cfg["runtime"] = {"cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"), "torch": str(torch.__version__), "host": platform.node()}
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    suite.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", log_file=suite / "benchmark.log")
    (suite / f"resolved_config_{shard_key}.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    records = []
    ex = cfg["experiments"]
    for target in args.targets:
        for split_name in args.splits or ex["splits"]:
            for seed in args.seeds or ex["seeds"]:
                protocol = prepare_target(cfg, data, target, split_name, seed, suite)
                for context in args.contexts or ex["contexts"]:
                    cache = None
                    names = args.models or (ex["models"] if context == "target_only" else ex["joint_models"])
                    for name in names:
                        if name in HEURISTICS and cache is None:
                            cache = structural_cache(data, protocol, context)
                        record = run_one(name, cfg, data, protocol, context, raw, mask, suite, seed, args.smoke, cache)
                        records.append({"run_name": record["run_name"], "status": record["status"], "elapsed_seconds": record.get("elapsed_seconds")})
                        write_json(suite / f"{'smoke' if args.smoke else 'benchmark'}_status_{shard_key}.json", {"runs": records, "status": "running"})
                        if record["status"] != "completed":
                            raise SystemExit(f"training failed: {record['run_name']}; evidence preserved")
    write_json(suite / f"{'smoke' if args.smoke else 'benchmark'}_status_{shard_key}.json", {"runs": records, "status": "completed", "count": len(records)})
    print(json.dumps({"status": "completed", "experiments": len(records), "smoke": args.smoke}))


if __name__ == "__main__":
    main()
