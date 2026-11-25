# Non-Coding RNA Knowledge Graph

## Final report and code guide (November 25, 2026)

**Submit only [the final PDF](output/final_project/final_report.pdf).**
For editing, [download the complete Overleaf ZIP](output/final_project/RNA_Knowledge_Graph_Overleaf.zip),
upload it as a new Overleaf project, select `main.tex` and use XeLaTeX. It uses
NeurIPS 2024 formatting and includes this GitHub repository's link in its abstract.
The editable source is [paper/course_project.tex](paper/course_project.tex), using
[the official style](paper/neurips_2024.sty). A historical code ZIP is retained as
an archive, but is not required for the final submission.

The report describes an **evidence-attributed RNA knowledge graph for interaction
prediction**. NPInter supplies interactions; Rfam supplies node annotations;
miRBase supplies mature-arm sequences/mappings. The reported learning projection
is RNA-only. Its selected GraphSAGE model uses adjacency and node features, not
all stored provenance fields. RNA-FM and GraphSAGE are established models.

### What was developed in this project

Repository-authored code implements graph/evidence construction, RNA-specific
pairing integration, simulated cold-head training, matched controls, relation
 grouping, learned-head sensitivity, the shared-arm stress objective and demo.
This does **not** claim invention of RNA-FM, GraphSAGE, seed pairing, robust
ranking or activation-region verification. AI assistance supported code,
experiments, analysis and writing; the student is responsible for reviewing and
explaining the work. External author repositories, pretrained weights and
public databases are reused assets and are not original project code.

### Maintained final-project files, classes and functions

| File / interface | What it does | Provenance |
|---|---|---|
| `src/datasets/npinter.py`: `InteractionEdge`, `iter_npinter_rows`, `parse_npinter_dir` | Represent and parse source-faithful interaction records | Project implementation; NPInter records reused |
| `src/datasets/rfam.py`: `RfamFamily`, `RfamCatalog`, `load_rfam_families` | Load family catalog and annotate RNAs; never generate interaction edges | Project implementation; Rfam records reused |
| `src/graph/build.py`: `GraphConfig`, `build_graph`, `add_disease_edges` | Apply configured RNA scope, consolidate undirected pairs, annotate KG; optional disease integration | Project implementation; NetworkX reused |
| `src/graph/evidence.py` | Normalize source/method/publication fields and classify evidence consistently | Project implementation; annotations are not independent experimental verification |
| `src/preprocessing/` | Normalize RNA types/identifiers, reconcile accessions and construct splits | Project implementation; clustering/alignment tools reused |
| `src/models/protein_context.py`: `MeanSAGE`, `mean_adjacency` | Implement mean-neighborhood aggregation and graph/self transformations reused by the RNA scorer | Established GraphSAGE design implemented locally |
| `src/models/rna_pairing.py`: `mature_references`, `SeedEvidence`, `PairingPredictor` | Resolve mature arms, scan target motifs, combine graph scores with gated pairing evidence | Project-specific integration; canonical seed classes reused |
| `src/graph/cold_training.py` | Build expanded supervision and mask simulated cold-query neighborhoods | Project recipe using established inductive/graph-perturbation ideas |
| `scripts/run_rna_cold_training.py` | Prepare, queue, select and replay equal-effort cold-training comparisons | Project orchestration; PyTorch/sklearn reused |
| `scripts/run_one_week_tests.py`: `leakage_relations`, `leakage_task` | Build relation groups and compare sequence, graph and pairing ablations | Project audit/evaluation; standard numerical tools reused |
| `src/models/arm_sensitivity.py`: `ArmCurve`, `certify_curve` | Represent frozen ReLU score curves; enumerate regions/crossings and return worst-rank witnesses | Project implementation of established verification/ranking ideas |
| `scripts/run_final_project.py` | Select analysis queries without outcomes, replay checkpoints and verify neural score/rank witnesses | Project implementation; saved predictor checkpoints reused |
| `src/models/arm_training.py`: `TorchArmCurve`, `pairing_curve`, `hinge_ranking`, `worst_mixture` | Build differentiable shared-arm curves, grouped ranking losses and worst-mixture searches | Project-specific objective/integration; robust ranking building blocks reused |
| `scripts/run_arm_training.py`: `prepare`, `fit`, `select`, `finish` | Audit cohorts, train matched controls, lock validation selection, then score test | Project orchestration; existing features, architecture and optimizers reused |
| `scripts/verify_arm_training.py`, `scripts/export_arm_training_demo.py` | Independently check saved metrics and export deterministic demo examples | Project implementation |
| `scripts/build_final_project.py`, `src/web/final_project_demo.html` | Generate evidence tables/plots and an offline saved-model demonstration | Project implementation; Matplotlib/browser libraries reused |
| `scripts/build_report_kg_figure.py`, `scripts/build_code_inventory.py` | Build the report's vector KG diagram and source-linked interface documentation | Project documentation tooling |
| `tests/` | Parsing, graph construction, training, score/rank consistency and regression checks | Project-authored tests; pytest reused |
| `configs/` | Freeze data scope, paths, feature/model settings, seeds and evaluation rules in YAML | Project run definitions |
| `paper/course_project.tex`, `paper/arm_training_results.tex` | Final report narrative, methods and measured comparison tables | Project writing; official NeurIPS style reused unchanged |

The [complete Python code inventory](docs/CODE_INVENTORY.md) lists each Python
file and its classes/functions/methods, with interface descriptions and source
line links. Tests and historical research branches are included for traceability;
they are not all components of the selected RNA model. Additional ownership and
input details are in [the reproduction guide](docs/FINAL_PROJECT_REPRODUCTION.md).

### Review compact evidence on a new computer

Use Python 3.10+ (the compact build was checked with Python 3.12):

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows: .venv\Scripts\Activate.ps1
python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-final-cpu.txt
python -m pip install -e . --no-deps
python scripts/verify_arm_training.py --config configs/final_submission.yaml
python scripts/build_final_project.py --config configs/final_submission.yaml
python -m pytest tests/test_arm_training.py tests/test_arm_sensitivity.py -q
```

Open `output/final_project/demo.html` directly in a browser. This replays saved
scores; it performs no new foundation-model inference. `build_final_project.py`
regenerates derived tables/plots/demo; it does not refit models or compile the PDF.

### Build a new KG and feature bundle

```bash
python scripts/download_data.py
python scripts/build_graph.py
python scripts/report_links.py
python scripts/extract_node_features.py
python scripts/build_relation_embeddings.py
python scripts/featurize_graph.py
```

These commands use `configs/rna_interaction.yaml`. Before any RNA-FM-based
training, inspect the configured `feature_coverage.json` and require
`rna_fm_used: true`. Source downloads, real sequences, pretrained weights and
sufficient GPU capacity must be available. Rfam is not an interaction source.
A new current database snapshot will not necessarily reproduce historical metrics.
The original general KG baseline entry point is `python scripts/train_kg.py`;
it is distinct from the selected mature-pairing experiment below.

### Refit the reported cold and grouped comparisons

Restore the historical inputs named by the YAML files and reproduction guide.
Change run names and dependent input paths consistently to preserve archived runs.

```bash
python scripts/develop_rna_pairing.py --config configs/rna_pairing.yaml --action prepare
python scripts/queue_rna_pairing.py --config configs/rna_pairing.yaml
python scripts/run_rna_cold_training.py --config configs/rna_cold_training.yaml --action prepare
python scripts/run_rna_cold_training.py --config configs/rna_cold_training.yaml --action queue
python scripts/run_one_week_tests.py --config configs/rna_one_week_tests_20261110_leakage.yaml --task leakage
```

### Refit all 30 shared-arm training controls

The following loops are Bash syntax. The YAML controls input paths, run name,
architecture, seeds and schedule; restore its five required historical inputs first.

```bash
python scripts/run_arm_training.py --config configs/rna_arm_training.yaml prepare
for seed in 11 23 37; do
  python scripts/run_arm_training.py fit --mode ordinary --seed "$seed"
  python scripts/run_arm_training.py fit --mode no_pairing --seed "$seed"
done
for mode in random independent grid exact; do
  for weight in 0.03 0.1; do
    for seed in 11 23 37; do
      python scripts/run_arm_training.py fit --mode "$mode" --weight "$weight" --seed "$seed"
    done
  done
done
python scripts/run_arm_training.py select
python scripts/run_arm_training.py finish
python scripts/export_arm_training_demo.py
```

For the earlier frozen-checkpoint analysis:

```bash
python scripts/run_final_project.py --config configs/rna_final_project.yaml
```

### Compile the final report

```bash
python scripts/build_report_kg_figure.py
cd paper
pdflatex -interaction=nonstopmode -halt-on-error course_project.tex
pdflatex -interaction=nonstopmode -halt-on-error course_project.tex
```

Alternatively, from the repository root, use Tectonic:

```bash
tectonic -X compile paper/course_project.tex --outdir output/final_project --keep-logs
```

To rebuild the self-contained Overleaf ZIP after compiling the final PDF:

```bash
python scripts/build_code_inventory.py
python scripts/package_overleaf.py
```

The submission filename is `output/final_project/final_report.pdf`; copy the
compiled `course_project.pdf` there after inspection. The style provenance and
SHA256 receipt are in `paper/style_source.json`. The PDF is the only required
course submission; its abstract links this repository.

### Results and verification boundaries

Primary AP is **0.77535 with pairing versus 0.74838 without pairing**.
The separate grouped comparison is **0.64756 versus 0.55840**. The 30-fit
arm-training follow-up completed and **did not outperform grid training or pass
its declared gate**. The report includes these comparisons, sensitivity results,
and explicit experiment-completion and presentation-future-work status tables.
The proposed external benchmarking, independent corpus, PU evaluation, measured
arm/cell context and wet-lab validation are not claimed as completed. External
biological validation and matched author-code SOTA comparisons were not performed.

The complete Seeklab environment passed **672 tests** (archived receipt:
`docs/completed_experiments/protein_adaptive_20261114/pytest.xml`). That historical
suite includes a separate unsuccessful protein pilot; its tests are not RNA
biological evidence. A minimal laptop environment lacks optional DGL/author-code
dependencies and cannot run every legacy graph test. Full-suite command:

```bash
python -m pytest tests/ -q
```

The sections below preserve earlier pipeline and research history. Their older
metric/test counts belong to their stated experiments, not the final report's
latest completion status.



**Current presentation (November 18, 2026):**
[RNA knowledge graph presentation](output/final_project/presentation_knowledge_graph.pptx)
and [speaking guide](output/final_project/KG_PRESENTATION_GUIDE.md).
The revised deck makes KG construction, evidence provenance, graph learning,
pairing integration and the measured RNA results the main story. It retains
the unsuccessful arm-training comparison and detailed checks as supporting
material. The earlier report, deck and submission ZIP remain preserved.

**Laptop-return backup (November 16, 2026):** use the
[current recovery guide](docs/LAPTOP_HANDOFF_20261116.md). It links the saved
report, editable slides, offline demo, submission ZIP, earlier submission backup
and compact experiment evidence. The professor approved presenting the current
RNA results; the deck has not yet been shortened to the recommended predictive
results outline. The latest complete Seeklab test receipt records 672 passing
tests. Raw data, downloaded models and credentials remain outside GitHub.

**Final course submission (November 14, 2026):** start with the
[final reproduction and code-contribution guide](docs/FINAL_PROJECT_REPRODUCTION.md).
The project is **Learning under Mature-Arm Uncertainty for ncRNA Interaction
Prediction**. Final report, editable presentation, offline
demo and submission ZIP are generated under `output/final_project/`.
The supported contribution is a problem-specific implementation and controlled
study; global algorithmic novelty and IJCAI-level novelty are not established.
See [the exact claims and presentation questions](docs/FINAL_PROJECT_CLAIMS.md).
The latest experiment receipt has **646 passing tests**. The new query-shared
training objective was compared with five controls in 30 fresh fits. It did
not pass the declared robustness/AP gate or outperform grid training; see
[the completed training experiment](docs/arm_training_results.md).
The earlier sensitivity
analysis uses frozen learned checkpoints and does not inherit the original
predictor's AP. Use the guide's verified environment rather than the older
general installation block when reproducing the final study.

**Moving to another computer:** start with [the complete November 7 project handoff](docs/PROJECT_HANDOFF_2026-11-07.md). It consolidates the research ideas, completed and negative results, current GPU work, restoration instructions, and all saved Markdown research notes. Raw data, embeddings, checkpoints, dependencies and large evidence archives are deliberately excluded from Git; their locations and recovery steps are documented in the handoff.

Construct a knowledge graph of **non-coding RNA–RNA interactions** from
structured public databases, featurize it with RNA/biomedical foundation
models, and run link prediction with heterogeneous graph neural networks.

The **core graph is ncRNA–ncRNA** (NPInter). An optional **RNA–disease** layer
(HMDD + LncRNADisease, Disease Ontology) can be enabled later via config; it is
**off by default**. No LLM scraping: everything comes from structured downloads.

## Overview

1. Download **NPInter v5** per-RNA-type interaction tables (RNA–RNA links).
2. Annotate RNA nodes with **Rfam** families (catalog only — not an edge source).
3. Build an undirected ncRNA–ncRNA graph, dropping protein/DNA partners and (by
   default) coding mRNA partners.
4. Featurize: RNA nodes with **RNA-FM** sequence embeddings; each link type with
   a curated **BiomedBERT** relation embedding.
5. Predict **RNA–RNA** links with a heterogeneous GNN (R-GCN / GraphSAGE / HGT)
   and a relation-aware decoder, against classical and feature baselines, under
   random and cold-RNA splits.
6. *(Optional later)* Fold in RNA–disease edges (`graph.include_disease: true`).

## Repository layout

```
RNA/
├── configs/
│   └── rna_interaction.yaml   Single source of truth for a run
├── data/
│   ├── raw/                   Downloaded NPInter + Rfam (+ optional sources)
│   └── processed/
│       └── rna_interactions/  nodes.tsv, edges.tsv, graph.graphml
├── src/                       Parsers, graph build, encoders, GNN
├── scripts/                   Download → build → featurize → train
├── slurm/                     HPC templates (pipeline + RNA-RNA train array)
├── results/runs/<run_name>/   summaries, figures, logs
└── tests/
```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt    # installs CUDA torch (cu130), not CPU
pip install -e .
```

`requirements.txt` pins `torch==2.14.0+cu130` via the PyTorch CUDA wheel index.
Confirm with `python -c "import torch; print(torch.__version__, torch.cuda.is_available())"`.
If your cluster only has CUDA 12.x drivers, see the `cu126` note in `requirements.txt`.

## Quickstart — build the knowledge graph

```bash
python scripts/download_data.py
python scripts/build_graph.py
python scripts/report_links.py
```

Outputs:

- `data/processed/rna_interactions/{nodes.tsv,edges.tsv,graph.graphml}`
- `results/runs/<run_name>/summary.json` and `links_report.txt`

## Featurization + training (SSH / HPC)

Recommended sequence sources for real RNA-FM coverage:

```bash
python scripts/download_data.py --only mirbase
# optional: --only noncode   and/or circbase (URLs can be flaky; see MANUAL_INSTRUCTIONS)
```

Then on a **GPU** node:

```bash
python scripts/extract_node_features.py
python scripts/build_relation_embeddings.py
python scripts/featurize_graph.py
# verify: data/embeddings/rna_interactions/feature_coverage.json -> rna_fm_used: true

python scripts/train_kg.py
python scripts/train_kg.py --model hgt --split cold_rna --run-name kg_hgt_cold_rna
```

Or via SLURM (edit `CONDA_ENV` / partition in the templates first):

```bash
sbatch slurm/pipeline.slurm      # through featurize_graph
sbatch slurm/train_array.slurm   # 8 RNA-RNA jobs: models × random/cold_rna × ablations
```

One-shot orchestration (disease stages auto-skip when off):

```bash
python scripts/run_pipeline.py --skip-download --to featurize_graph
```

### Integrated bundle layout

Under `data/embeddings/rna_interactions/`:

| Path | Role |
|---|---|
| `node_features.npy` + `node_index.tsv` | RNA-FM outputs (pre-integrate) |
| `relation_embeddings.npy`, `edges_relation.tsv` | Relation encoder outputs |
| `feature_coverage.json` | **Check `rna_fm_used` before trusting train numbers** |
| `integrated/rna_features.npy` | Bundle consumed by `train_kg.py` |
| `integrated/{nodes,edges}.tsv`, `relation_embeddings.npy`, `manifest.json` | Topology + relations |

Do **not** expect `integrated/node_features.npy` — training loads `rna_features.npy`.

Honest limitations:

- Without miRBase/Ensembl/etc., many nodes get deterministic fallback vectors.
- Sequences longer than `features.rna_fm.max_len` (1024) are truncated.
- If RNA-FM/HF models fail to load offline, encoders fall back and set
  `rna_fm_used: false` — training still runs on fake features.

## Link prediction (RNA–RNA)

```bash
python scripts/train_kg.py
python scripts/train_kg.py --ablation noRNAFM --run-name ablation_noRNAFM
python scripts/train_kg.py --ablation noGraph  --run-name ablation_noGraph
python scripts/train_kg.py --split cold_rna --model sage
```

- **Encoders**: `rgcn`, `sage`, `hgt` (pure PyTorch; no PyG required)
- **Decoders**: `distmult`, `dot`, `bilinear`, `mlp`
- **RNA-only splits**: `random`, `cold_rna`
- **Baselines**: matrix factorization, popularity, cosine; Adamic-Adar auto-skips on large graphs
- **Metrics**: AUROC, AUPRC, F1, MRR, Hits@10 → `train_kg_summary.json`

## Disease integration (optional, later)

```bash
python scripts/download_data.py --only mirbase,hmdd,lncrna_disease,disease_ontology
python scripts/build_disease_edges.py
# configs/rna_interaction.yaml -> graph.include_disease: true
python scripts/build_graph.py
python scripts/extract_disease_features.py   # then re-featurize + train --target rna_disease
```

## Data sources

- **NPInter v5**: <http://bigdata.ibp.ac.cn/npinter5/download/>
  (ZIP archives with a `.gz` suffix; the downloader handles this)
- **Rfam**: <https://ftp.ebi.ac.uk/pub/databases/Rfam/CURRENT/database_files/family.txt.gz>
- **miRBase**: <https://www.mirbase.org/download/>
- Optional disease: HMDD, LncRNADisease, Disease Ontology (see `scripts/download_data.py`)

## Configuration

Everything about a run is defined in
[`configs/rna_interaction.yaml`](configs/rna_interaction.yaml).

## Reproducibility

`src.utils.seed.set_seed` is called at every script entry. Each run writes under
`results/runs/<run_name>/`. Run `pytest tests/ -q` before large jobs.

## Protein-context transfer contribution

The [frozen contribution design](docs/protein_context_contribution.md) defines a
new experiment on the sequence-covered RNA/protein graph. Its primary question
is whether correctly assigned protein context improves a sequence-only
ncRNA interaction predictor after knowledge distillation. Improvement is a
hypothesis, not an established result. The [completed contribution results](docs/protein_context_results.md)
contain 60 verified runs and all 345 passing repository tests. Protein-context
distillation improved over the plain student but did not outperform RNA-only
distillation; protein-specific benefit was not established.

New code prepared with AI assistance:

- `src/graph/protein_context.py`: induced covered graph, exact encoder-input
  sequence groups, separate message-passing/supervision pairs, matched
  candidates, and degree-preserving bridge controls.
- `src/models/protein_context.py`: plain-PyTorch sequence MLP, standard mean
  GraphSAGE, availability-gated three-view teacher, symmetric pair decoder,
  and Bernoulli distillation loss. Prior techniques are credited in the design.
- `scripts/run_protein_context_transfer.py`: input provenance, immutable
  protocols, validation-AP checkpoint selection, training, final metric
  recomputation and checkpoint replay.
- `scripts/queue_protein_context_transfer_v2.py`: independent per-GPU smoke then
  training, teacher/student dependencies, and final verification after all runs.
- `scripts/verify_protein_context_transfer_v3.py`: versioned evaluation repair
  retaining frozen training sources and checkpoints. It checks GPU replay at
  the original score tolerance, bounds scalar AP drift by 1e-6 and a numerical
  ranking envelope, and computes reported metrics from saved predictions.
- `tests/test_protein_context_transfer.py`: graph parsing/construction,
  cold-split leakage, shuffling, gradients, graph-free student inputs, and
  end-to-end tiny checkpoint tests.

Run on the SSH host containing the verified feature bundle:

```bash
python -m pytest tests/ -q
python scripts/run_protein_context_transfer.py --config configs/protein_context_transfer.yaml --action prepare
python scripts/queue_protein_context_transfer_v2.py --config configs/protein_context_transfer.yaml
```

Use a detached process or job scheduler for the last command. The YAML defines
60 full runs: ten conditions, two splits, three seeds. Teacher stages are
additional compute for distilled students. Encoders remain frozen, and no
node without a verified sequence embedding is included. Exact encoder-input
groups do not establish homology-family independence. Results and intermediate
artifacts are written below `results/runs/protein_context_transfer_20261101_v1/`
and its per-model sibling directories. Older benchmark metrics do not apply to
this filtered graph and protocol.

## Completed ncRNA KG project

The latest [training refinement](docs/rna_cold_training_results.md) improves
original-cohort AP to **0.775**, versus **0.757** for the previous ensemble.
It uses more eligible warm-node evidence labels and masks training-query
neighborhoods to mimic cold RNAs. The paired gain is **+1.83 AP percentage
points**, positive on all three seeds, with a descriptive interval of
**+0.49 to +3.38 points**. The selected predictor uses one width64 network per
seed. Matched controls score **0.748** on this cohort. On two fixed additional
internal partitions, raw pairing scores **0.808** and **0.640**, with positive
mean gains against both controls but weaker seed/interval support on the harder
partition. These reused-corpus results are not external confirmation.
**108 full fits**, **54 checkpoint replays**, and **381 passing tests** support
the [audited report](docs/completed_experiments/rna_cold_training/audited_results.json)
and [result figure](docs/completed_experiments/rna_cold_training/study_result.png).

The original [sequence-pairing study](docs/rna_pairing_results.md) gives a positive
internal result: mature-miRNA pairing evidence improves cold-node AP from
**0.728 to 0.752**, versus **0.710** for shuffled pairing. All three training
seeds improve; the descriptive baseline-gain interval is **+0.58 to +4.19 AP
percentage points**. All 60 development fits completed, 12 selected checkpoints
replayed, and 370 tests passed. The gain is concentrated in mapped-arm and
literature-curated pairs; there is no external or wet-lab validation claim.
See the [result figure](docs/completed_experiments/rna_pairing/positive_result.png)
and [audited evidence](docs/completed_experiments/rna_pairing/audited_results.json).

The [ensemble follow-up](docs/rna_pairing_ensemble_results.md) increased mean AP
to **0.757** and reduced initialization SD from **0.0136 to 0.0070**, using four
existing configurations per seed. Matched ensemble controls score **0.737**
(RNA baseline) and **0.719** (shuffled pairing). The additional +0.53-point gain
over the previous pairing model is exploratory and not conclusive: its
descriptive interval is **-0.05 to +1.07 AP percentage points**, with two of
three seeds improved. All 48 constituents passed CPU/device score checks;
378 repository tests passed. No new training weights were produced.

Open the generated [offline KG explorer](docs/ncRNA_kg_explorer.html), then use
the [project/demo guide](docs/ncRNA_KG_project_guide.md) for MALAT1, NEAT1 and
HOTAIR examples. It contains 20,581 sequence-covered nodes and 299,277 pairs.
The template and builder are versioned source; the generated HTML embeds graph
data and is Git-ignored. Rebuild on seeklab with:

```bash
python scripts/build_kg_explorer.py --config configs/kg_explorer.yaml
```

The [earlier protein method report](docs/protein_residual_results.md) documents an
availability-masked protein-context correction with a shuffled-context training
penalty: 48 completed runs, 48 checkpoint replays, and 357 passing tests. Its
performance hypothesis was not supported. The [novelty brief](docs/protein_context_novelty_brief.md)
separates the task-specific extension from existing distillation, null-model and
counterfactual graph methods. No state-of-the-art, biological validation or
global priority claim is made. The user's existing proposal was not modified.

## License

Research code; license TBD at release.
