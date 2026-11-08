"""Run native HOP-REC/HPE with validation-only budget selection and saved embeddings."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

import numpy as np
from sklearn.decomposition import PCA
from sklearn.metrics import roc_auc_score
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / ".meeting_deps")]
from scripts.run_leaderboard_variant import variant_slug
from scripts.run_meeting_benchmark import digest, evaluate, feature_matrix, load_inputs, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def read_native_embeddings(path: Path, n: int, dim: int, fallback: np.ndarray) -> np.ndarray:
    """Validate native text output, retaining the declared unseen-node policy."""
    result = fallback.copy()
    seen = set()
    with path.open() as handle:
        header = handle.readline().split()
        if len(header) != 2 or int(header[1]) != dim:
            raise ValueError("invalid native embedding header")
        for line in handle:
            fields = line.split()
            if len(fields) != dim + 1:
                raise ValueError("invalid native embedding row width")
            node = int(fields[0])
            if not 0 <= node < n or node in seen:
                raise ValueError("invalid or repeated native entity ID")
            seen.add(node)
            result[node] = np.asarray(fields[1:], dtype=np.float32)
        if len(seen) != int(header[0]):
            raise ValueError("native embedding row count mismatch")
    if not np.isfinite(result).all():
        raise ValueError("nonfinite native embedding")
    return result


def run_one(cfg: dict, name: str, target: str, split: str, seed: int, smoke: bool,
            data: dict, raw: np.ndarray, mask: np.ndarray) -> dict:
    """Execute genuine binaries; preserve logs, budget candidates, and failures."""
    set_seed(seed)
    spec = cfg["native_embeddings"][name]
    out = ROOT / "results/runs" / f"{cfg['run_name']}_{variant_slug(name)}_{target}_{split}_seed{seed}{'_smoke' if smoke else ''}"
    if (out / "summary.json").exists():
        previous = json.loads((out / "summary.json").read_text())
        if previous["status"] == "completed" and previous["adapter"] == spec:
            return previous
        raise RuntimeError(f"refusing to overwrite existing native run: {out}")
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    pdir = ROOT / cfg["previous_suite"] / "protocols" / f"{target}_{split}_seed{seed}"
    metadata = json.loads((pdir / "protocol.json").read_text())
    assert digest(pdir / "candidates.npz") == metadata["candidates_sha256"]
    p = dict(np.load(pdir / "candidates.npz"))
    p["metadata"] = metadata
    binary = ROOT / spec["binary"]
    build = ROOT / "third_party/leaderboard_builds/smore_project_v1/build_manifest.json"
    build_manifest = json.loads(build.read_text())
    binary_relative = str(binary.relative_to(build.parent))
    assert digest(binary) == build_manifest["files_sha256"][binary_relative]
    r = {"run_name": out.name, "variant": name, "model": name, "target": target, "split": split, "seed": seed,
         "smoke": smoke, "status": "running", "adapter": spec, "training": spec, "device": "cpu-native",
         "protocol": str(pdir), "protocol_sha256": metadata["candidates_sha256"],
         "implementation": "Pinned native C++ binary with recorded seed and graph-size adapters", "official_ogb_reproduction": False,
         "binary": str(binary), "binary_sha256": digest(binary), "build_manifest": str(build), "build_manifest_sha256": digest(build),
         "code_sha256": {str(Path(__file__).relative_to(ROOT)): digest(Path(__file__)),
                         str((ROOT / 'third_party/leaderboard' / spec['source']).relative_to(ROOT)): digest(ROOT / 'third_party/leaderboard' / spec['source'])}}
    write_json(out / "summary.json", r)
    (out / "resolved_config.yaml").write_text(yaml.safe_dump({"suite": cfg, "variant": spec}, sort_keys=False))
    (out / "links_report.txt").write_text(f"Native model: {name}\nProtocol: {pdir}\nBuild: {build}\n")
    try:
        n, dim = len(data["types"]), spec["dimension"]
        initial = np.zeros((n, dim), dtype=np.float32)
        if spec.get("initialization"):
            features, provenance = feature_matrix(raw, mask, data, p)
            warm = np.unique(p["train_positive"])
            projection = PCA(n_components=dim, svd_solver="randomized", random_state=seed)
            projection.fit(features[warm])
            initial = projection.transform(features).astype(np.float32)
            np.savez(out / "feature_projection.npz", components=projection.components_, mean=projection.mean_, warm_nodes=warm)
            r["features"] = provenance
            r["projection_sha256"] = digest(out / "feature_projection.npz")
        graph = p["train_positive"]
        assert not np.isin(graph, np.concatenate([p["val_nodes"], p["test_nodes"]])).any()
        encounter = list(dict.fromkeys(graph.reshape(-1).tolist()))
        budgets = spec["sample_millions"][:1] if smoke else spec["sample_millions"]
        trials, best, selected = [], -1., None
        env = {**os.environ, "RNA_NATIVE_SEED": str(seed), "OMP_NUM_THREADS": "1"}
        # Native CLIs use fixed 100-character path buffers, hence short relative files.
        with tempfile.TemporaryDirectory(prefix="rna-native-") as temporary:
            work = Path(temporary)
            with (work / "network.txt").open("w") as handle:
                handle.writelines(f"{a} {b} 1\n" for a, b in graph)
            (work / "field.txt").write_text("".join(f"{node} u\n" for node in encounter))
            if spec.get("initialization"):
                np.savetxt(work / "initial.txt", initial[encounter], fmt="%.9g")
            for budget in budgets:
                command = [str(binary), "-train", "network.txt", "-save", "embedding.txt", "-dimensions", str(dim),
                           "-sample_times", str(budget), "-walk_steps", str(spec["walk_steps"]), "-threads", str(spec["threads"]),
                           "-alpha", str(spec["learning_rate"])]
                command += ["-embed", "initial.txt", "-undirected", "1", "-negative_samples", "5", "-reg", "0.01"] if spec.get("initialization") else ["-field", "field.txt"]
                log = out / f"native_{budget}m.log"
                tick = time.time()
                with log.open("w") as handle:
                    result = subprocess.run(command, cwd=work, env=env, stdout=handle, stderr=subprocess.STDOUT, check=False)
                if result.returncode:
                    raise RuntimeError(f"native process exited {result.returncode}; see {log}")
                embedding = read_native_embeddings(work / "embedding.txt", n, dim, initial)
                assert np.array_equal(embedding[np.setdiff1d(np.arange(n), encounter)], initial[np.setdiff1d(np.arange(n), encounter)])
                prediction = np.sum(embedding[p["val_pairs"][:, 0]] * embedding[p["val_pairs"][:, 1]], axis=1)
                val = float(roc_auc_score(p["val_labels"], prediction))
                embedding_path = out / f"embedding_{budget}m.npy"
                np.save(embedding_path, embedding)
                trials.append({"sample_millions": budget, "validation_auroc": val, "command": command, "exit_code": 0,
                               "embedding": str(embedding_path), "embedding_sha256": digest(embedding_path), "elapsed_seconds": time.time() - tick})
                if val > best:
                    best, selected = val, embedding
            np.save(out / "embedding_checkpoint.npy", selected)
        def score(queries: np.ndarray) -> np.ndarray:
            return np.sum(selected[queries[:, 0]] * selected[queries[:, 1]], axis=1)
        metrics = evaluate(score, p, out)
        write_json(out / "native_trials.json", {"trials": trials})
        (out / "train.log").write_text("\n".join(f"budget={v['sample_millions']}M validation_auroc={v['validation_auroc']:.8f}" for v in trials) + "\nCOMPLETED\n")
        r.update(status="completed", metrics=metrics, native_trials=trials,
            embedding_checkpoint=str(out / "embedding_checkpoint.npy"), embedding_sha256=digest(out / "embedding_checkpoint.npy"),
            model_selection={"selected_sample_millions": trials[int(np.argmax([v['validation_auroc'] for v in trials]))]["sample_millions"], "best_validation_auroc": best},
            predictions=str(out / "predictions.npz"), predictions_sha256=digest(out / "predictions.npz"),
            elapsed_seconds=time.time() - started, parameter_count=int(selected.size),
            cold_policy="PCA sequence-feature initialization" if spec.get("initialization") else "zero embedding for identities absent from the training graph")
    except Exception as exc:
        r.update(status="failed", error=str(exc), traceback=traceback.format_exc(), elapsed_seconds=time.time() - started)
        (out / "train.log").write_text(r["traceback"])
        LOG.exception("native experiment failed %s", out.name)
    write_json(out / "summary.json", r)
    return r


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(1)
    suite = ROOT / "results/runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "native_embedding_execution.log")
    data, raw, mask = load_inputs(yaml.safe_load((ROOT / cfg["base_config"]).read_text()))
    frozen = copy.deepcopy(cfg)
    (suite / "native_embedding_config.yaml").write_text(yaml.safe_dump(frozen, sort_keys=False))
    for name in cfg["native_embeddings"]:
        for target, split in [("rri", "random"), ("ppi", "cold_node")]:
            result = run_one(frozen, name, target, split, 0, True, data, raw, mask)
            if result["status"] != "completed":
                raise SystemExit("native smoke failed; full runs not launched")
    tasks = list(itertools.product(cfg["native_embeddings"], cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"]))
    def execute(task: tuple) -> dict:
        return run_one(frozen, *task, False, data, raw, mask)
    # Native RNG is process-local; Python seed calls occur before subprocesses,
    # and all NumPy sampling/projection uses explicit per-run random states.
    with ThreadPoolExecutor(max_workers=cfg.get("native_concurrency", 4)) as pool:
        reports = list(pool.map(execute, tasks))
    write_json(suite / "native_embedding_execution.json", {"status": "completed" if all(r["status"] == "completed" for r in reports) else "failed", "runs": [r["run_name"] for r in reports]})
    if any(r["status"] != "completed" for r in reports):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
