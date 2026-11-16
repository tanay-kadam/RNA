"""Frozen-encoder ProteinGym correction screen; no graph or DMS-label fitting."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))

import numpy as np
from scipy.stats import spearmanr
import torch
import yaml

from src.models.protein_adaptive import AMINO_ACIDS, QueryOracle, correct_scores, validate_variant
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
CONTROL_METHODS = ["uniform_exact", "uniform_residual", "stratified_equal", "neyman", "rank_uniform"]


def sha256(path: Path) -> str:
    """Hash one input or result artifact."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, data: dict | list) -> None:
    """Persist reviewable receipts without NumPy serialization ambiguities."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def download(url: str, destination: Path) -> None:
    """Retrieve a public benchmark source once, atomically."""
    if destination.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".partial")
    with urllib.request.urlopen(url, timeout=40) as response, temporary.open("wb") as out:
        while chunk := response.read(1024 * 1024):
            out.write(chunk)
    temporary.replace(destination)


def prepare(cfg: dict, run: Path, config_path: Path) -> dict:
    """Freeze sources/protocol and extract only selected public assay CSVs."""
    files = [config_path, ROOT / "docs/protein_adaptive_protocol.md",
             ROOT / "src/models/protein_adaptive.py", Path(__file__),
             ROOT / "tests/test_protein_adaptive.py"]
    frozen = {str(p.relative_to(ROOT)): sha256(p) for p in files}
    freeze_path = run / "protocol_freeze.json"
    if freeze_path.exists():
        if json.loads(freeze_path.read_text())["sha256"] != frozen:
            raise RuntimeError("frozen source changed; use a new run name")
    else:
        write_json(freeze_path, {"time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                 "sha256": frozen, "no_new_scores_examined": True})
    raw = ROOT / cfg["paths"]["raw"]
    reference, archive = raw / "DMS_substitutions.csv", raw / "DMS_ProteinGym_substitutions.zip"
    download(cfg["sources"]["reference"], reference)
    download(cfg["sources"]["substitutions"], archive)
    refs = {r["DMS_id"]: r for r in csv.DictReader(io.StringIO(reference.read_text()))}
    cohorts, audit = {}, {}
    with zipfile.ZipFile(archive) as z:
        members = {Path(name).name: name for name in z.namelist() if name.endswith(".csv")}
        for split in ("train", "validation", "test"):
            for assay in cfg["cohort"][split]:
                wt = refs[assay]["target_seq"]
                text = z.read(members[assay + ".csv"]).decode()
                (raw / (assay + ".csv")).write_text(text)
                selected, reasons, seen = [], Counter(), set()
                for row in csv.DictReader(io.StringIO(text)):
                    try:
                        edits = validate_variant(wt, row["mutated_sequence"], row["mutant"])
                        if not cfg["cohort"]["min_mutations"] <= len(edits) <= cfg["cohort"]["max_mutations"]:
                            reasons["mutation_count"] += 1
                            continue
                        score = float(row["DMS_score"])
                        if not np.isfinite(score):
                            reasons["nonfinite_score"] += 1
                            continue
                        if row["mutated_sequence"] in seen:
                            reasons["duplicate_sequence"] += 1
                            continue
                        seen.add(row["mutated_sequence"])
                        selected.append({"mutation": row["mutant"], "sequence": row["mutated_sequence"],
                                         "edits": edits, "fitness": score})
                    except (ValueError, KeyError):
                        reasons["invalid_variant"] += 1
                selected.sort(key=lambda r: hashlib.sha256((assay + "|" + r["mutation"]).encode()).digest())
                eligible = len(selected)
                selected = selected[:cfg["cohort"]["cap_per_assay"]]
                if len(selected) < cfg["cohort"]["cap_per_assay"]:
                    raise RuntimeError(f"insufficient eligible variants: {assay}")
                cohorts[assay] = {"split": split, "wt": wt, "rows": selected}
                audit[assay] = {"split": split, "length": len(wt), "eligible": eligible,
                                "selected": len(selected), "excluded": dict(reasons),
                                "selected_edit_counts": dict(Counter(len(r["edits"]) for r in selected)),
                                "csv_sha256": sha256(raw / (assay + ".csv"))}
    write_json(run / "cohort.json", cohorts)
    write_json(run / "eligibility.json", audit)
    write_json(run / "input_receipts.json", {"reference_sha256": sha256(reference),
        "archive_sha256": sha256(archive), "checkpoint_sha256": sha256(ROOT / cfg["sources"]["checkpoint"]),
        "rna_fm_coverage": "not applicable: frozen ESM protein inference, no RNA predictor training"})
    (run / "links_report.txt").write_text("\n".join([
        cfg["sources"]["reference"], cfg["sources"]["substitutions"],
        "https://doi.org/10.1103/zhx7-hcmm", "https://proceedings.mlr.press/v139/kossen21a.html",
        "https://doi.org/10.1126/science.adi6000"]) + "\n")
    return cohorts


def build_cache(cfg: dict, run: Path, cohorts: dict) -> None:
    """Collect full oracle profiles once; replay access is separately metered."""
    import esm
    device = torch.device(cfg["inference"]["device"] + (":" + str(cfg["inference"]["gpu"])
                          if cfg["inference"]["device"] == "cuda" else ""))
    model, alphabet = esm.pretrained.load_model_and_alphabet_local(str(ROOT / cfg["sources"]["checkpoint"]))
    model = model.eval().to(device)
    converter = alphabet.get_batch_converter()
    aa_ids = torch.tensor([alphabet.get_idx(aa) for aa in AMINO_ACIDS], device=device)
    cache_dir = ROOT / cfg["paths"]["cache"] / cfg["run_name"]
    cache_dir.mkdir(parents=True, exist_ok=True)
    batch_size = cfg["inference"]["batch_size"]
    receipts = {}
    for assay, data in cohorts.items():
        path = cache_dir / (assay + ".npz")
        if path.exists():
            receipts[assay] = json.loads(path.with_suffix(".json").read_text())
            LOG.info("using cached %s", assay)
            continue
        start = time.perf_counter()
        sequences = [data["wt"]] + [r["sequence"] for r in data["rows"]]
        length, count = len(data["wt"]), len(sequences)
        _, _, tokens = converter([(str(i), s) for i, s in enumerate(sequences)])
        embeddings = np.zeros((count, length, model.embed_dim), dtype=np.float32)
        profiles = np.zeros((count, length, 20), dtype=np.float32)
        masked_inputs = 0
        with torch.inference_mode():
            for start_index in range(0, count, batch_size):
                batch = tokens[start_index:start_index + batch_size].to(device)
                out = model(batch, repr_layers=[model.num_layers], return_contacts=False)
                embeddings[start_index:start_index + len(batch)] = out["representations"][model.num_layers][:, 1:length + 1].cpu().numpy()
            jobs = [(v, i) for v in range(count) for i in range(length)
                    if not (v > 0 and len(data["rows"][v - 1]["edits"]) == 1
                            and i == data["rows"][v - 1]["edits"][0])]
            for offset in range(0, len(jobs), batch_size):
                selected = jobs[offset:offset + batch_size]
                v_ids = [v for v, _ in selected]
                pos = torch.tensor([i + 1 for _, i in selected], device=device)
                batch = tokens[v_ids].to(device).clone()
                batch[torch.arange(len(batch), device=device), pos] = alphabet.mask_idx
                logits = model(batch, return_contacts=False)["logits"]
                probs = torch.log_softmax(logits[torch.arange(len(batch), device=device), pos][:, aa_ids], dim=-1)
                for row_index, (v, i) in enumerate(selected):
                    profiles[v, i] = probs[row_index].cpu().numpy()
                masked_inputs += len(batch)
            for v, row in enumerate(data["rows"], 1):
                if len(row["edits"]) == 1:
                    i = row["edits"][0]
                    profiles[v, i] = profiles[0, i]
        if device.type == "cuda":
            torch.cuda.synchronize(device)
        residues = np.array([[AMINO_ACIDS.index(aa) for aa in s] for s in sequences])
        observed = np.take_along_axis(profiles, residues[:, :, None], axis=-1).squeeze(-1)
        np.savez_compressed(path, embeddings=embeddings, profiles=profiles, residues=residues,
                            delta=observed[1:] - observed[0], fitness=np.array([r["fitness"] for r in data["rows"]]))
        receipts[assay] = {"sha256": sha256(path), "seconds": time.perf_counter() - start,
                           "unique_masked_inputs": masked_inputs, "unmasked_inputs": count,
                           "device": str(device), "batch_size": batch_size}
        write_json(path.with_suffix(".json"), receipts[assay])
        write_json(run / "cache_receipts.json", receipts)
        LOG.info("cached %s (%d masked inputs, %.1fs)", assay, masked_inputs, receipts[assay]["seconds"])
    write_json(run / "cache_receipts.json", receipts)


def train_proxy(cfg: dict, run: Path, cohorts: dict, caches: dict) -> dict:
    """Train a modest OFS-inspired distillation head, with protein-held-out selection."""
    train_ids = [a for a in cohorts if cohorts[a]["split"] == "train"]
    val_ids = [a for a in cohorts if cohorts[a]["split"] == "validation"]
    x = torch.from_numpy(np.concatenate([caches[a]["embeddings"].reshape(-1, caches[a]["embeddings"].shape[-1]) for a in train_ids]))
    y = torch.from_numpy(np.concatenate([caches[a]["profiles"].reshape(-1, 20) for a in train_ids])).exp()
    xv = torch.from_numpy(np.concatenate([caches[a]["embeddings"].reshape(-1, x.shape[-1]) for a in val_ids]))
    yv = torch.from_numpy(np.concatenate([caches[a]["profiles"].reshape(-1, 20) for a in val_ids])).exp()
    head = torch.nn.Sequential(torch.nn.LayerNorm(x.shape[-1]), torch.nn.Linear(x.shape[-1], cfg["proxy"]["hidden"]),
                               torch.nn.GELU(), torch.nn.Linear(cfg["proxy"]["hidden"], 20))
    optimizer = torch.optim.AdamW(head.parameters(), lr=cfg["proxy"]["learning_rate"], weight_decay=cfg["proxy"]["weight_decay"])
    best, best_epoch, history, state = float("inf"), 0, [], None
    started = time.perf_counter()
    for epoch in range(1, cfg["proxy"]["epochs"] + 1):
        head.train()
        order = torch.randperm(len(x))
        for ids in order.split(cfg["proxy"]["batch_size"]):
            optimizer.zero_grad()
            loss = torch.nn.functional.kl_div(head(x[ids]).log_softmax(-1), y[ids], reduction="batchmean")
            loss.backward()
            optimizer.step()
        if epoch % cfg["proxy"]["checkpoint_every"] == 0:
            head.eval()
            with torch.no_grad():
                val = float(torch.nn.functional.kl_div(head(xv).log_softmax(-1), yv, reduction="batchmean"))
            history.append({"epoch": epoch, "validation_kl": val})
            if val < best:
                best, best_epoch = val, epoch
                state = {k: v.detach().clone() for k, v in head.state_dict().items()}
    head.load_state_dict(state)
    head.eval()
    torch.save(head.state_dict(), run / "proxy_head.pt")
    write_json(run / "proxy_fit.json", {"selected_epoch": best_epoch, "validation_kl": best,
               "history": history, "seconds": time.perf_counter() - started,
               "published_OFS_reproduction": False, "DMS_labels_used": False})
    proxies = {}
    with torch.no_grad():
        for assay, cache in caches.items():
            reps = cache["embeddings"]
            predicted = head(torch.from_numpy(reps.reshape(-1, reps.shape[-1]))).log_softmax(-1).numpy().reshape(*reps.shape[:2], 20)
            scores = np.take_along_axis(predicted, cache["residues"][:, :, None], axis=-1).squeeze(-1)
            proxies[assay] = scores[1:] - scores[0]
    return proxies


def metrics(scores: np.ndarray, truth: np.ndarray, fitness: np.ndarray, top_fraction: float) -> dict:
    """Keep model-score approximation and biological association distinct."""
    k = max(1, int(np.ceil(len(scores) * top_fraction)))
    selected = set(np.argsort(scores)[-k:])
    exact = set(np.argsort(truth)[-k:])
    return {"rmse": float(np.sqrt(np.mean((scores - truth) ** 2))),
            "topk_recall": len(selected & exact) / k,
            "score_spearman": float(spearmanr(scores, truth).statistic),
            "fitness_spearman": float(spearmanr(scores, fitness).statistic)}


def replay(cfg: dict, run: Path, cohorts: dict) -> None:
    """Select on validation, write a lock receipt, then evaluate held-out assays."""
    cache_dir = ROOT / cfg["paths"]["cache"] / cfg["run_name"]
    caches = {a: dict(np.load(cache_dir / (a + ".npz"))) for a in cohorts}
    proxies = train_proxy(cfg, run, cohorts, caches)
    sampling = cfg["sampling"]
    rows, predictions = [], {}

    def evaluate(assay: str, method: str, strength: float, fraction: float, seed: int) -> dict:
        cache, data = caches[assay], cohorts[assay]
        n, length = cache["delta"].shape
        edits = [tuple(r["edits"]) for r in data["rows"]]
        full_mutant_cost = n * length - sum(len(e) == 1 for e in edits)
        budget = int(np.floor(fraction * full_mutant_cost))
        started = time.perf_counter()
        if method == "proxy":
            scores, queries = proxies[assay].mean(axis=1), 0
        elif method == "full":
            scores, queries = cache["delta"].mean(axis=1), full_mutant_cost
        else:
            oracle = QueryOracle(cache["delta"], edits)
            corrected = correct_scores(proxies[assay], edits, oracle.query, budget,
                np.random.default_rng(seed), method=method, near=sampling["near_distance"],
                middle=sampling["middle_distance"], pilot_count=sampling["pilot_per_stratum"],
                variance_floor=sampling["variance_floor"], rank_strength=strength,
                top_fraction=sampling["top_fraction"])
            scores, queries = corrected["scores"], corrected["charged_queries"]
            if queries != oracle.charged or queries != budget:
                raise RuntimeError("query accounting mismatch")
        record = {"assay": assay, "split": data["split"], "method": method,
                  "rank_strength": strength, "fraction": fraction, "seed": seed,
                  "queries": queries, "shared_wt_queries": length,
                  "full_mutant_queries": full_mutant_cost,
                  "replay_seconds": time.perf_counter() - started,
                  **metrics(scores, cache["delta"].mean(axis=1), cache["fitness"], sampling["top_fraction"])}
        predictions[f"{assay}|{method}|{strength}|{fraction}|{seed}"] = scores
        rows.append(record)
        return record

    def average(records: list[dict]) -> dict:
        return {m: float(np.mean([r[m] for r in records])) for m in
                ("rmse", "topk_recall", "score_spearman", "fitness_spearman")}

    primary = sampling["primary_fraction"]
    val = cfg["cohort"]["validation"][0]
    settings = [(m, 1.0) for m in CONTROL_METHODS] + [("proposed", float(s)) for s in sampling["rank_strengths"]]
    validation = {}
    for method, strength in settings:
        records = [evaluate(val, method, strength, primary, seed) for seed in sampling["seeds"]]
        validation[f"{method}:{strength}"] = average(records)
        LOG.info("validation %s %.1f: recall %.3f, RMSE %.5f", method, strength,
                 validation[f"{method}:{strength}"]["topk_recall"], validation[f"{method}:{strength}"]["rmse"])
    def key(setting: tuple[str, float]) -> tuple:
        result = validation[f"{setting[0]}:{setting[1]}"]
        return result["topk_recall"], -result["rmse"]
    selected = max([s for s in settings if s[0] == "proposed"], key=key)
    control = max([s for s in settings if s[0] != "proposed"], key=key)
    selection = {"proposed": selected, "control": control, "validation": validation,
                 "locked_before_test_metrics": True, "protocol_sha256": sha256(run / "protocol_freeze.json")}
    write_json(run / "selection_lock.json", selection)
    LOG.info("locked selection proposed=%s control=%s", selected, control)
    frozen_methods = [(m, 1.0) for m in CONTROL_METHODS] + [selected]
    for assay in cfg["cohort"]["test"]:
        for method in ("proxy", "full"):
            evaluate(assay, method, 0.0, 0.0 if method == "proxy" else 1.0, sampling["seeds"][0])
        for fraction in sampling["fractions"]:
            for method, strength in frozen_methods:
                for seed in sampling["seeds"]:
                    evaluate(assay, method, strength, fraction, seed)
            LOG.info("evaluated %s budget %.2f", assay, fraction)
    write_json(run / "metrics.json", rows)
    np.savez_compressed(run / "predictions.npz", **predictions)
    per_protein = {}
    for assay in cfg["cohort"]["test"]:
        per_protein[assay] = {}
        for method, strength in frozen_methods:
            per_protein[assay][method] = average([r for r in rows if r["assay"] == assay
                and r["method"] == method and r["rank_strength"] == strength and r["fraction"] == primary])
    aggregate = {method: {m: float(np.mean([per_protein[a][method][m] for a in per_protein]))
                for m in ("rmse", "topk_recall", "score_spearman", "fitness_spearman")}
                for method, _ in frozen_methods}
    ours, baseline = aggregate["proposed"], aggregate[control[0]]
    recall_gain = ours["topk_recall"] - baseline["topk_recall"]
    rmse_ratio = ours["rmse"] / baseline["rmse"]
    write_json(run / "summary.json", {"status": "completed", "selection": selection,
        "primary_fraction": primary, "per_protein": per_protein, "aggregate": aggregate,
        "recall_gain": recall_gain, "rmse_ratio": rmse_ratio,
        "passed_exploratory_gate": bool(recall_gain >= cfg["decision"]["minimum_topk_recall_gain"]
             and rmse_ratio <= cfg["decision"]["maximum_rmse_ratio"]),
        "novelty_confirmed": False, "measured_neural_speedup": False,
        "limitations": ["three held-out proteins", "ESM-2 8M only", "small OFS-inspired proxy",
                         "offline oracle-query replay", "no homology-controlled pretraining exclusion",
                         "sampling seeds are not independent protein replicates"]})


def main() -> None:
    """Run a reproducible bounded feasibility investigation."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/protein_adaptive_correction.yaml")
    parser.add_argument("--stage", choices=["all", "cache", "replay"], default="all")
    args = parser.parse_args()
    config_path = (ROOT / args.config).resolve()
    cfg = yaml.safe_load(config_path.read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["inference"]["threads"])
    run = ROOT / cfg["paths"]["results"] / cfg["run_name"]
    run.mkdir(parents=True, exist_ok=True)
    setup_logging(log_file=run / "run_protein_adaptive.log")
    cohorts = prepare(cfg, run, config_path)
    if args.stage in {"all", "cache"}:
        write_json(run / "summary.json", {"status": "building_oracle_cache", "novelty_confirmed": False})
        build_cache(cfg, run, cohorts)
    if args.stage in {"all", "replay"}:
        replay(cfg, run, cohorts)
    LOG.info("finished stage %s", args.stage)


if __name__ == "__main__":
    main()
