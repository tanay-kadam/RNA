# Non-Coding RNA Knowledge Graph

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
