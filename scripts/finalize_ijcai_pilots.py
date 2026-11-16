"""Recompute saved pilot metrics and export small receipts without raw datasets."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tarfile
import xml.etree.ElementTree as ET

import numpy as np
from scipy.sparse import load_npz
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def read_json(path: Path) -> dict | list:
    """Read a completed result; absence is a failure rather than a fabricated default."""
    return json.loads(path.read_text())


def sha256(path: Path) -> str:
    """Hash artifacts without loading large raw sources into memory."""
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/rna_ijcai_pilots_20261109.yaml")
    parser.add_argument("--controls", default="configs/rna_ijcai_pilot_controls_20261109.yaml")
    parser.add_argument("--filter", default="configs/rna_ijcai_search_filter_20261109.yaml")
    parser.add_argument("--export-dir", default="docs/completed_experiments/ijcai_pilots_20261109")
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    controls = yaml.safe_load((ROOT / args.controls).read_text())
    filter_cfg = yaml.safe_load((ROOT / args.filter).read_text())
    primary, control, filtered = [ROOT / c["paths"]["results_dir"] for c in [cfg, controls, filter_cfg]]
    set_seed(cfg["seed"]); setup_logging("INFO", primary / "finalize.log")
    source_receipts = read_json(primary / "source_receipts.json")
    checked = []
    for receipt in source_receipts:
        if receipt["downloaded"]:
            actual = sha256(ROOT / receipt["path"])
            if actual != receipt["sha256"]:
                raise ValueError("download input hash mismatch: " + receipt["path"])
            checked.append({"path": receipt["path"], "sha256": actual})
    graph_hashes = {key: sha256(ROOT / cfg["paths"][key]) for key in ["graph", "nodes", "rna_features", "coverage"]}
    coverage = read_json(ROOT / cfg["paths"]["coverage"])
    assert coverage["rna_fm_used"] is True
    archives = [ROOT / "results" / name for name in ["ijcai_pilots_impl_20261109.tar.gz", "ijcai_pilots_controls_20261109.tar.gz", "ijcai_pilots_filter_20261109.tar.gz"]]
    snapshots = {}
    for path in archives:
        with tarfile.open(path) as archive:
            snapshots[path.name] = {m.name: hashlib.sha256(archive.extractfile(m).read()).hexdigest()
                for m in archive.getmembers() if m.isfile()}
    source_checks = []
    for directory in [primary, control, filtered]:
        for path in directory.glob("*_manifest.json"):
            manifest = read_json(path)
            for source, expected in manifest.get("source_sha256", {}).items():
                if not any(snapshot.get(source) == expected for snapshot in snapshots.values()):
                    raise ValueError("no preserved matching source snapshot for " + source)
            source_checks.append(str(path.relative_to(ROOT)))
    chemical = read_json(control / "chemistry_summary.json")["chemistry"]
    checks = []
    for trial in chemical["trials"]:
        if trial["status"] != "completed":
            continue
        seed = trial["seed"]
        truth = np.load(control / f"chemistry_truth_{seed}.npz")["truth"]
        for model in ["additive", "contextual"]:
            saved = np.load(control / f"chemistry_{model}_pred_{seed}.npy")
            coefficients = np.load(control / f"chemistry_{model}_coef_{seed}.npy")
            matrix = load_npz(control / f"chemistry_{model}_test_design_{seed}.npz")
            replay = np.asarray(matrix @ coefficients).ravel()
            np.testing.assert_allclose(replay, saved, atol=1e-9, rtol=1e-9)
            mae = float(np.abs(truth - saved).mean())
            r2 = float(1 - ((truth - saved) ** 2).sum() / ((truth - truth.mean()) ** 2).sum())
            if abs(mae - trial[model]["test_mae"]) > 1e-10 or abs(r2 - trial[model]["test_r2"]) > 1e-10:
                raise ValueError("saved metric recomputation failed")
            checks.append({"seed": seed, "model": model, "mae": mae, "r2": r2, "max_replay_error": float(np.abs(replay - saved).max())})
    fold = read_json(control / "folds_summary.json")["folds"]
    fold_trials = read_json(control / "fold_trials.json")
    fold_coverage = sum(r["score_gap_per_base"] <= fold["calibration_gap_per_base"] for r in fold_trials) / len(fold_trials)
    assert abs(fold_coverage - fold["reference_coverage"]) < 1e-12
    tests = ET.parse(filtered / "repository_tests.xml").getroot()
    test_summary = {key: sum(int(s.get(key, 0)) for s in tests.findall("testsuite")) for key in ["tests", "errors", "failures", "skipped"]}
    if test_summary["errors"] or test_summary["failures"]:
        raise ValueError("final repository tests did not pass")
    results = {
        "repair": read_json(primary / "repair_summary.json")["repair"],
        "search": {"initial_branch_and_bound": read_json(primary / "search_summary.json")["search"],
                   "cached_branch_and_bound": read_json(control / "search_summary.json")["search"],
                   "ordinary_exact_filter": read_json(filtered / "search_summary.json")["search"]},
        "folds": fold,
        "library": read_json(primary / "library_summary.json")["library"],
        "chemistry": chemical}
    completed = [t for t in chemical["trials"] if t["status"] == "completed"]
    means = {"zero_change": float(np.mean([t["zero_change_mae"] for t in completed]))}
    means.update({name: float(np.mean([t[name]["test_mae"] for t in completed])) for name in ["additive", "contextual"]})
    verdicts = {
        "repair": "Exact restricted repair works, but standard sufficient statistics already provides it and no efficiency/new-method advantage was established.",
        "search": "Both branch-and-bound pilots fail the preset speed gate. The ordinary exact filter is a stronger simple baseline; no learned predictive advantage was tested.",
        "folds": "The restricted set representation executes, but observed coverage is below the target and pair-level conclusions are completely ambiguous. No useful new inference contribution demonstrated.",
        "library": "Real assay test could not be completed from the checked sources; synthetic simultaneous calibration is an established baseline and not biological validation.",
        "chemistry": "Matched contrasts exist, but contextual edit transfer does not reliably improve on the zero-change control across source/scaffold exclusions. No broad chemical-transfer benefit established."}
    verification = {"download_hashes_checked": len(checked), "source_snapshots_checked": source_checks,
        "graph_input_sha256": graph_hashes, "chemical_prediction_replays": checks,
        "fold_reference_coverage_recomputed": fold_coverage, "repository_tests": test_summary,
        "scope": "Same-author scripted recomputation of stored evidence; not independent peer review."}
    summary = {"status": "completed_bounded_pilots", "date": "2026-11-09", "results": results,
        "mean_chemistry_test_mae_pp": means, "verdicts": verdicts, "verification": verification,
        "conclusion": "No candidate is established as a successful new IJCAI method. These are restricted prototypes/data audits, not a refutation of all possible methods in each direction. Post-pilot controls are disclosed separately."}
    (primary / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    (primary / "verification.json").write_text(json.dumps(verification, indent=2, allow_nan=False) + "\n")
    export = ROOT / args.export_dir; export.mkdir(parents=True, exist_ok=True)
    copies = [(primary / "summary.json", "summary.json"), (primary / "verification.json", "verification.json"),
        (primary / "source_receipts.json", "source_receipts.json"), (primary / "repair_trials.json", "repair_trials.json"),
        (primary / "search_trials.json", "search_initial_trials.json"), (control / "search_trials.json", "search_cached_trials.json"),
        (filtered / "search_trials.json", "search_filter_trials.json"), (control / "fold_trials.json", "fold_trials.json"),
        (control / "fold_source_errors.json", "fold_source_errors.json"), (control / "chemistry_eligibility.json", "chemistry_eligibility.json"),
        (primary / "chemistry_trials.json", "chemistry_initial_trials.json"), (control / "chemistry_trials.json", "chemistry_control_trials.json"),
        (primary / "library_audit.json", "library_audit.json"), (filtered / "repository_tests.xml", "final_tests.xml")]
    for source, name in copies:
        shutil.copyfile(source, export / name)
    for prefix, directory in [("initial", primary), ("controls", control), ("filter", filtered)]:
        for path in directory.glob("*_manifest.json"):
            shutil.copyfile(path, export / (prefix + "_" + path.name))
    export_manifest = {p.name: sha256(p) for p in export.iterdir() if p.is_file() and p.name != "artifact_manifest.json"}
    (export / "artifact_manifest.json").write_text(json.dumps(export_manifest, indent=2) + "\n")
    LOG.info("finalized %d small evidence files", len(export_manifest))
    print(json.dumps({"tests": test_summary, "mean_chemistry_test_mae_pp": means,
        "filter_speedup": results["search"]["ordinary_exact_filter"]["median_speedup"], "export": str(export)}))


if __name__ == "__main__":
    main()
