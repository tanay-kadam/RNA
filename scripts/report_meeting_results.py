"""Generate meeting answers, scientific figures and an inline-data review canvas."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import statistics
import sys

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def estimate(row: dict, metric: str = "auroc") -> str:
    """Format the mean and sample standard deviation across the three seeds."""
    value = row["metrics"][metric]
    return f"{value['mean']:.4f} ± {value['sd']:.4f}"


def write_table(headers: list[str], rows: list[list[str]]) -> str:
    """Render an escaped, portable HTML table for the exported report."""
    return "<table><thead><tr>" + "".join(f"<th>{html.escape(h)}</th>" for h in headers) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>" for row in rows) + "</tbody></table>"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    suite = ROOT / cfg["paths"]["results_dir"] / "runs" / cfg["run_name"]
    setup_logging("INFO", log_file=suite / "report.log")
    read = lambda name: json.loads((suite / name).read_text())
    audit, diagnostics, graph = read("audited_results.json"), read("diagnostics.json"), read("graph_summary.json")
    assert audit["status"] == "passed" and read("summary.json")["audit_status"] == "passed"
    rows = audit["aggregation"]
    winners = audit["validation_selected_target_only_models"]
    execution = read("execution_summary.json")
    methods = read("ogb_methods_inventory.json")
    rna, protein = read("feature_coverage.json"), read("protein_feature_coverage.json")
    sections: list[tuple[str, str]] = []
    sections.append(("Completed scope and provenance", f"Training completed on seeklab on 22 October 2026. Audited on 24 October 2026. All 468 full runs completed: 456 controlled comparisons and 12 unified-checkpoint runs; zero failed shards. Forty-five smoke runs are excluded. The implementing agent recomputed all 492 task-level metric records, checked 15 split protocols, verified validation checkpoint selection, and replayed 60 representative scorers/checkpoints, including all four unified models on all three tasks. This is an artifact audit, not an independent scientific review.\n\nThe suite contains 20 methods: {', '.join(cfg['experiments']['models'])}. Only the four message-passing encoders and five structural controls receive all three graph contexts. The OGB source snapshot contains {len(methods)} entries and {len(set(m['method'] for m in methods))} distinct method names. The remaining named leaderboard variants have NOT been run; zero official OGB benchmark scores were reproduced. NCN/BUDDY/ELPH use pinned author code with project adapters. HGT is the repository's HGT-style implementation."))
    sections.append(("How training and splits work", "Random-edge evaluation uses 85% training, 5% validation and 10% test positive pairs. Canonical undirected pairs are split before graph construction. The identical saved splits and candidates are reused across methods and contexts within each seed.\n\nCold-node evaluation assigns 5% of target nodes to validation and 10% to test, disjointly. All edges touching test/validation cold nodes are excluded from training labels, training negatives and auxiliary message-passing structure. Edges joining a validation-cold node to a test-cold node are dropped and counted. Cold evaluation includes cold–warm and same-group cold–cold pairs; it is not exclusively cold–cold prediction. Reference sequence features remain available at evaluation.\n\nClassification uses one filtered nonedge per retained positive with matching endpoint subtype and tie-preserving training-degree bins (200 bins). Known positives and classification negatives from other splits are excluded. Candidate shortages drop the affected positive query and are recorded; scores therefore apply to the retained candidate population. Uniform negatives are a separate diagnostic. Ranking retains at most 1,000 positive queries with exactly 100 unique matched negative tails per query (20 degree bins), filtered against known positives and prior classification negatives. Ties use mean optimistic/pessimistic rank.\n\nNeural runs use hidden size 64, two layers, dropout 0.2, Adam lr 0.001, at most 150 epochs, minimum 20 epochs and patience 15. At most 100,000 supervised pairs are sampled per epoch. NCN instead uses target-masked minibatches and multiple optimizer steps per epoch. Checkpoints are selected on fixed validation AUROC; F1 thresholds use validation labels only. Three seeds (0, 1, 2) are reported as mean ± sample SD. Walks use five length-20 walks/node, window 5 and three unsupervised epochs; isolated cold nodes receive zero vectors. The common budget is not equivalent optimization or hyperparameter tuning across methods."))
    selected_lines = [f"{r['target'].upper()} / {r['split']}: {r['model']}; test AUROC {estimate(r)}, AP {estimate(r, 'average_precision')}, MRR {estimate(r, 'mrr')}." for r in winners]
    sections.append(("Which model should I present?", "Models below are selected by mean validation AUROC among the 20 target-only methods, then their untouched test scores are reported.\n\n" + "\n\n".join(selected_lines) + "\n\nRNA performance falls sharply on held-out node IDs: ELPH reaches only about 0.55 AUROC, while PPI cold-node MLP reaches about 0.86. Cold-node RNA generalization remains weak under this protocol. PPI sequence features provide a useful cold-node signal, but a homology-cluster split has not been tested. NCN's random-split PPI score is very high; target held-out pairs are absent from the message-passing graph and checkpoint scores were replayed. Strong structural baselines and the diagnostic common-neighbor distributions indicate this split is substantially easier than unseen-protein evaluation. Do not call this an OGB result or prospective biological validation."))
    ppi = audit["graph"]["ppi"]
    hubs = ", ".join(f"{h['name']} ({h['degree']})" for h in ppi["highest_degree_proteins"][:5])
    sections.append(("Protein–protein data in detail", f"Human STRING v12 physical associations at combined score ≥700 produce {graph['protein_nodes']:,} proteins and {graph['protein_protein_pairs']:,} unique undirected pairs. These are physical associations, including shared complexes; they are not all experimentally established direct binary binding. No edge weights are used by the predictors. PPI has {ppi['components']} components, a largest component of {ppi['largest_component']:,} ({100 * ppi['largest_component_fraction']:.2f}%), median degree {ppi['degree_quantiles']['median']:.0f}, mean degree {ppi['mean_degree']:.2f}, and maximum degree {ppi['degree_quantiles']['max']:.0f}. Highest-degree proteins: {hubs}. These hubs illustrate why uniform-negative and degree-matched comparisons must be distinguished.\n\nESM-2 t6/8M layer-6 mean-pooled features cover all {protein['encoded']:,} proteins (320 dimensions). {protein['truncated']:,} sequences are prefix-truncated to 1,022 residues. RNA-FM provides 640-dimensional features for {rna['encoded']:,}/{rna['total_rna']:,} RNA nodes ({100 * rna['coverage_fraction']:.2f}%); {rna['truncated']:,} encoded RNA sequences are truncated at 1,022 nucleotides. Unmapped RNA rows remain zero with explicit coverage/type flags. RNA and protein channels are separate and scaled using training-domain nodes; the other domain uses its shared available reference set. The same feature matrix is used across contexts.\n\nNPInter yielded {graph['bridge_mapping']['source_rna_protein_rows']:,} human RNA–protein source rows; {graph['bridge_mapping']['mapped_rows']:,} mapped rows collapse to {graph['rna_protein_pairs']:,} unique bridges. {graph['bridge_mapping']['unresolved_or_conflicting_rna']:,} rows failed the RNA stage and {graph['bridge_mapping']['unresolved_or_conflicting_protein']:,} failed the subsequent protein stage. Ambiguous aliases are dropped. This restriction to existing RNA nodes creates selection bias and should be disclosed."))
    sections.append(("Can we make one big network?", f"Yes, a mostly connected heterogeneous network is feasible. The graph has {graph['num_nodes']:,} nodes and {sum(graph[k] for k in ['rna_rna_pairs', 'rna_protein_pairs', 'protein_protein_pairs']):,} pairs: {graph['rna_rna_pairs']:,} RNA–RNA, {graph['rna_protein_pairs']:,} RNA–protein and {graph['protein_protein_pairs']:,} protein–protein. Adding the bridges reduces components from {audit['graph']['disconnected_union']['components']:,} in the disconnected union to {graph['components']:,}; the largest component contains {graph['largest_component']:,} nodes ({100 * audit['graph']['joint']['largest_component_fraction']:.2f}%). It still has 312 components, so describing it as one fully connected component would be inaccurate.\n\nPredictive improvement is not consistent. Across the four neural models and two targets/splits, several paired differences are negative or small relative to seed variability. For random RNA prediction, GCN, GraphSAGE and R-GCN all lose AUROC when bridges are added. Cold RNA R-GCN gains 0.0138 ± 0.0117 AUROC, but absolute performance remains weak. Random PPI HGT gains 0.00238 ± 0.00065 over both target-only and disconnected-union controls; it does not exceed target-only NCN. These are initial three-seed observations without multiplicity correction or significance claims. A large mean GCN gain on random PPI has SD 0.0575 and is not a stable general benefit.\n\nOne model can also predict all three relation types from one checkpoint. The unified experiment holds out each relation separately, message-passes only their training-edge union, and selects one checkpoint by macro validation AUROC. GraphSAGE yields RNA–RNA AUROC 0.6813 ± 0.0049, RNA–protein 0.7598 ± 0.0050, and PPI 0.9531 ± 0.0015. These scores demonstrate feasibility, not superiority: the unified and controlled experiments have different auxiliary-edge visibility. All four shared model checkpoints were reloaded and all three task predictions reproduced."))
    sections.append(("What can and cannot be claimed", "SUPPORTED: the declared 468-run suite completed with reproducible saved metrics; RNA/protein bridges connect most nodes; a single shared checkpoint can score all three edge types.\n\nSUPPORTED WITH CAVEAT: NCN is the validation-selected random-split winner among these fixed-budget target-only methods; cold PPI sequence-feature MLP generalizes to held-out IDs. These results use three seeds, one dataset construction and one shared hyperparameter budget.\n\nUNSUPPORTED: joint training universally improves both RNA and PPI; all 117 leaderboard variants were tested; these scores match OGB protocols; or predicted nonedges are experimentally verified interactions.\n\nLimitations: candidate nonedges are unlabeled, not verified negatives; random partitions preserve complexes, homologs and study-specific evidence; cold IDs are not cold sequence families; source annotation and pretrained encoders may contain unsupervised sequence overlap. No temporal, leave-study-out, homology-cluster, tissue-specific or prospective validation was performed. The original RNA graph's source study provenance cannot be reconstructed solely from this bundle. Feature missingness and transcript mapping affect RNA coverage. Protein features are smaller-model embeddings, and long-sequence prefix truncation loses information. Small paired gains need more seeds and properly tuned models before strong claims. No hyperparameter search was run. Existing historical metrics are not directly comparable to this corrected protocol and feature bundle."))
    start = min(datetime.fromisoformat(r["started_utc"].replace("Z", "+00:00")) for r in execution["shards"])
    finish = max(datetime.fromisoformat(r["finished_utc"].replace("Z", "+00:00")) for r in execution["shards"])
    sections.append(("Run time and reproducibility", f"The full training matrix ran concurrently on eight NVIDIA L40S GPUs from {start.isoformat()} to {finish.isoformat()}, {(finish - start).total_seconds() / 60:.1f} minutes wall time. This excludes downloads, mapping, sequence feature generation, smoke tests and audit. Actual per-model per-run median/min/max timings are in diagnostics.json and the interactive review. Every run retains summary.json, resolved YAML, links_report.txt, logs and predictions; learned models retain checkpoints and histories. run_artifact_manifest.json hashes the artifacts. environment.json records dependencies and pinned author commits. final_source.tar.gz and its manifest preserve the finalized source.\n\nRecompute: env PYTHONPATH=/home/tkadam/rna_remote/.meeting_deps python3 scripts/audit_meeting_results.py --config results/runs/meeting_linkpred_20261022/execution_config.yaml --replay-gpu 0\n\nRemote root: /home/tkadam/rna_remote. Suite: results/runs/meeting_linkpred_20261022. Individual directories use the same prefix followed by target, split, context, model and seed. Raw data, generated graphs and checkpoints stay on SSH and are not committed.\n\nPreparation failures are preserved: initial missing-ptflops encoder smoke, an initial YAML version-string setup failure, failed live Ensembl retrieval attempts, and a corrupted overlapping-download archive detected by CRC and replaced before the graph/features/training were built. The downloader now uses unique temporary paths and CRC checks. NONCODE coordinate retrieval used an expired-certificate exception recorded in config/source provenance. The original unverified legacy features were not reused. The full test log records 184 passed tests before the matrix."))
    sources = [("OGB leaderboard snapshot (method inventory)", "https://ogb.stanford.edu/docs/leader_linkprop/"),
               ("OGB link prediction dataset/protocol definitions", "https://ogb.stanford.edu/docs/linkprop/"),
               ("NCN author implementation", "https://github.com/GraphPKU/NeuralCommonNeighbor"),
               ("BUDDY/ELPH author implementation", "https://github.com/melifluos/subgraph-sketching"),
               ("ESM author repository", "https://github.com/facebookresearch/esm")]
    sections.append(("How this differs from OGB", "ogbl-ppa covers proteins across 58 species and mixed biological associations; its throughput split evaluates Hits@100 against 3 million negative edges. This experiment uses human STRING v12 physical associations, random/cold-ID splits, AUROC/AP and MRR against 100 negatives/query. The scores are not comparable. OGB's biomedical knowledge graph has protein, disease, drug, side-effect and function entities; adding RNA requires mapped biological bridge edges. The linked leaderboard spans seven datasets and many specialized variants. Remaining methods such as SEAL, Neo-GNN, NCNC, SUREL and GraphGPT require separate faithful adapters/pilots; they are not silently represented by this suite's baselines.\n\n" + "\n\n".join(f"{title}: {url}" for title, url in sources)))
    markdown = "# RNA/protein link prediction: completed experiments\n\n" + "\n\n".join(f"## {title}\n\n{body}" for title, body in sections) + "\n"
    (suite / "meeting_answers.md").write_text(markdown, encoding="utf-8")
    tables = []
    for target in ["rri", "ppi"]:
        for split in cfg["experiments"]["splits"]:
            subset = sorted([r for r in rows if r["target"] == target and r["split"] == split and r["context"] == "target_only"], key=lambda r: -r["metrics"]["validation_auroc"]["mean"])
            tables.append(f"<h2>{target.upper()} / {split}: all 20 target-only methods</h2><p>Sorted by mean validation AUROC. Values are mean ± sample SD across seeds 0, 1, 2.</p>" + write_table(["Method", "Validation AUROC", "Test AUROC", "Test AP", "MRR / 100 negatives"], [[r["model"], estimate(r, "validation_auroc"), estimate(r), estimate(r, "average_precision"), estimate(r, "mrr")] for r in subset]))
    delta_rows = [r for r in audit["paired_deltas"] if r["model"] in cfg["multitask"]["models"]]
    tables.append("<h2>Paired joint-network differences</h2><p>Same seed, same target split and candidates. Positive = joint graph improves AUROC. Mean ± sample SD.</p>" + write_table(["Target", "Split", "Model", "Contrast", "ΔAUROC"], [[r["target"], r["split"], r["model"], r["contrast"], estimate(r)] for r in delta_rows]))
    tables.append("<h2>Unified single-checkpoint results</h2>" + write_table(["Target", "Model", "AUROC", "AP", "MRR"], [[r["target"], r["model"], estimate(r), estimate(r, "average_precision"), estimate(r, "mrr")] for r in rows if r["context"] == "unified"]))
    tables.append("<h2>Actual split sizes and candidate shortfalls</h2>" + write_table(["Protocol", "Train positives", "Val positives", "Test positives", "Dropped cross-cold", "Classification retained / requested", "Ranking retained / requested"], [[p["protocol"], str(p["positive_counts"]["train"]), str(p["positive_counts"]["val"]), str(p["positive_counts"]["test"]), str(p["positive_counts"]["dropped_cross_cold"]), "; ".join(f"{s}: {p['candidates'][s]['retained']}/{p['candidates'][s]['requested']}" for s in ["train", "val", "test"]), f"{p['candidates']['ranking']['retained']}/{p['candidates']['ranking']['requested']}"] for p in audit["protocol_checks"]]))
    tables.append("<h2>Per-model run time on L40S (seconds)</h2>" + write_table(["Model", "Runs", "Median (s)", "Minimum (s)", "Maximum (s)"], [[r["model"], str(r["runs"]), f"{r['median']:.2f}", f"{r['min']:.2f}", f"{r['max']:.2f}"] for r in diagnostics["per_model_timing_seconds"]]))
    body = "".join(f"<section><h2>{html.escape(title)}</h2>" + "".join(f"<p>{html.escape(p)}</p>" for p in text.split("\n\n")) + "</section>" for title, text in sections)
    page = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>RNA/PPI completed experiments</title><style>body{font:16px/1.6 system-ui,sans-serif;max-width:1150px;margin:40px auto;padding:0 24px;color:#17212b;background:#fff}h1{font-size:30px}h2{font-size:22px;margin-top:36px}p{max-width:950px}table{border-collapse:collapse;font-size:13px;width:100%;margin:16px 0 36px}th,td{padding:8px;text-align:left;border-bottom:1px solid #ddd}th{background:#f3f5f7}img{max-width:100%}@media print{body{margin:10px}h2{break-after:avoid}tr{break-inside:avoid}}</style><h1>RNA/protein link prediction: completed experiments</h1>' + body + "".join(tables) + '<h2>Exportable figures</h2><img src="figures/target_only_comparison.png" alt="20-method target-only mean test AUROC with three-seed SD"><img src="figures/joint_effect.png" alt="Paired effect of joint graph versus target-only graph"><img src="figures/training_curves.png" alt="Validation curves and selected epochs for the validation-selected models"></html>'
    (suite / "meeting_answers.html").write_text(page, encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figdir = suite / "figures"
    figdir.mkdir(exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(16, 13))
    for ax, (target, split) in zip(axes.flat, [("rri", "random"), ("rri", "cold_node"), ("ppi", "random"), ("ppi", "cold_node")]):
        subset = sorted([r for r in rows if r["target"] == target and r["split"] == split and r["context"] == "target_only"], key=lambda r: r["metrics"]["validation_auroc"]["mean"])
        y = np.arange(len(subset))
        ax.errorbar([r["metrics"]["auroc"]["mean"] for r in subset], y, xerr=[r["metrics"]["auroc"]["sd"] for r in subset], fmt="o", color="#245878", markersize=4, capsize=2)
        ax.set(yticks=y, yticklabels=[r["model"] for r in subset], xlim=(.38, 1.02), xlabel="Held-out test AUROC (mean ± sample SD; 3 seeds)", ylabel="Method (ordered by validation AUROC)", title=f"{target.upper()} / {split}")
        ax.axvline(.5, color="gray", linestyle="--", linewidth=1)
    fig.suptitle("Target-only link prediction: all 20 methods", fontsize=16)
    fig.text(.01, .005, "Source: seeklab meeting_linkpred_20261022; training 22 Oct 2026, audited 24 Oct. Matched candidates; project protocol, not OGB scores.", fontsize=9)
    fig.tight_layout(rect=(0, .025, 1, .96))
    fig.savefig(figdir / "target_only_comparison.png", dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(2, 2, figsize=(12, 7))
    for ax, (target, split) in zip(axes.flat, [("rri", "random"), ("rri", "cold_node"), ("ppi", "random"), ("ppi", "cold_node")]):
        subset = [r for r in delta_rows if r["target"] == target and r["split"] == split and r["contrast"] == "joint minus target_only"]
        ax.errorbar(np.arange(len(subset)), [r["metrics"]["auroc"]["mean"] for r in subset], yerr=[r["metrics"]["auroc"]["sd"] for r in subset], fmt="o", color="#245878", capsize=4)
        ax.axhline(0, color="gray", linewidth=1)
        ax.set(xticks=np.arange(len(subset)), xticklabels=[r["model"] for r in subset], xlabel="Model", ylabel="Paired Δ test AUROC (mean ± SD)", title=f"{target.upper()} / {split}")
    fig.suptitle("Joint graph minus target-only: improvement is not consistent")
    fig.text(.01, .005, "Source: paired seeds 0, 1, 2; same saved candidates. Positive = joint graph improves AUROC. Three seeds; no significance claim.", fontsize=9)
    fig.tight_layout(rect=(0, .025, 1, .95))
    fig.savefig(figdir / "joint_effect.png", dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for ax, chosen in zip(axes.flat, winners):
        for seed in cfg["experiments"]["seeds"]:
            folder = suite.parent / f"{cfg['run_name']}_{chosen['target']}_{chosen['split']}_target_only_{chosen['model']}_seed{seed}"
            epochs = json.loads((folder / "history.json").read_text())["epochs"]
            values = [e["validation_auroc"] for e in epochs]
            ax.plot(range(1, len(values) + 1), values, label=f"seed {seed}")
            best = int(np.argmax(values))
            ax.scatter(best + 1, values[best], s=22)
        ax.set(xlabel="Training epoch", ylabel="Fixed validation AUROC", title=f"{chosen['target'].upper()} / {chosen['split']} / {chosen['model']}")
        ax.legend(fontsize=8)
    fig.suptitle("Training curves: dots mark validation-selected checkpoints")
    fig.text(.01, .005, "Source: saved history.json for validation-selected target-only models. Test scores were not used for checkpoint selection.", fontsize=9)
    fig.tight_layout(rect=(0, .025, 1, .95))
    fig.savefig(figdir / "training_curves.png", dpi=180)
    plt.close(fig)
    canvas_data = {"rows": rows, "deltas": delta_rows, "winners": winners, "timings": diagnostics["per_model_timing_seconds"]}
    template = '''import { useState, useHostTheme, Stack, Row, H1, H2, Text, Table, Select, BarChart, Callout, Stat } from "cursor/canvas";
const DATA = __DATA__;
const fmt = (m: {mean:number;sd:number}) => `${m.mean.toFixed(4)} ± ${m.sd.toFixed(4)}`;
export default function RNAProteinResults() {
 const theme = useHostTheme();
 const [target,setTarget]=useState("rri"); const [split,setSplit]=useState("random"); const [context,setContext]=useState("target_only");
 const selected=DATA.rows.filter(r=>r.target===target&&r.split===split&&r.context===context).sort((a,b)=>b.metrics.validation_auroc.mean-a.metrics.validation_auroc.mean);
 const deltas=DATA.deltas.filter(r=>r.target===target&&r.split===split&&r.contrast==="joint minus target_only");
 const control=DATA.deltas.filter(r=>r.target===target&&r.split===split&&r.contrast==="joint minus joint_no_bridge");
 const unified=DATA.rows.filter(r=>r.context==="unified");
 return <Stack gap={22} style={{padding:24,color:theme.text.primary,background:theme.bg.editor}}>
  <H1>RNA/protein experiments: verified results</H1>
  <Text>Training completed 22 October 2026 on seeklab; audited 24 October. Source: meeting_linkpred_20261022/audited_results.json and diagnostics.json. Three seeds; mean ± sample SD.</Text>
  <Callout tone="info" title="Connected does not mean consistently better">Bridges put 97.28% of nodes in the largest component. Joint training shows mixed gains; cold-node RNA remains weak. One shared checkpoint can predict all three relations.</Callout>
  <Row gap={24}><Stat value="468" label="Completed full runs"/><Stat value="60" label="Scorer/checkpoint replays passed"/><Stat value="20" label="Methods tested on project graph"/></Row>
  <Text>Scope: 456 controlled + 12 shared-model runs. All 492 task-level metrics recomputed; 15 protocols checked. Remaining OGB variants were not run. These are not official OGB benchmark scores. Artifact audit by the implementing agent.</Text>
  <H2>Validation-selected target-only models</H2>
  <Table headers={["Target / split","Model","Test AUROC","Test AP","MRR"]} rows={DATA.winners.map(r=>[r.target.toUpperCase()+" / "+r.split,r.model,fmt(r.metrics.auroc),fmt(r.metrics.average_precision),fmt(r.metrics.mrr)])}/>
  <H2>Explore the complete controlled comparison</H2>
  <Row gap={12}><label>Target <Select value={target} onChange={setTarget} options={[{value:"rri",label:"RNA–RNA"},{value:"ppi",label:"Protein–protein"}]}/></label><label>Split <Select value={split} onChange={setSplit} options={[{value:"random",label:"Random edges"},{value:"cold_node",label:"Cold nodes"}]}/></label><label>Context <Select value={context} onChange={setContext} options={[{value:"target_only",label:"Target only (20 methods)"},{value:"joint",label:"Joint (9 methods)"},{value:"joint_no_bridge",label:"Disconnected union (9 methods)"}]}/></label></Row>
  <Text>Random: 85/5/10 edges. Cold: disjoint 5% validation / 10% test nodes, removed from all training labels and auxiliary structure. Matched filtered nonedges; ranking uses 100 negatives/query, with average ranks for ties. Rows sorted by validation AUROC.</Text>
  <H2>{target.toUpperCase()} / {split} / {context}: mean test AUROC</H2>
  <Text size="small">Horizontal axis: AUROC (0–1); vertical axis: model. Bars show three-seed means; SD is in the table. Source: saved predictions, training 22 Oct 2026.</Text>
  <BarChart categories={selected.map(r=>r.model)} series={[{name:"Mean test AUROC",tone:"info",data:selected.map(r=>r.metrics.auroc.mean)}]} horizontal height={Math.max(260,selected.length*26)} yMin={0} yMax={1} referenceLines={[{value:.5,label:"Chance"}]}/>
  <Table headers={["Model","Val AUROC","Test AUROC","AP","F1 (val threshold)","MRR","Mean run (s)"]} rows={selected.map(r=>[r.model,fmt(r.metrics.validation_auroc),fmt(r.metrics.auroc),fmt(r.metrics.average_precision),fmt(r.metrics.f1),fmt(r.metrics.mrr),r.metrics.elapsed_seconds.mean.toFixed(1)])}/>
  <H2>Does adding bridges help? Paired AUROC differences</H2>
  <Text>Same seed, split and candidates. Positive means joint improves AUROC. Sample SD across three paired seeds; no significance claim. Source: 22 Oct controlled runs.</Text>
  <Table headers={["Model","Joint minus target-only","Joint minus disconnected union","Per-seed joint−target Δ"]} rows={deltas.map(r=>[r.model,fmt(r.metrics.auroc),fmt(control.find(v=>v.model===r.model)!.metrics.auroc),r.metrics.auroc.seeds.map(v=>v.toFixed(4)).join(", ")])}/>
  <H2>One checkpoint, three tasks</H2>
  <Text>All three tasks hold out edges simultaneously; checkpoint selection uses macro validation AUROC. This auxiliary-edge visibility differs from the controlled comparison. Same three seeds, all four seed-0 checkpoints replayed on all tasks.</Text>
  <Table headers={["Target","Shared model","Test AUROC","Test AP"]} rows={unified.map(r=>[r.target,r.model,fmt(r.metrics.auroc),fmt(r.metrics.average_precision)])}/>
  <H2>Protein data and connected-network construction</H2>
  <Text>Human STRING v12 physical score ≥700: 10,746 proteins, 86,519 pairs, median degree 6, 344 components. PPI alone: 91.48% in largest component. Add 15,427 RNA, 127,248 RNA–RNA pairs and 163,835 mapped NPInter bridges: 26,173 nodes, 377,602 pairs, 312 components; largest component 25,461 (97.28%). Physical association can include co-complex membership and need not be direct binary binding.</Text>
  <Text>Genuine RNA-FM coverage: 9,835/15,427 (63.75%); ESM-2 coverage: 100% of proteins. Missing RNA features remain flagged zero rows. Prefix truncation: 5,518 RNA and 1,484 proteins at 1,022 residues/bases. Cold IDs do not hold out homology families; unknown pairs are not experimentally confirmed negatives. No temporal or prospective validation; no hyperparameter search.</Text>
  <H2>Actual per-run time on L40S</H2>
  <Text>Seconds per full run, pooled over declared targets/contexts and seeds. Matrix wall time 11.3 minutes using up to eight GPUs; excludes data/feature preparation and audit.</Text>
  <Table headers={["Model","Runs","Median (s)","Minimum (s)","Maximum (s)"]} rows={DATA.timings.map(r=>[r.model,r.runs,r.median.toFixed(2),r.min.toFixed(2),r.max.toFixed(2)])}/>
  <Text>Artifacts on SSH: /home/tkadam/rna_remote/results/runs/meeting_linkpred_20261022. Local meeting_answers.html includes all model results, split counts and limitations. per_seed_results.csv preserves each seed; run_artifact_manifest.json hashes checkpoints, predictions and logs.</Text>
 </Stack>;
}
'''
    (suite / "RNA-protein-results.canvas.tsx").write_text(template.replace("__DATA__", json.dumps(canvas_data, separators=(",", ":"))), encoding="utf-8")
    LOG.info("Created meeting answers, HTML tables, three scientific figures and self-contained canvas source")
    print(json.dumps({"report": str(suite / "meeting_answers.html"), "status": "completed"}))


if __name__ == "__main__":
    main()
