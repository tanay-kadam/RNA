"""Evaluate native author heuristics with validation-only AA-DC calibration."""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np
import scipy.sparse as sp
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".meeting_deps"))
from scripts.run_leaderboard_variant import variant_slug
from scripts.run_meeting_benchmark import digest, evaluate, load_inputs, write_json
from src.models.author_linkpred import load_module
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def aa_dc_scorer(module: object, A: sp.csr_matrix, p: dict, spec: dict) -> tuple[object, dict]:
    """Reuse the author's progressive gate and Hits@50 L3 anchor search."""
    inv = module.precompute_inv_log_deg(A)
    weighted = module.precompute_aa_matrix(A, inv)
    adj = module.build_adj(A.shape[0], p["train_positive"])
    lcc = module.compute_exact_lcc(A)
    base = dict(A=A, A_invlog=weighted, inv_log_deg=inv, adj=adj, use_gate=True,
                gate_mode="threshold", ext_threshold=spec["ext_threshold"], ext_penalty=spec["ext_penalty"],
                lcc=lcc, use_l3=True, rescue_mode="anchor", anchor_scale=0., collect_l3=True, show_progress=False)
    pos_edges = p["val_pairs"][p["val_labels"] == 1]
    neg_edges = p["val_pairs"][p["val_labels"] == 0]
    pos, aa_pos, _, ext_pos, _ = module.score_edges(pos_edges, **base)
    neg, aa_neg, _, ext_neg, _ = module.score_edges(neg_edges, **base)
    mask_pos, mask_neg = np.flatnonzero(aa_pos > 0), np.flatnonzero(aa_neg > 0)
    gate = None
    if len(mask_pos) and len(mask_neg):
        k = spec["calibration_top_k"]
        ip = mask_pos[np.argsort(pos[mask_pos])[-k:]]
        ine = mask_neg[np.argsort(neg[mask_neg])[-k:]]
        lp = lcc[pos_edges[ip]].mean(1)
        ln = lcc[neg_edges[ine]].mean(1)
        gate = module.calibrate_gate_thresholds(ext_pos[ip], lp, ext_neg[ine], ln,
                    pos_protection_q=spec["pos_protection_q"], margin=spec["calibration_margin"])
    base.update(gate_mode="progressive", gate_thresholds=gate)
    yp, ap, _, _, stats_pos = module.score_edges(pos_edges, **base)
    yn, an, _, _, stats_neg = module.score_edges(neg_edges, **base)
    positives = stats_pos.get("l3_values", np.array([], dtype=np.float32))
    negatives = stats_neg.get("l3_values", np.array([], dtype=np.float32))
    neg_boundary = yn[an > 0]
    k = spec["calibration_hits_k"]
    kth = float(np.partition(neg_boundary, -k)[-k]) if len(neg_boundary) >= k else float(np.max(neg_boundary)) if len(neg_boundary) else 0.
    search = module.optimize_anchor_q(yp, yn, positives, negatives, kth_aa=kth, K=k)
    scale = float(search["best_anchor_scale"])
    base.update(anchor_scale=scale, collect_l3=False)

    def scorer(pairs: np.ndarray) -> np.ndarray:
        forward = module.score_edges(pairs, **base)[0]
        backward = module.score_edges(pairs[:, ::-1], **base)[0]
        return .5 * (forward + backward)

    return scorer, {"gate_thresholds": gate, "anchor_search": search, "anchor_scale": scale, "selection": "author validation Hits@50 gate/anchor calibration; no test labels"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--names", nargs="+")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--target", choices=["rri", "ppi"])
    parser.add_argument("--split", choices=["random", "cold_node"])
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg["execution"]["threads"])
    base = yaml.safe_load((ROOT / cfg["base_config"]).read_text())
    data, _, _ = load_inputs(base)
    protocols = list(itertools.product(cfg["scope"]["datasets"], cfg["scope"]["splits"], cfg["scope"]["seeds"]))
    protocols = [(target, split, seed) for target, split, seed in protocols if
                 (args.target is None or target == args.target) and (args.split is None or split == args.split) and (args.seed is None or seed == args.seed)]
    if args.smoke:
        protocols = [("rri", "random", 0)]
    for target, split, seed in protocols:
        set_seed(seed)
        path = ROOT / cfg["previous_suite"] / "protocols" / f"{target}_{split}_seed{seed}"
        p = dict(np.load(path / "candidates.npz"))
        metadata = json.loads((path / "protocol.json").read_text())
        assert digest(path / "candidates.npz") == metadata["candidates_sha256"]
        graph = p["train_positive"]
        row, col = np.concatenate([graph[:, 0], graph[:, 1]]), np.concatenate([graph[:, 1], graph[:, 0]])
        A = sp.csr_matrix((np.ones(len(row), dtype=np.float32), (row, col)), shape=(len(data["types"]), len(data["types"])))
        for name in args.names or cfg["heuristics"]:
            spec = cfg["heuristics"][name]
            revision = f"_r{spec['revision']}" if "revision" in spec else ""
            out = ROOT / "results/runs" / f"{cfg['run_name']}_{variant_slug(name)}_{target}_{split}_seed{seed}{revision}{'_smoke' if args.smoke else ''}"
            out.mkdir(parents=True, exist_ok=True)
            if (out / "summary.json").exists():
                old = json.loads((out / "summary.json").read_text())
                if old["status"] == "completed" and old["adapter"] == spec:
                    continue
                raise RuntimeError(f"refusing to replace partial heuristic record {out}")
            setup_logging("INFO", log_file=out / "train.log")
            started = time.time()
            source = ROOT / "third_party/leaderboard" / spec["source"]
            module = load_module("leaderboard_heuristic_" + digest(source)[:12], source,
                                 {"src, dst = edge_index[0, ind], edge_index[1, ind]": "src, dst = edge_index[0, ind].numpy(), edge_index[1, ind].numpy()"})
            record = {"run_name": out.name, "variant": name, "model": name, "target": target, "split": split, "seed": seed,
                      "status": "running", "smoke": args.smoke, "adapter": spec, "device": "cpu (declared native sparse heuristic)",
                      "input_provenance": base["input_provenance"], "protocol": str(path), "protocol_sha256": metadata["candidates_sha256"],
                      "author_commit": subprocess.check_output(["git", "-C", str(source.parents[len(Path(spec['source']).parts) - 2]), "rev-parse", "HEAD"], text=True).strip(),
                      "code_sha256": {str(f.relative_to(ROOT)): digest(f) for f in [Path(__file__), source]}, "official_ogb_reproduction": False}
            write_json(out / "summary.json", record)
            (out / "resolved_config.yaml").write_text(yaml.safe_dump({"suite": cfg, "variant": spec}, sort_keys=False))
            (out / "links_report.txt").write_text(f"{name}: native author sparse scorer; {target}/{split}/seed{seed}; protocol={path}\n")
            LOG.info("starting native heuristic %s", out.name)
            try:
                if spec["function"] == "aa_dc":
                    score, calibration = aa_dc_scorer(module, A, p, spec)
                    record["calibration"] = calibration
                else:
                    function = getattr(module, spec["function"])
                    def score(pairs: np.ndarray) -> np.ndarray:
                        return function(A, torch.as_tensor(pairs.T.copy(), dtype=torch.long))[0].numpy()
                result = evaluate(score, p, out)
                record.update(status="completed", metrics=result, predictions=str(out / "predictions.npz"),
                              predictions_sha256=digest(out / "predictions.npz"), checkpoint=None, elapsed_seconds=time.time() - started)
                LOG.info("completed %s AUROC %.5f", out.name, result["test_matched"]["auroc"])
            except Exception as exc:
                record.update(status="failed", error=str(exc), traceback=traceback.format_exc())
                LOG.exception("heuristic failed")
            write_json(out / "summary.json", record)
            if record["status"] != "completed":
                raise SystemExit(1)
    print(json.dumps({"status": "completed", "protocols": len(protocols), "smoke": args.smoke}))


if __name__ == "__main__":
    main()
