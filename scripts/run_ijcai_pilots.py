"""Run bounded falsification probes, keeping feasibility distinct from novelty."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import sys
import time
import zipfile

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.feature_extraction import FeatureHasher
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, mean_absolute_error, r2_score
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.ijcai_pilots import (bounded_windows, fast_bounded_windows, filtered_windows, chemical_tokens, conformal_quantile,
    exhaustive_windows, feasible_pairs, fold_max_marginals, fold_weights, graph_design,
    parse_modifications, repair_ridge, ridge_solution, rna_windows, structure_records,
    zero_failure_panels)
from src.utils import get_logger, merge_configs, set_seed, setup_logging

LOG = get_logger(__name__)


def write_json(path: Path, value: object) -> None:
    """Reject nonfinite output rather than silently writing invalid JSON."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def digest(path: Path) -> str:
    """Hash source and input artifacts in bounded memory."""
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def repair_probe(cfg: dict, out: Path) -> dict:
    """Controlled mapping errors on a real graph with exact convex-model replay."""
    p, spec = cfg["paths"], cfg["repair"]
    coverage = json.loads((ROOT / p["coverage"]).read_text())
    if coverage.get("rna_fm_used") is not True:
        raise ValueError("verified RNA-FM coverage required")
    data = np.load(ROOT / p["graph"])
    features = np.load(ROOT / p["rna_features"])
    available = np.flatnonzero(np.linalg.norm(features, axis=1) > 0)
    records = []
    for seed in spec["seeds"]:
        rng = np.random.default_rng(seed)
        ids = np.sort(rng.choice(available, min(spec["nodes"], len(available)), replace=False))
        remap = np.full(len(features), -1, dtype=int); remap[ids] = np.arange(len(ids))
        edges = data["rri"]
        edges = remap[edges[(remap[edges] >= 0).all(axis=1)]]
        edges = np.unique(np.sort(edges, axis=1), axis=0)
        rng.shuffle(edges)
        cut = int(len(edges) * (1 - spec["test_fraction"]))
        train_edges, test_edges = edges[:cut], edges[cut:]
        all_positive = {tuple(row) for row in edges}
        negatives = set()
        while len(negatives) < len(edges) * spec["negative_ratio"]:
            a, b = sorted(rng.choice(len(ids), 2, replace=False))
            if (a, b) not in all_positive:
                negatives.add((a, b))
        negatives = np.array(sorted(negatives)); rng.shuffle(negatives)
        train = np.concatenate([train_edges, negatives[:cut]])
        train_y = np.r_[np.ones(len(train_edges)), np.zeros(cut)]
        test = np.concatenate([test_edges, negatives[cut:len(edges)]])
        test_y = np.r_[np.ones(len(test_edges)), np.zeros(len(test_edges))]
        x = features[ids, :spec["feature_dim"]].astype(float)
        x = (x - x.mean(0)) / np.maximum(x.std(0), 1e-6)
        corrected, inverse = graph_design(train_edges, train, x, np.arange(len(ids)))
        corrected_y = np.zeros(len(corrected)); np.maximum.at(corrected_y, inverse, train_y)
        test_design, test_inverse = graph_design(train_edges, test, x, np.arange(len(ids)))
        t0 = time.perf_counter(); truth, _, _ = ridge_solution(corrected, corrected_y, spec["ridge"])
        retrain_time = time.perf_counter() - t0
        target_score = test_design[test_inverse] @ truth
        for count in spec["corrections"]:
            mapping = np.arange(len(ids))
            chosen = rng.choice(len(ids), 2 * count, replace=False).reshape(-1, 2)
            mapping[chosen[:, 1]] = chosen[:, 0]
            keep = mapping[train[:, 0]] != mapping[train[:, 1]]
            old, old_inverse = graph_design(train_edges, train[keep], x, mapping)
            old_y = np.zeros(len(old)); np.maximum.at(old_y, old_inverse, train_y[keep])
            stale, gram, rhs = ridge_solution(old, old_y, spec["ridge"])
            old_keys = np.unique(np.sort(mapping[train[keep]], axis=1), axis=0)
            new_keys = np.unique(np.sort(train, axis=1), axis=0)
            old_map = {tuple(key): index for index, key in enumerate(old_keys)}
            new_map = {tuple(key): index for index, key in enumerate(new_keys)}
            unchanged = {key for key in old_map.keys() & new_map.keys()
                if np.array_equal(old[old_map[key]], corrected[new_map[key]])
                and old_y[old_map[key]] == corrected_y[new_map[key]]}
            old_idx = [value for key, value in old_map.items() if key not in unchanged]
            new_idx = [value for key, value in new_map.items() if key not in unchanged]
            t0 = time.perf_counter()
            repaired = repair_ridge(gram, rhs, old[old_idx], old_y[old_idx], corrected[new_idx], corrected_y[new_idx])
            update_time = time.perf_counter() - t0
            repair_error = float(np.max(np.abs(test_design[test_inverse] @ repaired - target_score)))
            records.append({"seed": seed, "merges": count, "nodes": len(ids), "positive_edges": len(edges),
                "training_rows_before": len(old), "training_rows_after": len(corrected),
                "removed_or_changed_rows": len(old_idx), "inserted_or_changed_rows": len(new_idx),
                "stale_score_rmse": float(np.sqrt(np.mean((test_design[test_inverse] @ stale - target_score) ** 2))),
                "repaired_score_max_error": repair_error, "replay_pass": repair_error <= spec["replay_tolerance"],
                "corrected_ap": float(average_precision_score(test_y, target_score)),
                "solver_retrain_seconds": retrain_time, "solver_delta_seconds": update_time})
    write_json(out / "repair_trials.json", records)
    return {"status": "restricted_algorithm_works_no_new_method_established", "trials": len(records),
        "all_replays_pass": all(r["replay_pass"] for r in records),
        "max_score_error": max(r["repaired_score_max_error"] for r in records),
        "median_changed_fraction": float(np.median([r["inserted_or_changed_rows"] / r["training_rows_after"] for r in records])),
        "median_solver_speedup": float(np.median([r["solver_retrain_seconds"] / r["solver_delta_seconds"] for r in records])),
        "limits": "Supplied synthetic identity merges on real topology/features; standard ridge sufficient-statistics updates. Feature reconstruction/change detection is not incremental, so solver timing is not end-to-end speedup; no GNN unlearning or natural revision evaluation."}


def fasta_records(path: Path) -> list[tuple[str, str]]:
    """Read benchmark FASTA without confusing descriptions with sequence lines."""
    records = []; name = None; sequence = []
    for line in path.read_text().splitlines():
        if line.startswith(">"):
            if name is not None:
                records.append((name, "".join(sequence).upper().replace("T", "U")))
            name, sequence = line[1:], []
        elif line.strip():
            if name is None:
                raise ValueError("FASTA sequence before header")
            sequence.append(line.strip())
    if name is not None:
        records.append((name, "".join(sequence).upper().replace("T", "U")))
    return records


def search_probe(cfg: dict, out: Path) -> dict:
    """Test sound pruning and actual runtime on unmodified real RNA sequences."""
    spec = cfg["search"]; raw = ROOT / cfg["paths"]["raw_dir"]
    queries = [fasta_records(p)[0] for p in sorted((raw / "intarna/input").glob("*/query/*.fasta"))]
    targets = [r for p in sorted((raw / "intarna/input").glob("*/target/*.fa")) for r in fasta_records(p)]
    queries = [r for r in queries if set(r[1]) <= set("ACGU")][:spec["query_count"]]
    targets = [r for r in targets if set(r[1]) <= set("ACGU")]
    rng = np.random.default_rng(cfg["seed"])
    targets = [targets[i] for i in rng.choice(len(targets), spec["target_count"], replace=False)]
    table = np.full((4, 4), -1.)
    for a, b, score in [("A", "U", 2.), ("U", "A", 2.), ("G", "C", 3.), ("C", "G", 3.), ("G", "U", 1.), ("U", "G", 1.)]:
        table["ACGU".index(a), "ACGU".index(b)] = score
    rows = []
    for seed in spec["seeds"]:
        rng = np.random.default_rng(seed)
        w1 = rng.normal(0, .2, (8 * spec["motif_length"], spec["hidden_dim"]))
        w2 = rng.normal(0, .2, spec["hidden_dim"])
        for index, (name, sequence) in enumerate(queries):
            target_name, target = targets[(index * 7 + seed) % len(targets)]
            a = rna_windows(sequence, spec["motif_length"])
            b = rna_windows(target[::-1], spec["motif_length"])
            t0 = time.perf_counter(); exact = exhaustive_windows(a, b, table, w1, w2, spec["residual_scale"])
            full_time = time.perf_counter() - t0
            t0 = time.perf_counter()
            if spec.get("algorithm") == "filter":
                value, evaluated, bounds = filtered_windows(a, b, table, w1, w2, spec["residual_scale"])
            elif spec.get("algorithm") == "cached":
                value, evaluated, bounds = fast_bounded_windows(a, b, table, w1, w2, spec["residual_scale"], spec["block_size"], spec["leaf_pairs"])
            else:
                value, evaluated, bounds = bounded_windows(a, b, table, w1, w2, spec["residual_scale"], spec["block_size"])
            bounded_time = time.perf_counter() - t0
            rows.append({"seed": seed, "query": name, "target": target_name, "query_length": len(sequence),
                "target_length": len(target), "candidates": len(a) * len(b), "evaluated": evaluated,
                "exhaustive_score": exact, "returned_score": value,
                "bounds": bounds, "absolute_score_error": abs(exact - value), "full_seconds": full_time,
                "bounded_seconds": bounded_time, "speedup": full_time / bounded_time})
            LOG.info("search seed=%d query=%d speedup=%.3f candidates=%d/%d", seed, index, full_time / bounded_time, evaluated, len(a) * len(b))
    write_json(out / "search_trials.json", rows)
    return {"status": "mechanism_only_predictive_method_untested", "trials": len(rows),
        "all_exact": all(r["absolute_score_error"] <= spec["exact_tolerance"] for r in rows),
        "max_score_error": max(r["absolute_score_error"] for r in rows),
        "median_speedup": float(np.median([r["speedup"] for r in rows])),
        "median_evaluated_fraction": float(np.median([r["evaluated"] / r["candidates"] for r in rows])),
        "speed_gate_pass": float(np.median([r["speedup"] for r in rows])) >= spec["required_speedup"],
        "limits": "Real bacterial benchmark sequences; bounded neural residual is randomly initialized, not trained. Restricted ungapped 8-nt windows, no accessibility or full duplex grammar. Exactness is score-search correctness only. No biological gain or novel bound learned."}


def folds_probe(cfg: dict, out: Path) -> dict:
    """Evaluate exact score-level-set feasibility and ambiguity on real references."""
    spec = cfg["folds"]; raw = ROOT / cfg["paths"]["raw_dir"]
    eligible = []; counts = Counter(); errors = []
    for name, sequence, pairs in structure_records(raw / "bpRNAnew.tar.gz", errors):
        counts["all_records"] += 1
        if not spec["min_length"] <= len(sequence) <= spec["max_length"]:
            counts["length_excluded"] += 1; continue
        if not feasible_pairs(sequence, pairs, spec["min_loop"]):
            counts["grammar_excluded"] += 1; continue
        eligible.append((name, sequence, pairs))
    counts["invalid_source_records"] = len(errors)
    write_json(out / "fold_source_errors.json", errors)
    eligible.sort(key=lambda r: hashlib.sha256((str(cfg["seed"]) + r[0]).encode()).hexdigest())
    rows = []
    for name, sequence, pairs in eligible[:spec["max_records"]]:
        weights = fold_weights(sequence, spec["min_loop"])
        t0 = time.perf_counter(); best, marginal, _ = fold_max_marginals(weights, spec["min_loop"])
        score = sum(weights[i, j] for i, j in pairs)
        rows.append({"name": name, "length": len(sequence), "score_gap_per_base": float((best - score) / len(sequence)),
            "best_score": best, "marginal": marginal, "weights": weights, "seconds": time.perf_counter() - t0})
    cut = int(len(rows) * spec["calibration_fraction"])
    threshold = conformal_quantile(np.array([r["score_gap_per_base"] for r in rows[:cut]]), spec["alpha"])
    test = []
    for row in rows[cut:]:
        level = row["best_score"] - threshold * row["length"]
        allowed = np.isfinite(row["weights"])
        possible = (row["marginal"] >= level) & allowed
        test.append({k: v for k, v in row.items() if k not in {"marginal", "weights"}} | {
            "covered": row["score_gap_per_base"] <= threshold,
            "possible_pair_fraction": float(possible.sum() / max(1, allowed.sum())),
            "empty_structure_in_marginal_relaxation_but_not_exact_set": level > 0,
            "score_level": level})
    write_json(out / "fold_trials.json", test)
    return {"status": "restricted_set_queries_work_novelty_unestablished", "inventory": dict(counts),
        "eligible_records": len(eligible), "calibration_records": cut, "test_records": len(test),
        "nominal_coverage": 1 - spec["alpha"], "reference_coverage": float(np.mean([r["covered"] for r in test])),
        "mean_possible_pair_fraction": float(np.mean([r["possible_pair_fraction"] for r in test])),
        "calibration_gap_per_base": threshold,
        "mean_query_seconds": float(np.mean([r["seconds"] for r in test])),
        "limits": "Fixed Nussinov score and ordinary max-sum inside/outside; reference-label sets are not physical ensembles. Restricted lengths and pseudoknot-free canonical references. Sequence-level random split lacks family metadata/independence. No improvement over an existing structured conformal implementation demonstrated."}


def library_probe(cfg: dict, out: Path) -> dict:
    """Audit actual assay availability and separately stress ordinary joint calibration."""
    spec = cfg["library"]; raw = ROOT / cfg["paths"]["raw_dir"]
    sources = [{"name": p.name, "bytes": p.stat().st_size, "xlsx_archive": zipfile.is_zipfile(p)}
               for p in sorted((raw / "toehold").glob("*.xlsx"))]
    rng = np.random.default_rng(cfg["seed"])
    n, size = spec["synthetic_panels"], spec["synthetic_panel_size"]
    residual = rng.normal(size=(n, size, 1)) + rng.normal(size=(n, 1, size)) + rng.normal(size=(n, size, size))
    off = ~np.eye(size, dtype=bool)
    cut = n // 2; train, test = residual[:cut, off], residual[cut:, off]
    pointwise = conformal_quantile(train.ravel(), spec["risk"])
    joint = conformal_quantile(train.max(1), spec["risk"])
    summary = {"status": "real_assay_evaluation_data_gated", "supplement_inventory": sources,
        "usable_spreadsheet_count": sum(r["xlsx_archive"] for r in sources),
        "independent_zero_failure_panels_required": zero_failure_panels(spec["risk"], spec["failure_confidence"]),
        "synthetic_stress_only": {"test_panels": len(test), "panel_size": size,
            "pointwise_threshold_whole_panel_coverage": float(np.mean((test <= pointwise).all(1))),
            "ordinary_max_residual_whole_panel_coverage": float(np.mean((test <= joint).all(1)))},
        "limits": "No real matrix ingested: supposed XLSX downloads returned non-XLSX content; Europe PMC reported article not open-access for supplementary service. Synthetic panels only demonstrate known simultaneous-calibration behavior. No RNA-library optimization or biological risk control validated."}
    write_json(out / "library_audit.json", summary)
    return summary


def chemistry_probe(cfg: dict, out: Path) -> dict:
    """Fit shared edit contrasts with patent-family and exact-scaffold exclusions."""
    spec = cfg["chemistry"]; raw = ROOT / cfg["paths"]["raw_dir"]
    files = sorted((raw / "chemistry").glob("*.tsv"))
    tables = [pd.read_csv(p, sep="\t", dtype=str, keep_default_na=False) for p in files]
    data = pd.concat(tables, ignore_index=True).drop_duplicates("ID")
    counts = {"downloaded_files": len(files), "unique_raw_rows": len(data)}
    data["outcome"] = pd.to_numeric(data["Inhibition"], errors="coerce")
    valid = data["outcome"].between(0, 100)
    for key in ["Antisense_seqence", "Sense_seqence"]:
        data[key] = data[key].str.upper().str.replace("T", "U", regex=False)
        valid &= data[key].str.fullmatch("[ACGU]+")
    for key in ["Cell_Type", "Concentration", "Time_of_administration", "patent_ID", "Title"]:
        valid &= ~data[key].str.strip().str.lower().isin(["", "nan", "unknown", "none", "not reported"])
    valid &= data["Concentration"].str.replace(" ", "", regex=False).str.fullmatch(r"[0-9.]+(?:nM|uM|pM|mM|\u03bcM|\u00b5M)", case=False)
    data = data[valid].copy(); counts["strict_in_vitro_rows"] = len(data)
    for key in ["Cell_Type", "Concentration", "Time_of_administration"]:
        data[key] = data[key].str.lower().str.replace(r"\s+", "", regex=True)
    data["source_group"] = data["Title"].str.lower().str.replace(r"\W+", "", regex=True)
    data["scaffold"] = data["Antisense_seqence"] + "|" + data["Sense_seqence"]
    group_keys = ["source_group", "scaffold", "Cell_Type", "Concentration", "Time_of_administration", "Target_Gene", "Accession_number"]
    encoded = []; parse_errors = 0
    for index, row in data.iterrows():
        try:
            anti = parse_modifications(row["Modification_Types_Antisense_strand"], len(row["Antisense_seqence"]))
            sense = parse_modifications(row["Modification_Types_Sense_strand"], len(row["Sense_seqence"]))
            if not anti or not sense:
                raise ValueError("missing positional chemistry")
            additive = chemical_tokens(row["Antisense_seqence"], anti, "anti", False) | chemical_tokens(row["Sense_seqence"], sense, "sense", False)
            context = chemical_tokens(row["Antisense_seqence"], anti, "anti", True) | chemical_tokens(row["Sense_seqence"], sense, "sense", True)
            signature = repr((anti, sense))
            encoded.append((index, additive, context, signature))
        except ValueError:
            parse_errors += 1
    counts["position_parse_excluded"] = parse_errors
    data = data.loc[[r[0] for r in encoded]].copy()
    data["signature"] = [r[3] for r in encoded]
    hasher = FeatureHasher(n_features=spec["hash_features"], input_type="dict", alternate_sign=True)
    xa = hasher.transform([r[1] for r in encoded]); xc = hasher.transform([r[2] for r in encoded])
    data["row_index"] = np.arange(len(data))
    left, right, labels, sources, scaffolds, groups, weights = [], [], [], [], [], [], []
    for group_id, (key, group) in enumerate(data.groupby(group_keys, sort=True)):
        representatives = group.sort_values("ID").drop_duplicates("signature").sort_values("signature")
        if len(representatives) < spec["min_records_per_group"]:
            continue
        base = representatives.iloc[0]
        for _, row in representatives.iloc[1:].iterrows():
            left.append(int(base["row_index"])); right.append(int(row["row_index"]))
            labels.append(float(row["outcome"] - base["outcome"]))
            sources.append(key[0]); scaffolds.append(key[1]); groups.append(group_id)
            weights.append(1 / (len(representatives) - 1))
    labels, sources, scaffolds, groups, weights = map(np.asarray, [labels, sources, scaffolds, groups, weights])
    counts.update(matched_groups=len(np.unique(groups)), contrasts=len(labels), source_families=len(np.unique(sources)), exact_scaffolds=len(np.unique(scaffolds)))
    write_json(out / "chemistry_eligibility.json", counts)
    if counts["matched_groups"] < spec["min_matched_groups"] or counts["source_families"] < spec["min_independent_sources"]:
        return {"status": "matched_data_gate_failed", "inventory": counts, "limits": "No predictive fits: matched comparison/source thresholds were not met."}
    matrices = {"additive": xa[right] - xa[left], "contextual": xc[right] - xc[left]}
    rows = []
    unique_sources = np.unique(sources)
    for seed in spec["seeds"]:
        rng = np.random.default_rng(seed)
        ordered = rng.permutation(unique_sources)
        ntest = max(spec["min_test_sources"], len(ordered) // 5)
        nval = max(1, len(ordered) // 5)
        test = np.isin(sources, ordered[:ntest])
        val = np.isin(sources, ordered[ntest:ntest + nval])
        train = ~(test | val)
        train &= ~np.isin(scaffolds, np.unique(scaffolds[test | val]))
        val &= ~np.isin(scaffolds, np.unique(scaffolds[test]))
        if min(train.sum(), val.sum(), test.sum()) < 10:
            rows.append({"seed": seed, "status": "split_insufficient", "train": int(train.sum()), "val": int(val.sum()), "test": int(test.sum())}); continue
        split = {name: np.flatnonzero(mask).tolist() for name, mask in [("train", train), ("val", val), ("test", test)]}
        write_json(out / f"chemistry_split_{seed}.json", split)
        np.savez_compressed(out / f"chemistry_truth_{seed}.npz", truth=labels[test], group=groups[test], source=sources[test])
        result = {"seed": seed, "status": "completed", "train": int(train.sum()), "val": int(val.sum()), "test": int(test.sum()),
                  "test_source_families": len(np.unique(sources[test])), "zero_change_mae": float(mean_absolute_error(labels[test], np.zeros(test.sum()))),
                  "validation_zero_change_mae": float(mean_absolute_error(labels[val], np.zeros(val.sum())))}
        for name, matrix in matrices.items():
            candidates = []
            if spec.get("include_zero_change"):
                candidates.append((result["validation_zero_change_mae"], "zero_change", None))
            for alpha in spec["ridge_grid"]:
                model = Ridge(alpha=alpha, fit_intercept=False, solver="lsqr", tol=1e-7)
                model.fit(matrix[train], labels[train], sample_weight=weights[train])
                value = mean_absolute_error(labels[val], model.predict(matrix[val]))
                candidates.append((value, alpha, model))
            value, alpha, model = min(candidates, key=lambda r: r[0])
            pred = model.predict(matrix[test]) if model is not None else np.zeros(test.sum())
            np.save(out / f"chemistry_{name}_pred_{seed}.npy", pred)
            np.save(out / f"chemistry_{name}_coef_{seed}.npy", model.coef_ if model is not None else np.zeros(matrix.shape[1]))
            from scipy.sparse import save_npz
            save_npz(out / f"chemistry_{name}_test_design_{seed}.npz", matrix[test])
            replay = np.asarray(matrix[test] @ np.load(out / f"chemistry_{name}_coef_{seed}.npy")).ravel()
            np.testing.assert_allclose(pred, replay, atol=1e-9)
            result[name] = {"alpha": alpha, "validation_mae": float(value), "test_mae": float(mean_absolute_error(labels[test], pred)),
                "test_r2": float(r2_score(labels[test], pred)), "prediction_replay": True}
        rows.append(result)
    write_json(out / "chemistry_trials.json", rows)
    completed = [r for r in rows if r["status"] == "completed"]
    return {"status": "restricted_contrast_models_evaluated" if completed else "all_strict_splits_insufficient", "inventory": counts,
        "trials": rows,
        "limits": "Same-scaffold metadata-matched database contrasts, not independently verified causal chemistry effects. Patent title groups approximate families. Small hashed ridge edit models; no full ENsiRNA/FRAMEs/MoCHI comparison, no de novo chemistry, no external experiment. Outcome units are inhibition percentage points."}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/rna_ijcai_pilots_20261109.yaml")
    parser.add_argument("--only", choices=["repair", "search", "folds", "library", "chemistry"])
    args = parser.parse_args()
    config_path = ROOT / args.config; raw_cfg = yaml.safe_load(config_path.read_text())
    parent = ROOT / raw_cfg["parent_config"] if "parent_config" in raw_cfg else None
    cfg = merge_configs(yaml.safe_load(parent.read_text()), raw_cfg) if parent else raw_cfg
    set_seed(cfg["seed"])
    out = ROOT / cfg["paths"]["results_dir"]; out.mkdir(parents=True, exist_ok=True)
    setup_logging("INFO", out / ((args.only or "all") + "_run.log"))
    methods = {"repair": repair_probe, "search": search_probe, "folds": folds_probe, "library": library_probe, "chemistry": chemistry_probe}
    manifest = {"config_sha256": digest(config_path), "python": platform.python_version(),
        "config_inputs_sha256": {str(p.relative_to(ROOT)): digest(p) for p in [config_path, parent] if p},
        "resolved_config": cfg,
        "source_sha256": {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__), ROOT / "src/models/ijcai_pilots.py"]},
        "scope": cfg["gates"], "command": sys.argv}
    write_json(out / ((args.only or "all") + "_manifest.json"), manifest)
    summary = {}
    for name in ([args.only] if args.only else list(methods)):
        try:
            LOG.info("START %s", name)
            summary[name] = methods[name](cfg, out)
            LOG.info("COMPLETE %s: %s", name, summary[name]["status"])
        except Exception as exc:
            LOG.exception("FAILED %s", name)
            summary[name] = {"status": "execution_failed", "error": f"{type(exc).__name__}: {exc}"}
        write_json(out / ((args.only or "all") + "_summary.json"), summary)
    if not args.only:
        write_json(out / "summary.json", summary)
    print(json.dumps({name: value["status"] for name, value in summary.items()}))
    if any(value["status"] == "execution_failed" for value in summary.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
