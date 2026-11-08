"""Train explicit author-code variants on immutable saved project protocols."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
import traceback

import numpy as np
from sklearn.metrics import roc_auc_score
import torch
import yaml

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
sys.path.insert(0, str(ROOT / ".leaderboard_deps"))
from scripts.run_meeting_benchmark import TARGETS, digest, evaluate, feature_matrix, load_inputs, training_graph, write_json
from src.graph.joint import partition_pairs
from src.models.leaderboard_variants import make_adapter, resolve_adapter
from src.models.author_linkpred import load_module
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
ADAPTER_PATH = ROOT / "src/models/leaderboard_variants.py"


def variant_slug(name: str) -> str:
    """Preserve case-sensitive variant identities with collision-resistant names."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + "_" + hashlib.sha256(name.encode()).hexdigest()[:8]


def bounded_smoke_protocol(protocol: dict, limits: dict, seed: int) -> tuple[dict, dict]:
    """Subset saved evaluation candidates without altering graph or training inputs."""
    rng = np.random.default_rng(seed)
    sampled = dict(protocol)
    selected = {}
    per_class = int(limits["evaluation_per_class"])
    if per_class < 1 or int(limits["ranking_queries"]) < 1 or int(limits["ranking_negatives"]) < 1:
        raise ValueError("smoke evaluation limits must be positive")
    for split in ["val", "test"]:
        labels = protocol[split + "_labels"]
        indices = []
        for label in [0, 1]:
            candidates = np.flatnonzero(labels == label)
            if not len(candidates):
                raise ValueError(f"smoke {split} requires both label classes")
            indices.extend(rng.choice(candidates, min(len(candidates), per_class), replace=False))
        chosen = np.sort(np.asarray(indices, dtype=np.int64))
        sampled[split + "_pairs"] = protocol[split + "_pairs"][chosen]
        sampled[split + "_labels"] = labels[chosen]
        if split == "test":
            sampled["uniform_pairs"] = protocol["uniform_pairs"][chosen]
        selected[split + "_indices"] = chosen.tolist()
    positives, negatives = protocol["ranking_positive"], protocol["ranking_negative"]
    rows = np.sort(rng.choice(len(positives), min(len(positives), int(limits["ranking_queries"])), replace=False))
    columns = np.sort(rng.choice(negatives.shape[1], min(negatives.shape[1], int(limits["ranking_negatives"])), replace=False))
    sampled["ranking_positive"] = positives[rows]
    sampled["ranking_negative"] = negatives[rows][:, columns]
    selected.update(ranking_rows=rows.tolist(), ranking_columns=columns.tolist())
    return sampled, dict(limits=limits, selected_indices=selected,
        purpose="Execution check only; sampled smoke metrics are excluded from full experiment results.")


def walk_augmented_pairs(edge_index: torch.Tensor, positives: np.ndarray, negatives: np.ndarray,
                         n: int, length: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, dict]:
    """Use native PLNLP walk starts, retaining consistent fixed negative labels."""
    from torch_cluster import random_walk
    order = torch.argsort(edge_index[0] * n + edge_index[1])
    row, col = edge_index[:, order]
    starts = torch.as_tensor(positives.reshape(-1), device=edge_index.device)
    walk = random_walk(row, col, starts, walk_length=length)
    queries = torch.cat([walk[:, [0, offset + 1]] for offset in range(length)])
    queries = queries[(queries >= 0).all(dim=1) & (queries[:, 0] != queries[:, 1])]
    queries = torch.unique(queries.sort(dim=1).values, dim=0).cpu().numpy()
    negative_codes = np.sort(negatives, axis=1) @ np.array([n, 1])
    queries = queries[~np.isin(queries @ np.array([n, 1]), negative_codes)]
    count = min(len(queries), len(negatives))
    if not count:
        raise RuntimeError("random walks produced no usable positive pairs")
    chosen = queries[rng.choice(len(queries), count, replace=False)]
    negative = negatives[rng.choice(len(negatives), count, replace=False)]
    pairs = np.concatenate([chosen, negative])
    labels = np.concatenate([np.ones(count), np.zeros(count)]).astype(np.float32)
    provenance = {"walk_positive_pool": len(queries), "paired_examples": len(pairs),
                  "positive_pool_sha256": hashlib.sha256(queries.tobytes()).hexdigest(),
                  "training_pairs_sha256": hashlib.sha256(pairs.tobytes()).hexdigest()}
    return pairs, labels, provenance


def run_one(cfg: dict, name: str, data: dict, raw: np.ndarray, mask: np.ndarray, target: str,
            split: str, seed: int, smoke: bool) -> dict:
    """Preserve actual completion/failure and all model-selection artifacts."""
    set_seed(seed)
    spec = resolve_adapter(name, cfg["adapters"])
    protocol_path = ROOT / cfg["previous_suite"] / "protocols" / f"{target}_{split}_seed{seed}"
    p = dict(np.load(protocol_path / "candidates.npz"))
    p["metadata"] = json.loads((protocol_path / "protocol.json").read_text())
    assert digest(protocol_path / "candidates.npz") == p["metadata"]["candidates_sha256"]
    smoke_limits = cfg.get("smoke_test") if smoke else None
    smoke_subset = None
    if smoke_limits:
        p, smoke_subset = bounded_smoke_protocol(p, smoke_limits, seed)
    revision = f"_r{spec['revision']}" if "revision" in spec else ""
    smoke_suffix = ("_" + smoke_limits["revision"] if smoke_limits else "") + "_smoke" if smoke else ""
    out = ROOT / "results/runs" / f"{cfg['run_name']}_{variant_slug(name)}_{target}_{split}_seed{seed}{revision}{smoke_suffix}"
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        previous = json.loads((out / "summary.json").read_text())
        if previous["status"] == "completed" and previous["adapter"] == spec and previous["training"] == cfg["training"] and previous.get("smoke_subset") == smoke_subset:
            return previous
        raise RuntimeError(f"refusing to overwrite previous partial/mismatched experiment {out}")
    setup_logging("INFO", log_file=out / "train.log")
    started = time.time()
    record = {"run_name": out.name, "variant": name, "model": name, "target": target, "split": split, "seed": seed, "smoke": smoke,
              "status": "running", "adapter": spec, "training": cfg["training"], "input_provenance": cfg["input_provenance"],
              "protocol": str(protocol_path), "protocol_sha256": p["metadata"]["candidates_sha256"], "command": sys.argv,
              "host": platform.node(), "torch": str(torch.__version__), "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
              "device": torch.cuda.get_device_name(), "official_ogb_reproduction": False,
              "implementation": "pinned author scoring/architecture code with explicitly configured project-graph training and undirected scoring adapter"}
    if smoke_subset:
        record["smoke_subset"] = smoke_subset
        selected_path = out / "smoke_candidates.npz"
        np.savez_compressed(selected_path, **{key: p[key] for key in ["val_pairs", "val_labels", "test_pairs", "test_labels", "uniform_pairs", "ranking_positive", "ranking_negative"]})
        record["smoke_candidates"] = dict(path=str(selected_path), sha256=digest(selected_path))
    source = ROOT / "third_party/leaderboard" / spec["source"]
    repository = ROOT / "third_party/leaderboard" / spec["source"].split("/")[0]
    record["author_commit"] = subprocess.check_output(["git", "-C", str(repository), "rev-parse", "HEAD"], text=True).strip()
    record["code_sha256"] = {str(path.relative_to(ROOT)): digest(path) for path in [Path(__file__), ADAPTER_PATH, source]}
    for relative in spec.get("additional_sources", []):
        path = ROOT / "third_party/leaderboard" / relative
        record["code_sha256"][str(path.relative_to(ROOT))] = digest(path)
    for relative in spec.get("project_sources", []):
        path = ROOT / relative
        record["code_sha256"][relative] = digest(path)
    if "native_extension" in spec:
        import importlib
        path = Path(importlib.import_module(spec["native_extension"]).__file__)
        record["code_sha256"][str(path.relative_to(ROOT))] = digest(path)
    if "dependency_manifest" in spec:
        manifest = ROOT / spec["dependency_manifest"]
        record["code_sha256"][str(manifest.relative_to(ROOT))] = digest(manifest)
        for relative, expected in json.loads(manifest.read_text())["files_sha256"].items():
            assert digest(ROOT / relative) == expected, relative
            record["code_sha256"][relative] = expected
    (out / "resolved_config.yaml").write_text(yaml.safe_dump({"suite": cfg, "variant": spec}, sort_keys=False))
    (out / "links_report.txt").write_text(f"Variant: {name}\nTarget: {target}/{split}\nProtocol: {protocol_path}\nSource: {source}\n")
    write_json(out / "summary.json", record)
    try:
        t = {**cfg["training"], **spec.get("training_override", {})}
        x, features = feature_matrix(raw, mask, data, p)
        if spec.get("append_node2vec"):
            embedding_file = ROOT / cfg["previous_suite"]
            embedding_file = embedding_file.parent / f"{embedding_file.name}_{target}_{split}_target_only_node2vec_seed{seed}" / "embedding_checkpoint.npy"
            x = np.concatenate([x, np.load(embedding_file)], axis=1)
            record["node2vec_features"] = {"path": str(embedding_file), "sha256": digest(embedding_file)}
        record["features"] = features
        graph, relations = training_graph(data, target, "target_only", p)
        assert not np.isin(graph, np.concatenate([p["val_nodes"], p["test_nodes"]])).any()
        device = torch.device("cuda")
        torch.cuda.reset_peak_memory_stats()
        xt = torch.as_tensor(x, device=device)
        ei = torch.as_tensor(np.concatenate([graph.T, graph[:, ::-1].T], axis=1), device=device)
        et = torch.as_tensor(np.concatenate([relations, relations]), device=device)
        nt = torch.as_tensor(p["types"], device=device)
        runtime_spec = copy.deepcopy(spec)
        runtime_spec["task_relation"] = TARGETS[target]
        runtime_spec["experiment_seed"] = seed
        if spec["kind"] in {"author_anchor_sage", "author_cflp"}:
            runtime_spec["training_pairs"] = p["train_pairs"]
        if spec["kind"] == "author_eps":
            directory = ROOT / cfg["edge_proposals"]["directory"] / f"{target}_{split}_seed{seed}"
            manifest = json.loads((directory / "manifest.json").read_text())
            file = directory / "proposals.npz"
            assert manifest["protocol_sha256"] == record["protocol_sha256"] and digest(file) == manifest["proposals_sha256"]
            runtime_spec["proposal_file"] = str(file)
            record["proposal_file"] = {"path": str(file), "sha256": manifest["proposals_sha256"], "manifest_sha256": digest(directory / "manifest.json")}
        if spec["kind"] in {"author_pair_mlp", "author_gnnhe"}:
            runtime_spec["known_pairs"] = np.concatenate([p[key].reshape(-1, 2) for key in
                      ["train_pairs", "val_pairs", "test_pairs", "uniform_pairs", "ranking_positive", "ranking_negative"]])
        if spec["kind"] in {"author_seal", "author_s3grl"}:
            cache_root = ROOT / cfg["subgraphs"]["directory"] / f"{target}_{split}_seed{seed}"
            for label, folder in [("cache_file", "train_graph"), ("test_cache_file", "validation_input_graph")]:
                if label == "test_cache_file" and not spec.get("validation_input"):
                    continue
                manifest = json.loads((cache_root / folder / "manifest.json").read_text())
                file = cache_root / folder / "cache.npz"
                assert manifest["protocol_sha256"] == record["protocol_sha256"] and digest(file) == manifest["cache_sha256"]
                runtime_spec[label] = str(file)
                record[label] = {"path": str(file), "sha256": manifest["cache_sha256"]}
            runtime_spec["training_pairs"] = p["train_pairs"]
            if spec.get("architecture") == "sieg":
                file = cache_root / "train_graph" / spec.get("pair_feature_file", "pair_features.npz")
                manifest = json.loads(file.with_suffix(".json").read_text())
                assert manifest["cache_sha256"] == record["cache_file"]["sha256"]
                assert digest(file) == manifest["pair_features_sha256"]
                runtime_spec["pair_cache_file"] = str(file)
                record["pair_cache_file"] = {"path": str(file), "sha256": manifest["pair_features_sha256"]}
        model = make_adapter(ROOT, runtime_spec, len(x), x.shape[1], t, xt, ei, nt).to(device)
        if spec.get("smtp_pretrain"):
            record["pretraining"] = model.pretrain(xt, p["train_positive"], out, smoke)
            write_json(out / "summary.json", record)
        record["effective_training"] = t
        if hasattr(model, "proposed_edges"):
            record["predicted_structure"] = {"proposal_count": model.proposed_edges.shape[1],
                "proposal_pairs_sha256": hashlib.sha256(model.proposed_edges.T.cpu().numpy().tobytes()).hexdigest(),
                "source": "training-only native filter predictions; not observed positive labels"}
        if hasattr(model, "k"):
            record["training_derived_sortpool_k"] = model.k
        optimizer = torch.optim.Adam(model.parameters(), lr=spec.get("lr", t["lr"]))
        objective = None
        if "objective_source" in spec:
            objective_path = ROOT / "third_party/leaderboard" / spec["objective_source"]
            objective_module = load_module("leaderboard_objective_" + digest(objective_path)[:12], objective_path)
            objective = getattr(objective_module, spec["objective_function"])
            record["code_sha256"][str(objective_path.relative_to(ROOT))] = digest(objective_path)
        rng = np.random.default_rng(seed)
        relation = TARGETS[target]
        pairs, labels = p["train_pairs"], p["train_labels"]
        history, best, best_epoch, state = [], -1., -1, None
        pool = np.unique(data[target])
        warm_nodes = pool[~np.isin(pool, np.concatenate([p["val_nodes"], p["test_nodes"]]))]

        def set_stage(stage: str) -> None:
            model.stage = stage
            if spec.get("global_attention"):
                nodes = warm_nodes if stage == "train" else np.concatenate([warm_nodes, p["val_nodes"]]) if stage == "validation" else pool
                model.active_nodes = torch.as_tensor(np.unique(nodes), device=device)

        def encode() -> torch.Tensor:
            return model.encode(xt, ei, et, nt, None)

        def scorer(z: torch.Tensor):
            def score(queries: np.ndarray) -> np.ndarray:
                with torch.no_grad():
                    values = [model.score(z, torch.as_tensor(queries[i:i + t["evaluation_batch_size"]], device=device), relation).cpu().numpy()
                              for i in range(0, len(queries), t["evaluation_batch_size"])]
                return np.concatenate(values) if values else np.array([], dtype=np.float32)
            return score

        for epoch in range(int(smoke_limits["epochs"]) if smoke_limits else 2 if smoke else t["epochs"]):
            model.train()
            set_stage("train")
            augmentation = {}
            if spec.get("walk_augment"):
                pairs, labels, augmentation = walk_augmented_pairs(ei, p["train_positive"],
                    p["train_pairs"][p["train_labels"] == 0], len(x), spec["walk_length"], rng)
                assert not np.isin(pairs, np.concatenate([p["val_nodes"], p["test_nodes"]])).any()
            count = len(labels) // 2 if objective is not None else len(labels)
            cap = int(smoke_limits["train_pairs_per_epoch"]) if smoke_limits else 1024 if smoke else t["train_pairs_per_epoch"]
            indexes = rng.choice(count, min(count, cap // 2 if objective is not None else cap), replace=False)
            total, seen = 0., 0
            batch_width = t["batch_size"] // 2 if objective is not None else t["batch_size"]
            for start in range(0, len(indexes), batch_width):
                batch = indexes[start:start + batch_width]
                if objective is not None:
                    batch = np.concatenate([batch, batch + len(labels) // 2])
                pt = torch.as_tensor(pairs[batch], device=device)
                yt = torch.as_tensor(labels[batch], device=device)
                optimizer.zero_grad()
                if hasattr(model, "training_loss"):
                    loss = model.training_loss(xt, ei, pt, yt)
                else:
                    if spec.get("mask_training_pairs"):
                        blocked = torch.cat([pt[:, 0] * len(x) + pt[:, 1], pt[:, 1] * len(x) + pt[:, 0]])
                        keep = ~torch.isin(ei[0] * len(x) + ei[1], blocked)
                        z_train = model.encode(xt, ei[:, keep], et[keep], nt, None)
                    else:
                        z_train = encode()
                    score = model.score(z_train, pt, relation)
                    if objective is None:
                        loss = torch.nn.functional.binary_cross_entropy_with_logits(score, yt)
                    else:
                        half = len(batch) // 2
                        assert (yt[:half] == 1).all() and (yt[half:] == 0).all()
                        loss = objective(score[:half], score[half:], 1) / half
                    if hasattr(model, "auxiliary_loss"):
                        loss = loss + model.auxiliary_loss(pt[yt == 1], relation)
                if not torch.isfinite(loss):
                    raise RuntimeError("nonfinite training loss")
                loss.backward()
                optimizer.step()
                total += float(loss.detach()) * len(batch)
                seen += len(batch)
            model.eval()
            set_stage("validation")
            with torch.no_grad():
                z = encode()
            val = float(roc_auc_score(p["val_labels"], scorer(z)(p["val_pairs"])))
            history.append({"epoch": epoch + 1, "train_loss": total / seen, "validation_auroc": val, "examples": seen,
                            **({"augmentation": augmentation} if augmentation else {})})
            if val > best:
                best, best_epoch = val, epoch + 1
                state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            if epoch == 0 or (epoch + 1) % 10 == 0:
                LOG.info("%s %s/%s seed%d epoch%d loss%.5f validation%.5f", name, target, split, seed, epoch + 1, total / seen, val)
            if not smoke and epoch + 1 >= t["min_epochs"] and epoch + 1 - best_epoch >= t["patience"]:
                break
        if state is None:
            raise RuntimeError("no valid validation-selected checkpoint")
        model.load_state_dict(state)
        torch.save({"state_dict": state, "variant": name, "adapter": spec, "best_epoch": best_epoch, "protocol_sha256": record["protocol_sha256"]}, out / "checkpoint.pt")
        write_json(out / "history.json", {"epochs": history})
        model.eval()
        set_stage("validation")
        with torch.no_grad():
            validation_z = encode()
        validation_scores = scorer(validation_z)(p["val_pairs"])
        if spec.get("validation_input"):
            base = yaml.safe_load((ROOT / cfg["base_config"]).read_text())["experiments"]
            part = partition_pairs(data[target], pool, split, seed, base["train_frac"], base["val_frac"], base["cold_val_frac"], base["cold_test_frac"])
            final_graph = np.concatenate([graph, data[target][part.val]])
            assert not np.isin(final_graph, p["test_nodes"]).any()
            ei = torch.as_tensor(np.concatenate([final_graph.T, final_graph[:, ::-1].T], axis=1), device=device)
            et = torch.full((ei.shape[1],), relation, dtype=torch.long, device=device)
            record["test_input_policy"] = "training + validation positive structure after training-only checkpoint selection"
            record["test_graph_sha256"] = hashlib.sha256(final_graph.tobytes()).hexdigest()
        set_stage("test")
        with torch.no_grad():
            test_z = encode()
        test_scorer = scorer(test_z)
        val_hash = hashlib.sha256(p["val_pairs"].tobytes()).hexdigest()

        def final_scorer(queries: np.ndarray) -> np.ndarray:
            return validation_scores if hashlib.sha256(queries.tobytes()).hexdigest() == val_hash else test_scorer(queries)

        result = evaluate(final_scorer, p, out)
        record.update(status="completed", metrics=result, checkpoint=str(out / "checkpoint.pt"), checkpoint_sha256=digest(out / "checkpoint.pt"),
                      predictions=str(out / "predictions.npz"), predictions_sha256=digest(out / "predictions.npz"), parameter_count=sum(v.numel() for v in model.parameters()),
                      model_selection={"best_epoch": best_epoch, "best_validation_auroc": best, "stopped_epoch": len(history), "maximum_epochs": t["epochs"]},
                      elapsed_seconds=time.time() - started, peak_gpu_memory_mib=torch.cuda.max_memory_allocated() / 1024**2)
        LOG.info("COMPLETED %s test AUROC %.5f", out.name, result["test_matched"]["auroc"])
    except Exception as exc:
        record.update(status="failed", error=str(exc), traceback=traceback.format_exc(), elapsed_seconds=time.time() - started)
        LOG.exception("variant run failed: %s", out.name)
    write_json(out / "summary.json", record)
    torch.cuda.empty_cache()
    return record


def main() -> None:
    global make_adapter, resolve_adapter, ADAPTER_PATH
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--variants", nargs="+")
    parser.add_argument("--target", required=True, choices=["rri", "ppi"])
    parser.add_argument("--split", required=True, choices=["random", "cold_node"])
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    if "adapter_module" in cfg:
        ADAPTER_PATH = ROOT / cfg["adapter_module"]
        frozen = load_module("leaderboard_adapter_" + digest(ADAPTER_PATH)[:12], ADAPTER_PATH)
        make_adapter, resolve_adapter = frozen.make_adapter, frozen.resolve_adapter
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["execution"]["threads"])
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable; no silent device fallback")
    base = yaml.safe_load((ROOT / cfg["base_config"]).read_text())
    data, raw, mask = load_inputs(base)
    cfg["input_provenance"] = base["input_provenance"]
    for name in args.variants or cfg["adapters"]:
        r = run_one(cfg, name, data, raw, mask, args.target, args.split, args.seed, args.smoke)
        if r["status"] != "completed":
            raise SystemExit(f"variant failed; retained evidence: {r['run_name']}")
    print(json.dumps({"status": "completed", "variants": args.variants or list(cfg["adapters"]), "smoke": args.smoke}))


if __name__ == "__main__":
    main()
