# RNA project: complete laptop-return handoff

Saved November 7, 2026 (America/Indianapolis). This is the main restoration and research-memory document. It combines a current status summary with the full saved Markdown research notes below. Historical recommendations in the appendices are superseded by this current-status section when they conflict. This is a project record, not a verbatim chat transcript or a claim that all hypotheses succeeded.

## Restore the code on another computer

Existing repository: https://github.com/tanay-kadam/RNA

```sh
git clone https://github.com/tanay-kadam/RNA.git
cd RNA
git log -1 --oneline
```

Open this file and `AGENTS.md` first. The backup was prepared on branch `main`; the pre-backup parent commit was `08b996b3a5e51ca43ced4cb4c0d18009712c548d`. Use the latest commit from GitHub, rather than checking out that old parent. The final chat reply supplies the verified pushed commit if the network push succeeds.

The user requested committing and pushing all project code and documenting every idea because this laptop is being returned. Existing changes were preserved. Code, configs, tests, research reports, presentation source/artifacts permitted by `.gitignore`, small result summaries, scratch Python utilities and saved canvas source are included. Raw data, processed graphs, embeddings, model checkpoints, installed packages, large evidence archives, temporary transfer archives, caches and credentials are excluded in accordance with `AGENTS.md` and `.gitignore`.

GitHub CLI verified on November 7 that the existing repository is private and its default branch is `main`. Existing repository access rules determine who can view it; no visibility or permission change was made.

## Where the data and models live

- Seeklab SSH alias: `seeklab`. Remote project directory: `/home/tkadam/rna_remote`.
- Most project data: `/home/tkadam/rna_remote/data/`; models and detailed run artifacts are in `/home/tkadam/rna_remote/results/runs/`.
- November 7 primary study: `/home/tkadam/rna_remote/results/runs/rna_pivot_screen_20261107_v1/`.
- November 7 optimization controls: `/home/tkadam/rna_remote/results/runs/rna_pivot_controls_20261107_v1/`.
- New public assay inputs: `/home/tkadam/rna_remote/data/raw/rna_pivot_screen_20261107/`.
- Existing verified RNA-FM receipt: `/home/tkadam/rna_remote/data/embeddings/meeting_20261022/feature_coverage.json` (`rna_fm_used: true`).
- Historical detailed run names and evidence archives are described in the appendices. Large archives currently on this laptop are not guaranteed to have a separate remote copy unless their report says so. Never infer that an ignored local artifact was saved merely because code was pushed.

SSH alias configuration and private keys are machine-specific and are deliberately absent from Git. On a replacement laptop, obtain authorized Seeklab access through the lab. If the alias is not configured, reconstruct it using the lab's approved connection instructions. Do not copy credentials into the repository.

Recovery example once the new laptop has lab access:

```sh
ssh seeklab
cd /home/tkadam/rna_remote
cat results/runs/rna_pivot_screen_20261107_v1/gpu/summary.json
cat results/runs/rna_pivot_controls_20261107_v1/summary.json
```

Recover a specific run to a fresh local directory if necessary:

```sh
scp -r seeklab:/home/tkadam/rna_remote/results/runs/rna_pivot_controls_20261107_v1 ./recovered_controls
```

No remote files were deleted as part of the backup. Seeklab had about 62 GB free on `/home` at inspection; `/tmp` was a different filesystem with about 189 GB free. These are historical capacity observations, not current guarantees.

## Environment and commands

Code targets Python 3.10+. The November 7 GPU runs used `/usr/bin/python3` on Seeklab, PyTorch `2.5.1+cu121` and an NVIDIA L40S. The local scientific interpreter used in this session was `C:/Users/kadam/AST/.venv/Scripts/python.exe`; that external environment is not backed up here. Read `requirements.txt` and the encoder-environment YAMLs before installing; the default repository requirements were not newly validated as a replacement for the known Seeklab environment.

Seeklab commands for the November 7 work:

```sh
cd /home/tkadam/rna_remote
PYTHONPATH=.meeting_deps:.integrated_deps:.pivot_deps python3 scripts/fetch_rna_pivot_sources.py --config configs/rna_pivot_screen_20261107.yaml
PYTHONPATH=.meeting_deps:.integrated_deps:.pivot_deps python3 scripts/inspect_rna_pivot_sources.py --config configs/rna_pivot_screen_20261107.yaml
PYTHONPATH=.meeting_deps:.integrated_deps:.pivot_deps python3 scripts/audit_rna_pivot_eligibility.py --config configs/rna_pivot_screen_20261107.yaml
```

Training scripts refuse to overwrite completed smoke/full output directories. To repeat a fit, create a fresh config/run name, preserve original outputs, run preparation and smoke, then full training. `scripts/launch_rna_pivot_diagnostics.py` detaches the main job with the configured GPU. Both GPU models use assay-specific features; the existing RNA-FM receipt is a repository precondition, not a claim that the new assay RNAs were all embedded.

The optional spreadsheet reader was installed in remote `.pivot_deps` (`openpyxl` and `et-xmlfile`). Existing `.meeting_deps`, `.integrated_deps`, `.leaderboard_deps`, `.leaderboard_envs` and `third_party` dependencies remain machine-specific and excluded from Git. Comparator sources and setup references are in configs and setup/inventory scripts. GraphGPT requires its isolated Transformers 4.38.2 environment; prepending unrelated encoder dependencies can break the full test suite.

## Project outcome and user preferences

The professor-approved course deliverable remains an ncRNA knowledge graph plus evaluated RNA–RNA link prediction. A new IJCAI method is optional research exploration. Do not replace the course deliverable with a novelty claim that has not passed controls.

The user prefers a useful role for the existing KG in a new project, but it need not be central and may be dropped if no suitable direction remains. They authorize acting, implementing, testing and reporting rather than repeatedly asking for permission. They want clear, honest conclusions about which ideas work and how to pivot. Preserve negative results, source failures and superseded recommendations.

The covered demonstration graph has 9,835 RNAs and 82,160 RNA–RNA associations. The original graph has 15,427 RNAs; optional protein context exists. Historical internal AP gains and all their source/identity/split caveats are reproduced in the appendices. These counts are not independent evidence of a new architecture or a new biological interaction.

Latest professor-meeting deck: `docs/completed_experiments/ncRNA_KG_professor_meeting_splits_20261103.pptx`. It removes the CASC21 example and explains the sequence-cluster splits. Preserve the submitted proposal and original presentation. Some previously open PPT files were locked; use the newest filename identified in the relevant report.

## Every research direction and its disposition

1. **Protein context / protein-residual modeling:** completed controlled studies; a reliable protein-specific advantage was not established. Keep as optional context, not the principal novelty claim.
2. **RNA pairing features, ensembles and cold-RNA training:** positive internal results exist with explicit limitations; original partitions were inspected, and corrected-label/external evaluation remains important. Read the pairing, ensemble and cold-training reports.
3. **Alternative RNA encoders / full-length pooling:** 54 fits in the saved comparison; alternatives did not consistently improve the fixed downstream recipe.
4. **Identity/source contamination benchmark:** useful evidence-audit direction; 94 prior-source flags among 3,595 selected candidates are not a global error rate or new biological discoveries. Corrected rankings after label changes were not established.
5. **Uncertain molecular identities / prediction specificity:** tested prototype largely abstained; the stronger selective-prediction claim was unsupported.
6. **Provenance/observation-aware PU prediction:** completed prototype did not outperform ordinary nnPU; duplication invariance is also achieved by deduplication.
7. **Paid identity versus interaction verification:** initial simulator gain was explained by a grouping-only stronger control. Biological outcomes were not verified; retire the stronger claim.
8. **Robustness to failure of whole evidence sources:** tested structural prototype failed its continuation gate; no established robust-learning contribution.
9. **Ranking under bounded observation bias / partial identification:** benefit appeared under constructed finite-world assumptions, without justified realistic source assumptions.
10. **Allocating reusable computation / full-window branch:** tested expensive branch was worse; no supported allocation contribution.
11. **Mutation-and-rescue generalization:** required independently checked rescue labels were unavailable; not empirically validated.
12. **Separating assay response from biological context:** lacked a same-pair crossed assay/context design; not empirically validated.
13. **Compositional miRNA binding transfer:** source tables were downloaded and hashed (258,675 rows, only seven guide sequences). The novelty audit failed the proposal as specified because chimeras, factor models and mechanistic-map ingredients have close precedents and the new algorithm was undefined. No predictor was trained for that direction.
14. **RNA-molecule versus locus perturbation:** November 7 audit found zero shared cell contexts between the downloaded CasRx and reanalyzed CRISPRi tables. CasRx contexts: LN18, LN229, A549, NCIH460, KP4 and MIAPACA2. CRISPRi contexts: HeLa, K562, MCF7, MDAMB231 and U87. The proposed matched contrast cannot be estimated from this pairing. No GPU fit of that claim was performed.
15. **Higher-order multi-RNA contacts:** actual SPRITE clusters were downloaded and two narrower GPU diagnostics were run; results and unresolved optimization controls are detailed below. Independent-replicate generalization remains unverified.
16. **Direct ASO off-target versus downstream response:** GSE293987 metadata contain 53 samples: 16 untreated, 17 for ASO1 and 20 for one control ASO. This is insufficient multiple-reagent/multiple-target diversity for the proposed decomposition. No GPU fit of that claim was performed.
17. **Joint target repression and miRNA degradation:** the TDMD experimental validation sheet has 39 nonempty records and does not establish the required paired-outcome/intervention cohort. Hybrid/prediction rows are not joint degradation ground truth. No GPU fit of that claim was performed.
18. **Transcription-history-dependent folding:** three known family systems, two ligand conditions and replicate profiles support a narrower measurement-forecast diagnostic. A small ZTP NTP-concentration experiment also exists; broad unseen-sequence/schedule generalization was not tested.
19. **Integrated disease study / contextual duplex transfer:** preparation and designs exist, but the full integrated study and stronger disease/duplex claims were not completed. The optional disease layer remains off by default for the primary graph.

Several directions overlap or refine each other. This inventory preserves them rather than counting each reformulation as a distinct successful idea. Full designs, literature links, baselines and stop conditions are in the appendices.

## November 7 actual GPU results and pending verification

Primary config: `configs/rna_pivot_screen_20261107.yaml`. Saved completion record: `60 contact fits and 40 folding fits`, across five seeds and four equal optimizer settings, following successful CUDA smokes. Device: `NVIDIA L40S`. Selected checkpoints were replayed inside the execution script. This is same-author verification, not an independent review.

**Contact diagnostic, initial Adam fits:** DMSO test has 10,631 eligible barcode clusters and ACTD test has 31,285. Vocabulary: 28S, 18S, 5.8S, 5S, U2, U1, U4, U5, U6 and 7SK, chosen only from DMSO training. Pairwise DMSO NLL = 1.930426859; pairwise-plus-triple NLL = 1.930965220. Triple-over-pair gain = -0.000538361 nats/cluster (negative is worse). ACTD gain = -0.005440372. Exact state normalization conditions on selected RNA cardinality and full-cluster read-count bin. Barcode bootstrap intervals are conditional sampling intervals, not independent-library biological uncertainty.

**Important unresolved follow-up:** 12 GPU L-BFGS contact fits and four GPU ridge controls completed under `configs/rna_pivot_controls_20261107.yaml`, but final test artifacts were not retrieved or audited before the laptop-return request. Observed console validation NLLs for orders 1/2/3 were 2.081033 / 1.922808 / 1.903669, with maximum gradients around 1e-7. This materially improved optimization and means the initial Adam contact comparison is insufficient for a final negative verdict. Retrieve `contacts.json`, `contact_probabilities.npz`, `summary.json` and checkpoints from the remote controls run. Recompute test NLL and examine treatment transfer before saying this direction works or fails. A lower validation NLL is not a verified test improvement.

**Folding measurement forecast:** 30,963 training, 17,925 validation and 23,983 test nucleotide/length rows across six conditions in three known RNA systems. Replicate 1 early lengths train, its middle lengths tune, and replicate 2 late lengths test. Inputs are the three preceding observed unsmoothed profiles. Mean condition-macro MAE: training-mean 0.003528253; persistence 0.003777965; Adam linear 0.003100827; MLP 0.003057388. MLP improvement over Adam linear is 1.401%, below the planned 5% threshold. The post-pilot exact ridge control printed test MAE 0.00309747, but its saved artifact was not retrieved; treat that number as an observed console value, not an audited final result. This endpoint forecasts measurements in known systems, not molecular states or unseen transcription schedules.

**Source correction:** the earlier Cas13 paper PMC11682925 was retracted. Retraction notice: https://pubmed.ncbi.nlm.nih.gov/41344327/. Exclude that paper from eligible evidence. It was incorrectly cited in the earlier shortlist; the correction was added to the source audit. The separate Montero CasRx study is not that retracted paper.

**Test status:** seven new source/parser/normalization tests passed on Seeklab. The full repository suite was attempted: local collection lacked optional PyG/Hyperopt packages; the first remote suite failed in GraphGPT's required isolated Transformers environment. A rerun with pinned GraphGPT dependencies was started, but its final receipt was not recovered. Do not report a fresh all-tests-pass result. Historical 442-test success belongs to an earlier study and does not replace this missing current result.

**Transfer/access status:** SSH was intermittently unavailable. A permission prompt for retrieving the final control artifacts was denied before the user switched to the urgent laptop-return backup. The remote runs were not deleted or knowingly terminated. Re-establish authorized access on the replacement laptop, inspect process status, and fetch the completed receipts rather than rerunning blindly.

## Immediate continuation after restoration

1. Verify the GitHub clone contains this file, the new configs/scripts/tests and the small `docs/completed_experiments/pivot_screen_20261107/` receipts.
2. Restore authorized Seeklab access and fetch the optimization-control results plus `eligibility.json` and the final pinned test log from the primary run. Compare config/code hashes before interpreting them.
3. Audit the refitted contact test gain and treatment transfer. If real, next require independent library replication, finer detection controls and comparison to the originating paper's null. The current human KG was not validated by these mouse SPRITE contacts.
4. Keep Ideas 1/3/4 marked data-gated for the checked sources; additional GPU capacity does not supply missing intervention labels.
5. If contact controls fail, a possible data-first pivot is single-assay CasRx context-dependent lncRNA dependency prediction using the six observed cell contexts, rather than an unidentifiable cross-modality causal contrast. This is a proposed next task, not a novelty pass or a trained result. Audit current essential-lncRNA predictors and annotation mapping before investing in a new model. A KG role requires checked identifier mapping and no-KG controls.
6. Preserve the course KG deliverable regardless of research-pivot outcomes. No new biological interaction, causal mechanism or IJCAI-ready method has been established by these pilots.

## Small evidence saved in Git

The following receipts were copied from local completed-run artifacts and hashed. They are sufficient to read the initial results without this laptop's ignored run directories, but not to reproduce raw-data training without Seeklab/public source downloads.

- `docs/completed_experiments/pivot_screen_20261107/prepared.json` — SHA-256 `db1745baf6668ffc1b516c1f407d63f71c0dc367a4c044be7d12f29bc1d78c7b`
- `docs/completed_experiments/pivot_screen_20261107/gpu_summary.json` — SHA-256 `5db266fe8d5d0d1c2f662db535c255ab04a6caa732f99c597ac6fc532463efee`
- `docs/completed_experiments/pivot_screen_20261107/gpu_environment.json` — SHA-256 `47bd2b3ed22a9103c53931539406485ddcd85e3bc2e333df822688ccb4d59edd`
- `docs/completed_experiments/pivot_screen_20261107/contact_metrics.json` — SHA-256 `95e34befcaabeb125950d38abc434f1ce269dea5ed7c0f292eccefd85e583478`
- `docs/completed_experiments/pivot_screen_20261107/folding_metrics.json` — SHA-256 `90bd51de286dc15c66fe5ed084db59c86195cc350e40ef7f532ca80806ae7db6`
- `docs/completed_experiments/pivot_screen_20261107/execution_manifest.json` — SHA-256 `58f96c2793977849403e53fd3f7726003276666d94fef3b27d11721803f6cde4`
- `docs/completed_experiments/pivot_screen_20261107/smoke_summary.json` — SHA-256 `adc77d9ee6b7d3261e151797928a19849b4f895bc6d8c60fc0bc88b7611c8313`
- `docs/completed_experiments/pivot_screen_20261107/source_receipts.json` — SHA-256 `0b98b56de05d107e96f73a3ffc4c6bec012107c2cf144ff98dc95e9bf28c5253`
- `docs/completed_experiments/pivot_screen_20261107/retry_receipts.json` — SHA-256 `592b123dee094580ace3eed674b929df2db3c754c2ecb299a4b68149f4dd42b2`
- `docs/completed_experiments/pivot_screen_20261107/media_receipts.json` — SHA-256 `471ea37df90db3121972e7f810f5b8f41b9603822deb360da58580876172b7a8`
- `docs/completed_experiments/pivot_screen_20261107/links_report.txt` — SHA-256 `7f3b0da215a8eed1f9cbebef0fddb75b36d677f3b8297201d10f593b29508443`
- `docs/completed_experiments/pivot_screen_20261107/gpu_run.log` — SHA-256 `914ce9fa4a2f4f3c33d7c0d5bc94e18b726db9de9e81857c3e5d50eb05334406`
- `docs/completed_experiments/pivot_screen_20261107/prepare.log` — SHA-256 `75fdb754ea0237f907511df428f1b2c96c103751b722c794e9e00a8c5ac77812`

## Complete saved Markdown notes

The appendices reproduce every saved project Markdown note under `docs/` except this generated file and templates. The original source paths are stated explicitly. Dates and recommendations inside them are historical; the current-status section above controls.


---

# Appendix 1: AGENTS.md

Original file: `AGENTS.md`.

# Agent / contributor rules for this repo

## Repo conventions

- **Never commit raw data** under `data/raw/` or `data/processed/` beyond the
  `.gitkeep` markers.  Those directories are populated by
  `scripts/download_data.py` + `scripts/build_graph.py` on first run.
- **Never commit large artifacts** (downloaded databases, generated graphs).
  The `.gitignore` is authoritative; extend it if you add new artifact types.
- **Configs drive runs.**  A run is defined by a YAML under `configs/`
  (currently `configs/rna_interaction.yaml`).  Do not bake parameters such as
  RNA-type filters, organisms, or thresholds into scripts.
- **Every run writes to `results/runs/<run_name>/`** with `summary.json`,
  `links_report.txt`, and per-script logs.

## Coding conventions

- Python 3.10+, type hints on all public functions.
- No comments that merely narrate what the code does; use comments only
  for non-obvious intent, trade-offs, or constraints.
- Tests for every parsing and graph-construction routine; see
  `tests/test_npinter_parser.py` and `tests/test_graph_build.py`.
- Randomness: `src.utils.seed.set_seed(seed)` at every script entry; never
  use `np.random.seed` directly.
- Logging: `from src.utils import get_logger; LOG = get_logger(__name__)`.
  Do not use `print` except for CLI summary at end of a script.

## Pipeline hygiene

- Primary graph is **RNA-RNA** (NPInter). Disease is optional later via
  `graph.include_disease` (off by default).
- Rebuild end to end with
  `python scripts/download_data.py && python scripts/build_graph.py && python scripts/report_links.py`
  on a machine with network access to NPInter and Rfam.
- Remember NPInter serves ZIP archives with a `.gz` suffix; the downloader
  detects this from magic bytes. Do not assume gzip.
- Rfam supplies RNA *families*, not interactions; use it only to categorize
  nodes, never as an edge source.
- Before training, confirm `data/embeddings/.../feature_coverage.json` has
  `rna_fm_used: true`.
- Run `pytest tests/ -q` and confirm all tests pass.



---

# Appendix 2: README.md

Original file: `README.md`.

# Non-Coding RNA Knowledge Graph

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



---

# Appendix 3: docs/CHAT_CONTEXT_HANDOFF_2026-11-02.md

Original file: `docs/CHAT_CONTEXT_HANDOFF_2026-11-02.md`.

# ncRNA KG project — chat context and handoff

Updated: November 2, 2026 (America/Indianapolis).

> Latest consolidated state: [PROJECT_HANDOFF_2026-11-07.md](PROJECT_HANDOFF_2026-11-07.md), created for the laptop return. Read its current-status section before historical recommendations below. It preserves all research ideas and notes, the November 7 GPU diagnostics, unresolved control verification, and restoration paths.

This is a consolidated record of the available conversation context, project decisions, artifacts, results, and outstanding work. It is not a verbatim transcript. Earlier messages contain many status requests without their corresponding assistant replies; this document does not invent those replies. Historical execution details are distinguished from the current verified state.

## 1. Current direction — read this first

The user spoke with the professor and reported:

> “I can just show the ncrna kg with link predictions results, lets focus on this, make a plan and tell me if we have this or not in terms of deliverable.”

**The current project is an ncRNA interaction knowledge graph with evaluated RNA–RNA link prediction.** The graph is the central deliverable. Protein context is optional. Disease prediction, a new architecture, and a claim of strong global novelty are no longer prerequisites for the professor's requested deliverable.

**Core deliverables already exist:** an explorable graph with sequence-covered nodes, completed link-prediction experiments, saved reports, and an older PPT/PDF. **The remaining required work is consolidation and presentation:** refresh the slides and results panel, explain construction and evaluation clearly, and provide appropriately labeled examples.

The latest assistant response proposed a plan; it did not execute that final packaging work. The user's next request was to save the chat context in this Markdown file.

Suggested project title: **Construction of an ncRNA interaction knowledge graph with RNA–RNA link prediction.**

## 2. User preferences and constraints

- Keep the ncRNA KG central; do not turn the project into only a model benchmark.
- The user has already submitted the proposal. Do not recreate or modify it.
- Preserve the user's original presentation, `docs/ncRNA_KG_biweekly_update_v3.pptx`.
- Explain the project in plain language. The user has repeatedly said that they lack context and finds shifting claims about novelty confusing.
- Give direct, concise answers about completion, model performance, runtime, and what remains.
- Earlier, the user wanted all applicable OGB leaderboard variants tested. Variants requiring unavailable inputs should be marked **not applicable to RNA/PPI**, rather than tested on unrelated OGB datasets.
- Earlier, the user authorized SSH training, repairs, queued reruns, use of available GPUs, and automatic verification after training. They preferred each GPU to proceed independently from its own smoke test to training.
- The user asked for positive results and improvements. Report measured outcomes honestly; never hide negative controls, invent improvements, or change evaluation to obtain a desired result.
- The latest professor-approved scope supersedes the earlier push for disease modeling and architectural novelty. Preserve that exploratory work, but do not make it a dependency of the current deliverable.

## 3. Workspace and repository rules

- Local repository: `C:\Users\kadam\RNA`.
- Shell: PowerShell; Python 3.10+.
- Remote host: `seeklab`.
- Remote project: `/home/tkadam/rna_remote`.
- The user's IDE has frequently shown `scripts/audit_meeting_results.py`, `docs/ncRNA_kg_research_overview.html`, and `docs/protein_context_contribution.md`.
- Course requirement PDF previously referenced: `C:\Users\kadam\Downloads\NCSU ECE592 Course Project (1).pdf`. Its complete contents are not reproduced in this context; do not infer exact rubric wording from this handoff.

Repository instructions supplied by the user:

1. Never commit raw/processed data beyond `.gitkeep`, or large generated artifacts. Follow and extend `.gitignore` as necessary.
2. YAML configuration defines each run; avoid baking biological filters or thresholds into scripts.
3. Runs write to `results/runs/<run_name>/` with `summary.json`, `links_report.txt`, and logs.
4. Public Python functions require type hints. Use the repository logger and `src.utils.seed.set_seed(seed)` at entry points; do not use `np.random.seed` directly.
5. Test parsing and graph-construction routines. Run `pytest tests/ -q` for required repository validation.
6. Primary graph is NPInter RNA–RNA. Disease is optional and off by default.
7. NPInter sometimes serves ZIP files with a `.gz` suffix; detect archive type from magic bytes.
8. Rfam supplies family annotations, not interaction edges.
9. Before training, verify the relevant `feature_coverage.json` records `rna_fm_used: true`.
10. Preserve existing edits, frozen configurations, failed trials, and historical results. Do not silently overwrite completed studies.

## 4. How the project reached this point

1. The original meeting request was to explain training/splits, examine protein–protein interactions, and test link prediction for a combined network.
2. The user requested all models/variants from the OGB link-prediction leaderboard: <https://ogb.stanford.edu/docs/leader_linkprop/>.
3. The conversation expanded into implementation, smoke tests, multi-GPU queues, runtime estimates, repair/rerun cycles, and final result verification.
4. The user requested a cumulative PPT based on the existing biweekly deck, plus answers to the meeting questions.
5. The focus shifted from model benchmarking to demonstrating a tangible semester-project ncRNA KG, including graph counts, real versus missing embeddings, train/test splits, and biological examples.
6. Several controlled protein-context and RNA-sequence-pairing studies were added. Protein-specific improvements were not established; later RNA-specific pairing/training studies produced positive internal results.
7. The user repeatedly asked whether the graph, architecture, and project were novel. Global architectural novelty was not established. Task-specific integration and controlled evaluation are defensible project contributions.
8. A larger plan explored alternative RNA encoders, disease integration, publication-controlled evaluation, and a candidate disease predictor. Some data preparation and encoder extraction were implemented; the full study was not completed.
9. **Latest scope change:** the professor permits the ncRNA KG plus link-prediction results. Return to that deliverable and finish the presentation rather than expanding the research scope.

## 5. What the knowledge graph contains

### Original combined graph

- 15,427 RNA nodes.
- 10,746 protein nodes.
- 26,173 total nodes.
- 127,248 RNA–RNA associations.
- 163,835 RNA–protein associations.
- 86,519 protein–protein associations.
- 377,602 total unique undirected pairs.
- 312 connected components; approximately 97.28% of nodes in the largest component.

### Sequence-covered graph recommended for the main demo

Retain only nodes with verified sequence-embedding coverage; keep isolates.

- **RNA-only view: 9,835 RNA nodes and 82,160 RNA–RNA associations.**
- RNA-only view has 822 connected components and 253 isolated nodes.
- With optional protein context: **20,581 nodes and 299,277 associations**.
- Optional context consists of 10,746 proteins, 130,598 RNA–protein associations, and 86,519 protein–protein associations.
- Combined covered graph has 399 components and 140 isolated nodes.
- Largest combined component: 19,841 nodes and 298,854 associations.
- Removing uncovered nodes drops 5,592 RNA nodes and 78,325 associations from the original combined graph.
- Covered RNA types: 7,472 lncRNA, 1,255 miRNA, 800 ncRNA, 216 snRNA, and 92 snoRNA.

Count provenance: [sequence_covered_network_counts.json](completed_experiments/sequence_covered_network_counts.json). Counts refer to unique undirected pairs, not doubled message-passing edges.

**“One big network” means an integrated graph, not necessarily a single connected component.** Do not imply every node is connected to every other node.

### Embeddings and biological interpretation

- Existing RNA features use RNA-FM, 640 dimensions.
- 9,835 of 15,427 RNAs have verified sequence coverage, approximately 63.75%.
- Missing RNA sequence features in the original benchmark bundle are explicit zero rows with coverage flags. They must not be called genuine sequence embeddings.
- 5,518 covered RNA sequences were truncated to a 1,022-nucleotide prefix in the historical extraction.
- Existing protein embeddings use ESM2 t6, 320 dimensions, for all 10,746 proteins; 1,484 were truncated to 1,022 amino acids.
- More relations do not automatically create real sequence embeddings. Coverage requires valid sequences and extraction.
- NPInter supplies documented interaction/association evidence, not RNA three-dimensional structures. Evidence categories do not uniformly establish direct binding.
- STRING physical associations can include shared complexes; they are not uniformly direct binary interactions.
- Rfam is used for family classification, not as an interaction source.
- A sequence-covered graph exists, but metrics obtained on the original full graph cannot simply be reassigned to the filtered graph.

## 6. Existing interactive graph deliverable

- Offline explorer: [ncRNA_kg_explorer.html](ncRNA_kg_explorer.html).
- Guide: [ncRNA_KG_project_guide.md](ncRNA_KG_project_guide.md).
- Builder: `scripts/build_kg_explorer.py`.
- Template: `docs/templates/ncRNA_kg_explorer.html`.
- Configuration: `configs/kg_explorer.yaml`.
- Remote generated artifact: `results/runs/protein_residual_20261102_v1/explorer/index.html`.

Features include stable identifiers, search, RNA/protein and relation filters, neighborhood exploration, and case-study buttons. The displayed neighborhood is capped at 80 neighbors for readability; displayed graph totals describe the complete exported graph. The HTML is self-contained and can run offline. Generated HTML is intentionally Git-ignored.

There were 1,187 display-name corrections based on unambiguous same-organism registry matches. This did not merge nodes, alter edges, or change benchmark results.

Case studies:

- **MALAT1**, `NONHSAG008675`: 389 RNA and 790 protein neighbors.
- **NEAT1**, `NONHSAG008670`: 312 RNA and 1,517 protein neighbors.
- **HOTAIR**, `NONHSAG011264`: 34 RNA and 41 protein neighbors.

Literature provides biological context for these cases; it is not automatically the per-edge publication provenance of every displayed association. RNA–RNA evidence annotations exist in the export. Per-edge publication IDs are absent from the older integrated RNA–protein/PPI export.

The explorer's results tab preserves earlier protein-context studies. It still needs updating to highlight the latest RNA link-prediction results. Observed graph edges are not automatically augmented with model predictions.

## 7. Completed experimental studies

These are separate experiments with different datasets or protocols. Do not combine their scores into one leaderboard without explaining those differences. Values below come from saved reports and prior recorded audits; they were not all recomputed while writing this handoff.

### A. Broad historical leaderboard benchmark

- Recorded scope: 117 OGB method names across 183 entries; 114 applicable method names across 180 entries, with three not applicable.
- Recorded execution: 1,752 full runs, comprising 456 core, 12 shared, and 1,284 expansion runs; 1,776 task/seed result rows.
- These counts describe link-prediction runs/variants, not thousands of RNA embedding models. RNA-FM was the historical RNA encoder.
- Original full-graph RNA random-split SEAL: AUROC 0.8606, AP 0.8824.
- RNA cold-split A*Net: AUROC 0.7890, AP 0.7353, with a query-batch stability limitation.
- PPI random-split NCN: AUROC 0.9902, AP 0.9905.
- PPI cold-split validation-selected MLP + DiffPredictor: AUROC 0.8509, AP 0.8348.
- Supporting report: `docs/completed_experiments/results_and_meeting_answers.md`.

### B. Protein-context transfer

- Run: `protein_context_transfer_20261101_v1`.
- Recorded completion: 60 runs, 60 replays, 345 repository tests.
- Cold AP: MLP 0.54997; RNA distillation 0.55878; protein distillation 0.55755.
- Conclusion: no established protein-specific improvement.
- Documents: `docs/protein_context_contribution.md`, `docs/protein_context_results.md`.

### C. Pair-specific protein residual

- Run: `protein_residual_20261102_v1`.
- Recorded completion: 48 runs, 48 replays, 357 repository tests.
- Known-partner AP: null-penalty 0.54353; no penalty 0.54350; shuffled context 0.54473.
- Conclusion: negative evidence for the intended protein-specific gain.
- Documents: `docs/protein_residual_results.md`, `docs/protein_context_novelty_brief.md`.

### D. RNA sequence-pairing predictor

- Run: `rna_pairing_20261102_v1`.
- Architecture: two-layer mean GraphSAGE; RNA-FM features, 70 unary composition features and RNA types; symmetric pair decoder; availability-gated 48-dimensional pairing channel.
- Official miRBase precursor/mature mappings support 6/7/8-mer sequence matches with five dinucleotide-shuffled decoys.
- Eligible evidence cohort includes experimental-direct and literature-curated pairs and is dominated by miRNA-related evidence.
- Original positive-pair counts: training 1,243; validation 623; test 977, with one matched unlabeled negative per positive.
- Search: hidden widths 64/128, dropout 0.1/0.3, initialization seeds 11/23/37.
- AP: genuine pairing 0.751790 ± 0.013631; unary baseline 0.728345 ± 0.004014; shuffled pairing 0.709876 ± 0.014723.
- Paired gain over unary: +0.023445 AP, descriptive interval [0.005763, 0.041905].
- Experimental-direct subset of 310 pairs did not beat shuffled pairing: 0.65791 versus 0.66550. Literature-curated evidence drove much of the gain.
- Recorded completion: 60 development fits, 12 selected checkpoint replays, 370 tests.
- Report: `docs/rna_pairing_results.md`.

### E. RNA pairing ensemble

- Run: `rna_pairing_ensemble_20261102_v2`.
- Four existing configurations per seed, selected on validation; no new training.
- AP: genuine pairing 0.757049 ± 0.006954; unary 0.737109; shuffled 0.719479.
- Gain over the prior single pairing model: +0.005259 AP, interval [-0.000458, 0.010734], positive in two of three seeds. This extra improvement was not conclusive.
- Recorded audit: 378 tests, 48 validation and 48 test constituent checkpoint evaluations, 12 ensemble prediction vectors.
- Report: `docs/rna_pairing_ensemble_results.md`.

### F. Latest completed RNA training refinement — main presentation result

- Run: `rna_cold_training_20261102_v1`.
- Same architecture, with a controlled comparison of legacy versus expanded labels and intact versus masked query neighborhoods.
- Validation selected expanded labels, masked neighborhoods, hidden width 64 for each condition.
- Budget: up to 250 epochs, minimum 30, patience 30, learning rate 0.001, dropout 0.3.
- Initialization seeds: 11, 23, 37. Partition seeds: 20261117, 20261119, 20261120.
- Completed: **108 full fits and individual smoke tests, 54 independently recomputed final prediction sets, 381 repository tests** according to the completed audit.

Held-out AP, averaged across three initialization seeds:

- Partition 20261117: **genuine pairing 0.77535**, RNA baseline 0.74838, shuffled pairing 0.74818.
- Partition 20261119: **genuine pairing 0.80830**, RNA baseline 0.78939, shuffled pairing 0.78361.
- Partition 20261120: **genuine pairing 0.64049**, RNA baseline 0.62203, shuffled pairing 0.62366.

Original-partition improvement over the matched baseline: **+2.70 AP percentage points**, positive in all three initialization seeds; descriptive interval [1.31, 4.06] points. Improvement over the previous ensemble: +1.83 points, interval [0.49, 3.38].

Positive training / message-graph / validation / test pair counts:

- Partition 20261117: 4,216 / 37,942 / 623 / 977.
- Partition 20261119: 4,569 / 38,604 / 500 / 814.
- Partition 20261120: 3,371 / 38,792 / 432 / 1,991.

All methods share the relevant graph and sampling protocol. Supervised evidence pairs are removed from message topology; validation/test RNA nodes are excluded from the training graph. The masked recipe additionally removes edges incident to sampled warm training-query nodes.

Report: [rna_cold_training_results.md](rna_cold_training_results.md).

Artifacts: `docs/completed_experiments/rna_cold_training/`, including `audited_results.json`, `training_trials.csv`, `selection.json`, `evidence_manifest.json`, `factorial_effects.csv`, `study_result.png`, and `verified_evidence.zip`.

Recorded evidence archive SHA-256: `2d7e222525c04d1ada3a51b451c9f79bbce4fd5a6de5952d1bf2195cea4510a1`.

## 8. Required interpretation of the results

- AP is **average precision**, not accuracy, biological validation, or the fraction of all possible network links predicted correctly.
- Historical results use sampled/matched unlabeled negatives. Missing database edges are not guaranteed biological negatives.
- The latest positive study evaluates a specific evidence-filtered cohort, not all 82,160 RNA–RNA graph associations or every possible RNA pair.
- The original test partition had previously been inspected. Additional partitions reuse overlapping corpus/source evidence and are internal robustness checks, not independent external datasets.
- Sequence grouping used representative prefix clusters (historically CD-HIT at 90% identity and 80% coverage); this does not guarantee RNA-family or full homology separation.
- The harder partition has weaker seed/interval support against shuffled pairing. Do not claim uniformly conclusive gains or uniform generalization.
- The measured improvement is useful for the term project. It does not establish a globally novel architecture or causality.
- Preserve negative protein-context results in supporting material rather than presenting them as successes.
- GraphSAGE and neighborhood-dropout ideas have established prior work. The project combines data integration, RNA-specific features, and evaluated prediction.

## 9. Presentation and artifact status

Existing local deliverables verified during the latest review:

- `docs/ncRNA_kg_explorer.html`: approximately 7.65 MB, updated November 2.
- `docs/ncRNA_KG_project_guide.md`: updated November 2.
- `docs/rna_cold_training_results.md`: updated November 2.
- `docs/completed_experiments/sequence_covered_network_counts.json`.
- `docs/completed_experiments/ncRNA_KG_completed_results.pptx`: approximately 236 KB, dated October 29.
- `docs/completed_experiments/ncRNA_KG_completed_results.pdf`: approximately 519 KB, dated October 29.
- `docs/ncRNA_kg_research_overview.html`: existing project overview referenced throughout the conversation.

**The existing PPT/PDF predate the latest positive controlled experiments.** Their existence does not mean the final current-scope presentation is finished.

Historical browser checks of the explorer passed desktop/mobile checks without JavaScript errors; receipt: `docs/completed_experiments/protein_residual/browser_qa.json`. This is not a substitute for checking the explorer after its next edit.

A separate ranked export of new, unobserved predicted RNA–RNA links has not been confirmed in the latest review. Saved held-out predictions and metrics do exist. If adding a prediction demo, inspect the existing artifacts first; distinguish held-out recovery examples from new unvalidated hypotheses.

## 10. Final packaging plan for the professor-approved scope

1. **Freeze the displayed graph.** Use the 9,835-node RNA-only sequence-covered view as the primary object. Offer the 20,581-node combined graph as optional protein context. Show all components honestly.
2. **Explain construction.** Describe NPInter evidence, canonical identifiers, RNA types, deduplication, relation annotations, RNA-FM features, coverage exclusions, and truncation limits.
3. **Explain training/testing visually.** Separate message-passing edges, supervised training pairs, validation pairs, test pairs, and held-out RNA nodes. Show actual counts for the chosen experiment, not an invented generic split.
4. **Present a compact result comparison.** Use the latest matched RNA baseline, genuine-pairing predictor, and shuffled control. Show three partitions and initialization variation; keep the historical leaderboard in an appendix.
5. **Demonstrate the graph and predictions.** Show real RNA neighborhoods and a small number of clearly labeled prediction examples. Keep observed associations and predicted hypotheses in separate layers.
6. **Refresh and check deliverables.** Update the PPT/PDF, explorer results panel, and project guide so all numbers, graph definitions, model descriptions, and caveats agree. Render/review slides and recheck the demo.

Suggested slide flow: motivation → data sources → graph construction/counts → embeddings/coverage → KG demo → prediction task/splits → model → main results → examples → limitations/conclusion.

**Additional training is not required to demonstrate the currently completed project.** A new encoder comparison can remain optional future work. Do not delay the core deliverable waiting for disease-model experiments.

## 11. Earlier expanded research direction — preserved but not required now

Before the scope change, the user approved work on a larger integrated study:

- Audit real sequence coverage and explore recovery.
- Compare frozen RNA-FM, RiNALMo, and RNAErnie embeddings on a common cohort, including prefix versus full-sequence window pooling.
- Add experimental RNA–disease associations with publication provenance.
- Evaluate a candidate disease model using publication budgets over graph paths and exclusion of publications supporting the answer.
- Compare against matched baselines/ablations with validation-only selection and later verification.

This was a proposed research hypothesis, **not an established novel or successful model**. The current simpler scope does not require its completion.

### Implemented files

Configurations:

- `configs/integrated_ncrna_20261102.yaml` (initial version).
- `configs/integrated_ncrna_20261102_v2.yaml` (corrected audit configuration).
- `configs/integrated_encoder_environment.yaml`, `_v2.yaml`, `_v3.yaml`.
- `configs/integrated_study_protocol.yaml`.

Documentation: `docs/integrated_ncrna_implementation_20261102.md`. Its original contract describes the older expanded direction and must not override the latest user scope.

Scripts:

- `prepare_integrated_ncrna.py`, `setup_integrated_encoders.py`, `extract_integrated_embeddings.py`.
- `run_integrated_gpu_job.py`, `prepare_integrated_study.py`, `train_integrated_encoder_probe.py`.
- `train_integrated_disease.py`, `run_integrated_pipeline.py`, `verify_integrated_study.py`.

Modules include `src/datasets/evidence.py`, `src/utils/integrated_artifacts.py`, `src/models/rna_representations.py`, `src/graph/publication_paths.py`, `src/models/publication_disease.py`, and `src/graph/integrated_protocol.py`.

Tests added included `test_integrated_evidence.py`, `test_rna_representations.py`, `test_publication_paths.py`, and `test_integrated_protocol.py`. Nineteen targeted tests were previously reported passing. A later metrics/verification patch was interrupted; `scripts/verify_integrated_study.py` now exists locally, but its existence alone does not establish validation or deployment of all related code.

### Completed source audit, not model results

Remote run: `results/runs/integrated_ncrna_20261102_v2`.

- Initial audit had a parser/header problem; the corrected parser handles the official misspelled `specise` column. Preserve the failed initial audit.
- RNADisease experimental archive, Human Disease Ontology, and miRBase human mappings were downloaded with checksums.
- HMDD certificate failure and LncRNADisease URL failure prevented inclusion; do not claim those sources were integrated.
- Eligible human noncoding experimental rows: 283,841; mapped rows: 82,274; unmapped: 201,567.
- Mapped disease graph: 941 disease nodes and 39,515 unique RNA–disease pairs.
- Sequence-covered, PMID-supported primary cohort: 34,233 associations, 2,887 RNAs, 939 diseases.
- Publication-component split: 27,385 train, 3,424 validation, 3,424 test associations; 216 diseases represented in all three.
- 5,895 publication components; largest contains 22,777 associations, a substantial concentration to disclose.
- Experimental expanded graph: 27,114 nodes and 417,117 associations. These are **not** the current RNA-only demo counts.
- Recovered NPInter interaction pairs: 232,313, of which 130,826 have publication support.

Artifacts include `audit_complete.json`, `summary.json`, `feasibility.json`, `sources.json`, `publication_split.json`, assertion/ontology/alias files, `integrated_graph.json`, `sequences.json`, source record JSONL files, and logs.

The v2 audit reuses versioned download/embedding directories named `integrated_ncrna_20261102_v1`; directory naming alone is not evidence of the audit version.

### Optional encoder extraction — last known state

- Models obtained: existing RNA-FM weights, RiNALMo giga-v1, and RNAErnie author weights/tokenizer.
- Common target cohort: 9,835 RNAs.
- Planned extraction: first 1,022 nucleotides versus full-sequence windows of length 1,022, stride 768, end-anchored and overlap-corrected pooling.
- Last assigned GPUs: RNA-FM on 0–1, RiNALMo on 2–5, RNAErnie on 6–7, using independent bounded smoke-to-full wrappers.
- Repairs addressed the RNA-FM alphabet/loader, RNAErnie's custom tokenizer, and isolated Python header paths required for RiNALMo's attention dependencies.
- Last confirmed before connection loss: RNA-FM and RNAErnie had passed smoke tests and entered full extraction; RiNALMo was relaunched after its header-path repair.
- Output root: `data/embeddings/integrated_ncrna_20261102_v1/<encoder>/shardN/`, including arrays, row IDs, progress and completion files.
- Job summaries: `results/runs/integrated_ncrna_20261102_v2/gpu_jobs/extract_<hash>/summary.json`.
- **Current completion state is unknown. No encoder winner has been established.**

No encoder-probe training, disease training, or full coordinator launch was confirmed before the interruption. Do not describe these as completed or currently running without checking.

Known unfinished integration work included a missing report generator, an uncreated implementation manifest, incomplete final export/refit handling, untested full disease execution, and unverified path-cache/runtime limits. Do not launch the coordinator merely because its script exists.

## 12. Latest operational status and safe continuation

On November 2, SSH to `seeklab` timed out, including a retry outside the sandbox. Therefore the most recent deliverable assessment relied on saved local files. It did not verify current GPU availability or completion of optional extraction workers.

When SSH becomes available:

1. Read the existing run and job summaries before launching anything.
2. Check timestamps, logs, completion receipts, process command lines, and GPU ownership.
3. Do not duplicate extraction jobs or stop unrelated shared-server processes.
4. Do not use historical process IDs without verifying the current process identity.
5. Preserve completed optional extraction artifacts; keep disease experiments outside the current required scope.
6. If resuming experiments later, follow the experiment-design, experiment-execution, and results-audit skills and validate the actual pipeline rather than relying on old test totals.

The last resource observation mentioned eight L40S GPUs and limited shared disk space. This is historical, not a current availability statement. The expanded pipeline intended to reserve at least 20 GB free.

## 13. Completion checklist for the current request scope

Already available:

- [x] Constructed ncRNA interaction graph.
- [x] Sequence-covered RNA-only graph counts and optional protein context.
- [x] Offline searchable KG explorer with biological case studies.
- [x] Completed link-prediction experiments and saved evaluation artifacts.
- [x] Positive internal RNA-specific results with matched controls.
- [x] Existing report, guide, and older PPT/PDF.

Remaining packaging work:

- [ ] Refresh PPT/PDF for the professor-approved KG + link prediction scope.
- [ ] Update explorer results panel to the latest completed RNA study.
- [ ] Add a clear diagram of the actual training/validation/test protocol.
- [ ] Make graph-wide statistics and evaluation-cohort counts visibly distinct.
- [ ] Confirm or create a small labeled prediction-example export.
- [ ] Reconcile documentation, render/review slides, and check the final demo.

Optional, not required for this deliverable:

- [ ] Determine status of alternative-encoder extraction when SSH returns.
- [ ] Complete a fair encoder comparison if later useful.
- [ ] Resume the larger disease project only if the user chooses that direction again.

**Handoff conclusion:** the project is no longer waiting for a new research idea or more model training. The defensible next step is to package the existing ncRNA KG and completed link-prediction evidence into a coherent, current presentation and demo.

## November 3 continuation — encoder comparison completed

The user requested completion of the alternative-encoder comparison and asked
that SSH work run independently so the local PC could be shut down. RiNALMo's
padding-API compatibility failure was repaired without changing pretrained
weights. All three encoders now cover the same 9,835 RNAs.

`rna_encoder_comparison_20261103_v1` completed 54 full fits, 54 smoke tests and
54 CPU/GPU checkpoint replays across three encoders, two pooling treatments,
three saved partitions and three initialization seeds. The independent metric
and artifact audit passed, and all 410 repository tests passed. No fits remain
pending in this comparison. Results, checkpoints and evidence are saved on
`seeklab` and the reports are copied locally.

Neither RiNALMo nor RNAErnie consistently improved over the matched RNA-FM
control. Keep RNA-FM as the main encoder under this recipe. New RNA-FM rerun
scores differ from the historical study; do not silently replace or conflate
those results. See [the completed comparison](rna_encoder_comparison_results.md)
for scores, uncertainty, baseline reproduction and artifact paths. Disease
training was not part of this comparison.

## November 3 continuation — first candidate-discovery pilot

The user clarified that prediction should produce interpretable new information,
not only model comparisons, and asked whether this had been attempted. The
earlier completed status referred to training/evaluation and encoder comparison;
it did not establish a checked shortlist of previously unknown interactions.

`rna_candidate_pilot_20261103_v1` now exports a first shortlist from saved
unlabeled evaluation-candidate predictions. It scanned 3,782 records, excluded
one same-name alias pair, retained 3,595 unique RNA pairs absent by exact
accession from the observed graph and broader local NPInter assertion export,
and selected a diversity-limited reading list of 20. A secondary exact-name
alias check found no matching broader-source pairs among those 20. All 412
repository tests passed. Scores are raw logits, not calibrated probabilities.

This is explicitly a pilot from the sampled evaluation pool, not exhaustive
all-pairs inference. Initial literature checking found that OIP5-AS1/miR-126 is
already reported at gene/miRNA level (PMID 33161106), and CRNDE/miR-485 already
appeared as a computational candidate in Hu et al. 2019, Table 4. These are not
new biological discoveries. Other entries remain hypotheses with incomplete
alias, transcript/arm, database and literature checks. No new interaction is
confirmed; predicted edges have not been inserted into the observed KG.

See [candidate-pilot results](rna_candidate_pilot_results.md), the corresponding
YAML and exporter, and local `docs/completed_experiments/rna_candidate_pilot/`.
Full ranked records/manifests remain in the same-named run on seeklab and in
the Git-ignored local results directory. Broader candidate inference and a
complete evidence review remain outstanding discovery work before making
claims of new biological information in the presentation.

## November 3 continuation — novelty audit correction

This section supersedes the initial pilot's absence-based novelty suggestions.
The leading miR-106a/CTD-2651B20.6 pair is **already catalogued** in the original
NPInter downloads: record `ncRI-40001062`, PMID `25531890`, CLIP, human HeLa.
The initial literal-ID screen missed source accession `NONHSAG016771` versus
graph accession `NONHSAG016771.2`. The precursor/arm distinction still requires
care; the raw database annotation is not independent proof of a 3p-specific site.

The CASC21 candidate is **quarantined**. Its stored 2,938-nt feature sequence
matches RNAcentral `URS0002338A7B` / `NONHSAT216395.1`; the named CASC21 RefSeq
`NR_117099.1` is 585 nt and does not match it. Different isoforms remain possible,
so this is an unresolved transcript-to-gene mapping, not a proved wrong-gene claim.

`rna_candidate_source_audit_20261103_v1` scanned 2,734,562 raw rows and classified
the 3,595 unique pilot pairs: 94 flagged with prior raw-source evidence under
conservative aliases, 2 additional pairs quarantined for CASC21 identity, and
3,499 not matched in those sources. Unmatched does **not** mean novel; external
literature already rules out novelty for some. The revised 20-entry list is a
reading queue only. All 415 repository tests passed. Frozen graphs, checkpoints,
splits and historical metrics were preserved; no corrected evaluation has run.

Known-source associations in the unlabeled evaluation pool mean that its labels
cannot be treated as biologically verified negatives. An alias-aware, versioned
evaluation is needed before stronger biological claims; the performance effect
has not been measured. No new biological interaction has been established.

See [the corrected novelty report](rna_novelty_audit_results.md),
`configs/rna_candidate_source_audit.yaml`, `scripts/audit_rna_candidate_sources.py`,
and `docs/completed_experiments/rna_novelty_audit/`. Full source responses and
retrieval receipts remain in `rna_novelty_audit_20261103_v1` on seeklab and in the
Git-ignored local run directory. The presentation remains uncreated as requested:
explain and resolve the discovery claims before producing slides.

## November 3 continuation — genuine embedding verification

The user asked whether the study has real embeddings. The direct audit
`rna_embedding_audit_20261103_v1` passed. The original RNA-FM checkpoint and
feature-matrix checksums match their provenance records. The full matrix has
15,427 rows and 640 dimensions: 9,835 genuinely encoded rows and 5,592 zero
rows for unencoded RNAs. Those zero rows are excluded from the covered cohort.
The 9,835 covered vectors exactly equal the selected rows of the full matrix.
Their standardized 640 embedding columns exactly reconstruct the saved training
inputs for all three cold-study partitions (maximum difference zero).

Six uncached fresh RNA-FM forwards were compared with historical vectors,
including MI0000113, CTD-2651B20.6 and the quarantined CASC21-labelled node.
All matched to numerical precision; maximum absolute difference was
9.5367431640625e-7. This supports genuine encoder output, not correctness of
the biological label attached to a sequence: CASC21 remains quarantined.
The historical vectors use at most the first 1,022 nucleotides; the miR-106a
input is the 81-nt precursor, not a mature-arm-only sequence.

RNA-FM, RNAErnie and RiNALMo checkpoint hashes and all 16 prefix/window shard
matrices were also checked against the completed comparison manifests. All
rows were finite and nonzero, with complete, unique row alignment over the
same 9,835 RNAs. Fresh forwards in this audit sampled RNA-FM only; alternative
encoders were checked through saved provenance and artifact integrity.

Reproduce with `scripts/audit_rna_embeddings.py --config
configs/rna_embedding_audit.yaml` in the existing seeklab dependency environment.
See `docs/completed_experiments/rna_embedding_audit/summary.json` for exact
sample differences and hashes. This check did not modify embeddings or models.
All 415 repository tests passed again after adding the audit; the XML receipt
is saved alongside its local evidence.

## November 3 continuation — requested 20-minute presentation completed

The user explicitly requested the presentation after the novelty and embedding
checks. The new editable deliverable is
[ncRNA_KG_link_prediction_20min_final.pptx](completed_experiments/ncRNA_KG_link_prediction_20min_final.pptx).
It contains 20 main slides with suggested speaking times totaling 1,200 seconds,
approximately 2,310 words of embedded speaker notes, and six appendix slides.
Present through slide 20 for the main talk; slides 21–26 support questions.

The main deck covers source integration and KG schema, covered graph counts,
the offline explorer, real embeddings and prefix limitations, random-edge versus
cold-RNA evaluation, exact held-out RNA and candidate counts, message topology
versus supervision, sampled-unlabeled label limitations, historical model families
and results, the pairing predictor, controlled training, held-out AP and split
sensitivity, the completed encoder comparison, negative protein-context findings,
the raw-source novelty correction and the unresolved CASC21 transcript identity.
Historical full-graph scores are separated from the newer covered-cohort scores.
The presentation explicitly says corrected-label performance remains unmeasured
and no verified new biological interaction has been established.

All 26 slides were rendered and individually reviewed. The final PPTX was
reimported and all 26 final slides rendered again. Package, geometry, font,
native table and editable-chart/workbook checks passed. It was not opened in
native PowerPoint for this review. Source builder, outline, notes, preview images
and validation receipts are under `results/presentation_20min_20261103/`.
The original presentation and prior model/data artifacts were preserved.

Final SHA-256:
`8a978d9a2f902296f9f5a90026afaec0b11687e37a87202485ddc5a36df6b2a4`.

## November 3 continuation — professor meeting revision

The user clarified that this is a regular one-on-one progress meeting with a
professor who already knows the project. Future presentation edits should
emphasize completed work, clear numerical comparisons, tables, figures and
open issues, rather than introducing the KG or teaching link-prediction basics.

The current meeting deliverable is
[ncRNA_KG_professor_meeting_20261103_final.pptx](completed_experiments/ncRNA_KG_professor_meeting_20261103_final.pptx).
It has **15 main slides plus 5 backup slides**, approximately 1,932 words of
discussion notes, and suggested meeting time totaling 20 minutes. There are
18 editable tables and 6 native quantitative charts, including graph relation
counts, embedding coverage, AP gains, training-factor effects, encoder deltas
and the CASC21 sequence-length comparison. AP/AUROC values are explicitly shown
on a 0–100 scale, with AP differences in points. Mean and sample SD remain visible.

All three partitions now have both actual node allocations and retained label /
message-edge counts. RNA-FM's fresh encoder-comparison control is explicitly
separated from the historical controlled-training result. The CASC21 slide
compares reference identifiers and lengths, preserves the isoform caveat, and
states that genuine embeddings do not resolve the gene label. The next-work
slide distinguishes completed source screening from the pending corrected
evaluation and transcript reconciliation.

All 20 slides were rendered, reviewed, then rendered again from the final
reimported PPTX. Package, layout, font, native table arithmetic and editable
chart/workbook checks passed. No native PowerPoint opening is claimed.
Source, evidence hashes, notes, previews and receipts are in
`results/professor_meeting_20261103/`.

The prior generic presentation was backed up as
`results/presentation_20min_20261103/prior_generic_final.pptx`. Updating
`ncRNA_KG_link_prediction_20min_final.pptx` in place failed because another
process holds the file open. It remains the earlier generic version. Use the
new meeting filename above. The original biweekly presentation is unchanged.

Current meeting deck SHA-256:
`cf4dca8d5feaf60423e88f5b952356156017222beb5ec1686dfa26ce836ad7cb`.

## November 3 continuation — remove identity example and explain split construction

The user requested removal of CASC21 material from the presentation and a more
concrete explanation of every split mentioned. The current deliverable is
[ncRNA_KG_professor_meeting_splits_20261103.pptx](completed_experiments/ncRNA_KG_professor_meeting_splits_20261103.pptx).
It has 16 main slides and 5 backups, with discussion timings totaling 20 minutes.
The previous meeting file is locked by another process and could not be updated
in place. Use the new filename. Its prior version is backed up under
`results/professor_meeting_splits_20261103/prior_meeting_version.pptx`.

All CASC21 material, identifiers, comparison figures, candidate rows and speaker
note references were removed from the new PPTX. Its XML parts were scanned to
confirm removal. This is a presentation edit only: the research audits, identity
quarantine and original results remain unchanged.

The split explanation now includes:

- Normalized sequence prefixes of at most 1,022 nt, clustered by CD-HIT-EST into
  9,276 representative groups at 90% identity and 80% coverage.
- Fixed-seed shuffling of group IDs, assigning 463 groups to validation, 927 to
  test and 7,886 to training. Every RNA in a group stays in that subset.
- A pair-assignment matrix: warm–warm training pool, validation–warm and
  validation–validation validation pool, test–warm and test–test test pool,
  and validation–test pairs dropped before later evidence/candidate filtering.
- Actual RNA counts across A/B/C, plus explicit positive and matched-unlabeled
  pair counts. Message topology stays distinct from supervised labels.
- Partition seeds versus initialization seeds, held-out sequence availability,
  and a separate explanation of historical random-edge and cold-ID protocols.

The candidate-audit slide now reports the raw-source-only distinction:
94 prior-source flags and 3,501 without a raw-source match, totaling 3,595.
The 3,501 count is before the separate follow-up quality exclusions; it is not
the 3,499 eligible reading pool and is not a biological novelty count.

Package, geometry, font, native table/chart/workbook and import checks passed.
All 21 final slides were reimported, rendered and individually reviewed; all
have cited notes. No native PowerPoint opening is claimed. Source and receipts:
`results/professor_meeting_splits_20261103/`.

SHA-256:
`84bb21449624c4e931051157e2c230d77f2fd6621e2285d392c10eccb1342def`.

## November 3 continuation — three research-idea pilots completed

The user requested implementation and evaluation of the latest three proposed
ideas: (1) choosing prediction specificity under uncertain identity,
(2) provenance/observation-aware prediction, and (3) choosing paid identity versus
interaction verification actions. These differ from the earlier shortlist in
`docs/novelty_audit_research_directions_20261103.md`.

Current result: **all three minimal prototypes completed; no stronger proposed
paper contribution is supported by the completed controls.** This does not rule
out improved methods for the broader research questions. Natural identity truth
and biological interaction/noninteraction outcomes were unavailable; pilots used
real RNA-FM features and publication-separated evidence with explicitly simulated
identities, observation channels and verification oracles.

Primary configuration: `configs/rna_reliable_discovery.yaml`, run
`rna_reliable_discovery_20261103_v3`. Preparation-only v1/v2 were preserved. The
executed study completed 150 full fits, 150 smokes, 150 checkpoint replays and
15 identity/verification simulations on SSH GPUs 0/1/4. The corrected preparation
scanned 2,734,562 source rows, retained 4,776 primary positive pairs with PMIDs,
and excluded 105,122 source-known/ambiguous pairs from unlabeled sampling.

Identity specificity: robust hierarchy utility 0.001994 versus mean hierarchy
0.002137, gain in 0/15 runs; 7 claims emitted, 3 errors; mean coverage ~0.10%.
Do not use the mean run error (zero for abstaining runs) as pooled error.

Provenance PU: primary AP 0.66599 versus standard nnPU 0.67209 and deduplicated
BCE 0.66396. No supported predictive gain. Copies preserve deduplicated gradients,
but simple deduplication has that property too.

Verification initially passed its simulator gate (+1.032 percentage points in
normalized curve area over score-first). A separate post-pilot study,
`configs/rna_reliable_verification_controls.yaml`, run
`rna_reliable_verification_controls_20261103_v1`, added 270 stronger-control
histories. Joint lookahead gained 0.861 points over cost-aware myopic, but only
0.083 points over grouping alone with every RNA score set to 0.5; descriptive
interval [-0.164, 0.319] points. The stronger claim therefore fails. At budget100,
grouping-only recovered45.73 benchmark positives versus joint44.27 and
score-first37.11, averaged across runs/costs. These are simulated recoveries.

All **442 repository tests passed** (zero failures/errors/skips); 945 verification
histories total. Audits checked code/input hashes, source/pair separation,
checkpoint selection, shared capture draws and budget accounting. Two tiny
validation AP reload changes (max5.35e-7) were retained in the verification
receipt; saved metrics match saved vectors. Same-author audit, not an independent
external review. No historical graph/checkpoint or presentation was overwritten.

Primary deliverable: `docs/rna_reliable_discovery_results.md`.
Evidence: `docs/completed_experiments/reliable_discovery/`; use
`final_assessment.json` and `final_results.png` for the final conclusion. The
original `claims.json` preserves the initial positive simulator gate and must be
read alongside `verification_controls/summary.json`.

Local final archive: `results/rna_reliable_discovery_20261103_final_evidence.zip`,
SHA-256 `af038ed4dd3b885ff36209fea510cdd51ca2c7f2891ae4de6bd76dd09b9c4fed`.
Archive integrity and local/remote hash match verified. Raw tables, feature
matrices and checkpoints remain on seeklab in the two run directories. Both
studies are complete; no remaining training is queued for these pilots.

## November 4 continuation — retire five pitches and seek another direction

The five additional ideas were screened in
`docs/rna_five_ideas_results_20261104.md`. Their broader claims remain
unverified. Source-robust structural scoring and the expensive full-window
branch failed their tested gates; partial-identification optimization benefited
only under constructed assumptions; mutation rescue and assay/context transfer
lacked the required checked outcome cohorts. Retire these from the active
IJCAI shortlist while preserving their evidence. Do not report them as five
successful methods or five universally disproven ideas.

The user requested a different direction, and clarified that the existing KG
should be included if useful but need not be central; dropping it from a new
research direction is acceptable if no suitable project can include it.

Current recommendation: a bounded pilot of **compositional generalization in
RNA recognition**, predicting measured binding preferences of engineered
miRNAs from natural sequence components. See
`docs/rna_compositional_direction_20261104.md` for the novelty objections,
baseline requirements, proposed experiment and stop conditions. This is not
yet a novel or supported IJCAI contribution. Published mechanistic factor
models already explain modularity and are the first baseline to beat.

The source audit successfully downloaded GEO GSE174715 metadata, eight
relative-affinity tables and two native-guide coefficient tables. Eight
affinity tables contain 258,675 rows before filtering but only seven guide
sequences, with related architectures and a repeat purification. Raw data
are ignored under `data/raw/rna_composition_source_audit_20261104_v1/`.
Configuration: `configs/rna_composition_source_audit.yaml`; acquisition helper:
`tmp/audit_composition_sources.py`; checksummed receipts:
`results/runs/rna_composition_source_audit_20261104_v1/summary.json`.
No baseline or new predictor was trained. Sequence reconstruction, label
eligibility, frozen executable pilot config and performance checks are pending.

Keep the existing KG as evidence/candidate navigation for compatible natural
RNAs. A predictive KG extension requires separate controls; do not fabricate
KG membership for synthetic guides or treat in-vitro affinity as cellular
interaction validation. The existing course deliverable is preserved.

## November 4 continuation — conditional novelty audit completed

The user requested a novelty audit of the composition proposal, with a search
for five new ideas only if it fails. Decision: **FAIL AS SPECIFIED** for
promotion to an IJCAI methods proposal. The originating study already examines
chimeras/shifts and factorization; mechanistic maps/couplings and compositional
evaluation have close precedents. No distinct algorithm is specified. This does
not prove the exact zero-shot protocol was previously run or that it would fail
empirically. No composition predictor was trained.

Only after making that decision, five replacement hypotheses were screened:
(1) RNA-molecule versus locus intervention effects; (2) higher-order RNA contacts
beyond pairwise structure; (3) direct oligonucleotide off-target versus downstream
responses; (4) post-binding target versus miRNA degradation outcomes; (5)
transcription-history-dependent folding prediction. All remain conditional and
unverified, not five novelty-qualified methods. The next recommended check is
matched-intervention data feasibility for (1), with (2) as the graph-learning
alternative. Do not launch all five full model studies from this recommendation.

Authoritative report:
`docs/novelty_gate_and_five_alternatives_20261104.md`.
The composition brief is marked superseded; data and historical work are retained.



---

# Appendix 4: docs/chat_log_rna_kg_session.md

Original file: `docs/chat_log_rna_kg_session.md`.

# Full chat log: RNA–RNA knowledge graph (IJCAI project)

**Repository:** `C:\Users\tkadam\RNA`  
**Span:** Monday 14 Sep 2026 ~10:22 AM – Sunday 20 Sep 2026 ~12:37 PM (America/New_York, UTC−4)  
**Machine:** Windows 10, local venv, NVIDIA RTX 6000 Ada; SSH/GPU machine discussed but training also ran locally  
**Purpose of this file:** exhaustive reconstruction of the conversation (user questions + assistant answers, measured numbers, bugs, fixes, paper advice). System “briefly inform” / subagent-completion pings are noted only when they changed the work.

This is **not** a verbatim dump of every tool call. It **is** a complete record of every scientific and engineering question asked, what was answered, what was later found to be wrong, and the state at the end of the chat.

---

## 0. Project context (before / at the start of this chat)

The repo had already pivoted from an **RNA–disease / RNAKGNet** IJCAI charter (`research_paper.md`, `paper/main.tex`) to an **RNA–RNA knowledge graph** from **NPInter**, with disease optional (`graph.include_disease: false`). Rfam is for **node family labels only**, never as an edge source.

Configs drive runs (`configs/rna_interaction.yaml`). Artifacts go under `results/runs/<run_name>/`. Raw/processed data are not meant to be committed.

**Graph that already existed when sequence/coverage discussion began:**

| Quantity | Value |
|---|---|
| RNA nodes | 15,427 |
| RNA–RNA edges | 127,248 |
| Connected components | 658 |
| Largest component | 13,814 nodes (~89.5%) |
| Human ncRNA–ncRNA (NPInter) | yes |

**Early sequence coverage (first full RNA-FM extract, before miRBase/NONCODE were wired correctly):**

| Quantity | Value |
|---|---|
| Real sequences → RNA-FM (as then reported) | 5,657 (36.7%) |
| Deterministic hash fallback | 9,770 |
| Sources that actually worked | Ensembl ~5,206; circBase ~451 |

Pipeline scripts: `download_data.py`, `build_graph.py`, `extract_node_features.py`, `build_relation_embeddings.py`, `featurize_graph.py`, `train_kg.py`, `check_ready.py`.

---

## 1. Monday 14 Sep 2026 — SSH readiness, CUDA, RNA-FM, coverage

### 10:22 — “I have access to a PC which has SSH login required, tell me if the code is ready to make the knowledge graph”

**Ask:** Is the codebase ready to build the KG on an SSH machine?

**Answer (substance of that stretch of work):** The RNA–RNA pipeline exists (NPInter → graph → features → train). Disease is off. Readiness depended on: data downloaded, graph built, RNA-FM weights local, CUDA torch, feature bundle present. The chat then spent the morning making the **local** machine SSH-ready without necessarily training yet.

### 10:29 — Critical analysis vs PPT / experimentation

**Ask:** Can I actually run the experiments described (including the PPT)?

**Answer:** Code and PPT/paper were **not aligned**. The paper/PPT still talked RNA–disease, UTR-LM, k-mers, knowledge editing. The runnable pipeline is RNA–RNA link prediction on NPInter. Experimentation is possible for **that** pipeline, not for every unimplemented slide item.

### 10:34 — Pivot to RNA–RNA; check everything before SSH training

**Ask:** Project pivoted to RNA–RNA KG; disease later. Check everything, then training goes on SSH.

**Work done in that vein (across the morning):**

- Config/docs/SLURM consistency for RNA-only (invalid `cold_disease` when no disease nodes).
- Guards if integrated bundle missing.
- `RELATION_TYPES` vs `KG_RELATION_TYPES` bug in `build_relation_embeddings.py`.
- RNA-FM `max_len` set to **1022** (1024 crashed CUDA because of CLS/EOS slots).
- Adamic-Adar auto-skip on huge graphs.
- Train guards for missing bundle / disease cold splits.
- SLURM RNA-only array.
- Docs pivoted toward RNA–RNA.

### 10:42 — Why only miRBase? Can you run the steps in Cursor?

**Ask:** Why miRBase-only, and run the pipeline in the Cursor terminal.

**Answer:** miRBase is for **miRNA sequences** (and name↔accession), not the only source. Ensembl, circBase, NONCODE, RNAcentral also exist in config. Assistant started running local pipeline steps.

### 10:43 — CUDA in `requirements.txt`

**Ask:** This machine and SSH have strong GPUs; don’t use CPU torch.

**Done:** `requirements.txt` pins `torch==2.14.0+cu130` from the PyTorch CUDA index. Verified: CUDA true, **NVIDIA RTX 6000 Ada**. On SSH, same install; if drivers are CUDA 12.x, swap to cu126 as noted in requirements.

### 10:54 — Don’t train; make everything work for SSH

**Ask:** Don’t train. Make the pipeline work so SSH can start a run directly.

**Done / verified around this:**

- Local RNA-FM weights: `data/models/RNA-FM_pretrained.pth` (HuggingFace `cuhkaih/rnafm`; CUHK hub often 403).
- Torch 2.14 `weights_only` needs `argparse.Namespace` in `safe_globals` to load the RNA-FM pickle.
- Featurize path completed once with real RNA-FM; `check_ready.py` reported READY (with sequence-coverage warnings).
- **Confirm:** encoder loads **local** checkpoint; **no HuggingFace download** for RNA-FM at encode time if the `.pth` is present.

### 11:42 — Confirm model imported and running locally

**Ask:** Confirm we imported the model and run locally.

**Answer:** Yes. RNA-FM from local `.pth` on this GPU.

### 11:43 — “so we are making no requests to HF”

**Answer:** Correct for RNA-FM **if** `RNA-FM_pretrained.pth` is on disk. Other optional APIs (Ensembl, RNAcentral REST) can still hit the network if enabled and sequences are missing.

### 11:44 — When creating edges, are we defining the edges?

**Answer:** Yes. Edges come from NPInter interaction rows, filtered to in-scope RNA–RNA, merged into undirected pairs, with attributes from NPInter columns (class, level, organism, pubmed, etc.).

### 11:46 — Only ncRNAs? Are interaction types defined on edges?

**Answer:** Default graph is **ncRNA–ncRNA** (NPInter; mRNA not in the primary graph). Interaction type is taken from NPInter `interaction_class` / `level` and mapped to a canonical relation (`mirna_target`, `binding`, …). At this date the mapping **priority-collapsed** most edges to `mirna_target` (~96%).

### 11:48 — Unknown interaction types? What info is on edges?

**Answer:** Unknown/unmapped class tokens fall through to a generic relation (`other` / similar). Edge file then included fields such as `node_a`, `node_b`, `edge_kind`, `pair_category`, `interaction_class`, `level`, `organism`, `pubmed` (later: `data_source`, `n_sources`; still later: `methods`, `tissue_or_cell`, `evidence_tier`).

### 11:49 — Give an example

**Answer:** Example pair of two RNA IDs with `interaction_class` like `miRNA target interaction;RNA-RNA interaction`, organism Homo sapiens, pubmed or `-`.

### 11:51 — Does RNA-FM understand that raw interaction-class text?

**Answer:** **No.** RNA-FM embeds **nucleotide sequences** of **nodes**. Edge text is (later) embedded by a **text encoder** (BioBERT/BiomedBERT) into **relation** vectors. Mixing those two is a common confusion and was explained repeatedly.

### 11:54 — Complete steps left after CUDA switch (user stopped a mid-run)

**Ask:** Finish leftover pipeline after CUDA pin; still **don’t train**; SSH should be able to start.

Work continued: RNA-FM load fix, featurize, coverage. Sequence coverage still low without local miRBase/NONCODE.

### 12:02 — How many RNA sequences in the run? How long will train take?

**Answer (then):** 15,427 nodes in the graph. Only a minority had real sequences (later stated as 5,657). Training time: tens of minutes on RTX 6000 Ada for 30 full-batch epochs (later runs were longer: ~30 min for 30 epochs; 150 epochs + baselines much longer).

### 12:04 — Are we covering all ncRNA sequences?

**Answer:** **No.** NPInter does not ship sequences. Lookup against Ensembl/circBase/miRBase/NONCODE/RNAcentral. Missing IDs → fallback.

### 12:05 — Fix: all nodes without fallback

**Ask:** Investigate and solve so every node has a real sequence.

**Work:** circBase ID normalization; RNAcentral xref TSVs; API fill. **Blocked by HTTP 429.** Parallel RNAcentral API is the wrong approach; need bulk FASTA. miRBase/NONCODE auto-download failed (timeouts/403/404). User moved to **manual download**.

### 12:20–12:21 — Stop the terminal; what issues?

**Answer:** RNAcentral rate limit (429). Missing local miRBase FASTAs and NONCODE FASTA. Extract job stopped by user.

### 12:22 — Links to download them

**Answer:**

- miRBase: https://www.mirbase.org/download/ (`mature.fa`, `hairpin.fa`)
- NONCODE: v7/v6 human FASTA + hg38 BED (config named `NONCODEv6_human.fa` / `NONCODEv6_hg38.lncAndGene.bed`)
- RNAcentral mappings: EBI FTP `database_mappings` (`mirbase.tsv`, `noncode.tsv`)

### 12:28–12:29 — User pasted NONCODE v5 species download table

**Guidance:** For this **human** graph, only **Human** FASTA (+ hg38 BED). Not mouse/cow/etc. Config still said v6; v5 usable if renamed or config retargeted.

---

## 2. Monday 14 Sep 2026 — Giant component, real vs fallback, databases

### 12:50 — How many nodes make one huge KG?

**User pasted:** 15,427 nodes; 5,657 real; 9,770 fallback; 127,248 edges.

**Answer:**

| | |
|---|---|
| Largest connected component | **13,814 / 15,427 (89.5%)** |
| Remaining | **1,613** nodes in **657** smaller components |
| Same graph file? | Yes — one graph object, not all path-connected |

Almost all edges sit in the giant component.

### 12:52 — How many of those are RNA-FM not fallback?

**Measured on the giant component (then):**

| | Count | Share of LCC |
|---|---:|---:|
| RNA-FM (real sequence) | **5,116** | **37.0%** |
| Fallback | 8,698 | 63.0% |

Sources in LCC: Ensembl 4,686; circBase 430; miRNA real **4 / 1,296**. Whole graph: 5,657 real / 9,770 fallback. Most real nodes sit inside the giant component.

### 12:54 — Explain real vs fallback and 4/1296 in simple language

**Real:** we have A/U/G/C → RNA-FM → biological features.  
**Fallback:** no sequence → **deterministic fake vector from node ID** so training doesn’t crash.  
**4/1296:** in the giant component, **1,296 miRNAs**, only **4** with a real sequence; **1,292** fallback. Worst coverage type because miRBase FASTAs were missing.

### 12:57 — Why use fallbacks if they are not real?

**Answer:** The GNN needs a vector **per node**. Without fallback, missing-sequence nodes drop out or training crashes. Fallbacks are a **safety net**, not a scientific claim. Tradeoff: weaker features; structure/edges still real.

### 13:02 — Why no sequence? Will miRBase remove fallbacks?

**Why missing:** NPInter has IDs/names, not sequences. Lookup failed for many IDs.

**Then coverage by type (saved extract):**

| Type | Total | Real |
|---|---:|---:|
| lncRNA | 12,013 | 4,238 |
| miRNA | 1,382 | 4 |
| circRNA | 861 | 462 |
| ncRNA | 853 | 652 |
| snRNA | 220 | 216 |
| snoRNA | 98 | 85 |

**miRBase:** mostly yes for **miRNAs** (~1,382). **Not** for the whole graph: most fallbacks are **lncRNAs** (~7,775), which need **NONCODE** (or Ensembl/RNAcentral), not miRBase.

### 13:10 — I downloaded both; where to extract?

```
data/raw/mirbase/mature.fa
data/raw/mirbase/hairpin.fa
data/raw/noncode/NONCODEv6_human.fa
data/raw/noncode/NONCODEv6_hg38.lncAndGene.bed
```

(Unzip `.gz` first.) v5 filenames need rename or config change.

### 13:13 — Do extracted files look complete / full dataset?

**miRBase (then still R22-era files):**

| File | Size | Entries | Human `hsa-` |
|---|---:|---:|---:|
| `mature.fa` | ~3.9 MB | 48,885 | 2,656 |
| `hairpin.fa` | ~6.1 MB | 38,589 | 1,917 |

Full multi-species dump; pipeline uses `species_prefix: hsa`. Dates ~2018 → **release 22**. Headers valid (`MIMAT…` / `MI…`).

**NONCODE v5 (first extract):**

| File | Size | Content |
|---|---:|---|
| `NONCODEv5_human.fa` | ~292 MB | 172,216 `NONHSAT` transcripts |
| `NONCODEv5_hg38.lncAndGene.bed` | ~24 MB | 268,524 BED rows |
| `NONCODEv5_Transcript2Gene` | ~27 MB | 841,911 tx→gene (many species) |

Complete **for v5 human**. Config expected **v6 names** → loader would **skip NONCODE** until rename/config.

### 13:17 — Latest miRBase expected?

**Answer:** Config does **not** pin a version. Latest on the site then: **Release 23** (Aug 2026). User had **R22** (38,589 hairpins). R22 is enough for almost all human miRNAs in this graph.

### 13:18–13:19 — NONCODE v6; no Transcript2Gene

**Answer:** v6 does **not** need Transcript2Gene. Pipeline uses FASTA + BED:

```
NONCODEv6_human.fa.gz
NONCODEv6_hg38.lncAndGene.bed.gz
```

BED mixes `NONHSAT` and `NONHSAG` rows.

### 13:20 — Difference between miRBase v26 and v22

**Answer:** **There is no miRBase v26.** Sequence is … → 22 → 22.1 → 22.2 → **23**. User meant 23 vs 22.

| | R22 (old files) | R23 (latest) |
|---|---|---|
| Date | Mar 2018 | Aug 2026 |
| Species | 271 | 318 |
| Hairpins | 38,589 | 47,192 |
| Mature | ~48,885 | 69,020 |
| Human mature (user files) | ~2,656 | 2,789 |

R23: new miRNAs, name fixes (`-5p`/`-3p`), end adjustments from deep sequencing, some deletions.

### 13:30 — New miRBase v23 look?

Clean R23:

| File | Size | Entries | Human |
|---|---:|---:|---:|
| `mature.fa` | 5.7 MB | **69,020** | **2,789** |
| `hairpin.fa` | 7.8 MB | **47,192** | **1,862** |

User kept R22 under `v22_backup/`.

### 13:46 — Check NONCODE + miRBase vs config

**miRBase:** PASS R23 at expected paths.

**NONCODE:** BED `NONCODEv6_hg38.lncAndGene.bed` present (~269k rows). FASTA **missing** at `NONCODEv6_human.fa`. File on disk: **`outLncRNA.fa`** (~293 MB, **173,112** `NONHSAT` sequences) — human FASTA, wrong name. Pipeline would skip NONCODE.

### 13:49 — Rename `outLncRNA.fa` (that is human.fa)

**Done:** `outLncRNA.fa` → `NONCODEv6_human.fa`. Config unchanged.

### 13:50 — How many samples? Still fallbacks? How many RNA sequences?

**Clarification:** “Samples” here = **graph nodes**, not experimental GEO samples.

**Local DBs (full dumps, not graph hits):**

| Source | Indexed sequences |
|---|---:|
| miRBase R23 (human names/accs used) | 4,651 |
| NONCODE v6 human | 173,112 |
| circBase | 281,464 |

**Last saved extract (before re-run):** 5,657 real / 9,770 fallback.

**Offline probe with new FASTAs + Ensembl cache (no new network):**

| | Count |
|---|---:|
| Would get real sequence | **~6,915 (44.8%)** |
| Still fallback | **~8,512 (55.2%)** |
| miRNA | ~1,227 / 1,382 (88.8%) |
| NONCODE hits on graph IDs | **~2** |

NONCODE barely matched **graph IDs** (NPInter uses `NONHSAG` genes; FASTA is `NONHSAT` transcripts; BED gene/tx on **separate lines** → mapping loop required both IDs on one line → **zero** such lines).

### 13:55 — “explain simply cant understand”

Phone-book analogy: graph has 15,427 people; we have phone books (miRBase, NONCODE); lookup only works if **names match**. miRNAs mostly match; lncRNA IDs often don’t match NONCODE transcript IDs → still fake numbers (fallbacks). ~55% fallbacks in that probe.

### 13:56 — Fallbacks create fake nodes? How many real embeddings?

**Fallbacks do not create fake nodes.** Nodes and edges are real NPInter biology. Only the **feature vector** can be fake.

On disk then: **5,657 real embeddings** / 9,770 fallback. Probe after re-extract: **~6,915**.

### 14:00 — Are fake vectors bad? Can all 15,427 be real?

**Fake vectors:** bad for **feature quality**, not for **edge truth**. Usually better than dropping thousands of real edges.

**100% real embeddings:** only if every ID gets a sequence. Possible in theory; not guaranteed (bad IDs, withdrawn entries). Plan: re-extract; RNAcentral bulk; accept a small leftover.

### 14:03 — Re-run feature embeddings

**Ran:** `extract_node_features.py` then `featurize_graph.py` then `check_ready.py`.

**Reported after this run (later shown to be partly wrong — see sticky cache):**

| | Before | After (claimed) |
|---|---:|---:|
| Real | 5,657 (36.7%) | **7,098 (46.0%)** |
| Fallback | 9,770 | **8,329** |
| miRNA | 4 | **1,230 / 1,382** |

Sources claimed: Ensembl 5,205; miRBase 1,228; circBase 480; RNAcentral 183; NONCODE 2.  
`rna_fm_used: true`. Truncated >1022: 4,233. READY to train.

### 14:35 — Train; how do edges have info if embeddings are fake? Safe to include?

**Training (then):** `train_kg.py`, R-GCN + DistMult, **random** split, 30 epochs, CUDA.

**Split:** train 108,160 / val 6,362 / test 12,726.

**Test (uniform negatives — later shown to be the wrong protocol):**

| Model | AUROC | AUPRC | F1 | MRR | Hits@10 |
|---|---:|---:|---:|---:|---:|
| rgcn_distmult | **0.975** | 0.950 | 0.952 | 0.143 | 0.288 |
| popularity | 0.966 | 0.964 | 0.667 | **0.224** | **0.562** |
| matrix factorization | 0.521 | 0.531 | 0.522 | 0.053 | 0.094 |
| cosine (features) | 0.451 | 0.442 | 0.502 | 0.049 | 0.090 |

Adamic-Adar skipped (>20k train edges). Summary: `results/runs/rna_rna_kg/train_kg_summary.json`.

**Edges vs fake embeddings:** edges = real interactions. Fallback = missing sequence description. GNN still uses links, neighbors, relation types. **Safe to keep nodes.** Cosine ~0.45 vs GNN 0.97 → **structure >> sequence** under this split. Popularity almost matches AUROC and **beats ranking** → degree bias.

### 14:57 — Done with the knowledge graph?

**Answer:** **Core pipeline yes** (build, featurize, one train). Optional: more coverage, cold-start, other models, disease, paper-ready ablations.

### 14:58 — How does it look for IJCAI?

**Answer (paper + results):** **Not submission-ready.** Paper still RNA–disease. Random-split AUROC misleading (popularity 0.966). RNA-FM story weak (46% claimed real; cosine chance). Missing cold-start, ablations, multi-seed, ranking honesty. Novelty of “R-GCN + DistMult + pretrained embeddings” is incremental unless a sharp claim (e.g. confounds / cold-start). Roughly **40–50%** of an IJCAI paper.

### 14:59 — Don’t look at the paper; only results

**Verdict on results alone:** Promising engineering, **weak scientific result**. One split, one model, one seed. Does **not** show beating topology or that RNA-FM helps.

---

## 3. Saturday 19 Sep 2026 — Publishability, bugs, rebuild

### 13:33 — How to make it IJCAI-publishable: edges, fewer fake embeddings

**User:** Not publishable now. How to create edges better and reduce fake embeddings.

**Immediate measured diagnosis:**

1. **Eval negatives are uniform** (`hard_frac=0.0` at test) while train uses 50% degree-matched. Random RNA pairs are low-degree same-type; positives are hub-attached miRNA–lncRNA. Popularity AUROC 0.966 is expected.

2. **NONCODE mapping bug:** 7,121 of 8,329 fallbacks were `NONHSAG*` genes. 173,112 transcripts on disk unused. BED gene vs transcript on **separate lines**.

**Offline rescue estimate (A = RNAcentral xref, B = BED interval join):** A+B could rescue ~5,715 fallbacks → projected **~83%** real sequences (before sticky-cache discovery).

**Architect review (methodology plan)** added, and later **verified**, much stronger defects:

**Defect A — metric is a degree/type detector**

Recomputed on the same uniform protocol:

| Scorer | Test AUROC |
|---|---|
| Reported R-GCN | 0.9748 |
| Popularity (reported) | 0.9664 |
| Raw degree-sum | **0.9705** |
| Binary “is miRNA–lncRNA pair?” | **0.9118** |

Mean degree true-edge endpoint **246.2** vs uniform pair **16.2**. Positives **96.9%** lncRNA–miRNA; uniform negatives **60.8%** lncRNA–lncRNA. Cosine **0.451 below chance** is type-composition **inverted** (cross-type positives vs same-type negatives), **not** proof RNA-FM is useless.

**Defect B — sticky RNA-FM cache (this contradicted the 14:03 “miRNA 1,230 real” story)**

Cache keyed on **node id only**, consulted **before** sequence availability. Fallback vectors from the pre-miRBase run were **permanent**.

Independent check of `node_features.npy` vs `_fallback_vector`:

| | Claimed | True |
|---|---:|---:|
| Genuine RNA-FM | 7,098 (46.0%) | **5,657 (36.7%)** |
| Claimed-real but bitwise hash | | **1,441** |
| of which miRNA | 1,230 | **4 / 1,382 genuine** |

Hash L2 **0.23–0.28**; genuine RNA-FM **11.5–13.0**; **no overlap**. First linear layer can read “has sequence / RNA type” from **norm**. **miRNAs carry ~97% of edges and almost none had real RNA-FM.** The foundation-model claim had **not been tested**.

**Defect C — “heterogeneous” graph is one relation + unused fields**

122,611 / 127,248 edges (`96.4%`) `mirna_target` because `primary_relation` **max-priority** (`mirna_target` 60 vs `binding` 50). `methods` (NPInter col 8) parsed but **not stored**. `level` whitespace bug: 116,187 edges `'binding;binding;regulatory;regulatory'`. `n_sources` almost all **2** because the same pair appears in two per-type dumps.

**~93% of edges are TargetScan/miRanda ∩ AGO-CLIP predictions**, not direct pairing assays. ~10k experimental/literature. PubMed-datable ~11,104 (8.7%).

**Defect D — 30 full-batch Adam steps, no early stopping.** Unfair to the GNN as well.

**Defect E — ranking:** 100 negatives, **max 500 pairs**; tail-only; Adamic-Adar skipped; one seed.

**Recommended paper shape:** audit + evidence-provenance; **not** “our model wins.” Candidate claims: (C1) computational→experimental transfer; (C2) degree/type dominate reported numbers; (C3) RNA-FM helps — **untested**, likely only in cold-start if at all; (C4) relation-aware text embeddings — **very weak** as headline.

**Fixes implemented that day (cache + NONCODE):**

- Cache key includes **sequence hash** + `noseq`; fallbacks **not** cached.
- `encode()` provenance mask; `feature_coverage.json` reports `rna_fm_encoded` separately.
- NONCODE gene→transcript via **BED containment** + RNAcentral xref; longest transcript per gene.
- Join validated: xref transcript set ⊂ coordinate set **97%**; same longest transcript **90.6%**.
- Tests: 63 then later 68+; regression test for sticky cache.

**Re-extract after fixes (verified bitwise):**

| Type | Genuine RNA-FM before | After |
|---|---:|---:|
| miRNA | 4 / 1,382 | **1,232 / 1,382 (89.1%)** |
| lncRNA | 4,238 / 12,013 | **9,034 / 12,013 (75.2%)** |
| circRNA | 462 / 861 | 491 / 861 |
| **Total** | **5,657 (36.7%)** | **11,711 (75.9%)** |
| Claimed-real but hash | 1,441 | **0** |
| NONCODE as source | 2 | **6,288** |
| Truncated >1022 nt | 4,233 | **7,119 (60.8% of encoded)** |

**Did not retrain yet** on the old uniform protocol (would still be degree-dominated).

### User chose: build degree-and-type-matched evaluation first, then retrain

**Implemented:**

- `sample_matched_negatives`, `degree_bins` in `src/graph/splits.py`
- `eval_neg_schemes`: `degree_and_type_matched`, `type_matched`, `degree_matched`, `uniform`
- Ranking: Hits@1/3/10, `max_rank_pairs` 5000, matched candidate pools
- Tests for samplers

**Shortcut sanity (before train):**

| Negatives | Degree-sum AUROC | Type-indicator AUROC |
|---|---:|---:|
| uniform | 0.9664 | 0.9145 |
| degree_matched | 0.5109 | 0.5584 |
| type_matched | 0.7271 | 0.5000 |
| **degree_and_type_matched** | **0.5131** | **0.5000** |

**Retrain:** 150 epochs, run `rna_rna_matched_eval`, still **one seed**, still hash features in that **older** matrix? Wait: this retrain was **after** the 11,711 re-extract but **before** replacing hash with zeros/learned type embedding. So this table used **75.9% genuine RNA-FM + remaining hash fallbacks**.

Results (`results/runs/rna_rna_matched_eval/`):

| Negatives | R-GCN AUROC | Popularity AUROC |
|---|---:|---:|
| uniform | 0.986 | 0.967 |
| degree_matched | 0.622 | 0.512 |
| type_matched | 0.782 | 0.723 |
| **degree_and_type_matched** | **0.573** | **0.514** |

Ranking: popularity still wins MRR **0.178 vs 0.099**. Cosine ~**0.503** even with 75.9% real FM. **GNN only method clearly above chance on matched AUROC**, but **not a ranking win**. Paper reframed as audit.

**Caveats stated:** one seed; no val model selection in that run (150 full-batch steps); Adamic-Adar skipped; coarse log degree bins.

### 14:54 — “I am planning to present the knowledge graph not the model”

**Answer:** Right pitch. Product = **resource**. Experiments = **diagnostics** (naive eval inflates; task hard under fair negatives). Stop selling R-GCN SOTA and 0.97 AUROC. Need evidence-aware edges, schema figure, coverage/bias tables, release story.

### 14:59 — Is experimentation IJCAI-ready? Flaws? Fix, rerun, complete KG. First: do we have everything? How many fallbacks? Keep or remove?

**Then (post 75.9% extract, pre full provenance rebuild):**

**Have for a KG?** Almost: nodes, edges, FM features, relation embeddings, scripts. **Missing/broken for a resource paper:**

- `methods` and `tissue_or_cell` documented in parser docstring but **not on `InteractionEdge`**
- `level` / `data_source` not normalized (whitespace, Literature mining vs Mining, GSE suffixes)
- No **evidence tier**
- Relation taxonomy priority artifact
- Single source, human only, Rfam on 257 nodes

**Fallbacks then:** **3,716 / 15,427 (24.1%)**  
By type: lncRNA 2,979; circRNA 370; ncRNA 200; miRNA 150; snoRNA 13; snRNA 4.  
By ID: NONCODE 2,512; symbol/other 917; Ensembl 219; miRBase 66.  
**Structural weight:** fallback nodes = **6.6%** of edge endpoints; median degree 1 vs 4.

**Keep nodes, delete hash vectors.** Hash is a **memorization leak** (unique ID signature + separable norms). Replace with `has_sequence` + **learned per-RNA-type** embedding.

**Experiment flaws listed:** 1 seed; no early stopping; Adamic-Adar skipped; coarse bins; no feature std; missing node2vec/KGE/MLP/structure-only; no coverage-stratified; 60.8% truncation; `cold_rna` not run.

**Orchestrator launched** overnight: provenance rebuild, leak removal, experiment matrix. Session later hit a **usage limit** before the final written report.

---

## 4. Overnight rebuild (completed in repo; wrap-up Sunday)

What landed in code and artifacts (verified Sunday 20 Sep):

### Graph / provenance (`src/graph/evidence.py`, parser, builder)

Edge header now:

`node_a, node_b, edge_kind, pair_category, interaction_class, level, organism, pubmed, methods, tissue_or_cell, data_source, n_sources, evidence_tier`

- `n_sources`: **126,655 × 1** (was almost all 2)
- `level` normalized (top: `binding;regulatory` 117,881; `binding` 6,969; `regulatory` 2,394)
- `data_source` canonical (Literature Mining once; GSE suffixes stripped)
- Tiers: **clip_anchored_prediction 118,121**; **literature_curated 6,492**; **experimental_direct 2,635**
- Relations: **mechanism × evidence_tier**, schema `mechanism_x_tier.v1`, **10** relation embeddings aligned with vocab (8 RNA–RNA + unused `associated_with` / `is_a` for disease)

### Features / leak

- Hash fallback **removed from feature path**; missing sequence → **zeros** in `rna_features.npy`
- `NoSequenceEmbedding`: `nn.Embedding` by RNA subtype + `has_sequence` column (`SequenceFeatureBlock`)
- Coverage file: **11,782 real (76.4%)**, **3,645 fallback (23.6%)**, truncated **7,149**
- Real L2 11.4–13.1; fallback all-zero

### Training stack

- Early stopping + best checkpoint (`model_selection_scheme: degree_and_type_matched`)
- Degree bins: quantile 200 (after a sweep; log/20 was coarse)
- Baselines: popularity, MF, cosine, Adamic-Adar (**subsampled** 20k edges, degree cap 200, disclosed), node2vec, DeepWalk, KGE DistMult/ComplEx/RotatE
- Ablations: `noRNAFM` (norm-matched), `noGraph`, `structureOnly`, `noRelText`, `singleRelation`
- `scripts/check_shortcuts.py`, `aggregate_seeds.py`, `generate_resource_report.py`
- Resource report: `results/runs/rna_rna_kg/resource_report.md`

### Main 3-seed random-split AUROC (mean ± std)

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| rgcn_distmult | 0.9879 ± 0.0004 | 0.7784 ± 0.0054 | 0.5920 ± 0.0124 | **0.5518 ± 0.0117** |
| popularity | 0.9679 ± 0.0006 | 0.7287 ± 0.0013 | 0.5083 ± 0.0004 | 0.5104 ± 0.0005 |
| node2vec | 0.8019 ± 0.0111 | 0.7845 ± 0.0063 | 0.6768 ± 0.0036 | **0.6750 ± 0.0061** |
| kge_complex | 0.9900 ± 0.0027 | 0.8745 ± 0.0007 | 0.6639 ± 0.0078 | 0.6317 ± 0.0056 |
| cosine | 0.4405 ± 0.0036 | 0.5022 ± 0.0011 | 0.4685 ± 0.0024 | 0.4975 ± 0.0026 |
| adamic_adar | ~0.50 | ~0.50 | ~0.49 | ~0.50 |

**GNN ranking (matched):** MRR 0.127 ± 0.007; H@1 0.051; H@10 0.255 (n_ranked=5000).

**cold_rna (1 seed):** GNN matched AUROC **0.5576**; structure methods (node2vec/DeepWalk/AA) ~0.50; popularity 0.502. Uniform still 0.93 for GNN (confound).

**Ablations (1 seed, matched AUROC):** full 0.5498; noRNAFM 0.5160; noGraph 0.5471; structureOnly 0.5206; noRelText 0.5524; singleRelation 0.5473.  
**Interpretation stated:** RNA-FM content helps a little; **message passing and relation text barely matter**; node2vec **beats** the GNN under fair negatives → resource/audit paper, not SOTA GNN.

**Coverage-stratified (seed0, matched):** both-encoded 0.5511 (n=22147 pair-slots); exactly-one 0.5613; neither 0.5749 (n=121, tiny).

**D9 cross-tier transfer: not run.** experimental_direct nodes 2,747 vs CLIP-anchored 9,683; **overlap 20 (0.73%)** — would be cold-node shift, not provenance transfer.

**Chunked RNA-FM:** resource report **overclaimed** it was implemented. Encoder still **truncates** at 1,022 nt. Overclaim **corrected** Sunday in `generate_resource_report.py` and report regenerated.

**Shortcut re-check Sunday:** matched degree-sum **0.5102**, type **0.5002**; uniform degree-sum **0.9685**. Uniform type-indicator **0.1915** (same-type indicator, inverted vs earlier “is miRNA–lncRNA” 0.91).

**Tests:** 132 passing.

**Seed 3** extra random-split run started Sunday 11:17 (`rna_rna_random_seed3`) toward a 5-seed table; GNN early-stopped epoch 27 (best val 0.5172 @ epoch 12); baselines (AA subsample, node2vec) still running at 11:38.

Independent verifier subagent **failed** (usage limit); parent re-verified KG, leak, and 3-seed mean **0.5518** matching `random_split_3seeds.json`.

---

## 5. Sunday 20 Sep 2026 — Continue, explain the KG, paper gaps

### 11:13 — Continue where we left off

**Answer:** Overnight rebuild succeeded; wrap-up had died. Verified artifacts; fixed truncation overclaim; started seed 3; listed remaining reviewer gaps (3 vs 5 seeds, 1-seed ablations, truncation, sampled ranking).

### 11:22 — What are we training/testing? One big graph?

**Train/test:** **RNA–RNA link prediction** on **one** KG. Random **edge** split (85/5/10): 108,160 / 6,362 / 12,726. Message passing uses **train edges only** (no test-link leakage through GNN hops). All **nodes** remain visible (transductive). Test: held-out real links vs **degree- and type-matched non-edges**.

**Graph shape:** one graph object; **658 components**; **one giant 13,814 nodes (89.5%)**; 1,613 nodes in small islands.

**Cold-RNA:** hold out **nodes** so their incident edges are eval-only.

### 11:23 — Naming and describing interaction type?

**Yes.** Canonical **label + paragraph description** per `mechanism × evidence_tier`, embedded by BiomedBERT. Dominant: `mirna_target__clip_anchored_prediction` (118,121). Plus raw NPInter fields on the TSV.

### 11:23 — What info does an edge contain?

Fields listed (who, mechanism tokens, level, organism, pubmed, methods, tissue, data_source, n_sources, evidence_tier). **Not** on the edge: sequences, RNA-FM vectors, a true confidence score.

### 11:25 — Types of `interaction_class`

**53 distinct full strings**; semicolon-joined bags. Token counts e.g. `mirna target interaction` 121,647; `mirna` 117,616; `regulatory` 116,806; `rna-rna interaction` 10,985; plus rare coexpression/genetic/noise tags (`tag16`, `16`, `6`). **116,179** edges are exactly `mirna;mirna target interaction;regulatory`. Collapsed into few canonical mechanisms for the model.

### 11:32 — Example of edge info

**Experimental example:** `MI0000060` (hsa-let-7a-1) — `ENSG00000203993`; `rna-rna interaction`; level `binding`; methods `clash`; RISE; pubmed 23622248; HEK293; tier `experimental_direct`; relation **Physical RNA–RNA binding (direct experimental capture)**.

**Typical example:** miRNA `MI0000095` → `NONHSAG016639`; TargetScan/miRanda ∩ AGO-CLIP; tier `clip_anchored_prediction`.

### 11:36 — Why didn’t we use NONCODE?

**We did**, for **sequences**, not as an interaction edge database. After the mapping fix NONCODE is the **largest** sequence source (**6,288** nodes). Early “2 nodes” was the gene/transcript bug. Still ~2,500 `NONHSAG` nodes unmatched. NONCODE is not an extra **edge** source (that remains NPInter).

### 11:37 — What’s pending for a publishable paper?

**KG is built; paper is not.** `paper/main.tex` still RNA–disease.

**Must:** rewrite claim (resource + eval audit); 5-seed main table; multi-seed cold/ablations or label single-seed; matched negatives as primary; schema + evidence tables; limitations (93% computational, truncation, 24% no sequence, disjoint tiers); IJCAI template; reproducible release.

**Should:** chunked RNA-FM or demote FM headline; fuller ranking; one external dataset/method.

**Don’t:** chase GNN SOTA; add disease unless that’s a new paper; scoped cross-tier transfer (20 overlapping nodes).

### 11:38 — Make an MD file of the entire chat in absolute detail

**This file** (`docs/chat_log_rna_kg_session.md`). Chronological reconstruction of every scientific/engineering question, measured numbers, bugs, later corrections, and paper advice. Not a verbatim dump of tool calls.

### ~11:38 — System ping: seed 3 finished; seed 4 started

**Seed 3** (`rna_rna_random_seed3`) succeeded in ~23 min.

- GNN early-stopped at epoch **27/150** (best val AUROC **0.5172 @ epoch 12**, scheme `degree_and_type_matched`).
- **Test matched:** GNN AUROC **0.501**, AUPRC 0.501, F1 0.660, MRR 0.106, H@1 0.041, H@10 0.208 — **chance**.
- **node2vec matched:** AUROC **0.677** (same as seeds 0–2).
- **Uniform GNN:** AUROC **0.961** vs popularity **0.969**.
- Saved at `results/runs/rna_rna_random_seed3/`.

This is a **real negative result**, not a logging glitch: with early stopping this GNN can fail to learn the hard (matched) task while still looking strong under uniform negatives.

**Seed 4** launched immediately: `scripts/train_kg.py --seed 4 --run-name rna_rna_random_seed4`.

### 11:41 — User: what is pending, and what is needed to make this paper publishable?

User restated the agreed frame (quoted in full in substance):

> The KG is built. The paper is not. IJCAI will judge a claim + evidence + writing, not the TSV files. Frame it as a **resource + evaluation audit**, not “our GNN wins.”

**Already in place (do not redo):**

- One human ncRNA–ncRNA KG: 15,427 nodes, 127,248 edges, provenance, evidence tiers, named relations.
- Sequences: ~76% real RNA-FM; no-sequence nodes kept; hash leak removed.
- Honest diagnostic: uniform AUROC ~0.99 is a degree artifact; matched negatives ~0.55 for the GNN (then 3-seed); node2vec stronger on that protocol.
- Resource report on disk; 132 tests passing.
- At the time of that message, seed 3 of extra random-split runs was still training (baselines); it finished seconds later (above).

**Must do for a publishable IJCAI submission:**

1. **Lock the paper claim (writing, first).** `paper/main.tex` still describes RNA–disease / RNAKGNet. Rewrite title, abstract, intro, figures around: a provenance-aware ncRNA interaction KG, and why standard link-prediction numbers overstate the task. Without that, nothing else counts as a paper.
2. **Finish a small, honest experiment table.** Minimum that survives review:
   - ≥5 seeds mean±std on the main random split (then: 3 done; 4–5 running/pending).
   - `cold_rna` with ≥3 seeds (then: 1).
   - Ablations (`noRNAFM`, `noGraph`, `structureOnly`) with more than 1 seed, or label them as single-seed.
   - Keep matched negatives as the **primary** number; uniform only to show inflation.
   - Schema figure + tables: size, types, evidence mix (~93% CLIP-anchored prediction), coverage, giant component.
3. **Be explicit about what this KG is not.** Datasheet already has the right points — they must be in the paper: single source (NPInter), human only, ~93% computational edges, 24% nodes without sequence, 61% of sequences truncated at 1,022 nt, Rfam on 257 nodes, experimental vs CLIP node sets almost disjoint.
4. **Release + reproducibility.** Code + config + how to rebuild; do not dump raw NPInter into git. A schema figure and a “how to load the graph” paragraph matter more than another model.

**Should do (reviewers will ask):**

| Item | Why |
|---|---|
| Chunked RNA-FM (or clearly drop the FM-as-main-story) | 7,149 sequences are prefix-truncated; cosine is ~chance |
| Stronger ranking protocol (or disclose 100-neg / 5k-pair cap) | Ranking is where popularity/node2vec look better; Adamic-Adar H@1 ~0.99 under matched looks pathological (tiny pools / subsample) |
| One external check (RISE-only subset, or non-human NPInter, or a published method) | One-dataset resource papers get “too thin” |
| IJCAI `ijcai.sty`, page limit, related-work vs NPInter/RISE/RNA-FM | Format and positioning |

**Do not need for this paper:** disease layer; NONCODE as an extra edge source; chasing GNN SOTA (current numbers argue against that); cross-tier transfer as scoped (only 20 overlapping nodes).

**Suggested order:** rewrite paper around resource + confound claim → finish seeds 3–4, aggregate 5-seed table → schema figure + evidence/coverage tables from `resource_report.md` → optional truncation ablation or demote RNA-FM to “features we ship” → related work, limitations, IJCAI checklist.

**Bottom line (as stated then):** publishability is now **writing + a tight diagnostic table**, not more graph construction. The KG is the product; the experiments exist to show it is documented, biased, and hard under fair negatives — not that link prediction is solved.

### 11:41 — Follow-up: so what are the things pending in experimentation?

Inventory from disk at that moment (seed 4 still running):

**On disk**

| Run | Status | Matched AUROC (GNN) |
|---|---|---|
| random seeds 0, 1, 2 | done, in `random_split_3seeds` | 0.5498 / 0.5386 / 0.5669 |
| random seed 3 | done, **not** yet in the 3-seed table | **0.5010** (chance; early-stop epoch 12) |
| random seed 4 | **running** | — |
| `cold_rna` | seed 0 only | 0.5576 |
| ablations (`noRNAFM`, `noGraph`, `structureOnly`, `noRelText`, `singleRelation`) | seed 0 only | 0.5160 / 0.5471 / 0.5206 / 0.5524 / 0.5473 |
| shortcut check | done | matched degree-sum **0.5102**; type-indicator **0.5002**; uniform degree-sum **0.9685** |

The published 3-seed GNN number **0.5518 ± 0.0117** would drop once seed 3 was included. node2vec stayed **~0.67–0.68** on every seed, including the one where the GNN collapsed.

**Must finish (minimum table that survives review):**

1. Wait for seed 4, then re-aggregate seeds **0–4**. That is the 5-seed mean±std. Do **not** ship the 3-seed table after seed 3 exists; seed 3 is a real negative result, not an outlier to drop.
2. **`cold_rna` seeds 1 and 2** (3 seeds total). Seed 0 alone cannot support a cold-start claim. On seed 0 the GNN was 0.56 matched and node2vec was **chance**, which is the **opposite** of the random-split ranking — that needs to replicate.
3. Repeat the three ablations the paper would discuss, on ≥2 more seeds — `noRNAFM`, `noGraph`, `structureOnly`. Single-seed “noGraph ≈ full” is not a result. If not rerun, the paper must label them **single-seed** and not interpret them.

**Should do (reviewers will ask; not blocking a first draft):**

4. Truncation check, or demote RNA-FM. 7,149 sequences are prefix-truncated at 1,022 nt; cosine is already ~chance. Either a prefix-vs-random / short-vs-long split, or stop treating RNA-FM as a headline feature. Chunked pooling is **not** implemented.
5. Ranking protocol. Current Hits/MRR use 100 negatives and a 5k-pair cap. Adamic-Adar is worse: 20k-edge subsample, degree cap 200, 500 pairs, and H@1 ≈ 0.99 under matched negatives. Either fix the candidate pool or disclose it and do not rank methods by Hits@1.
6. One external check — RISE-only / `experimental_direct` subset, non-human NPInter, or a published method on this graph.

**Do not run:** disease layer, NONCODE as an extra edge source, more GNN variants, cross-tier transfer (20 overlapping nodes).

**Order:** seed 4 → 5-seed aggregate (include seed 3) → `cold_rna` ×2 → ablation repeats ×2. Writing can start in parallel; the paper is still the blocker, not the KG.

### 12:21 — Seed 4 finished; 5-seed table aggregated

**Seed 4** (`rna_rna_random_seed4`) succeeded in ~40 min.

- GNN early-stopped at epoch **116/150** (best val AUROC **0.5641 @ epoch 101**).
- **Test matched:** GNN AUROC **0.554**, AUPRC 0.549, F1 0.667, MRR 0.127, H@1 0.052, H@10 0.260 — in line with seeds 0–2, **not** the seed-3 collapse.
- **node2vec matched:** AUROC **0.675**.
- **Uniform GNN:** AUROC **0.988**.
- Saved at `results/runs/rna_rna_random_seed4/`.

**Per-seed GNN matched AUROC (random split, `degree_and_type_matched`):**

| seed | GNN | node2vec | GNN uniform |
|---|---|---|---|
| 0 | 0.5498 | 0.6831 | 0.9875 |
| 1 | 0.5386 | 0.6736 | 0.9880 |
| 2 | 0.5669 | 0.6683 | 0.9884 |
| 3 | **0.5010** | 0.6770 | 0.9609 |
| 4 | 0.554 | 0.675 | 0.988 |

Immediate follow-up: `scripts/aggregate_seeds.py` over `rna_rna_random_seed{0,1,2,3,4}` → `results/tables/random_split_5seeds.{json,md}`; Tables 1–2 of `results/tables/final_summary_tables.md` rewritten from 3-seed to **5-seed**.

**5-seed mean ± std (test AUROC):**

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| adamic_adar | 0.4976 ± 0.0002 | 0.5004 ± 0.0002 | 0.4856 ± 0.0007 | 0.5001 ± 0.0002 |
| cosine | 0.4424 ± 0.0038 | 0.5012 ± 0.0018 | 0.4694 ± 0.0023 | 0.4984 ± 0.0024 |
| deepwalk | 0.8260 ± 0.0068 | 0.7845 ± 0.0027 | 0.6533 ± 0.0045 | 0.6494 ± 0.0040 |
| kge_complex | 0.9900 ± 0.0025 | 0.8728 ± 0.0036 | 0.6604 ± 0.0105 | 0.6285 ± 0.0117 |
| kge_distmult | 0.9864 ± 0.0028 | 0.8618 ± 0.0057 | 0.6098 ± 0.0095 | 0.5722 ± 0.0116 |
| kge_rotate | 0.9322 ± 0.0015 | 0.8204 ± 0.0020 | 0.5562 ± 0.0014 | 0.5337 ± 0.0014 |
| matrix_factorization | 0.5253 ± 0.0055 | 0.5210 ± 0.0053 | 0.5094 ± 0.0033 | 0.5083 ± 0.0038 |
| node2vec | 0.7976 ± 0.0149 | 0.7821 ± 0.0084 | 0.6777 ± 0.0030 | **0.6755 ± 0.0048** |
| popularity | 0.9677 ± 0.0010 | 0.7284 ± 0.0017 | 0.5081 ± 0.0005 | 0.5103 ± 0.0004 |
| rgcn_distmult | **0.9825 ± 0.0108** | 0.7581 ± 0.0431 | 0.5805 ± 0.0227 | **0.5421 ± 0.0225** |

**5-seed GNN ranking (rgcn_distmult):**

| scheme | MRR | Hits@1 | Hits@3 | Hits@10 | n_ranked |
|---|---|---|---|---|---|
| uniform | 0.1639 ± 0.0265 | 0.0747 ± 0.0160 | 0.1650 ± 0.0289 | 0.3172 ± 0.0517 | 5000 |
| type_matched | 0.0958 ± 0.0138 | 0.0250 ± 0.0052 | 0.0748 ± 0.0149 | 0.2218 ± 0.0399 | 5000 |
| degree_matched | 0.1223 ± 0.0155 | 0.0492 ± 0.0103 | 0.1049 ± 0.0188 | 0.2469 ± 0.0288 | 5000 |
| degree_and_type_matched | 0.1229 ± 0.0100 | 0.0491 ± 0.0060 | 0.1063 ± 0.0120 | 0.2468 ± 0.0213 | 5000 |

**Model selection across 5 seeds (GNN):** best_epoch **75.2 ± 38.9**, best_val_auroc **0.555 ± 0.021**, stopped_epoch **90.2 ± 38.9**. High epoch variance is the seed-3 early collapse (epoch 12) vs seed 4 stopping at 116.

Cite **0.542 ± 0.023 matched GNN** and **0.676 ± 0.005 node2vec** as the random-split primary numbers — not the old 3-seed 0.552 ± 0.012.

**Still pending in experimentation after this aggregation:** `cold_rna` seeds 1–2; ablation repeats (`noRNAFM`, `noGraph`, `structureOnly`) if those are to be more than single-seed; optional truncation / ranking / external check. Writing `paper/main.tex` remains the main product.

### 12:23 — User: add this in the MD file

This continuation (publishability checklist, experimentation inventory, seed 3/4 results, 5-seed table) appended here.

### 12:26 — Is the complete KG built? Did we miss a dataset? How does the KG look exactly?

**Ask:** Check whether a dataset was left out, and describe the built graph exactly.

**Answer:** The KG is **complete for the stated paper**: one human ncRNA–ncRNA graph from NPInter. Nothing required for that scope was forgotten. Other databases were **not merged by design**.

**Exact shape (measured on disk):** one **undirected** graph. Nodes = RNA molecules. Edges = ncRNA–ncRNA interactions. No proteins, no DNA, no mRNA, no diseases.

| | Count |
|---|---|
| RNA nodes | 15,427 |
| RNA–RNA edges | 127,248 |
| Components | 658 |
| Giant component | 13,814 nodes (89.5%) |
| Degree | mean 16.5, median 3, max 1,995 (miRNA hub) |
| Organism | Homo sapiens only |
| Interaction source | NPInter v5 only |

On disk: `data/processed/rna_interactions/{nodes.tsv, edges.tsv, graph.graphml}`; features in `data/embeddings/rna_interactions/integrated/` (640-d RNA-FM, 768-d BiomedBERT relation vectors, `has_sequence` mask). Relation schema `mechanism_x_tier.v1`: 10 types in the bundle, 8 observed; **93%** of edges are `mirna_target__clip_anchored_prediction`.

**Node is:** id, display name, RNA type, optional Rfam, degree.  
**Edge is:** two ids, raw NPInter class/level/methods/tissue/pubmed/`data_source`, `n_sources`, `evidence_tier`, composed `relation_id`.

Example (literature-curated): `circRNF13` — `MI0000095` (hsa-mir-93-3p), RIP, pubmed 29704631, `binding__literature_curated`.  
Typical edge: miRNA → lncRNA, TargetScan or miRanda ∩ AGO-CLIP, no pubmed, `mirna_target__clip_anchored_prediction`.

**Nodes by type:** lncRNA 12,013; miRNA 1,382; circRNA 861; ncRNA 853; snRNA 220; snoRNA 98. Config also lists piRNA, tRNA, rRNA — **zero nodes** (NPInter v5 has no per-type files for those).

**Edges by type pair:** lncRNA–miRNA **123,389 (97%)**; circRNA–miRNA 1,164; lncRNA–ncRNA 964; lncRNA–lncRNA 707; snRNA–snRNA 471; everything else <200.

**Evidence / source:** CLIP-anchored prediction 118,121; literature 6,492; experimental direct 2,635; PubMed on 11,105 edges (**8.7%**). Data sources: TargetScan+Ago CLIP 82,736; miRanda+Ago CLIP 35,441; Literature Mining 7,115; RISE 2,633; both predictors 1.

**Features:** 11,782 real RNA-FM (76.4%); 3,645 no sequence; 7,149 truncated at 1,022 nt. Sequence sources: NONCODE 6,288; Ensembl 3,600; miRBase 1,228; circBase 480; RNAcentral 186. Rfam on **257** nodes.

**Used as intended:** NPInter v5 five tables (lncRNA/miRNA/circRNA/snoRNA/snRNA); Rfam labels; miRBase/NONCODE/circBase/Ensembl/RNAcentral sequences; RNA-FM + BiomedBERT.

**On NPInter’s download page, not ingested — on purpose:** `interaction_NPInterv5.txt.gz` (ALL, `include_all: false`); `.expr` / `.comp` slices; RNA–DNA and GWAS DNA files; binding-site files; NPInter v3/v4.

**Configured but off, not on disk:** HMDD, LncRNADisease, Disease Ontology.

**Never part of this KG:** standalone RISE, RAID, RNAInter, starBase/ENCORI, miRTarBase, circAtlas as extra edge sources. RISE already appears *inside* NPInter. The five per-type tables still contain RNA–protein and RNA–mRNA rows; those are parsed then **dropped** because both endpoints must be in-scope ncRNAs.

**One-sentence description:** a human, undirected, **miRNA-hub-dominated lncRNA–miRNA target graph**, with a thin shell of literature/experimental RNA–RNA binding, shipped with provenance and (mostly truncated) sequence features.

Honest limitation (datasheet, not unfinished download): single source, human only, 93% CLIP-anchored prediction, no piRNA/tRNA/rRNA, no independent interaction DB.

### 12:28 — What databases did I miss for a non-coding RNA KG?

**Ask:** Explicit list of databases not ingested that belong in an ncRNA KG discussion.

**Answer:** Nothing required for *this* NPInter human RNA–RNA resource was missed. Reviewers will still name every other public ncRNA interaction resource that was not merged.

**Already in (do not add again as new edges):** NPInter v5; RISE-via-NPInter (~2,633); TargetScan/miRanda+AGO-CLIP (~93% of edges); Rfam; miRBase, NONCODE, circBase, Ensembl, RNAcentral. NPInter v5’s own paper compares against starBase, LncTarD, miRTarBase, RNAInter, and notes **RNAInter ingested NPInter v4** — large overlap, not empty holes.

**Missed RNA–RNA interaction sources (the real list):**

Broad interactomes (highest reviewer expectation):

| Database | What it is | vs this KG |
|---|---|---|
| **RNAInter v4** (successor of **RAID**) | RNA–RNA / protein / DNA / compound, many species, confidence scores | Largest competing all-RNA resource. Merge = extra edges + scores, not a second independent graph. |
| **ENCORI / starBase** | CLIP-seq miRNA–ncRNA, RBP–RNA, predicted RNA–RNA, ceRNA | Different CLIP→pair pipeline; would add many miRNA–lncRNA/circRNA edges and computational duplicates. |
| **RISE (standalone)** | PARIS, SPLASH, LIGR-seq, MARIO, CLASH, RAP-RNA | Gold-standard direct duplex set. NPInter has RISE-tagged rows; not RISE’s full transcript-resolved interactome or mouse/yeast. Best **external check**. |

Type-specific targeting:

| Database | What you’d get | Fit |
|---|---|---|
| **miRTarBase** | experimentally supported miRNA targets | Mostly miRNA–**mRNA**; we drop mRNA. |
| **TarBase / DIANA-LncBase** | miRNA–lncRNA (+ mRNA), CLIP/degradome | Closest competitor to the 97% lncRNA–miRNA mass. |
| **miRDB, TargetScan, miRanda (raw)** | predicted sites | Raw predictions would explode the graph; NPInter already CLIP-filters those predictors. |
| **LncRNA2Target, LncTarD, LncACTdb** | lncRNA → gene/disease | Often lncRNA–mRNA or disease. |
| **CircInteractome, circAtlas, CSCD** | circRNA–miRNA / RBP | Would grow circRNA (we have only 1,164 circ–miRNA edges), mostly predictions. |

Class-specific catalogs (graph has 0 piRNA / tRNA / rRNA nodes): **piRBase / piRNAdb / piRTarBase**; **snoDB**; **GtRNAdb**, SILVA/RNAcentral rRNA.

**If the KG were “all ncRNA biology,” not RNA–RNA:** RNA–protein (POSTAR, starBase RBP, NPInter RBP, RNAct); RNA–DNA (NPInter DNA, LnChrom, RADAR, ChIPBase); RNA–disease (HMDD, LncRNADisease, MNDR, LncTarD, OncomiRDB); expression (GTEx, TANRIC, MiTranscriptome); modifications (RMBase, m6A-Atlas). These change the **claim**.

**Three scientifically real gaps for related work / optional extra work:**

1. No second interaction database — RNAInter or ENCORI is the standard merge; value is discordance and extra experimental pairs, not node count.
2. No independent duplex set — standalone RISE (or NPInter `experimental_direct` / `.expr` held out) as an external check.
3. Almost no non-miRNA RNA–RNA biology — RISE/ENCORI RNA–RNA, snoDB, piRBase. This graph is a **miRNA–lncRNA target network**, not a general ncRNA interactome.

Do **not** add HMDD, RNA–protein, or raw TargetScan for this paper.

### 12:37 — User: add this in the MD file as well

This KG-completeness audit and missed-database inventory appended here.

---

## 6. Snapshot of numbers at the end of the chat (20 Sep 2026, ~12:37 PM)

### Knowledge graph

| | |
|---|---|
| Nodes | 15,427 |
| Edges | 127,248 |
| Components | 658 (largest 13,814, 89.5%) |
| Node types | lncRNA 12,013; miRNA 1,382; circRNA 861; ncRNA 853; snRNA 220; snoRNA 98 |
| Evidence | CLIP-anchored pred. 118,121; literature 6,492; experimental 2,635 |
| n_sources=1 | 126,655 |
| Rfam-annotated nodes | 257 |
| Organism | Homo sapiens |
| Interaction source | NPInter only |

### Node features

| | |
|---|---|
| RNA-FM dim | 640 |
| Genuine encoded | 11,782 (76.4%) |
| No sequence (zeros + learned type embedding) | 3,645 (23.6%) |
| Truncated at 1,022 nt | 7,149 |
| by_source | noncode 6,288; ensembl 3,600; mirbase 1,228; circbase 480; rnacentral 186; fallback 3,645 |

### Link-prediction protocol (current)

- Target: `rna_rna`
- Split: random edges 0.85 / 0.05 / 0.10 (5 seeds done); `cold_rna` once (seed 0 only)
- Primary negatives: `degree_and_type_matched`
- Model: 2-layer R-GCN, DistMult, hidden 256, early stopping on matched val AUROC
- **Primary random-split result (5 seeds):** GNN matched AUROC **0.5421 ± 0.0225**; node2vec **0.6755 ± 0.0048**; GNN uniform **0.9825 ± 0.0108** (degree artifact)
- Seed 3 GNN matched **0.501** (chance); do not drop it from the mean
- **Do not cite uniform ~0.99 as the scientific result**

### Paper files still stale

- `paper/main.tex` — RNA–disease / RNAKGNet abstract
- `research_paper.md` — historical RNA–disease charter
- Need `ijcai.sty` at submission

### Runs on disk

`rna_rna_kg`, `rna_rna_matched_eval`, `rna_rna_random_seed{0,1,2,3,4}` (all finished), `rna_rna_cold_rna_seed0`, ablations `noGraph`, `noRNAFM`, `noRelText`, `singleRelation`, `structureOnly`.

Tables: `results/tables/final_summary_tables.md` (Tables 1–2 now 5-seed), `random_split_5seeds.{json,md}`, `random_split_3seeds.{json,md}` (superseded for the main claim).  
Resource: `results/runs/rna_rna_kg/resource_report.md`.

---

## 7. Explicit corrections (things said in chat that were later shown false)

1. **“miRBase raised miRNA real embeddings from 4 to ~1,230”** after the first post-miRBase extract — **false** until the cache key included the sequence. 1,226 miRNAs were still **hash** vectors. After cache fix: **1,232 genuine**.
2. **“46% real RNA-FM”** after that extract — **sequences resolved**, not encoded. Genuine was **36.7%** until re-encode.
3. **“NONCODE unused / we didn’t use NONCODE”** — unused **until** gene–transcript join; then **6,288** nodes.
4. **AUROC 0.975 as model quality** — **degree/type protocol artifact**.
5. **Cosine 0.45 = RNA-FM useless** — **not licensed** under uniform negatives (type inversion). Under matched negatives cosine ~0.50; still weak, but that’s a different statement.
6. **“Chunked pooling is implemented as an opt-in ablation”** in an early resource-report draft — **false**; encoder truncates. Text corrected.
7. **`n_sources` as independent evidence strength** — was dump double-counting; now a deduped tuple count, still **not** a quality score.
8. **3-seed GNN matched 0.5518 ± 0.0117 as the final random-split number** — superseded. After seeds 3–4: **0.5421 ± 0.0225** over 5 seeds. Seed 3 is chance (0.501) and must stay in the mean.

---

## 8. Simple through-line of the scientific story (as agreed by the end)

NPInter gives a **large human ncRNA–ncRNA interaction graph**. Most links are **miRNA–lncRNA** with **CLIP-anchored TargetScan/miRanda** evidence, not duplex capture. Sequences were filled from miRBase, NONCODE, Ensembl, circBase, RNAcentral; ~24% of nodes still have no sequence and must stay as **nodes** with a **shared type embedding**, not ID-hash fakes. Naive link prediction looks “solved” (AUROC ~0.99) because of **degree and RNA type**. Under matched negatives the task is **near-unsolved**: 5-seed GNN **0.542 ± 0.023**, and one seed at **chance (0.501)**; **node2vec 0.676 ± 0.005** is stronger and stable. Construction is complete for that scope: no required dataset was forgotten. Related work should name **RNAInter, ENCORI/starBase, and standalone RISE** as unmerged interaction sources (plus LncBase / CircInteractome / piRBase / snoDB); ingesting them is optional extra work, not a construction bug. That is the honest IJCAI **resource + evaluation** paper, not a GNN leaderboard paper. Experimentation still missing for the minimum table: **`cold_rna` ×2 more seeds** and **ablation repeats** (or label them single-seed). Writing the actual `paper/main.tex` is the main remaining product.
)



---

# Appendix 5: docs/completed_experiments/reliable_discovery/report.md

Original file: `docs/completed_experiments/reliable_discovery/report.md`.

# Reliable discovery pilots: completed

150 full fits and checkpoint replays; 15 identity/verification simulation runs.

Real RNA features and publication-separated evidence. Synthetic identity, capture, and verification truth; benchmark unlabeled pairs are not verified noninteractions.

## identity_specificity: UNSUPPORTED

{
  "classification": "UNSUPPORTED",
  "pilot_gate_passed": false,
  "contrast": {
    "mean": -0.00014245014245014241,
    "sd": 0.0005517070293742758,
    "lower": -0.00042735042735042724,
    "upper": 0.0,
    "positive_runs": 0,
    "runs": 15,
    "positive_fraction": 0.0,
    "interval_scope": "descriptive resampling of overlapping partition/initialization runs",
    "max_test_risk": 0.5
  },
  "scope": "synthetic identities with calibrated generated priors; natural identity truth absent"
}

## provenance_pu_gain: UNSUPPORTED

{
  "classification": "UNSUPPORTED",
  "pilot_gate_passed": false,
  "contrasts": {
    "deduplicated_bce": {
      "mean": 0.0020330476999457967,
      "sd": 0.047634472145891234,
      "lower": -0.01618874628146397,
      "upper": 0.028585876958859998,
      "positive_runs": 4,
      "runs": 15,
      "positive_fraction": 0.26666666666666666,
      "interval_scope": "descriptive resampling of overlapping partition/initialization runs",
      "partition_source_bootstraps": {
        "20261130": {
          "lower": -0.028040558671816887,
          "upper": 0.004234035488652398,
          "groups": 228,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261201": {
          "lower": -0.027792182825065036,
          "upper": 0.031149429589315117,
          "groups": 195,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261202": {
          "lower": -0.015560395321801526,
          "upper": 0.03493999315275481,
          "groups": 204,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        }
      }
    },
    "nnpu": {
      "mean": -0.006095403352330897,
      "sd": 0.007498067610832574,
      "lower": -0.009801526218338371,
      "upper": -0.0028445150188471727,
      "positive_runs": 3,
      "runs": 15,
      "positive_fraction": 0.2,
      "interval_scope": "descriptive resampling of overlapping partition/initialization runs",
      "partition_source_bootstraps": {
        "20261130": {
          "lower": -0.014687161617433272,
          "upper": 0.011302423841305644,
          "groups": 228,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261201": {
          "lower": -0.030359505853756186,
          "upper": 0.02746995872513764,
          "groups": 195,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261202": {
          "lower": -0.012807598255198133,
          "upper": 0.017597174520651848,
          "groups": 204,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        }
      }
    }
  },
  "scope": "simulated conditionally independent capture channels; supplied class prior"
}

## joint_verification_efficiency: SUPPORTED WITH CAVEAT

{
  "classification": "SUPPORTED WITH CAVEAT",
  "pilot_gate_passed": true,
  "contrast": {
    "mean": 0.010324846233724741,
    "sd": 0.004286335721232314,
    "lower": 0.008326867483647082,
    "upper": 0.012393058377562402,
    "positive_runs": 15,
    "runs": 15,
    "positive_fraction": 1.0,
    "interval_scope": "descriptive resampling of overlapping partition/initialization runs"
  },
  "strongest_fixed_baseline_by_mean": "score_first",
  "per_identity_cost_gain": {
    "0.5": 0.006391355184563907,
    "2.0": 0.01217610485395531,
    "5.0": 0.012407078662654981
  },
  "scope": "retrospective benchmark oracle with assumed action costs"
}

## natural_biological_discovery: UNVERIFIED

{
  "classification": "UNVERIFIED",
  "reason": "no new experiment or naturally adjudicated identity cohort"
}

## ijcai_ready: UNSUPPORTED

{
  "classification": "UNSUPPORTED",
  "reason": "pilots do not establish methodological novelty, external generalization or superiority to published competitors"
}

## Limitations

Shared RNA entities/families across source partitions; partitions overlap. No claim of independent fifteen-dataset replication.
Thresholds and Platt calibrator use validation only; empirical risk targets have no finite-sample biological guarantee.
Generated identity priors are calibrated by construction; natural mapping truth was not available.
Observation and class-prior assumptions are simulated and cannot identify biological truth from the source ledger alone.
Source-adjudicated natural identities, independent assay truth, published baselines and broader datasets remain required for a paper claim.



---

# Appendix 6: docs/completed_experiments/results_and_meeting_answers.md

Original file: `docs/completed_experiments/results_and_meeting_answers.md`.

# RNA/protein experiments: completed results

Prepared 29 October 2026 from the final verified artifacts on seeklab.

## Main findings

The graph can support one shared heterogeneous network: 26,173 nodes and 377,602 unique pairs, with 97.28% of nodes in the largest component. It still contains 312 components. A single checkpoint can predict RNA–RNA, RNA–protein, and protein–protein relations, but controlled bridge ablations do not show consistent predictive improvement.

Models below were selected by mean validation AUROC among training-structure-only configurations, then evaluated on untouched test candidates. Values are mean ± sample SD across seeds 0, 1, and 2. Different configurations use documented, model-specific project budgets.

- RRI / random: **SEAL**, test AUROC **0.8606 ± 0.0017**, AP 0.8824 ± 0.0016, MRR 0.5105 ± 0.0175.
- RRI / cold_node: **A*Net**, test AUROC **0.7890 ± 0.0241**, AP 0.7353 ± 0.0228, MRR 0.1432 ± 0.1174.
- PPI / random: **NCN**, test AUROC **0.9902 ± 0.0013**, AP 0.9905 ± 0.0014, MRR 0.8593 ± 0.0152.
- PPI / cold_node: **MLP+DiffPredictor**, test AUROC **0.8509 ± 0.0058**, AP 0.8348 ± 0.0060, MRR 0.2476 ± 0.0213.

SEAL improves random-edge RNA prediction over the core NCN result of 0.7726 ± 0.0076 AUROC. A*Net's cold-RNA result needs care: its per-seed MRR values are 0.1441, 0.0253, and 0.2601, despite stronger classification AUROC. Its inference also depends on native query-batch context. The original batch context reproduces saved predictions; evaluation under different query batching needs a dedicated stability study before broad biological claims.

For cold PPI, MLP+DiffPredictor wins validation selection. The plain ESM-feature MLP has slightly higher held-out test AUROC, 0.8565 ± 0.0089, versus 0.8509 ± 0.0058. We do not switch the selected winner using test results. Sequence MLP remains an inexpensive reference baseline.

GraphGPT's 2B architecture uses 20 supervised epochs, 2,000 pairs per epoch, batch size 1, and 1,000 native SMTP steps. It reaches 0.8079 ± 0.0290 AUROC on random PPI and 0.5022 ± 0.0050 on cold RNA. Full run times average 16.9–24.1 hours depending on protocol. It does not beat the leading specialized models under this project budget. Original large-scale OGB pretraining is not reproduced.

## Training and split design

Random-edge splits use 85% training, 5% validation, and 10% test positive pairs. Cold-node splits hold out 5% validation and 10% test node IDs. Training labels, training negatives, and auxiliary message-passing structure exclude validation/test cold nodes. Validation–test cross-cold edges are dropped and counted. Cold evaluation includes cold–warm and same-group cold–cold pairs. Reference sequence features remain available.

Each seed reuses immutable candidate files across methods. Classification matches one filtered nonedge per retained positive using endpoint subtype and tie-preserving training-degree bins (200 bins). Candidate shortages remove affected positive queries and remain recorded. Ranking uses up to 1,000 queries with 100 unique filtered matched negative tails each and 20 degree bins. Unknown nonedges are candidate negatives, not experimentally verified noninteractions.

Fixed validation AUROC selects checkpoints and validation labels choose F1 thresholds. Three-seed uncertainty uses sample SD, not standard error. The sweep is not an equal-compute hyperparameter search. Validation-as-input variants add validation positives only after checkpoint selection and appear with an asterisk in the numerical appendix; they are excluded from headline selection.

## Protein–protein data in detail

Human STRING v12 physical associations at combined score ≥700 yield 10,746 proteins and 86,519 undirected pairs. PPI has 344 components, a 9,830-node largest component (91.48%), median degree 6, mean degree 16.10, and maximum degree 434. Highest-degree proteins include RPS27A (434), UBA52 (347), H4C6 (287), UBC (279), and H3C13 (265). Physical association can represent shared complexes; it does not establish direct binary binding for every pair. The predictors do not use confidence weights.

ESM-2 t6/8M supplies genuine 320-dimensional protein features for all 10,746 proteins. Of these, 1,484 sequences are prefix-truncated to 1,022 residues. RNA-FM supplies 640-dimensional features for 9,835/15,427 RNAs (63.75%); 5,518 encoded RNA sequences are truncated at 1,022 bases. Missing RNA features remain explicit zero rows with type/coverage flags. The encoders occupy separate feature channels.

Random PPI has a strong local structural signal: around 92% of test positives have a common neighbor, compared with around 15% of matched negatives. That helps explain high random-edge reconstruction scores. Cold IDs do not test unseen homology families, complexes, evidence sources, or future discoveries.

## Can we make one big network?

Mapped NPInter RNA–protein associations add 163,835 bridges to the 127,248 RNA–RNA and 86,519 PPI pairs. Of 516,032 human RNA–protein source rows, 170,496 map to existing node identities and collapse to the unique bridge set. Ambiguous aliases are dropped. Restriction to the existing RNA and protein populations creates mapping selection bias.

The disconnected union has 1,002 components and 52.78% of nodes in its largest component. Bridges reduce it to 312 components and place 97.28% of nodes in the largest component. This supports graph integration.

The matched, paired three-seed comparison gives mixed prediction changes. Random RNA loses AUROC with GCN, GraphSAGE, and R-GCN. Cold RNA R-GCN improves by 0.0138 ± 0.0117. Random PPI HGT improves by only 0.0024 ± 0.0006. These observations do not establish universal gains or statistical significance.

Four shared encoders each use one checkpoint for all three relations. Shared GraphSAGE reaches RNA–RNA AUROC 0.6813 ± 0.0049, RNA–protein 0.7598 ± 0.0050, and PPI 0.9531 ± 0.0015. Auxiliary-edge visibility differs from the target-only experiment, so these values demonstrate feasibility rather than superiority.

## Coverage and verification

The two suites contain 1,752 completed full protocol runs: 456 core controlled comparisons, 12 shared-checkpoint runs, and 1,284 additional configuration/protocol runs. The shared runs produce three task records each, so the combined per-seed CSV contains 1,776 metric rows rather than 1,752.

The saved OGB snapshot has 117 named methods across 183 entries. All 114 applicable method names are covered: 100 by new audited results and 14 through prior audited project adaptations. Entry-specific aliases produce 107 expansion result configurations. Of 183 entries, 180 are covered and three are not applicable. The excluded names are StarGraph + TripleRE + Text (missing entity descriptions), GAV, and DRESS (missing physical 3D coordinates). These are project adaptations, not official OGB score reproductions.

Final expansion verification passed coverage, metric/artifact audit, 190 representative checkpoint replays, and repository tests. The earlier core audit passed 60 scorer/checkpoint replays, including shared models on all three relations. All 15 initially failed expansion replays passed after isolating author-code processes and reproducing the original inference batches, without modifying weights, saved predictions, or numeric tolerances. Replay checks declared representative seed-0 protocols rather than every pair from every checkpoint. This is an implementing-agent artifact audit, not independent external review.

## Limits and next steps

The historical template's 0.54/0.99 scores belong to an earlier protocol/feature bundle and are not directly comparable. This sweep did not include a new homology-family, temporal, leave-study-out, tissue-specific, or prospective validation. NPInter/STRING evidence and pretrained sequence overlap remain relevant limitations. Small paired gains need more seeds and stronger tuning controls.

Next priorities are A*Net query-batch and ranking stability, cold-family evaluation for PPI, evidence-aware holdouts, and testing a shared method that improves unseen-node retrieval under the same candidate and feature controls.

## Files and evidence trail

- The PowerPoint contains 26 main slides plus 15 appendix slides, following the source deck's Calibri typography, white background, thin rules, and footer layout.
- `all_aggregate_results.csv`: every core context/task and expansion configuration, with mean and sample SD for validation AUROC, test AUROC/AP/F1, uniform-negative AUROC, MRR, Hits@10, and elapsed time.
- `all_per_seed_results.csv`: all 1,776 task-level metric records, including the 1,284 expansion records and 492 core task records.
- Slide speaker notes cite source artifacts. The private source snapshot retains 4,662 downloaded artifacts plus a SHA-256 manifest.
- SSH root: `/home/tkadam/rna_remote/results/runs/meeting_linkpred_20261022` and `/home/tkadam/rna_remote/results/runs/leaderboard_variants_20261024`.



---

# Appendix 7: docs/completed_experiments/rna_encoder_comparison/report.md

Original file: `docs/completed_experiments/rna_encoder_comparison/report.md`.

# Frozen RNA encoder comparison

All 54 full fits, 54 smoke tests, and 54 CPU/GPU checkpoint replays completed.
Independent tie-aware AP recalculation, AUROC, seed aggregation and frozen artifact checks passed.

Same 9,835 RNAs, saved candidate pairs and graph partitions, pairing features, expanded labels, masked-neighborhood training, hidden width 64 and validation-only checkpoint selection.

## Held-out average precision

Values are mean ± sample SD across initialization seeds 11, 23 and 37.

### Partition 20261117

- prefix: RNA-FM **0.77733 ± 0.01010**; RNAErnie **0.74934 ± 0.02856**; RiNALMo **0.76539 ± 0.00396**.
- windows: RNA-FM **0.75158 ± 0.00605**; RNAErnie **0.74029 ± 0.01259**; RiNALMo **0.74835 ± 0.01389**.

### Partition 20261119

- prefix: RNA-FM **0.80643 ± 0.00584**; RNAErnie **0.78542 ± 0.00765**; RiNALMo **0.81007 ± 0.00556**.
- windows: RNA-FM **0.81745 ± 0.00494**; RNAErnie **0.79017 ± 0.02264**; RiNALMo **0.79994 ± 0.00150**.

### Partition 20261120

- prefix: RNA-FM **0.64026 ± 0.00977**; RNAErnie **0.63753 ± 0.00780**; RiNALMo **0.64089 ± 0.00979**.
- windows: RNA-FM **0.63926 ± 0.00183**; RNAErnie **0.63140 ± 0.00574**; RiNALMo **0.63807 ± 0.00709**.

## Paired comparisons against RNA-FM

Changes and descriptive 95% query-cluster bootstrap intervals are in AP percentage points. Each comparison uses the same treatment, partition and initialization seed.

- 20261117 / prefix / RNAErnie: -2.80 points [-3.78, -1.65]; 0/3 seeds positive. UNSUPPORTED.
- 20261117 / prefix / RiNALMo: -1.19 points [-2.11, -0.16]; 1/3 seeds positive. UNSUPPORTED.
- 20261117 / windows / RNAErnie: -1.13 points [-2.11, -0.20]; 1/3 seeds positive. UNSUPPORTED.
- 20261117 / windows / RiNALMo: -0.32 points [-1.25, +0.60]; 2/3 seeds positive. UNSUPPORTED.
- 20261119 / prefix / RNAErnie: -2.10 points [-3.03, -1.12]; 0/3 seeds positive. UNSUPPORTED.
- 20261119 / prefix / RiNALMo: +0.36 points [-0.72, +1.44]; 3/3 seeds positive. SUPPORTED WITH CAVEAT: inconclusive positive estimate.
- 20261119 / windows / RNAErnie: -2.73 points [-3.83, -1.75]; 0/3 seeds positive. UNSUPPORTED.
- 20261119 / windows / RiNALMo: -1.75 points [-2.69, -0.92]; 0/3 seeds positive. UNSUPPORTED.
- 20261120 / prefix / RNAErnie: -0.27 points [-1.19, +1.76]; 0/3 seeds positive. UNSUPPORTED.
- 20261120 / prefix / RiNALMo: +0.06 points [-0.93, +2.71]; 2/3 seeds positive. SUPPORTED WITH CAVEAT: inconclusive positive estimate.
- 20261120 / windows / RNAErnie: -0.79 points [-1.51, +0.47]; 0/3 seeds positive. UNSUPPORTED.
- 20261120 / windows / RiNALMo: -0.12 points [-2.39, +1.21]; 1/3 seeds positive. UNSUPPORTED.

## Full-sequence windows versus prefix

- 20261117 / RNA-FM: -2.58 points [-3.63, -1.35]; 0/3 seeds positive.
- 20261117 / RNAErnie: -0.90 points [-1.79, -0.15]; 1/3 seeds positive.
- 20261117 / RiNALMo: -1.70 points [-2.61, -0.74]; 0/3 seeds positive.
- 20261119 / RNA-FM: +1.10 points [+0.17, +2.13]; 3/3 seeds positive.
- 20261119 / RNAErnie: +0.47 points [-0.38, +1.37]; 2/3 seeds positive.
- 20261119 / RiNALMo: -1.01 points [-1.83, -0.16]; 0/3 seeds positive.
- 20261120 / RNA-FM: -0.10 points [-0.82, +1.68]; 1/3 seeds positive.
- 20261120 / RNAErnie: -0.61 points [-1.40, +0.30]; 1/3 seeds positive.
- 20261120 / RiNALMo: -0.28 points [-2.15, +0.49]; 1/3 seeds positive.

## Baseline reproduction and limitations

Largest absolute RNA-FM prefix AP change from the historical matched checkpoint result: 0.01458655.

- exploratory internal comparison on previously inspected corpus.
- sampled unlabeled candidates are not established biological negatives.
- prefix sequence clusters do not establish full-sequence homology separation.
- different pretrained model sizes, corpora and projection parameter counts.
- Input projection parameter counts differ because pretrained embedding dimensions differ; see per_seed.csv.
- No hyperparameters or encoders were filtered using test results. All frozen conditions are reported.
- Prefix is the primary encoder comparison; windows are a secondary pooling analysis. Positive windows results require the full-sequence homology caveat.

## Evidence

- `verified_results.json`: all metrics, paired effects and bootstrap intervals.
- `audit.json`: independent metric calculations and per-checkpoint receipts.
- `per_seed.csv`: all seed metrics and downstream parameter counts.
- `selection.json` and `plan.json`: frozen checkpoint selection, configuration and source/input hashes.
- `encoder_comparison.png` / `.pdf`: all partitions and treatments, with seed variation.



---

# Appendix 8: docs/disease_novelty_decision.md

Original file: `docs/disease_novelty_decision.md`.

# Selected research direction: publication-budgeted ncRNA disease prediction

Decision date: 2026-11-02. Status: researched candidate method; not implemented, trained, or established as globally novel. This is a project direction record, not a replacement for the submitted proposal.

## Decision and scope

Keep the sequence-covered ncRNA/protein KG as the main project resource and add a provenance-preserving disease-association layer. Predict missing RNA-disease associations using RNA sequence information and documented RNA/protein paths. Preserve RNA-RNA prediction as the completed foundational task and comparison material.

The existing experimental KG has 9,835 RNAs, 10,746 proteins, and 299,277 unique pairs. Keep the full original KG as the source archive. The experimental graph contains lncRNA, miRNA, snRNA, snoRNA, and unspecified ncRNA labels; retaining these categories does not imply equal disease-label coverage. Do not manufacture disease labels for underrepresented categories. Disease features come from ontology identifiers/definitions, not RNA sequence encoders.

The candidate method contribution is a learned path aggregator with a shared contribution budget for paths citing the same publication, coupled with query-specific removal of answer-reporting publications during training. The question is whether this combination improves prediction from other publications and reduces reliance on repeatedly reused evidence. It is not a claim that a graph path proves a biological mechanism, or that distinct PMIDs constitute statistically independent experiments.

## What the literature already covers

- RNA-KG v2.0 already integrates RNA-centered biomedical knowledge and experimental context: https://rna-kg.biodata.di.unimi.it/ . Adding disease nodes or context is not sufficient novelty.
- Supervised contrastive knowledge graph learning for ncRNA-disease association prediction (2025) already jointly models multiple ncRNA classes and diseases: https://doi.org/10.1016/j.eswa.2024.126257 . Publisher search abstract inspected; full publisher page returned 403.
- SSLGRDA (2026) already applies graph self-supervision to ncRNA-disease association prediction: https://doi.org/10.1038/s41598-026-36030-2 . Primary abstract inspected; subsequent PubMed open encountered a browser challenge.
- Multiple-metapath hierarchical attention for lncRNA-disease prediction (2024) establishes that learning from biological paths is not new: https://doi.org/10.1186/s12859-024-05672-2 . Primary abstract inspected.
- HyHG (2026) already models publication hyperedges and temporal biomedical hypothesis generation: https://doi.org/10.1007/s10115-026-02785-3 . Full primary article inspected. Representing papers or predicting future associations alone is not new.
- Biomedical KG leakage benchmarking (2026) already studies redundant relations, split design, and independent evaluation: https://doi.org/10.1093/bioinformatics/btag608 . Primary abstract inspected. A leakage audit is necessary, not automatically a novel method.
- ProVe already verifies KG statements against their documented textual provenance: https://doi.org/10.3233/SW-233467 . Provenance itself is not a new concept.

This bounded search did not identify the exact shared-publication path-budget plus answer-publication-exclusion training procedure described below. That is a candidate distinction, not evidence of absence from the literature. Source-dependent evidence aggregation and constrained optimization have established antecedents. A full comparison of their closest algorithms is required before claiming methodological priority. Do not describe the candidate as proven strong novelty or rename it if an equivalent method is found.

## Data feasibility and a concrete local gap

The repo already has optional HMDD/LncRNADisease integration, disabled in the primary configuration. `RnaDiseaseAssociation` includes a PMID, but `build_processed_dataset` writes only deduplicated pairs and drops publication provenance. NPInter's parser retains PubMed IDs, experimental methods, and tissue/cell fields; the benchmark edge table does not retain those fields. Recover evidence from source rows and deterministic identifier mappings rather than assigning citations retrospectively by RNA names.

RNADisease's official download description lists experimental and predicted tables separately, RNA type, organism, disease ontology IDs, and PMIDs: https://rnadisease.org/download . Use experimental-table records as source assertions, with their actual evidence strength retained. Predicted associations must not become ground-truth labels. HMDD/LncRNADisease may corroborate records; the same PMID imported through two databases remains one publication source. Official landing-page fetches timed out during this review, so bulk-download availability and mapped overlap are not yet verified.

Before model work: acquire and hash source tables, validate their schemas, map RNA identifiers to the frozen covered graph, ground disease synonyms, preserve all citation sets, and report mapped pairs/publications/types and source overlaps. Resolve accession/gene/transcript/precursor ambiguity explicitly. Preserve unknown provenance as unknown. Check whether enough label and path evidence survives publication exclusion before committing to a training matrix.

## Candidate mechanism

1. Build canonical assertion records: relation, endpoints, source records, PMIDs, and available assay/context metadata. Deduplicate database copies of the same assertion/publication. Publication IDs are grouping metadata, not learned identity features or text containing the answer.
2. For an RNA-disease query, gather simple typed paths such as RNA-RNA-disease and RNA-protein-RNA-disease, excluding the direct query association and its aliases. Each path carries explicit source witnesses for its constituent assertions. Primary source-controlled paths require recoverable provenance on every edge. Unprovenanced PPI remains in the displayed KG but is excluded from this strict path channel; its use requires a separately labeled sensitivity experiment.
3. A shared neural scorer uses verified sequence representations, relation types, and disease ontology features to assign nonnegative path scores. Compare against an identical scorer with ordinary path pooling.
4. Aggregate scores through a linear optimization: maximize sum(alpha_path * score_path), with 0 <= alpha_path <= 1 and sum(alpha_path for paths using publication p) <= 1 for each p. A publication used by many paths therefore has a shared contribution budget. Exact duplicate witness paths are canonicalized before aggregation. This is a proposed evidence aggregation rule, not a calibrated probability or proof of evidence independence.
5. During supervised training, remove all witness records from publications reporting the positive query before extracting its context. Assertions supported by another permitted publication may remain with that witness. Apply the SAME removal set to its matched unlabeled comparison queries, preventing label-dependent graph-density artifacts. Train the sequence/ontology baseline and path contribution jointly on the observed-pair ranking/classification task.
6. Export the contributing paths, their publication witnesses, and the score change when the dominant publication is removed. Label paths as supporting model evidence, not causal mechanisms.

## Decisive experiments and falsification

- Hypothesis: the combination improves held-out RNA-disease ranking over an equally tuned ordinary path model and both single-component ablations when publications reporting test answers are excluded from graph context.
- Use a two-by-two factorial: ordinary versus publication-budgeted pooling, crossed with ordinary versus answer-publication-exclusion training. Add sequence/ontology-only, standard relational GNN, and matched random-edge-removal controls. All methods receive identical allowed information at evaluation. Hold candidate extraction, feature coverage, path limits, optimizer/search budgets, and initialization seeds constant.
- Split publication groups before graph construction. Canonicalize aliases and remove any evaluation association already known through a training source. Strip held-out source witnesses across all relation types, not just target edges. Never compute similarities from the complete RNA-disease label matrix. Label this a publication-controlled evaluation, not full historical forecasting.
- Retain a random-edge evaluation as a secondary contrast. A true temporal experiment requires dated/versioned context for every permitted relation, ontology, and feature source; current STRING and pretrained features prevent an unqualified historical-discovery claim.
- Use five initialization seeds, validation-only selection, per-disease AP and filtered ranking, and paired uncertainty grouped by publication/association dependence. Unknown pairs are unlabeled; report candidate sampling and never equate AP with deployment precision. Predeclare exact splits, grids, candidate budgets, and primary contrasts after the data feasibility audit and before training.
- Report every RNA category's label coverage and performance where supported. An all-type architecture does not justify claiming improvement for categories with few or no labels.
- Stress tests: exact duplicate ingestion must leave scores unchanged; repeated source-sharing paths must respect the shared budget; shuffled provenance tests whether authentic source grouping matters; random removal matched to the exclusion size tests whether gains are ordinary regularization; no-path queries must reduce to the sequence/ontology baseline.
- Falsification: no positive held-out improvement against ordinary pooling and both component ablations means the claimed predictive benefit is unsupported. Gains only on random-edge splits, dependence on leaked citations, or failure of source-budget checks also reject the intended claim. A positive performance result does not itself establish scientific priority.

## Work order and artifacts

First complete the provenance/mapping feasibility audit and closest-algorithm review. Then freeze a new versioned experiment design and implement the minimal source-aware path model. Run individual GPU smoke-to-full jobs, followed by checkpoint replay, independent metric recomputation, and repository tests. Do not start another broad leaderboard sweep or foundation-model pretraining campaign as a prerequisite.

Every suite must follow results/runs/<run_name>/ conventions with summary.json, links_report.txt, source/config/split hashes, logs, checkpoints, raw predictions, ablations, and failures. Preserve old studies. The final user-facing product is the ncRNA/protein/disease KG explorer plus ranked RNA-disease candidates with traceable evidence and explicit limits. No disease model or new result has been created by this decision document.



---

# Appendix 9: docs/integrated_ncrna_implementation_20261102.md

Original file: `docs/integrated_ncrna_implementation_20261102.md`.

# Integrated ncRNA KG: implementation contract

Version 20261102_v1. Approved direction: preserve the ncRNA KG, audit sequence coverage, compare RNA-FM/RiNALMo/RNAErnie, integrate publication-linked disease evidence, and evaluate a publication-budgeted disease model. The submitted proposal and historical experiments are unchanged.

Primary hypothesis: shared-publication path budgets combined with answer-publication-exclusion training improve publication-controlled RNA-disease macro AP over equally tuned ordinary paths and both single-component controls. Failure to exceed the frozen validation-selected strongest baseline by 0.01 test AP, four of five positive seeds, a positive paired disease-bootstrap interval, and positive mean gains against both component ablations rejects the intended predictive claim. Positive performance does not establish global novelty or biological causation.

The authoritative configuration is `configs/integrated_ncrna_20261102.yaml`. All source, code, split, configuration and checkpoint hashes must be preserved. No primary test evaluation precedes frozen validation selection. Existing inspected tests are historical only. New disease supervision is split by components of publications sharing canonical assertions (80/10/10, seed 20261123), before training contexts are constructed. All held-out publication witnesses are removed across relations. Every target edge and alias is absent from its own prediction context. Training exclusions are shared with matched unlabeled queries.

The delivered graph retains documented nodes with missing-sequence flags. Primary model comparisons use the common sequence-covered cohort. Missing embeddings are never called genuine sequence embeddings. Existing raw records are immutable; unambiguous recoveries are separately recorded. The first primary study uses the frozen 9,835-RNA sequence cohort to avoid historical mapping changes; new sequence recoveries form a separately reported coverage sensitivity cohort.

Source gate: require >=500/100/100 train/validation/test associations and >=10 diseases represented in each partition. Also disclose usable path and PMID coverage. Lack of recoverable source support blocks the source-controlled model; do not silently relax evidence requirements or switch to random-edge evaluation. RNADisease experimental data are the first source; inaccessible HMDD/LncRNADisease remain recorded limitations, not invented data. Unprovenanced STRING PPI remains in the delivered KG but outside the strict model path channel.

Encoder development: three frozen encoders x prefix/full-window treatment x MLP/GraphSAGE x hidden64/128 x seeds11/23/37 =72 fits, selected only on mean GraphSAGE development validation AP. Window length1022, stride768, final window reaches sequence end; overlap-corrected pooling. Practical tie <=0.005 AP uses extraction speed then RNA-FM. Development RNA supervision uses only disease-training-source NPInter evidence, with representative sequence groups held out; this is not a guaranteed homology/family-disjoint evaluation.

Disease main study: features, relational GNN, ordinary paths, budgets only, exclusion only, combined, shuffled-publication control. Same allowed evidence, path candidates, training data and tuning grid. Hidden64/128 x three development seeds; freeze each condition's width before five-seed confirmation. Additional fixed no-protein and matched-random-exclusion diagnostics. Publication path optimization is a maximum-weight fractional packing with one unit capacity per publication and path weight in [0,1]. Exact witness-path duplicates are removed. No-path queries fall back to the feature scorer. Compare ontological features only; no association-derived similarities or answer-revealing text.

Primary endpoint is per-disease macro AP over the sequence-covered RNA candidate universe, filtering known context associations and treating other candidates as unlabeled. Report filtered MRR/Hits@10, five-seed distributions, RNA-type and direct-RNA-neighbor strata, and 2,000 paired disease-cluster bootstrap draws. These are descriptive internal uncertainty intervals, not independent external replication.

Execution: independent bounded smoke-to-full workers on available GPUs, resumable outputs, explicit device and effective configuration records; reserve20GB disk. No test-dependent retries of scientific choices. Verify source assertions, split isolation, path budgets, matched removal, model gradients, score batch invariance, checkpoint replay, independent metrics, and full repository pytest. Preserve failed trials. Only frozen audited models may export top20 per-disease hypotheses in a separate predicted layer.

Two weeks is a conditional scheduling target. Source access, feasibility, disk and pilot runtimes are explicit gates; the pipeline must show blocked/failed/partial rather than falsely complete. Final report/explorer/presentation follow verified metrics, not placeholders.



---

# Appendix 10: docs/leaderboard_variants_plan_20261024.md

Original file: `docs/leaderboard_variants_plan_20261024.md`.

# Full leaderboard variant expansion

Apply every distinct named variant from the frozen OGB link-prediction leaderboard to the existing RNA–RNA and human physical PPI project datasets where its required inputs and public algorithm are available. Track every row, including repeated method names with different dimensionalities, input policies and author settings. This is a project-dataset adaptation rather than reproduction of scores on seven official OGB datasets.

Hypothesis: a faithful specialized variant improves held-out matched-candidate AUROC/AP over the previously validation-selected target-only method. No improvement, or a gain smaller than its three-seed variation, fails to support the hypothesis. Report all outcomes rather than selecting favorable seeds. Treat variant, architecture, dimensionality, loss and input policy as explicit factors; do not attribute a combined change to one factor.

Keep existing graph sources, genuine RNA-FM/ESM-2 feature bundle, saved positive partitions and matched candidates, seeds 0/1/2, and primary AUROC/AP plus fixed-100-negative ranking. Retain the previous 20-method results only where the algorithm, settings and evaluation actually match. For dimensional variants, preserve their stated dimension and record parameter counts. For author methods, pin repositories and use author layers/algorithms, documenting project-specific input adapters. Optimization budgets are declared per variant; unequal original settings do not justify an equal-budget superiority claim. No test-driven tuning is allowed.

Validation-as-input variants select checkpoints with training-only structure and validation-only selection, then use the declared expanded structure for final test scoring. They are reported separately from training-only comparisons. Never insert test pairs or test-cold entities into training structure or negative training labels. Evaluate methods unable to encode unseen nodes as their actual cold behavior; do not create learned cold IDs using evaluation labels.

Inventory required node text, temporal edge attributes, spatial coordinates, public checkpoints, unavailable code and custom compiled dependencies. Missing scientific inputs or absent implementations are explicit unresolved entries, not completed tests and not excuses to substitute an easier namesake. Investigate actual source/dependency failures before declaring a barrier.

For EPS, the observed training graph remains fixed, and its filtering model generates explicit pseudo-edge proposals from two-hop training structure. Predicted proposals may coincide with held-out positive or negative queries; excluding them with hidden labels would leak evaluation information. Keep those guesses separate from observed interactions, exclude cold identities through training-only candidate generation, and report proposal counts and graph hashes. Do not interpret pseudo-edges as confirmed interactions or use them as extra positive training labels.

Download source only into ignored third_party paths, with isolated dependencies. Capture commits, selected source hashes, import diagnostics and author commands. Smoke-test actual adapted GPU/CPU/device behavior before each full batch. Run at most one worker per idle GPU and respect other server jobs. Preserve failed attempts and partial records; immutable results go under results/runs/<run_name>/ with summary.json, links_report.txt, resolved YAML, logs, predictions, histories and checkpoints. Hash every saved protocol and prediction artifact, recompute metrics and check checkpoint selection before final reporting. Duplicate leaderboard entries link to shared experimental evidence only if their implementation and effective configuration are identical.

Audit alternative explanations: source duplicates, graph construction overlap, preprocessing on evaluation nodes, edge-derived test features, validation leakage in input-policy variants, structural/degree shortcuts, missing-feature coverage, homology overlap, unequal optimization budgets and model scale. Three seeds provide descriptive uncertainty, not conclusive significance. Extend the final report with exact coverage (entries and named variants), per-seed outcomes and unresolved barriers; never state all variants completed unless all required experiments actually finished.


Remaining-variant queue extension (2026-10-24): keep the same 12 immutable RNA/PPI protocols per configured variant. Add real native neighborhood/partition/walk sampling with fixed matched pair endpoints included in sampled subgraphs, followed by full training-graph inference. GraphSAINT samples only the compact nonisolated training graph to avoid a native random-walk crash on cold/isolated nodes. Record project sampling sizes, widths, epochs and fixed-pair caps; this is not an original-budget comparison.

GraphSAGE with anchor distance uses the released SAGE ensemble and decoder and the equivalent mean BFS anchor-distance formula; anchors and maximum scaling use training identities/pairs only. Native finite distances are uncapped and unreachable distances equal ten. CFLP uses native JKNet, k-core treatment and nearest-counterfactual search with factual, counterfactual and discrepancy losses; project sequence features replace the original MVGRL neighbor features. Sparse counterfactual storage and searching only supervised training pairs preserve those outputs. No separate decoder fine-tuning stage is claimed.

CFG v1 and v2 are separate swing/bridge conditions, computed from query-deleted enclosing graphs without altering existing SIEG caches. TopoLink retains native persistence images, ViT and SGA. Native SGA ignores graph-batch boundaries, so evaluate one enclosing graph per native call; retain the batch dimension in native pair aggregation and assign an empty persistence diagram a zero image. These repairs prevent predictions from depending on unrelated evaluation queries.

GraphGPT uses native Eulerian tokens, stacked feature aggregation, transformer blocks, binary head and training-only SMTP. Declare 1000 SMTP optimization steps and 20 fine-tuning epochs capped at 2000 fixed pairs per epoch, with validation checkpoint selection. Separately queue the released architecture scales (12x768, 8x512 and 48x1600) and the depth-one, 30-neighbor sampling condition. RNA/PPI vocabulary/feature dimensions change parameter counts. Do not describe these project budgets as the original multi-billion-token pretraining or claim original OGB scores.

HyperFusion tests native incidence and H@H.T fusion with explicitly named existing project experts. The published E2N prediction files are absent: use project GIDN as a declared expert substitution, without asserting equivalence to E2N. The released recipe builds incidence from separately labeled validation/test positive and negative score groups. Use validation-positive/negative groups only, then freeze weights for every held-out query; test labels cannot affect weights. Preserve epsilon=0.1 and report zero-incidence/constant predictions as negative results rather than changing the threshold. Sigmoid transforms make the project logit experts comparable to probability score inputs. Test the DDI and collab expert sets separately. This tests transfer of the fusion algorithm, not the complete released expert ensemble.

Final verification waits for all training/auxiliary controllers to reach a recorded terminal state. It recomputes every completed full-run metric, verifies configs/source/protocol/checkpoint/prediction hashes and validation checkpoint selection, verifies SMTP history/provenance, replays representative RRI-random/PPI-cold seed-zero checkpoints on an idle GPU, and runs the full repository tests. Missing, failed or blocked applicable entries prevent an overall pass. Queue status never counts as experimental completion.

Training-only normalization check: CFLP computes training losses on the compact graph of supervised training identities, so native BatchNorm cannot fit cold-node or unrelated-type features. AGDN GraphSAINT walks start only from nonisolated training nodes; sampled graph IDs are mapped back explicitly. Regression tests perturb all excluded node features by large offsets and require exactly unchanged seeded training losses. The first waiting extension was superseded before any of its GPU batches started; completed HyperFusion artifacts were retained.



---

# Appendix 11: docs/meeting_experiment_plan_20261022.md

Original file: `docs/meeting_experiment_plan_20261022.md`.

# Meeting experiment plan — 22 October 2026

The requested deliverable is completed SSH experiments addressing training/split quality, protein–protein prediction, model comparisons, and whether a connected RNA/protein network improves prediction.

## Questions and falsifiable hypotheses

1. If RNA–protein bridge edges convey useful information, the same model trained on the joint graph will improve held-out RNA–RNA or protein–protein AUROC and average precision over its target-only counterpart. No consistent paired gain across three seeds rejects that hypothesis.
2. If the gain is caused by bridges, it will exceed the disconnected-union control using the same nodes and protein edges without bridges. A gain shared by that control cannot be attributed to cross-domain information.
3. If methods generalize to unseen nodes, performance will exceed the popularity control on a cold-node split with validation and test cold nodes separated, and cold nodes excluded from positive and negative training labels. Chance-level results reject this claim.

## Design and controls

Retain the existing human RNA–RNA graph as the primary target. Add a separate, explicitly versioned human STRING v12 physical PPI layer, with score threshold set in YAML, and NPInter RNA–protein bridges restricted to already-present RNA nodes. Keep experimental versus functional-association interpretations distinct. Canonicalize undirected pairs before splitting; hold all parallel target relations for a pair together. Resolve protein identifiers only through unambiguous source aliases; report failures and ambiguous aliases.

Use the exact same saved target split and evaluation candidates for every model and context in a seed. Random edges use 85/5/10 train/validation/test. Cold nodes are assigned to disjoint validation and test groups; edges between those two groups are dropped and counted. Remove evaluation-cold nodes from auxiliary training structure as well as positive and negative training labels. Fit feature scaling on training nodes only.

Primary classification uses negatives matching endpoint types and training-degree bins; retain uniform negatives as a shortcut diagnostic. Nonedges are unlabeled candidates rather than experimentally confirmed negatives. Never infer biological validation from classification metrics. Match the held-out role when constructing cold-node negatives. Save candidate shortfalls rather than falling back silently to easier negatives.

Use AUROC and average precision as primary metrics. Ranking uses a fixed saved set of 100 negatives per query, filtered against all known pairs, and average rank for ties: 1 + count(greater) + 0.5*count(equal). Report MRR and Hits@10 with actual candidate counts. These metrics are project experiments, not official OGB leaderboard reproductions. Select checkpoints using fixed validation candidates only; test is evaluated after selection.

Use three seeds (0, 1, 2), report each result and sample standard deviation, and compare contexts using paired seed differences. Three seeds provide an initial stability check, not strong confidence in small differences. Models receive the same maximum 150 epochs, early-stopping patience 15, minimum 20 epochs, hidden size 64, and one declared learning rate. This is a fixed-budget comparison without hyperparameter tuning, so rankings do not establish superiority under optimal tuning.

## Preconditions, scope, and provenance

The original feature-coverage JSON is absent on the confirmed server. Do not invent it or treat the existing 640-column matrix as verified RNA-FM output. Regenerate a separate feature bundle using a verified real RNA-FM forward pass and source FASTA sequences, recording its actual coverage and retaining zero rows for unavailable sequences. Check `rna_fm_used: true` before any new training.

Capture every distinct method in the linked OGB page, its dataset and official code URL. The 17-method initial matrix in YAML covers standard model families. The four message-passing models and five structural controls additionally receive joint and disconnected-union contexts, so any neural gain must also be compared with the joint graph's degree and common-neighbor shortcuts. Specialized leaderboard architectures require their actual implementations; do not label a simplified surrogate as a completed reproduction. Record implementation and resource barriers explicitly and preserve the remaining scope.

The matrix additionally includes NCN, BUDDY and ELPH using pinned author repositories (20 methods total). NCN masks each supervised minibatch's queried pairs from message-passing input and uses the author's encoder and predictor; it takes multiple minibatch optimizer steps per epoch. BUDDY and ELPH use the authors' two-hop MinHash/HLL sketches and learned layers; immutable sketches are cached for the fixed training graph. The adapter only renames conflicting absolute Python imports and symmetrizes undirected predictions. It does not replace these methods with similarly named heuristics. These three specialized predictors initially use target-only contexts; the joint ablation remains the four graph encoders and five structural controls.

Use a small published ESM-2 t6/8M model for protein sequence features from the matching STRING v12 FASTA, with 1,022-residue prefix truncation and mean pooling of layer 6. This makes cold-protein evaluation informative beyond a constant protein type vector. RNA and protein representations occupy separate input channels and are standardized separately. For PPI, fit protein scaling only on proteins in target training edges and RNA scaling on the available RNA reference graph; reverse the roles for RNA targets. These scalers and feature matrices remain fixed across graph contexts. Cold splits hold out node identifiers, not sequence-similarity families; do not claim homology-independent generalization. The pretrained sequence encoders were not trained here and may have seen evaluated sequences during their original unsupervised pretraining.

Use 200 tie-preserving degree-quantile bins for classification. Ranking uses 20 bins to obtain full pools of 100 candidates; report its wider degree ranges and any dropped queries explicitly. Training negatives are fixed and matched, unlike the historical resampled mixed-negative objective. HGT denotes the existing repository's HGT-style implementation, not an exact reproduction of the original architecture. All methods collapse the original evidence/mechanism subrelations to three pair types (RNA–RNA, RNA–protein, protein–protein); relation-aware models therefore use the same coarse task graph as other models. PPI models fit RNA scaling on the available RNA reference nodes (their held-out entities are proteins); this fixed feature matrix is shared by all contexts. Walk methods use a prespecified unsupervised budget of three epochs, five walks of length 20 per node, and dot-product scoring; isolated nodes receive zero vectors. These budgets do not constitute equal hyperparameter tuning across algorithms.

Run at most one bounded worker per currently idle GPU, checking availability before launch. Eight GPUs became idle during feature preparation and are available for the full matrix. Run tests and short smoke configurations before the full matrix. Preserve failures, exact resolved YAML, commands, environment, source and split hashes, checkpoint, prediction arrays, history, metrics, exit status, and per-script logs under `results/runs/<run_name>/`. Every finished run must contain `summary.json` and `links_report.txt`.

Add a unified-checkpoint feasibility experiment: hold out random links independently for all three relation types; message passing uses only the union of their training edges. Train GCN, GraphSAGE, R-GCN, and the repository's HGT-style encoder with relation-specific decoder gates and equal loss weights across tasks, using the same three seeds. Select one shared checkpoint by macro validation AUROC and evaluate all three relation types from that checkpoint. This tests multi-relation viability; it is not directly comparable to the controlled per-target experiment that treats other relations as fully observed context.

Sequence retrieval uses versioned RNAcentral, NONCODE gene/transcript coordinates, Ensembl release 115 ncRNA FASTA, and GENCODE v49 lncRNA FASTA after live Ensembl REST calls repeatedly timed out. Match only unambiguous reference genes, use their longest matching transcript, and do not resolve circular RNAs from linear reference transcripts. Freeze the effective YAML before scheduling workers. The NONCODE coordinate file was fetched from its documented public URL with expired-certificate validation disabled for that data file; record its exact content hash and this exception in source provenance.

## Checks and alternative explanations

Audit duplicate/reversed-pair overlap, held-out nodes in training negatives and auxiliary edges, train-only preprocessing and degree computation, fixed negatives across methods, correct tie handling, and checkpoint selection. Compare joint versus target-only versus disconnected union, and inspect relation-specific and coverage-specific results so that extra edges, hub degree, missing sequence, or luck cannot masquerade as biological transfer. Existing historical scores remain historical unless their full provenance can be verified. A graph can be connected without joint training improving either prediction target.



---

# Appendix 12: docs/ncRNA_KG_project_guide.md

Original file: `docs/ncRNA_KG_project_guide.md`.

# ncRNA knowledge graph project: demo and contribution guide

The latest [training refinement](rna_cold_training_results.md) improves original-cohort AP to **0.775**, versus **0.757** for the previous ensemble and **0.748** for each newly tuned control. It uses additional eligible warm-node evidence labels and training-query neighborhood masks. The **+1.83 AP percentage-point gain** is positive on all three initialization seeds, with a descriptive interval **[+0.49, +3.38] points**. The selected predictor needs one width64 network per seed, rather than the previous four-network ensemble. All **108 fits**, **54 final checkpoint replays**, and **381 tests** completed. See the [three-partition/ablation figure](completed_experiments/rna_cold_training/study_result.png).

Two additional partitions were fixed before this study's development and evaluated with frozen settings: pairing AP is **0.808** versus baseline **0.789**, and **0.640** versus baseline **0.622**. Mean gains against both controls are positive, but the harder partition has one negative seed and an interval crossing zero against shuffled pairing. Absolute performance varies substantially. These partitions reuse the corpus and source studies; they are internal robustness checks, not external confirmation. Preserve this scope when presenting the improvement.

The original method study has a **positive internal result**: adding mature-miRNA sequence-pairing evidence to RNA-FM/GraphSAGE improves held-out average precision from **0.728 to 0.752**, versus **0.710** for shuffled pairing. Gains are positive on all three initialization seeds; the descriptive query-group interval against the baseline is **+0.58 to +4.19 AP percentage points**. See the [completed sequence-pairing report](rna_pairing_results.md) and [presentation-ready figure](completed_experiments/rna_pairing/positive_result.png). This uses a new internal evidence-labeled cohort; its scores should not be compared directly with the older all-edge experiments.

A subsequent [ensemble refinement](rna_pairing_ensemble_results.md) reached mean AP **0.757** and reduced initialization SD from **0.0136 to 0.0070**. Its equally selected RNA-only and shuffled ensembles score **0.737** and **0.719**. The additional gain over the previous pairing model is **+0.53 AP percentage points**, with a descriptive interval **[-0.05, +1.07]** and two of three initialization groups improved, so it is an observed exploratory gain rather than a confirmed additional advance. It averages four existing configurations per seed and requires more inference work; it adds no new biological-method novelty. The original positive study remains the main contribution claim.

## Start the demo

Open [the offline KG explorer](ncRNA_kg_explorer.html) in a browser. It is self-contained and needs neither SSH nor a web server after download. The generated HTML embeds graph data and is intentionally Git-ignored; its template, builder and config are versionable source files.

The graph contains **9,835 ncRNA nodes, 10,746 protein nodes and 299,277 unique undirected pairs**: 82,160 RNA-RNA, 130,598 RNA-protein and 86,519 protein-protein. All retained nodes have verified sequence embeddings. The RNA-only subgraph remains the project's primary object; proteins provide optional context. The new predictor scores candidate RNA links; it does not insert predictions into this observed graph as confirmed interactions.

Search by name or stable ID, select a case study, filter relation types, adjust the displayed neighborhood, and click a neighboring node to inspect it. The visible neighborhood is capped for readability; counts refer to the full graph. The Research Results tab preserves the protein-context studies and both information regimes, including negative findings. Use the separate pairing and training-refinement reports above for the latest positive experiments.

## What to present as the project

**Project title:** Construction and controlled learning of an evidence-annotated ncRNA interaction knowledge graph.

Explain the biological motivation and graph construction first, demonstrate the RNA neighborhoods, then introduce the method question: *does accession-linked mature-miRNA pairing provide useful information beyond pooled sequence embeddings and RNA structure for unseen RNA nodes?* Show the pairing branch, equal-effort baseline search and shuffled-sequence control. Present the original positive pairing result, followed by the new training refinement: **0.775 AP versus 0.748 for equally trained controls**, and **+1.83 points over the prior ensemble**. Show the two added partitions and four-cell label/masking ablation, including the harder partition. Keep the earlier leaderboard sweep and unsuccessful protein-context methods as supporting comparisons.

The small contribution is the task-specific integration of full-sequence pairing evidence with RNA-FM/GraphSAGE and its controlled evaluation, using genuine mature-arm mappings and composition-preserving decoys. Seed matching and the model components have prior work. The positive gain concentrates in mapped-arm and literature-curated pairs; the experimental-direct subset does not outperform the shuffled control. The study uses one internal cluster-held-out split and does not establish external generalization or independently confirmed binding. All 60 development fits completed, 12 selected checkpoints replayed, and 370 repository tests passed. Your proposal remains unchanged.

The earlier [pair-specific protein-context correction](protein_residual_results.md), supported by a [comparison with prior work](protein_context_novelty_brief.md), remains an implemented negative study. It should not be presented as a successful protein-specific performance advance. Its frozen source/results are preserved alongside the new positive RNA-specific study.

## Three real RNA case studies

Counts and neighbor identifiers below come from [the exported case-study data](completed_experiments/protein_residual/case_studies.json). Literature provides biological context; it is not asserted to be the exact publication provenance of each exported edge.

### MALAT1: RNA interaction neighborhood and splicing context

Select **MALAT1**, identifier `NONHSAG008675`: **389 RNA-RNA** and **790 RNA-protein** neighbors. Its protein neighborhood includes SRSF1 (`9606.ENSP00000258962`), SRSF2 (`9606.ENSP00000376276`) and SRSF3 (`9606.ENSP00000362820`). Tripathi et al. experimentally studied MALAT1's interactions with SR proteins and its effects on alternative splicing. [Primary paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC4158944/)

In the demo, hide RNA-protein edges to inspect the 389 RNA associations, then restore them to show protein context. Select an RNA-RNA connection and read its actual evidence category. Some categories are CLIP-anchored predictions, so these are database associations rather than uniformly confirmed direct binding events. Degree alone does not measure biological importance.

### NEAT1: protein partners associated with paraspeckles

Select **NEAT1**, identifier `NONHSAG008670`: **312 RNA-RNA** and **1,517 RNA-protein** neighbors. Its observed protein neighbors include NONO (`9606.ENSP00000276079`), SFPQ (`9606.ENSP00000349748`) and PSPC1 (`9606.ENSP00000343966`). These proteins give a biologically interpretable neighborhood; experimental work established a role for NEAT1 in paraspeckle structure. [Primary paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696186/)

Click NONO to inspect its other RNA and protein associations. A path through NONO is a way to explore shared context, not proof that two RNAs directly interact. Gene/transcript mapping and prefix embeddings do not resolve every NEAT1 isoform-specific mechanism.

### HOTAIR: a smaller neighborhood with chromatin-related context

Select **HOTAIR**, identifier `NONHSAG011264`: **34 RNA-RNA** and **41 RNA-protein** neighbors. Its protein neighbors include EZH2 (`9606.ENSP00000320147`), SUZ12 (`9606.ENSP00000316578`), EED (`9606.ENSP00000338186`) and KDM1A (`9606.ENSP00000383042`). Tsai et al. investigated HOTAIR as a scaffold for histone-modification complexes. [Primary paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC2967777/)

This case is compact enough to inspect most of the neighborhood without a large visual sample. The KG stores source associations; it does not reproduce the paper's experiments or prove that all edges coexist in one tissue or cell state.

## Identifier and evidence hygiene

Names are not unique identifiers. The explorer preserves distinct accessions and original aliases, and uses same-organism unambiguous RNAcentral/miRBase registry matches to update **1,187 display names**. For example, stable accession `MI0000268` is labeled `hsa-mir-34a` by the saved registry although the legacy graph alias was `mmu-mir-34a`. Similarly, a precursor accession is displayed as a precursor name rather than silently retaining a mature-arm alias. This is a display/provenance correction; no nodes were merged, no edges were rewritten and no benchmark score was changed.

STRING preferred names are shown alongside stable protein IDs. RNA-RNA relation/evidence strings are joined from the integrated export for all 82,160 retained pairs. The source categories are preserved as annotations, not independently certified. RNA-protein and PPI edges have source-level descriptions; per-edge publication IDs are absent from the integrated export. Do not invent them. STRING physical associations can include shared complexes and are not all direct binary binding.

## Rebuild and test the explorer

On seeklab:

```bash
python scripts/build_kg_explorer.py --config configs/kg_explorer.yaml
```

The generated file is at `results/runs/protein_residual_20261102_v1/explorer/index.html`. Copy it locally as `docs/ncRNA_kg_explorer.html`. The editable template is [here](templates/ncRNA_kg_explorer.html); the [builder](../scripts/build_kg_explorer.py) and [configuration](../configs/kg_explorer.yaml) preserve source joins and naming rules.

The project passed 357 repository tests. Headless Edge checked stable-ID search, case navigation, relation filtering, both result regimes, desktop/mobile layout and absence of JavaScript errors; [browser QA receipt](completed_experiments/protein_residual/browser_qa.json). Source and result evidence are linked from [the completed method report](protein_residual_results.md). The proposal was left outside this work at your request.



---

# Appendix 13: docs/novelty_audit_research_directions_20261103.md

Original file: `docs/novelty_audit_research_directions_20261103.md`.

# Novelty audit: three research directions for the ncRNA KG

Audit date: November 3, 2026. Scope: a targeted literature and project-artifact review, not an exhaustive systematic review or a guarantee of priority. No new training or corrected-label evaluation was performed for this audit. These are proposed contributions, not established novel findings.

## Decision

Start with **Idea 1, an identity- and source-controlled discovery benchmark**. It is the most achievable course deliverable and supplies the evaluation needed for either methods extension. **Idea 2, prediction under unresolved molecular identity**, offers the most distinctive methods question but needs a real ambiguity dataset. **Idea 3, transferring association evidence to duplex prediction**, is the strongest biological question and carries the greatest data-curation burden. Do not attempt three full studies simultaneously.

The earlier suggestion that RNA-FM + a GNN + cold-start prediction would itself establish novelty was too broad. DeepLMI already covers that combination. RNA-KG v2.0 also demonstrates time-stratified prediction; adding a time split alone is insufficient.

## What already exists

- **RNA-KG (2024)** integrates coding/noncoding RNAs and biomolecular relationships from more than 60 databases. A unified ncRNA graph is established prior work. [Paper](https://www.nature.com/articles/s41597-024-03673-7).
- **RNA knowledge-graph analysis through homogeneous embedding methods (2025)** uses LINE/node2vec with classifiers for RNA-KG node and edge prediction. Generic KG link prediction is established. [Paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12150776/).
- **RNA-KG v2.0 (2026)** adds contextual properties, sequence attributes, multimodal prediction and a time-stratified example on its miRNA/disease-related view. Context, sequences, provenance and temporal testing individually are not new contributions. [Paper](https://doi.org/10.1093/nargab/lqaf194).
- **miRInter-Trans (2026)** uses RNA-FM sequence representations for miRNA–lncRNA, miRNA–miRNA and miRNA–snoRNA prediction. Its described input limit is 1,022 nt; its reported split procedure groups original interaction pairs. RNA-FM interaction prediction is already published. [Paper](https://doi.org/10.1093/bioadv/vbag073), [author-hosted PDF](https://air.unimi.it/retrieve/handle/2434/1231557/3293675/mirInterTrans_vbag073.pdf).
- **DeepLMI (2026)** combines RNA-FM/structure information for miRNAs, lncRNA representations and graph learning. It reports cold-start and independent testing; its repository includes lncRNA-, miRNA- and both-cold splits. It is a particularly close comparator for our miRNA–lncRNA subset. [Paper](https://doi.org/10.1093/bioinformatics/btag145), [code](https://github.com/Hhhzj-7/DeepLMI).
- **RIME (2026)** predicts RNA duplex interactions from sequence embeddings and contact windows, trains on psoralen-derived data, and tests other experimental datasets. Merely predicting sites, adding sequence windows or evaluating another assay would overlap substantially. [Paper](https://doi.org/10.1038/s41467-026-68356-w).
- **MBSTAR (2015)** already uses multiple-instance learning for miRNA target sites; **DeepLPI (2021)** uses it for lncRNA–protein isoforms. Neither multiple-instance learning nor isoform-aware modeling is new by itself. [MBSTAR](https://pmc.ncbi.nlm.nih.gov/articles/PMC4648438/), [DeepLPI](https://pmc.ncbi.nlm.nih.gov/articles/PMC7814738/).
- **AGO CLIP/CLASH multitask prediction (2016)** learns shared and context-specific sequence preferences. Assay/context multitask learning itself is established. [Primary paper](https://doi.org/10.1371/journal.pcbi.1005026).
- **RNA–RNA benchmarks (2017; 2025)** already compare interaction tools, including base-pair predictions against structural data. Our benchmark would need a different measured failure mode and useful reusable resource. [2017](https://doi.org/10.1093/bioinformatics/btw728), [2025](https://doi.org/10.1093/bioinformatics/btaf289).

These overlaps do not prove that any of those papers contains our exact proposed experiment. Conversely, not finding an exact match is not proof of novelty. No published scores were compared numerically with ours because cohorts, labels and splits differ.

## Current-project claim audit

- **SUPPORTED WITH CAVEAT — Internal pairing gain.** Saved means in `completed_experiments/rna_cold_training/audited_results.json` give genuine-minus-unary AP gains of 2.696, 1.891 and 1.846 percentage points. These are three overlapping internal partitions; the original test had been inspected. They are not external confirmation and await corrected-label evaluation.
- **SUPPORTED WITH CAVEAT — Known-source flags among candidates.** `completed_experiments/rna_novelty_audit/source_audit_summary.json` records 94 raw-source flags among 3,595 unique pilot pairs, two further identity-quarantined pairs, and 3,499 unmatched pairs. The 94/3,595 fraction is approximately 2.61%, but it is a flag rate in a selected candidate pool, not a dataset-wide error rate. Ambiguous alias matches require adjudication.
- **UNSUPPORTED — A verified new biological interaction.** None has been established. CTD-2651B20.6–miR-106a has prior source evidence; unmatched pairs remain hypotheses.
- **OVERSTATED — Novel architecture from RNA-FM + GraphSAGE + seed features.** Components and closely related combinations exist. A specific new capability and controlled comparison are required.
- **UNVERIFIED — Source corrections change model rankings.** No corrected-label rerun has measured this. Performance could increase, decrease or remain stable.
- **UNVERIFIED — Any of the three ideas is globally novel.** They are defensible candidate gaps from this search, with explicit nearest precedents and rejection criteria below.

Project evidence: [novelty audit](rna_novelty_audit_results.md), [pairing report](rna_pairing_results.md), [cold training](rna_cold_training_results.md), [encoder comparison](rna_encoder_comparison_results.md). This review checked those reports and the two structured summaries above; it did not re-run checkpoints or independently recompute every historical metric.

## Idea 1 — Does the model discover interactions, or recover database mapping failures?

**Working title:** *Identity and evidence provenance reshape evaluation of ncRNA interaction discovery.*

**Question and hypothesis.** If accession aliases, duplicated source evidence and sequence-related RNAs are controlled, apparent discovery counts and/or method rankings will change relative to literal-ID evaluation. Measure this rather than assume scores must fall.

**Proposed new contribution.** A reusable ncRNA discovery benchmark that quantifies separately: identifier-induced known-positive contamination; replication of the same paper across databases; sequence/miRNA-family exposure; and genuine recovery of later or independent evidence. The distinctive result would be how these interact and affect conclusions across methods/resources. Fixing our own parser alone is not a research paper.

**Nearest prior work and boundary.** RNA-KG already includes provenance and temporal prediction; DeepLMI includes cold tests; RNA interaction benchmarks exist. The proposed gap is an experimentally measured, joint identity/source contamination audit for ncRNA discovery. This search did not establish that the exact package has already been evaluated, but full methods/supplement checks remain necessary.

**Minimum experiment.** Freeze a miRNA–lncRNA cohort and raw evidence ledger. Compare literal-ID handling versus conservatively reconciled IDs on the same candidate pairs and frozen scores first. Adjudicate matches; distinguish source evidence from confirmed eligible positives. Then retrain three methods: our fixed sequence/graph baseline, its pairing variant, and a reproducible close published comparator. Extend the paper version to both DeepLMI and miRInter-Trans plus an eligible RNA-KG embedding baseline. Preserve author split reproductions as separate tasks.

Use separate interventions for identity correction, paper deduplication and sequence grouping. Follow with a joint strict protocol, rather than attributing the joint effect to one cause. A different database is not independent if it repeats the same publication or interaction.

**Evaluation.** Report adjudicated contamination fractions, AP against fixed observed/unlabeled labels, paired AP changes, ranking agreement, and recovery of withheld positives at K=20 and 100 over a declared candidate universe. Later-confirmation yield is not biological precision: an unconfirmed pair may still be real. Record earliest evidence dates across aliases, not database ingestion dates.

**Falsification / stop condition.** If independent resources show negligible contamination and model rankings/discovery yields remain stable within uncertainty, the proposed distortion hypothesis fails. Publishable scope would then depend on an unusually useful benchmark, not a claim of widespread inflation. Do not generalize our local 94 flags to other databases or papers.

**Course deliverable.** An evidence ledger, corrected benchmark, a before/after comparison figure and an explorer that shows why a candidate is already known, uncertain, or eligible for follow-up. A repaired end-to-end evaluation is useful even with a null result.

**Paper expansion.** Demonstrate the phenomenon across at least two independently processed resources and several representative models; release stable identifiers, split manifests, admissible redistributable evidence and reproducible evaluation.

**Effort estimate.** Approximately 1–2 weeks for a bounded course pilot; 4–8 weeks for a broader paper study, assuming accessible source metadata and comparator code. These are planning estimates, not measured runtime or guaranteed acceptance.

## Idea 2 — Predict interactions while admitting uncertainty about which RNA is represented

**Working title:** *Molecular-identity uncertainty in ncRNA knowledge-graph link prediction.*

**Question and hypothesis.** If a model propagates uncertainty over defensible precursor/mature-arm and gene/transcript mappings, it will reduce wrong molecular-specific claims at matched prediction coverage compared with choosing one mapping, without sacrificing useful retrieval on resolved pairs.

**Proposed new contribution.** Represent the ambiguity explicitly and output both an interaction score and its stability across plausible identities. Permit a gene- or precursor-level claim while abstaining from an unsupported arm/transcript claim. Our `MI0000113` example motivates the problem: a precursor accession cannot by itself specify the 3p mature arm.

**Nearest prior work and boundary.** MBSTAR already marginalizes unknown sites and DeepLPI handles protein isoforms; entity resolution is established. The proposed contribution is propagation and evaluation of *identifier-to-sequence uncertainty* through ncRNA KG prediction, with selective molecular-level claims. It is not simply an isoform model or a new name for multiple-instance learning.

**Minimum experiment.** Build an independently curated set of resolvable and genuinely ambiguous records using versioned registries, exact sequence checks and original evidence. Keep verified biological isoforms distinct from competing annotation hypotheses. Hide the correct mapping for a controlled stress test, but evaluate natural ambiguous records separately; synthetic corruption alone is insufficient for the paper claim.

Freeze one predictor and compare: canonical/first mapping; best-scoring mapping; mean across mappings; discard ambiguous records; ensemble-uncertainty abstention; and an identity-aware set-valued score with abstention. Only after this isolates mapping effects, test end-to-end training. Without justified mapping probabilities, report score ranges over candidates instead of calling an arbitrary weighted mean a calibrated probability.

**Evaluation.** Use wrong-identity claim rate versus retained coverage; arm/transcript retrieval where independent truth exists; AP on resolved pairs; and sensitivity to mapping choice. Evaluate scores against known labels separately from biological probability calibration. Match candidate-set size, RNA degree, sequence length and mapping availability; otherwise the model may merely identify easy records. A model must not achieve apparent safety by refusing every prediction.

**Split.** Keep all aliases, arms and transcript alternatives of an entity in one split; group related miRNA seeds and sequence-similar targets. Obtain mapping truth independently of predicted interaction scores. Never assign an identity because it produces the desired prediction.

**Falsification / stop condition.** If simple ambiguity filtering or ensemble uncertainty achieves the same risk/coverage tradeoff, or if naturally ambiguous records lack independent adjudication, the specialized-model claim is unsupported. A few striking case studies are insufficient.

**Course deliverable.** A small curated ambiguity benchmark and a KG panel showing the possible identities, their scores, and the specificity of the claim the evidence permits.

**Paper expansion.** A sufficiently broad natural ambiguity set, method improvements beyond strong filtering/aggregation baselines, and external validation of resolved identities. This is the most distinctive methods direction here, but its data feasibility is unverified.

**Effort estimate.** 2–3 weeks for a course prototype; 6–10 weeks for a serious methods study, conditional on obtaining adjudicated examples.

## Idea 3 — Can broad association evidence improve prediction of independently observed duplexes?

**Working title:** *Evidence-aware transfer from ncRNA associations to RNA duplex prediction.*

**Question and hypothesis.** If broad association records are treated as weaker auxiliary supervision rather than pooled with duplex evidence, a predictor will recover more independently measured RNA duplexes at a fixed retrieval budget than both a pooled-label model and a duplex-only model.

**Proposed new contribution.** Learn when the broader KG helps a narrower biological endpoint. Separate duplex-supporting evidence, co-complex/proximity evidence, curated association claims and predictions. Use missing evidence as unknown, not as a negative label for another relation. A pair can have several evidence types. The target is recovery of assay-supported duplexes, not proof that an unobserved pair binds directly or only indirectly.

**Nearest prior work and boundary.** RIME already performs duplex prediction and cross-assay testing; AGO CLIP/CLASH multitask models already exist. The proposed difference is controlled transfer from a heterogeneous ncRNA association KG into a held-out duplex endpoint, measuring whether graph evidence adds value beyond a sequence/site predictor. A metadata field or two output heads alone would not suffice.

**Minimum experiment.** First recover pair-level assay/publication provenance and count usable ncRNA-containing duplex records. Consider released RIME/psoralen datasets and original experiments, auditing overlap with training sources and pretrained model supervision. This search confirmed published datasets exist, not that enough qualifying ncRNA pairs survive our filters.

Compare duplex-only training, naive pooled training, simple evidence weighting, and masked multi-output training with an auxiliary association task. Hold architecture and training budget constant. Compare with a suitable site predictor such as RIME and a thermodynamic reference such as IntaRNA on inputs each supports. Adaptation or retraining must be explicit; a pretrained comparator whose supervision includes the test data cannot be treated as an independent test.

**Evaluation.** Hold out entire publications/experiments, with a separate unseen-RNA analysis. Evaluate retrieval of independent duplex positives, AP under an explicitly matched unlabeled protocol, and site overlap only when coordinates are available. Audit expression, abundance, assay, species and cell-context confounding. Assay identity and target-edge evidence cannot be supplied as features that reveal the answer. Unmeasured pairs remain unlabeled; non-detection is not a verified noninteraction.

**Ablations.** Remove association supervision; shuffle auxiliary labels within matched strata; remove graph information; preserve relation counts while perturbing topology. Protein context is optional and would require its own matched/shuffled control, since our previous protein-context experiments were negative.

**Falsification / stop condition.** If duplex-only or simple weighted training performs equally well, the KG transfer claim fails. If there are too few independent experiments or assay and biological class cannot be separated, narrow the study to a descriptive evidence audit and do not claim transferable direct-binding prediction.

**Course deliverable.** An evidence-layered KG and a small controlled transfer experiment answering whether extra association data helps the duplex endpoint. The earlier pairing study's weak experimental-direct subset is motivation, not proof of a mechanism.

**Paper expansion.** Consistent improvement on independently held-out assays/publications, a clear definition of the biological endpoint, and preferably experimental follow-up of one identity-resolved prediction.

**Effort estimate.** 3–5 weeks for a pilot; 8–12+ weeks for a paper study. The main risk is evidence mapping and eligible sample size, not GPU availability.

## Shared experimental contract

1. Register a versioned YAML and a written hypothesis before new test access. Treat all previously inspected partitions as development evidence.
2. Keep data, eligible candidate pairs, preprocessing, model capacity (where comparable), optimization budget, selection metric and hardware/software conditions matched. Record justified differences for published architectures.
3. Use fixed seeds 11/23/37 for the course pilot and five initialization seeds for paper comparisons if affordable. Initializations measure optimization variability; they do not create independent biological datasets.
4. Construct a source-grouped train/validation/test allocation, targeting 70/15/15 by eligible evidence count, with deterministic seed 20261103 and reported actual counts. Assign a multiply sourced pair to one partition or quarantine it; remove duplicate evidence and supervised targets from all training topology. Also construct a separate entity/family-grouped challenge. Report overlap rather than calling different splitting objectives equivalent.
5. For a temporal extension, choose cutoffs using date/size metadata before scores. Freeze topology and all label-derived features at the cutoff. Distinguish current identity harmonization from historical information availability; encoder pretraining exposure is a separate limitation.
6. Never fit scalers, select hyperparameters, calibrate thresholds or select mappings on test labels. Use validation only. Check aliases, duplicate sequences, both edge orientations, source PMIDs and shared assay accession IDs for leakage.
7. Distinguish both-new and one-new RNA pairs, especially for graph-only methods with no inductive capability. Do not silently give held-out nodes their test neighborhoods.
8. Prespecify the primary comparison for each idea and report all named controls. Report AP prevalence and the unlabeled sampling scheme; a sampled balanced test cannot establish whole-network precision.
9. Report per-source/per-entity performance and paired differences. Use resampling at the relevant independent publication/experiment unit and a separate RNA-family sensitivity analysis; do not treat correlated edges or overlapping split seeds as independent replicates. With too few groups, report descriptive uncertainty rather than strong significance claims.
10. Define a practical effect threshold on development data and check required sample size before locking the test. The pilot is a feasibility test, not automatically a powered confirmation. Do not choose the success threshold after observing results.
11. Save input hashes, source/licensing manifests, mapping decisions, configs, split IDs, predictions, checkpoints, environment, logs, `summary.json` and `links_report.txt` in a new run directory. Preserve historical results unchanged; do not commit raw data or large artifacts.
12. Before training, verify real feature coverage, including `rna_fm_used: true` for the RNA-FM branch. Follow repository seeding/logging conventions and run required tests for implementation changes.

## First decision checkpoint

Allocate the first 2–3 working days to Idea 1's data feasibility: adjudicate raw-source flags; inventory pair-level PMIDs/assays; reconstruct identity mappings; quantify surviving source- and entity-separated cohorts; and check published comparator inputs. Produce a go/no-go memo before committing to a large run matrix.

Then finish one course-sized study. If identity ambiguity is common and independently resolvable, extend to Idea 2. If sufficient independent duplex evidence exists, Idea 3 is an alternative paper direction. Neither extension is required to present the existing KG successfully in class.

Suggested professor wording: “The graph and baseline prediction tasks have close prior work. I propose studying a specific reliability gap: whether identifier ambiguity and duplicated evidence make apparent ncRNA discoveries unreliable, and whether explicitly modeling that uncertainty improves which predictions we can trust.”

## Search record and limitations

Search families included RNA/ncRNA KG and temporal link prediction; RNA-FM graph/cold-start models; RRI leakage, aliases and provenance; mature-arm/transcript ambiguity and multiple-instance learning; assay-specific/multitask and positive-unlabeled interaction prediction. Exact representative queries: `RNA RNA interaction prediction benchmark data leakage sequence similarity publication split miRNA lncRNA`; `miRNA lncRNA interaction prediction ambiguous isoform mature precursor uncertainty multiple instance learning`; `RNA RNA interaction prediction direct indirect assay aware multi task learning`; `RNA RNA interaction prediction positive unlabeled learning lncRNA miRNA`; `RNA interaction knowledge graph entity resolution uncertainty prediction`.

The search used public web indexing of publisher pages, PubMed/PMC, author repositories and primary preprints. Several publisher/PMC direct opens were blocked; indexed article sections and the author repository were used for bounded claims. Full supplementary materials and comparator implementations were not exhaustively audited. No absence claim is based on search silence. A search result dated 2027 (PMID 42955688) was excluded from the as-of-November-3-2026 prior-art conclusions because pre-cutoff availability was not established.

Before a submission, update the search, inspect the complete methods/supplements of the closest competitors, and explicitly test whether the proposed distinction survives. The current recommendation is based on feasibility and identifiable questions, not a promise of publication or three certified original inventions.



---

# Appendix 14: docs/novelty_gate_and_five_alternatives_20261104.md

Original file: `docs/novelty_gate_and_five_alternatives_20261104.md`.

# Novelty decision and five replacement research hypotheses

> November 7 correction: the Liang et al. Cas13 paper cited below (PMC11682925) is retracted; exclude it from eligible evidence. Retraction notice: https://pubmed.ncbi.nlm.nih.gov/41344327/. The separate Montero CasRx study remains an eligible source, but its supplementary CasRx and CRISPRi tables have no common cell lines. The latest execution status and all limitations are preserved in `PROJECT_HANDOFF_2026-11-07.md`; the earlier recommendation to prioritize matched intervention prediction is therefore superseded for this particular source combination.

Literature search recorded November 4, 2026; report finalized November 5, 2026. User instruction: audit the compositional RNA-binding proposal; search for five alternatives only if it fails. **Decision: FAIL AS SPECIFIED. The replacement search was undertaken only after that decision.**

This is a literature and contribution-design audit, not a new experiment. No replacement idea below has passed empirical testing or established global novelty. The existing KG and course deliverable remain valid independent of these research bets.

## 1. Decision on the compositional proposal

The reviewed proposal is [the saved composition brief](rna_compositional_direction_20261104.md), specifically: transfer shared sequence-interaction factors to engineered miRNAs, model alignment alternatives and residual couplings, and evaluate withheld chimeras/shifts.

**Passing criterion.** A proposal needs a concrete technical distinction from the closest methods, an evaluation that can isolate that distinction, and no located precedent that already subsumes the distinction. A promising dataset or an untested improvement objective is insufficient. Passing would still be provisional, not proof of worldwide priority.

**Finding A: the biological intervention and modularity argument are already central to the originating study.** McGeary et al. construct reciprocal seed/3-prime chimeras and shifted guides, examine component-specific preferences, and fit pairing/offset/mismatch models. Their methods compare additive, multiplicative and multiplicative-plus-constant forms. This directly overlaps the proposed biological motivation and factorization. [eLife 2022, Results around Figure 6 and model-fitting Methods](https://elifesciences.org/articles/69803).

**Finding B: learning quantitative recognition from sequence is established.** The 2019 biochemical-targeting study already combines measured affinities, a CNN and a biochemical repression model. scanMiR makes this framework usable for target prediction. A new backbone, quantitative head, or RNA application is not the missing contribution. [McGeary et al., 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC7051167/), [scanMiR](https://academic.oup.com/bioinformatics/article/38/9/2466/6533438).

**Finding C: the suggested model ingredients do not establish a new method.** MAVE-NN learns genotype-to-phenotype maps with experimental nonlinearities and supports thermodynamic maps. MoCHI extends mechanistic fitting to multiple phenotypes and pairwise/higher-order couplings. Summing alternative RNA-binding states also has longstanding thermodynamic precedents. [MAVE-NN](https://link.springer.com/article/10.1186/s13059-022-02661-7), [MoCHI](https://link.springer.com/article/10.1186/s13059-024-03444-y), [RNA-RNA binding thermodynamics](https://academic.oup.com/bioinformatics/article/22/10/1177/236620).

**Finding D: a compositional split alone does not rescue the methods claim.** mRNABench already investigates compositional generalization in RNA representations. It does not establish that our exact two-molecule chimera split has been run, but it rules out presenting compositional evaluation itself as new. [mRNABench primary preprint](https://www.biorxiv.org/content/10.1101/2025.07.05.662870v1).

**Precise verdict.** The proposed ingredients are covered, and the brief leaves the crucial new representation/learning constraint unspecified. Therefore it fails promotion to an active IJCAI methods proposal. We did **not** establish that an earlier paper ran the exact proposed zero-shot protocol. We did **not** test predictive failure. A sharply specified new algorithm could reopen the question, but we will not continue investing based on the current pitch. The downloaded tables remain reusable assets.

Claim classifications: public data availability **SUPPORTED WITH CAVEAT** by local download/hash receipts; a novel method **UNVERIFIED**; treating this as already novelty-qualified **UNSUPPORTED**; superior transfer performance **UNVERIFIED**. The decision to stop is a research-prioritization judgment, not a theorem of impossibility.

## 2. Five alternatives

These change the scientific target rather than renaming the retired source robustness, PU ranking, computation allocation, identity verification, mutation rescue or assay/context proposals. Each has existing close precedents; the narrow gap and rejection condition are explicit. New-source availability below means an official paper/repository was located, not that raw files were downloaded and audited in this turn.

### Idea 1 — Predict the consequence of removing the RNA versus silencing its locus

**Question.** Can we predict when a phenotype attributed to a lncRNA persists under RNA-targeting perturbation, and when it instead reflects transcriptional or neighboring-locus disruption?

**Proposed technical object.** An intervention-aware graph response model with distinct nodes for genomic loci, transcripts and nearby genes. CRISPRi and Cas13/CasRx act on different parts of that graph. Share the transcript-mediated component across interventions while explicitly modeling local genomic interference and reagent efficacy. The target is an intervention-dependent outcome difference, not merely whether a lncRNA is essential. Identification assumptions and uncertainty must be stated; modality disagreement alone does not identify mechanism.

**Data lead.** The 2024 CasRx pan-cancer study provides RNA-targeting screens, supplementary tables and ENA project PRJEB60776. Separate transcriptome-scale Cas13 screens examine lncRNAs and neighboring coding genes. Older CRISPRi screens provide a candidate comparison resource. Exact matching of loci, cell lines, endpoints, exposure and knockdown remains unverified. [CasRx primary study](https://www.nature.com/articles/s41592-024-02190-0), [Cas13 study](https://pmc.ncbi.nlm.nih.gov/articles/PMC11682925/), [CRISPRi study](https://pmc.ncbi.nlm.nih.gov/articles/PMC5394926/).

**Closest objection.** Distinguishing locus effects from RNA effects is known biology, and the Cas13 study already investigates neighboring-gene confounding. A 2026 preprint directly compares CRISPRi/CasRx performance, reversibility and isoform resolution. Neither the comparison nor its biological motivation is new. The potential methods gap is generalization to an unmeasured intervention at a held-out locus through explicit intervention semantics, beyond ordinary multitask learning and genomic-distance controls. [Comparative preprint, May 2026](https://www.biorxiv.org/content/10.64898/2026.05.13.724469v1).

**First falsification test.** Before fitting, inventory genuinely matched locus/cell/phenotype pairs with efficacy controls. If adequate matches exist, hold out whole loci and a study; compare expression/TSS-distance/neighbor-essentiality regression, a modality-conditioned predictor, and the structured model. Measure error in intervention contrasts and direction agreement, not agreement of raw screen scales. Stop if matching is too sparse, efficacy differences explain the contrasts, or a simple neighborhood model suffices. A reasonable initial screening minimum is 50 matched loci in two cell contexts, subject to a precision assessment before freezing the protocol.

**KG role.** Strong but requires augmentation: preserve existing interaction evidence and add genomic/transcript relationships from authoritative annotations. Existing unsigned RNA edges are not causal regulatory paths. Include no-KG, degree-only and randomized-graph controls.

**Assessment.** First feasibility priority because of project fit and an intervention endpoint. High data-matching and identification risk; novelty remains conditional on the precise model and existing causal/multitask methods audit.

### Idea 2 — Learn RNA group contacts that cannot be explained by pairwise contacts

**Question.** Can a model predict reproducible co-occurrence of three or more RNAs after accounting for every constituent pair, abundance and cluster size?

**Proposed technical object.** A conditional model of observed molecular sets with a fitted pairwise reference distribution and a regularized higher-order residual. Train and assess the residual on held-out experimental replicates, with nuisance marginals learned from training data. The intended contribution would be efficient inference and transfer of this residual under variable set sizes and incomplete molecular detection, with calibrated reference tests. Merely fitting a hypergraph neural network is not the contribution.

**Data lead.** RD-SPRITE records multi-molecule spatial clusters and includes higher-order RNA analyses; the originating work also uses conditional randomization. Those clusters are spatial co-occurrences, not proof of direct binding or stable molecular complexes. Species and assay matching must precede use of our human KG. [RD-SPRITE primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9115877/).

**Closest objection.** MATCHA/Hyper-SAGNN already predict multi-way chromatin contacts. Bayesian hypergraph reconstruction from pairwise networks also exists; maximum-entropy and higher-order reducibility analyses are established. Thus neither group prediction nor contrasting higher-order and pairwise structure is new. The candidate distinction must be a demonstrably improved inference procedure for residual multi-RNA contacts with explicit detection/marginal controls, not RNA relabeling of MATCHA. [MATCHA](https://pmc.ncbi.nlm.nih.gov/articles/PMC7299183/), [hypergraph reconstruction](https://www.nature.com/articles/s42005-021-00637-w), [higher-order reducibility](https://www.nature.com/articles/s41467-025-68273-4).

**First falsification test.** Reproduce the paper's conditional null and fit a pairwise maximum-entropy baseline before any neural model. Split entire libraries/replicates; keep all projections of a barcode cluster together. Test held-out log likelihood and reproducibility of preselected group enrichments. Compare MATCHA, generic set models and the new residual model with matched features. Stop if pairwise/abundance controls explain the signal or independent libraries cannot confirm it. Sampling one large cluster into many triples does not create independent observations.

**KG role.** Natural relational extension. Use compatible KG edges as an optional prior, keeping direct interaction evidence and spatial proximity as different relation types. The graph alone cannot identify unobserved hyperedges without assumptions.

**Assessment.** Second feasibility priority and the clearest graph-learning angle. High overlap risk; first demonstrate a reproducible residual that existing controls miss.

### Idea 3 — Separate direct oligonucleotide off-target effects from downstream responses

**Question.** When an antisense oligonucleotide changes many transcripts, which changes are due to unintended direct targeting and which are downstream effects of its intended perturbation?

**Proposed technical object.** Jointly fit a sequence-constrained sparse direct-effect component and a shared network response component across oligonucleotides aimed at the same target. Model dose through observed on-target suppression, with a separate reagent-specific component. Predict held-out reagent response curves and, where independent cleavage evidence exists, direct-effect attribution. The central difficulty is identifying two mechanisms that can generate similar expression patterns.

**Data lead.** CR-DGE profiles transcriptome responses across increasing gapmer concentrations and has GEO accession GSE293987 linked by its primary PubMed record. This supplies a prospective source for dose-response matrices. Matched reagents, time courses and direct-cleavage labels must be checked; a transcript decreasing with dose is not automatically a direct off-target. [Damle et al., 2025](https://pubmed.ncbi.nlm.nih.gov/41021289/).

**Closest objection.** DEMETER2 already separates intended gene and seed-associated off-target effects in RNAi screens. ASO specificity workflows already distinguish direct and secondary effects experimentally. Applying a residual model or a KG does not by itself exceed those precedents. The candidate distinction is transcript-resolved, concentration-dependent response decomposition with sequence/site constraints and an explicit identifiability result or validation under changed reagents. [DEMETER2 primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6214982/), [ASO specificity study](https://doi.org/10.1093/nar/gkx056).

**First falsification test.** Check whether enough independently designed reagents share intended targets and comparable dose ranges. Hold out entire reagents/targets rather than dose rows. Compare sequence complementarity, independent dose-response fits, a shared on-target factor model and a DEMETER-style adaptation. Evaluate prediction of whole held-out response curves. Evaluate mechanistic attribution only on separately verified direct effects; otherwise label it unresolved. Stop if the direct/indirect decomposition is nonidentifiable with available interventions, or generic factors explain the gain.

**KG role.** Potentially central as a constrained propagation prior, but the existing RNA interaction KG is neither signed nor complete enough to be a ready-made causal network. Any regulatory augmentation must have source-held-out controls and a no-KG comparison.

**Assessment.** A distinct inverse problem with a useful graph role, but more demanding labels and causal assumptions than ordinary efficacy prediction. No safety or clinical-performance claim is proposed.

### Idea 4 — Predict which molecule is degraded after an RNA interaction

**Question.** Conditional on binding, when does the interaction repress/degrade the target RNA, versus promote degradation of the miRNA itself, and can the model predict an outcome change under translation perturbation?

**Proposed technical object.** A joint outcome model for the two molecules, conditioned on interaction geometry and cellular intervention. Predict a quantitative response vector rather than forcing mutually exclusive classes: target repression and miRNA turnover need not be exclusive. Learn transition behavior under perturbations with mechanistic consistency constraints, and require these constraints to improve held-out interventions over an ordinary multi-output model.

**Data lead.** TDMDfinder has experimentally evaluated trigger predictions. A 2025 primary study tests how translation alters target-mediated miRNA decay and uses sequencing assays. These are leads for paired outcome/perturbation data, not a verified large training cohort. [TDMDfinder primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC8887481/), [translation/TDMD study](https://www.nature.com/articles/s41467-025-60374-4).

**Closest objection.** TDMD prediction already exists. The translation effect is already experimentally established. MIRNAPEX also links target-site availability/alternative polyadenylation to miRNA expression changes. A new classifier of known trigger geometry or adding expression is too close to existing work. The potential distinction is prediction of jointly measured outcome changes under unseen interventions, with a new transferable mechanism model rather than static trigger ranking. [MIRNAPEX, 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC13270998/).

**First falsification test.** Inventory paired target/miRNA abundance responses in matched perturbation conditions and separate binding evidence from outcome labels. Hold out whole guide families, trigger transcripts and studies. Compare TDMDfinder-like features, binding-strength plus expression models, and ordinary multi-output regression. Measure errors in both outcomes and perturbation contrasts. Stop if labels comprise only positive trigger anecdotes, matched outcomes are absent, or a simple geometry model explains performance.

**KG role.** Useful for typed, directed outcome relations and evidence tracking on compatible natural RNAs. Existing association edges cannot supply missing degradation labels. Add outcome edges only from experimental evidence.

**Assessment.** Biologically distinct from edge prediction and attractive if a paired-outcome cohort exists. Highest immediate label-scarcity risk; do not launch a large model from a small list of successful triggers.

### Idea 5 — Predict how transcription history changes RNA folding

**Question.** Can a learned dynamical model predict folding trajectories under a new transcription pause/elongation schedule, rather than only predict the final equilibrium structure?

**Proposed technical object.** Infer a compact latent folding-state model from partially observed nascent-RNA probing, with constrained transition rates and a measurement model. The candidate technical challenge is transferring a learned state representation and rate corrections across sequence families and schedules while preserving probabilities and physical constraints. A generic neural ODE, recurrent network or differentiable energy layer is insufficient novelty.

**Data lead.** Cotranscriptional SHAPE-Seq and later systematic probing measure reactivity as nascent transcript length changes. Data-guided reconstructions and public implementations exist. Length-indexed measurements are not single-molecule trajectories or a time series; schedule-transfer claims additionally require controlled pause/speed or time-resolved data. [Cotranscriptional SHAPE-Seq](https://pmc.ncbi.nlm.nih.gov/articles/PMC5497173/), [systematic probing, 2023](https://www.nature.com/articles/s41467-023-43395-9).

**Closest objection.** R2D2 reconstructs folding from experimental data. DrTransformer models cotranscriptional kinetic ensembles; StraD handles additional landscape exploration and trapped intermediates. The question of folding history itself is established. The possible gap is a learned, data-efficient and transferable dynamics inference method with validated schedule extrapolation, beyond these simulators and generic state-space learning. [R2D2](https://pubmed.ncbi.nlm.nih.gov/33453165/), [DrTransformer](https://pmc.ncbi.nlm.nih.gov/articles/PMC9889959/), [StraD](https://pmc.ncbi.nlm.nih.gov/articles/PMC12634414/).

**First falsification test.** Establish that the measurement protocol identifies the intended dynamical parameters; use simulator counterexamples with indistinguishable reactivity profiles as an identifiability check, not as empirical success. If adequate real data exist, hold out whole families and schedules. Compare equilibrium-prefix folding, DrTransformer, R2D2 in the appropriate reconstruction setting, and an unconstrained state-space model. Score held-out reactivities and experimentally supported transitions. Stop if only simulation transfers, if a fixed kinetic simulator matches it, or if the schedule endpoint is unmeasured.

**KG role.** Peripheral: the current interaction KG is not a folding-state transition graph. It can remain a separate evidence interface; do not manufacture a graph-learning claim to retain it.

**Assessment.** Broadest AI methods opportunity but the largest departure from our assets and highest modeling burden. Lower priority unless suitable schedule-resolved data are found.

## 3. What to prioritize, and what not to claim

Start with **Idea 1's matched-intervention inventory**. Idea 2 is the next candidate if the first has insufficient matched coverage. No agents or experiments were launched. Ideas 3 and 4 require stronger mechanistic labels; Idea 5 requires a different modeling stack and suitable dynamic data.

The recommended next action is a bounded data-and-baseline feasibility check, not implementing all five architectures. Freeze eligibility, a primary endpoint, baseline search budget, five stochastic initialization seeds, split manifests, uncertainty units and practical continuation thresholds before accessing comparison results. Replicate/site/reagent rows must not be mistaken for independent biological units. Keep new results in fresh config-driven run directories and retain null results.

Four ideas have plausible uses for the existing KG; the fifth has only a peripheral use. **None of the five is certified novel or empirically supported by this audit.** They are new, narrower questions with located precedents and rejection tests. If a candidate reduces to a straightforward application of those precedents, reject it as an IJCAI methods pitch even if its application is useful.

## 4. Audit scope and limits

The search followed biological synonyms, mechanism names and general methods precedents through November 4, 2026. It covered the composition proposal first, then intervention-specific lncRNA function, direct versus indirect oligonucleotide effects, higher-order contacts, post-binding outcomes and cotranscriptional dynamics. Primary papers, official repositories and accession references support the source facts. Reviews were used to find primary sources, not as evidence of an unoccupied gap. Preprints are identified as such; they can still negate a priority claim.

Depth is uneven: composition was checked at the methods/contribution level; replacements received an initial nearest-neighbor audit. Some publisher/PMC pages failed with redirects or challenges, so accessible primary extracts, author-hosted versions and PubMed records were used. New raw datasets and full implementations were not independently verified. No finite search proves absence of prior work. Most importantly, the replacement list is not five new passes through the same strict gate that the composition pitch failed.



---

# Appendix 15: docs/protein_context_contribution.md

Original file: `docs/protein_context_contribution.md`.

# Protein-context transfer for unseen ncRNA interaction prediction

## Contribution and claim boundary

Implement and evaluate a sequence-covered ncRNA knowledge graph completion method that transfers training-only protein-network context into a sequence-only RNA pair predictor. A three-view teacher keeps RNA sequence, RNA-neighbor, and protein-neighbor representations separate, masks unavailable graph views, and learns a per-RNA fusion gate. A separate student is distilled from that teacher and requires no interaction edges at inference.

This is a course-project method and controlled empirical investigation, not a claim to have invented attention, heterogeneous graphs, or knowledge distillation. Graph-less Neural Networks (Zhang et al., ICLR 2022, https://arxiv.org/abs/2110.08727) already transfers GNN knowledge to MLPs. NPI-HGNN (Zhang et al., 2025, https://doi.org/10.1007/s12539-025-00689-4) integrates RNA/protein networks for RNA-protein prediction. EGRL (Li et al., 2026 preprint, https://arxiv.org/abs/2608.12906) already studies relation fusion and cold-start RNA-protein prediction. Our narrower question concerns **RNA-RNA targets, complete exclusion of held-out RNA topology, and whether correctly assigned protein context helps a sequence-only student beyond RNA-only distillation and degree-preserving shuffled bridges**. Related-work review is bounded and does not establish global priority.

## Frozen experimental design (before implementation/training)

1. **Hypothesis:** Protein-context distillation increases held-out cold-sequence-group RNA-RNA average precision relative to the identical sequence-only student trained without distillation and to RNA-only-teacher distillation.
2. **Falsification:** The mean paired AP change across the three predefined seeds is nonpositive against either control. Mixed seed signs or differences comparable to seed variability are inconclusive. A gain also present with degree-preserving shuffled bridges does not establish specificity to biological bridge assignments.
3. **Independent variables:** Protein context (RNA-only versus correct versus shuffled bridges), learned gate (uniform versus learned fusion), and distillation (off versus on) have explicit separate contrasts. Do not attribute an omnibus architecture difference to a single component.
4. **Controls:** Identical filtered graph, positive partitions, supervision/message-passing separation, saved negative/ranking candidates, standardization, latent width, decoder, learning rate, epoch cap, early stopping, and validation-only selection. Ordinary RNA-only and joint GraphSAGE are additional architectural references. Teacher plus student uses more compute than plain student; disclose this and report both stages.
5. **Data:** Keep nodes only when the verified RNA-FM/ESM-2 coverage mask is true. Expected induced graph: 9,835 RNAs + 10,746 proteins; 82,160 RNA-RNA, 130,598 RNA-protein, and 86,519 protein-protein pairs. Preserve isolates. Encoders stay frozen; no synthetic sequence vectors, no disease edges, no Rfam interaction edges.
6. **Splits:** New predefined seeds 17, 29, 43; random edges 85/5/10 and cold exact-sequence groups approximately 85/5/10 by number of groups. Normalize resolved RNA sequences by uppercase, whitespace removal, and T-to-U conversion; use the same prefix length as the verified RNA-FM encoder input (1,022 bases). Keep all identical encoder inputs in the same cold partition, including different long transcripts with an identical encoded prefix. This is **not a homology/family-disjoint split**. Cold-group proportions in node/edge counts can differ from requested group proportions. Drop validation-test cross-cold positives and report counts.
7. **Leakage controls:** Remove all held-out RNA IDs from all training labels, training negative endpoints, RNA-protein bridges, and RNA-RNA message passing. Use a fixed 70% of training positive pairs as message-passing structure and the other 30% as supervised positive examples; no supervised target pair or its reversal is in message passing. Test/validation target edges are never added at inference. Teacher outputs are generated only for supervised training pairs; students never distill validation/test nodes or predictions. Fit RNA scaling on non-held-out training RNAs and protein scaling on the fixed available protein reference set. Exact encoder-input grouping does not remove partial sequence homology or possible encoder pretraining overlap.
8. **Baselines:** Own plain-PyTorch implementations of sequence MLP, RNA-only GraphSAGE, joint GraphSAGE; teacher variants with mean fusion, learned fusion, no protein view, and shuffled bridges. Student variants use identical initialization and minibatch order, with either no teacher, RNA-only teacher, correct-protein teacher, or shuffled-protein teacher.
9. **Fairness:** Hidden width 64, two graph layers, dropout 0.2, Adam lr 0.001, maximum 150 epochs, minimum 20, patience 15; fixed temperature 2 and distillation weight 0.5. No test-informed tuning. Teacher/student stages get the same per-stage cap; this is not equal total compute. Report parameter counts, wall time, stopped epochs, and both-stage cost.
10. **Metrics:** Primary cold-sequence-group AP on one saved degree/subtype-matched unlabeled nonedge per positive. Secondary AUROC, validation-threshold F1, MRR, Hits@10 with 100 matched tails per query; at most 1,000 queries. Save candidate shortfalls and ties. Query sets are shared across all methods. Nonedges are unlabeled, not experimentally verified negatives; balanced AP is not a deployment precision estimate.
11. **Ablations:** Learned versus mean fusion; correct protein teacher versus RNA-only teacher; student versus the identical no-distillation MLP; correct versus degree-preserving shuffled RNA-protein bridges. Shuffling must preserve both endpoint degree sequences exactly and exclude held-out RNA IDs.
12. **Seeds:** Three paired seeds are an initial robustness assessment, not adequately powered proof of small improvements. Publish each seed, mean, sample SD, and paired changes without significance claims.
13. **Uncertainty:** Report descriptive uncertainty and sign consistency. No test-set winner selection, no numerical success claim before completion. Current test data already informed this project; new locked partitions are within-corpus follow-up evaluations, not independent external confirmation.
14. **Failure criteria:** Preserve failed/partial runs. Do not retune after reading test metrics. Negative or inconclusive results are valid findings about protein-context transfer under the stated protocol.
15. **Artifacts:** Config and design hashes; graph, feature, sequence-map, coverage-mask and code hashes; old-to-new node mapping; exact candidate arrays; held-out identities/group hashes; training graph and bridge-control hashes; checkpoints, histories, validation selection, saved prediction arrays, summary JSON, links report, logs, metric recomputation and checkpoint replay. Every run writes below results/runs/<run_name>/.
16. **Alternatives:** Protein hub effects (degree-preserving shuffle), extra model capacity (same teacher architecture and RNA-only teacher), easier negatives (matched candidates), target-edge exposure (supervision/message-passing separation), sequence duplication (exact-sequence groups), seed luck (paired repetitions), and hidden test use (validation-only selection, predeclared contrasts).

## Model

Project frozen RNA-FM and ESM-2 inputs into a common space. Aggregate RNA neighbors and protein neighbors in separate mean-message branches. Proteins receive PPI context before their messages reach RNAs. The protein branch has no RNA self-feature path; an RNA with no protein neighbors has an unavailable protein view.

For RNA i, let s_i be its sequence representation, r_i its RNA-neighbor representation, and p_i its protein-neighbor representation. Availability-masked softmax gates produce z_i = sum_v a_iv h_iv; unavailable views have exactly zero weight and an isolated RNA has a_iv = (1,0,0). A symmetric pair decoder uses [z_i*z_j, abs(z_i-z_j)]. Mean-fusion ablation uses equal weights over available views.

After validation-selecting and freezing a teacher, train an independently initialized sequence-only student on the same supervised training pairs. Its loss is (1-lambda)*BCE(y, student_logits) + lambda*T^2*KL(Bernoulli(sigmoid(teacher_logits/T)) || Bernoulli(sigmoid(student_logits/T))). Teacher outputs are detached. The plain student has lambda=0 and the same architecture, initialization and training schedule. Select all checkpoints by validation AP. Teacher validation AP is a selection criterion only; test predictions are written after all models in a split/seed finish training.

## Course deliverables and authorship

- A testable contribution statement, architecture/objective, literature boundaries and predeclared contrasts (this file).
- Original plain-PyTorch teacher, student, graph preparation, training and evaluation code, plus leakage/invariance/gradient tests. Standard mean aggregation and distillation are credited to prior methods; implementation was prepared with AI assistance and must not be described as unaided student authorship.
- A reproducible configuration and SSH execution with per-GPU smoke then training; final replay/metric verification after training.
- A results report that labels the hypothesis supported, rejected or inconclusive under the frozen rule, and separates benchmark results from biological validation.
- An ncRNA graph explorer and biological case studies remain separate presentation/demo work; they are not implemented by this contribution alone.

Status at design freeze: not yet trained; no performance improvement established.



---

# Appendix 16: docs/protein_context_novelty_brief.md

Original file: `docs/protein_context_novelty_brief.md`.

# From closest prior work to a testable ncRNA contribution

## Decision

Proceed with a **null-regularized protein-context correction for RNA-RNA link prediction**, evaluated under explicitly different auxiliary-information regimes. Preserve the completed distillation study as preliminary negative evidence. Do not call the new method globally novel or claim it meets the instructor's novelty requirement automatically.

## Closest prior work and the actual overlap

- **LLP, ICML 2023** ([paper](https://proceedings.mlr.press/v202/guo23f.html)): distills GNN link predictors into MLPs using relational objectives; direct logit matching is an existing comparator. Our completed student is close to this family. Distillation is not the new contribution.
- **SgCPI-KD, 2024** ([paper](https://doi.org/10.1016/j.str.2024.02.004)): heterogeneous subgraph learning and distillation for unseen compound/protein interactions. Biological graph integration and unseen-entity distillation are established.
- **rna2rna** ([paper](https://arxiv.org/abs/1906.07289)): learns RNA sequence representations preserving interaction/functional network proximity. Combining RNA sequences and interaction topology is established.
- **NPI-HGNN, 2025** ([paper](https://doi.org/10.1007/s12539-025-00689-4)): integrates ncRNA/protein networks for ncRNA-protein prediction. A heterogeneous RNA/protein graph is not itself novel.
- **EGRL, 2026 preprint** ([paper](https://arxiv.org/abs/2608.12906)): relation fusion and generated soft edges for cold-start RNA-protein prediction. Predicting missing neighbors is not an unoccupied idea.
- **Hetnet connectivity search, 2023** ([manuscript](https://greenelab.github.io/connectivity-search-manuscript/)): compares degree-weighted path counts against permuted-network distributions. Null-adjusted path features are not themselves novel.
- **Residual2Vec, NeurIPS 2021** ([paper](https://papers.nips.cc/paper_files/paper/2021/hash/ca9541826e97c4530b07dda2eba0e013-Abstract.html)): learns graph representations relative to random-graph baselines. Removing degree-related structural bias is established.
- **CFHAN, published online 2024** ([paper](https://doi.org/10.1007/s12539-024-00652-9)): counterfactual heterogeneous graph attention for plant lncRNA-miRNA prediction. Counterfactual graph learning for RNA interactions is already represented in the literature. We do not claim a new causal method.

This is a bounded review of primary papers/author manuscripts, not an exhaustive proof of priority. Abstract-level comparisons cannot rule out overlapping details in every supplement or unpublished method.

## Unresolved limitation in this project

The completed study improved over a plain student but not an RNA-only distillation control. Correct and degree-preserving shuffled protein graphs performed similarly. Ordinary fusion therefore does not establish that the model uses assignment-specific protein evidence. In the strict isolated-RNA protocol, every held-out RNA-protein edge is unavailable; a protein branch has no direct query context to exploit.

## Proposed mechanism and its bounded contribution

Freeze a validation-selected RNA-only GraphSAGE predictor b(i,j). Build symmetric RNA-protein-RNA and RNA-protein-protein-RNA path features c(i,j), their degree-preserving-null means/variances, and a standardized excess over that null. Learn a pair-conditioned correction r_theta to the fixed baseline:

    logit(i,j) = b(i,j) + availability(i,j) * r_theta(sequence/graph pair representation, c(i,j)).

The training loss combines supervised BCE on the real protein graph with an explicit penalty forcing the correction toward zero on independently shuffled protein graphs. An ablation uses the identical normalized features and architecture without this penalty. Another trains the full method on a shuffled observed graph with an independent null ensemble. Zero protein availability forces exact baseline recovery.

The incremental method contribution is **training an availability-masked correction to a frozen RNA predictor against a degree-preserving protein-context null ensemble**, together with a matched test of whether that training change helps. It is not simply appending protein edges or presenting a shuffled graph only as a post-hoc diagnostic. This combination is a candidate problem-specific extension; global novelty and improved performance remain unestablished until assessed against prior work and experiments.

## Decisive experiment

Use sequence-cluster-held-out RNA identities with identical RRI partitions/candidates across methods. Distinguish (A) unknown RNA-RNA interactions with known RNA-protein partners at inference, and (B) fully isolated RNA identities with no auxiliary query edges. Setting A is the primary application; B is a separate stress test and cannot be relabeled as a successful cold-start result if A improves.

Compare frozen RNA-only prediction, ordinary joint GraphSAGE, ordinary gated fusion, raw residual correction, null-feature correction without the penalty, the proposed penalty, a shuffled-context control, and a linear path correction. All baseline implementations are attributed; use own repository code rather than claim author-code runs as original implementation. Primary outcome: paired held-out AP difference against both the no-penalty and shuffled controls; report ranking, uncertainty, availability strata, and failure cases. All improvements remain hypotheses.

## Deliverables

Original model/protocol code and tests, immutable configs/artifacts, a measured outcome with honest claim classification, an offline KG explorer with real RNA examples, and a two-page NeurIPS-style proposal draft that states completed versus proposed work separately. The proposal must disclose assistance and distinguish implementation originality from scientific priority.



---

# Appendix 17: docs/protein_context_results.md

Original file: `docs/protein_context_results.md`.

# Protein-context transfer: completed contribution and results

Status: 60/60 full training runs completed on seeklab, 60/60 checkpoint replays passed, and all 345 repository tests passed (zero failures/errors/skips). Three seeds: 17, 29, 43. These are new experiments on the sequence-covered graph, separate from the earlier leaderboard sweep.

## What was added

An original, AI-assisted plain-PyTorch implementation of an availability-aware, three-view RNA interaction teacher and a graph-free sequence student. The teacher separately models RNA sequence, RNA neighbors, and protein/PPI context. A masked gate gives exactly zero weight to unavailable neighborhood views. The student receives only sequence/type features and learns from training labels plus detached teacher predictions. It cannot consume graph edges through its encoding interface.

The course-project contribution is the task-specific method, its implementation and the controlled investigation of **whether biologically assigned protein context transfers useful information to RNA-RNA prediction when evaluation RNA topology is completely unavailable**. It does not establish invention of gating, distillation or heterogeneous GNNs. See the [frozen design and related-work boundaries](protein_context_contribution.md).

Important implementation files:

- [Graph preparation and protocols](../src/graph/protein_context.py): sequence-covered induced graph, exact encoder-input groups, disjoint message-passing/supervised edges, degree/subtype matching and degree-preserving bridge shuffling.
- [Models and objective](../src/models/protein_context.py): mean GraphSAGE references, three-view fusion, symmetric decoder, sequence student and temperature-scaled Bernoulli KL distillation.
- [Training](../scripts/run_protein_context_transfer.py): verification of genuine feature provenance, fixed configurations, teacher dependencies and validation-AP checkpoint selection.
- [Recommended scheduler](../scripts/queue_protein_context_transfer_v2.py): independent same-GPU smoke-to-training pipelines, failed-teacher propagation, controller lock and final verification after all training.
- [Versioned verifier](../scripts/verify_protein_context_transfer_v3.py): checkpoint replay, prediction preservation, metric recomputation and predeclared paired contrasts.

## Data and evaluation

The induced graph contains **20,581 nodes** (9,835 RNAs and 10,746 proteins) and **299,277 unique undirected edges**: 82,160 RNA-RNA, 130,598 RNA-protein and 86,519 protein-protein. Missing-sequence nodes and incident edges are removed. RNA-FM and ESM-2 remain frozen.

Ten conditions were evaluated on random-edge and cold-sequence-group splits. Cold grouping keeps identical normalized RNA-FM inputs together, including transcripts sharing the encoded 1,022-base prefix. There are 9,400 distinct encoder-input groups. This is exact-input independence, **not homology-family independence**. All held-out RNA IDs are excluded from training labels, negatives and every auxiliary edge. Cold validation/test cross-edges are dropped.

Seventy percent of each split's training positives form the message-passing graph; the remaining 30% supply supervised positives. Supervised pairs never appear in message passing. All conditions use the same saved positive/nonedge and ranking candidates. Nonedges are unlabeled candidates, not experimentally established negatives. All target test edges stay hidden at inference.

Maximum 150 epochs per stage, minimum 20, patience 15, hidden width 64, Adam lr 0.001, dropout 0.2. Checkpoints are selected by validation AP. Distillation weight 0.5 and temperature 2 were fixed before training. Student architecture, initialization and minibatch ordering are matched across student conditions. Teacher plus student costs more than a plain student; stage times are reported separately. GPU training is small and fast at this graph/model size; data preparation, imports and verification have additional wall time.

## Primary result: protein-specific benefit was not established

Cold-sequence-group test average precision, mean +/- sample SD across three seeds:

- Plain sequence MLP: **0.54997 +/- 0.00282**.
- Student distilled from RNA-only teacher: **0.55878 +/- 0.00367**.
- Student distilled from correct-protein teacher: **0.55755 +/- 0.00474**.
- Student distilled from shuffled-protein teacher: **0.55660 +/- 0.00374**.

The protein-distilled student improves over the identical plain MLP by **+0.00758 AP**, or **+0.758 percentage points**, with paired sample SD 0.00751 and positive changes on all three seeds. However, it is **-0.00122 AP below RNA-only distillation** on average, with only one positive seed. Its advantage over degree-preserving shuffled bridges is **+0.00095 AP**, with paired SD 0.00133 and only two positive seeds.

Therefore the predeclared protein-context hypothesis is **not supported under these controls**. Distillation shows a descriptive benefit over the plain student, but this cannot be credited specifically to biologically assigned protein partners. This does not establish that proteins are uninformative in every setting; it concerns this construction, graph availability, candidates and fixed training budget.

## Secondary observations

- On random edges, RNA-only GraphSAGE obtains AP **0.70946 +/- 0.00221**, versus **0.69281 +/- 0.00599** for ordinary joint GraphSAGE. A larger connected graph does not automatically improve RNA interaction prediction.
- Learned fusion obtains cold AP **0.56339 +/- 0.00326**, versus mean fusion **0.55437 +/- 0.00720**. The paired gain is +0.00902 +/- 0.00996 AP: positive on all three seeds but variable. This does not establish superiority to all baselines or isolate a protein-specific effect.
- On cold RNA groups, the protein-context teacher has AP **0.56339**, while shuffled-protein fusion has **0.56331** on average. Their near-equality further cautions against attributing performance to specific biological bridges.
- All graph views are unavailable for truly isolated cold RNAs; teacher fusion then falls back exactly to its sequence branch. The student's deployment interface makes that constraint explicit.

No test-set winner switching or post-result hyperparameter search was performed. The protein-specific hypothesis was retained and reported as unsupported, rather than relabeled as a success after seeing the test data.

## A defensible proposal/report statement

"We construct a sequence-covered ncRNA/protein knowledge graph and develop an availability-aware multi-view teacher with a sequence-only distilled student for ncRNA interaction prediction. Our evaluation separates training supervision from message passing, holds identical encoder inputs in the same cold partition, and uses RNA-only and degree-preserving bridge controls to test the source of transfer. Initial three-seed experiments show that distillation improves over a plain sequence predictor, while a specific benefit from protein context is not established. The contribution is a reproducible method and controlled analysis of when graph connectivity translates into predictive utility."

This is suitable as a truthful account of completed work, not a promise of a future improvement or a claim of global method priority. The course's novelty criterion still requires a careful comparison with related methods and accurate disclosure of code/tool assistance. A polished graph explorer and biological case studies are separate demo work and are not claimed completed here.

## Verification and evidence

All 60 full runs used the full configured budget/early-stopping rule; smoke runs are separate. All checkpoints/prediction hashes were checked during export. All 60 checkpoint replays and symmetric/different-query-batch checks passed, using score atol/rtol 2e-5. Saved arrays are the canonical metric source.

The first verifier stopped on GPU inference's tiny AP rank drift. A subsequent check also exposed an inappropriate exact comparison between metrics from fresh versus saved floating-point scores. Separate versioned verifiers preserve the original training code, plan, failed checks, predictions and checkpoints. The final verifier permits AP scalar drift no greater than 1e-6 **and** requires compatibility with the AP interval induced by the unchanged score tolerance. The largest observed AP difference was **8.51915e-8**. No training was rerun, no checkpoint was changed, and score replay tolerances were not widened. This is an implementing-agent audit, not independent external review.

- [All verified results and paired contrasts](completed_experiments/protein_context_transfer/verified_results.json).
- [All 60 per-seed result rows](completed_experiments/protein_context_transfer/per_seed_results.csv).
- [Evidence receipt](completed_experiments/protein_context_transfer/evidence_summary.json).
- [345-test JUnit result](completed_experiments/protein_context_transfer/final_tests.xml).
- [Verified source/evidence bundle](completed_experiments/protein_context_transfer/verified_evidence.zip): 412 files, all file hashes checked after SSH download; no raw databases, feature matrices or large checkpoints included. Full inputs/checkpoints/predictions remain under `/home/tkadam/rna_remote/results/runs/` on seeklab.

The original frozen design file describes its status at design time; this results document is the completion update. Existing leaderboard scores must not be compared numerically as if this new filtered graph and stricter supervision protocol were unchanged.



---

# Appendix 18: docs/protein_residual_experiment_plan.md

Original file: `docs/protein_residual_experiment_plan.md`.

# Frozen protocol: null-regularized protein correction

Freeze before training; follow-up to the inspected 60-run distillation study, not independent external confirmation.

1. **Hypothesis:** With known protein partners at inference, null-regularized residual correction improves RNA-RNA held-out AP over an identical no-penalty residual and a degree-preserving shuffled-context control. Positive mean paired changes against both, positive signs on all three seeds, and gains exceeding descriptive paired SD constitute positive preliminary evidence only.
2. **Falsification:** A nonpositive paired mean against either primary control does not support the hypothesis. Mixed signs or mean no larger than paired SD are inconclusive. Do not retune after test evaluation. No performance guarantee or global novelty claim.
3. **Variables/ablations:** Raw versus null-normalized path features isolates normalization; null-normalized residual with versus without null penalty isolates the objective; correct versus shuffled observed bridges isolates assignment specificity. RNA-only, joint GraphSAGE, gated fusion, and linear path correction are references. The fixed baseline and residual stages must be reported separately.
4. **Controls:** Same verified sequence-covered graph, cluster IDs, RNA labels, 70/30 message/supervision separation, negative and ranking candidates, initialization, minibatch order, 64-wide residual, 150-epoch cap, minimum 20, patience 15, Adam lr .001. Select checkpoints by validation AP only. Additional residual stages use extra compute, not equal total FLOPs.
5. **Data:** Reuse the hash-verified covered bundle from protein_context_transfer_20261101_v1: 9,835 RNAs, 10,746 proteins, 299,277 unique undirected pairs. Check genuine RNA-FM/ESM-2 provenance. Freeze encoders. Retain isolates and no disease data. Existing scores are not reusable as measurements for this new protocol.
6. **Grouping/splits:** CD-HIT-EST v4.8.1 on normalized 1,022-base encoder-input prefixes, identity .90, coverage of both shorter/longer .80, word length 8, one thread, forward-strand only, exact duplicate inputs grouped together. These are greedy representative-based similarity clusters, not guaranteed pairwise homology-disjoint RNA families. Seeds 101, 211, 307; 5% validation and 10% test clusters. Drop val-test cross-cold RRI pairs. Use no CD-HIT labels as interaction edges.
7. **Information regimes:** For both settings, training excludes all held-out RNA IDs from every positive/negative label and every RNA/protein message edge. Primary `known_partners`: validation inference adds only validation RNA-protein edges; test inference adds only test RNA-protein edges, never RRI labels/edges. All methods receive the same permitted auxiliary data. `isolated`: no held-out auxiliary edges at training/validation/test. It is a separate protocol, not a reinterpretation of setting A. Never compare A to an isolated baseline as if information were equal.
8. **Leakage:** RRI message pairs and supervision pairs are disjoint. Negative generation excludes all known RRI positives and matches subtype/training-degree and cold role. Validation never accesses test auxiliary edges. Test is scored after all training. RNA scaler fits warm IDs; protein scaler fits the fixed reference set. Similarity grouping uses unlabeled reference sequences. Pretrained sequence exposure and same-source study effects remain possible.
9. **Method:** Frozen RNA-only GraphSAGE logits plus a symmetric pair-conditioned correction. Path channels: log(1+shared proteins), log(1+protein-degree-weighted shared proteins), and log(1+degree-normalized R-P-P-R path mass). Compute null mean and SD from eight independent degree-preserving bridge shuffles; normalize excess with an SD floor .1 and clip to +/-10. No significance/p-value interpretation for an eight-shuffle ensemble. Null training penalty averages squared corrections on a sampled null view, weight 1.0. Final residual layer initializes to zero. Missing protein context gives correction exactly zero.
10. **Negative controls:** Preserve both RNA and protein bridge degree sequences via two successful double-edge swaps per edge; save each graph hash and changed-pair fraction. Use independent shuffle seeds for an observed shuffled control and its null ensemble, and independent ensembles for train/validation/test. PPI stays fixed. No claim that finite swaps sample the uniform graph ensemble.
11. **Metrics:** Primary balanced matched-negative AP. Secondary AUROC, validation-threshold F1, MRR, Hits@10 (100 filtered tails, <=1000 queries), and both-context-present versus absent strata. Save matching shortfalls; never silently use easier negatives. Nonedges remain unlabeled. AP is not deployment precision. Report every seed, mean, sample SD and paired changes; no significance claims with three seeds.
12. **Baselines:** Eight conditions: `rna_sage`, `joint_sage`, `fusion_gate`, `raw_residual`, `null_features`, `null_regularized`, `shuffled_residual`, `path_linear`. Staged corrections share the same selected RNA-only checkpoint within regime/seed. The null-regularized and no-penalty residuals share architecture/input features, differing only in the objective. Existing distillation outcomes are motivation, not matched baseline scores.
13. **Matrix/resources:** 8 conditions x 2 regimes x 3 seeds = 48 full runs plus separate bounded smokes. Each independent job performs its smoke then full run on the same idle GPU. Use at most one worker per available L40S. Preparation/feature caching can run on CPU. Final verification follows all training.
14. **Artifacts:** Source/config/design/input/cluster hashes, CD-HIT commit/binary hash/command, cluster membership, candidates and graph hashes, null ensemble hashes/degree checks, checkpoint/history/log/summary/links report, saved scores and decomposition, final metric recomputation, reload and query-batch/symmetry checks. Run outputs below results/runs/<run_name>/. Preserve failures. Record exact tolerances before evaluation: score atol/rtol 2e-5; validation AP drift <=1e-6 and compatibility with score-induced AP ambiguity interval.
15. **Uncertainty/status:** Only a fixed-budget within-corpus follow-up. Cluster identity thresholds are an operational grouping choice, not proof of evolutionary independence. Auxiliary RPI and RRI may share experiments; source-study holdouts require provenance recovery and are not claimed here. Null penalty may suppress useful signal, null SD can be noisy, or a simple baseline may win. Report null/negative outcomes.
16. **Claim rules:** Strong implementation/evaluation does not alone establish course novelty. Cite LLP, SgCPI-KD, rna2rna, NPI-HGNN, EGRL, Residual2Vec, connectivity-search, CFHAN. Do not claim causal protein mediation, biological verification, a calibrated probability, state-of-the-art performance or instructor acceptance. In the isolated regime the proposed correction must equal its baseline by construction; this is a correctness property, not a learned improvement.



---

# Appendix 19: docs/protein_residual_results.md

Original file: `docs/protein_residual_results.md`.

# Completed method extension: null-regularized protein-context correction

All **48 full runs**, **48 checkpoint replays**, and **357 repository tests** passed. No proposal was created or edited. This is a follow-up to the completed 60-run distillation study; the original negative result remains intact.

## Implemented contribution

The model freezes an RNA-only GraphSAGE predictor, extracts symmetric RNA-protein-RNA and RNA-protein-protein-RNA path evidence, and learns a pair-specific additive correction. Eight degree-preserving null graphs provide reference feature moments. A training penalty drives the correction toward zero on shuffled protein contexts. When either RNA lacks protein context, the correction is exactly zero by construction.

This is a concrete problem-specific extension of established techniques. Its distinction from ordinary fusion is the **fixed RNA baseline plus an explicit null-context correction penalty**, rather than simply adding protein edges or inspecting a shuffled graph after training. Its distinction from the earlier student is direct use of declared available query-side protein context. Gating, graph distillation, null-model normalization and counterfactual graph learning have prior work. [The novelty brief](protein_context_novelty_brief.md) documents the overlaps; no global priority or instructor-acceptance claim is made.

```mermaid
flowchart LR
    R[RNA features and training RNA graph] --> B[Frozen RNA-only predictor]
    P[Observed protein context] --> F[Symmetric path features]
    N[Degree-preserving shuffled contexts] --> M[Null feature moments]
    M --> F
    F --> C[Learned pair-specific correction]
    N --> Z[Penalty toward zero correction]
    Z --> C
    B --> S[Final interaction score]
    C --> A[Availability mask]
    A --> S
```

## Protocol

The same sequence-covered reference KG contains 20,581 nodes and 299,277 pairs. CD-HIT-EST v4.8.1 groups 9,835 RNA encoder-input prefixes into **9,276 representative clusters** at 90% identity and 80% shorter/longer coverage. These operational clusters are not guaranteed pairwise homology-disjoint families. Three new seeds are 101, 211 and 307.

Training supervision is separated from message passing. All evaluation RNA IDs are excluded from training labels, negatives and auxiliary edges. The primary `known_partners` setting adds only the validation group's protein partners at validation inference and only the test group's partners at test inference. The separate `isolated` setting never adds held-out auxiliary edges. RRI test edges remain hidden in both settings. Every method receives the same permitted information in its regime.

Eight model/control conditions were run in both regimes with three seeds. The residual's baseline checkpoint is shared across its ablations within each regime/seed. Standard models are independently trained and validation-selected in each regime; numerical training variation and different checkpoint selections mean their cross-regime score differences should not be interpreted as an isolated protein-context effect.

## Measured result

Known-partner test AP, mean +/- sample SD across three seeds:

- Frozen RNA-only GraphSAGE: **0.54356 +/- 0.00789**.
- Ordinary joint GraphSAGE: **0.53532 +/- 0.02185**.
- Ordinary gated fusion: **0.55929 +/- 0.01109**.
- Null-feature correction without penalty: **0.54350 +/- 0.00839**.
- Proposed null-regularized correction: **0.54353 +/- 0.00861**.
- Shuffled-context control: **0.54473 +/- 0.00817**.

The proposed penalty changes AP by **+0.0000348 +/- 0.0002245** relative to the identical no-penalty model. It changes AP by **-0.0011934 +/- 0.0010716** relative to the shuffled-context control, with zero positive seeds against that control. The predeclared hypothesis is therefore **not supported**. The proposed model is not the best baseline and is not a state-of-the-art result. About 48.2% of matched test pairs have protein partners at both endpoints; the availability condition is material to the application.

In the isolated setting, the residual is exactly zero and its score reduces to the frozen baseline. Scalar AP values can differ in the final few floating-point digits across checkpoint inference; the saved correction arrays are exactly zero. This is a verified fallback property, not an improvement learned from unavailable information.

The result does not prove protein context is useless in other data, tissues, relation categories or training designs. It shows that this fixed-budget correction objective did not establish protein-specific benefit under these declared controls. Three seeds are descriptive uncertainty, not significance evidence. No post-test tuning was performed to change this conclusion.

## Artifacts and reproduction

- [Source method](../src/models/protein_residual.py).
- [Training, cached path features and verification](../scripts/run_protein_residual.py).
- [Scheduler](../scripts/queue_protein_residual.py).
- [Frozen design](protein_residual_experiment_plan.md) and [configuration](../configs/protein_residual.yaml).
- [All 48 per-seed rows](completed_experiments/protein_residual/per_seed_results.csv), [aggregates/paired contrasts](completed_experiments/protein_residual/verified_results.json), and [evidence receipt](completed_experiments/protein_residual/evidence_summary.json).
- [Verified source/evidence bundle](completed_experiments/protein_residual/verified_evidence.zip): 335 files with hashes checked after download. Large features, graphs and checkpoints remain on seeklab.

On seeklab, with the verified prior source bundle and CD-HIT-EST available:

```bash
python -m pytest tests/ -q
python scripts/run_protein_residual.py --config configs/protein_residual.yaml --action prepare
python scripts/queue_protein_residual.py --config configs/protein_residual.yaml
```

The queue performs parallel CPU preparation and an independent smoke then full run on each GPU, followed by verification after all training. Checkpoints are validation-AP selected. Replays retain score atol/rtol 2e-5, bounded scalar validation AP drift, saved prediction hashes and full metric recomputation. This is an implementing-agent audit, not independent external review.

Original code was developed with AI assistance. Standard components and prior papers must be credited. NPInter label positives include heterogeneous evidence categories, including predicted associations; benchmark AP is not experimental validation or deployment precision. The integrated export lacks per-edge PubMed identifiers, and no tissue-, temporal- or study-disjoint validation is claimed.



---

# Appendix 20: docs/research_ideas_novelty_audit_20261104.md

Original file: `docs/research_ideas_novelty_audit_20261104.md`.

# Additional research ideas and novelty audit

Audit date: November 4, 2026. Target: an IJCAI-style methods contribution, with the ncRNA interaction KG as the application. This research exploration does not replace the professor-approved course deliverable.

## Recommendation

Investigate **A: prediction robust to failure of entire evidence sources** first. Keep **B: ranking under explicitly bounded observation bias** as the theory-heavy alternative and **C: allocating reusable computation across interaction predictions** as the computational alternative. **D: mutation-and-rescue generalization** is a biological alternative requiring substantially different labels. **E: separating assay response from biological context** is a refinement of the earlier transfer idea, not an entirely new direction.

These are conditional research proposals. No method below has been implemented or shown to work in this audit, and no global priority claim is established. The ranking reflects project fit, a plausible technical gap, and feasibility—not acceptance probabilities. A and B develop different questions from the earlier provenance proposal; C changes the action from purchasing verification to purchasing computation. Those connections are explicit rather than treating a renamed old idea as new.

## What changed after reading the current project evidence

The November 2 handoff is superseded on experimental status by the November 3 reports:

- [Reliable-discovery results](rna_reliable_discovery_results.md) and [final assessment](completed_experiments/reliable_discovery/final_assessment.json): the three earlier minimal prototypes were completed; none supports the stronger paper claim after controls. The identity policy mostly abstained. Provenance-adjusted PU did not outperform ordinary nnPU. The verification policy did not demonstrate added value over a grouping-only control.
- [Encoder comparison](rna_encoder_comparison_results.md): neither the alternative encoders nor full-sequence pooling consistently improved the fixed downstream recipe. This undermines a proposal whose entire contribution is a larger encoder or more sequence.
- [Prior novelty audit](novelty_audit_research_directions_20261103.md): source reconciliation and independent evidence remain essential infrastructure, but do not themselves establish a new learning method.

These are readings of saved reports and structured receipts, not a fresh recomputation of historical predictions or a verification of the remote machine. Existing test partitions have been inspected and should be development material for new method selection.

## How the literature audit was conducted

The search covered RNA interaction methods; entity resolution and hierarchical prediction; dependent-source fusion; robust graph learning and explanation; positive–unlabeled learning and conformal selection; active acquisition and metareasoning; and RNA perturbation/assay modeling. It included foundational work and indexed work available by the audit date, including 2026 publications. Search-result dates were not substituted for the publication dates in papers.

For each direction, the audit asked: does prior work already solve the same problem; are the proposed mechanisms standard; is the distinction merely RNA as a new application; and what observation would defeat the claimed contribution? Primary proceedings, publisher/PMC texts, author papers, and author repositories support the conclusions. Secondary summaries were used only to locate primary material.

Depth varies: the closest methodological objections were checked in accessible text or methods; some comparators were inspected through abstracts and author repositories. Publisher access occasionally failed, including Oxford DOI redirects, an OpenReview browser challenge, and a later direct fetch of the Du et al. publisher page. Accessible primary alternatives were used where available. This is a broad, targeted novelty audit, not an exhaustive systematic review, a full theorem/code replication, or proof that an exact method does not exist. Unpublished submissions and unindexed work remain outside its reach.

## Reassessment of the earlier shortlist

**Choosing the specificity of a prediction: substantial direct overlap.** Goren et al.'s [Hierarchical Selective Classification, NeurIPS 2024](https://proceedings.nips.cc/paper_files/paper/2024/file/c8b100b376a7b338c84801b699935098-Paper-Conference.pdf) already reduces specificity under uncertainty and formalizes the associated risk–coverage tradeoff. [Mortier et al., 2025 preprint, revised 2026](https://arxiv.org/abs/2501.19038) constructs hierarchical conformal prediction sets. [Knowledge Graph Identification, ISWC 2013](https://linqs.org/assets/resources/pujara-iswc13.pdf) already combines entity resolution, classification, and link prediction. An RNA implementation of those ideas is insufficient. A remaining question would need to address uncertain entity mappings that alter shared graph structure and claim semantics, with natural identity truth. The local negative pilot makes this a lower-priority restart.

**Distinguishing copied evidence from independent evidence: old ingredients, unsupported local gain.** Source dependence is a classical truth-discovery problem: [Dong, Berti-Equille and Srivastava, 2009](https://doi.org/10.14778/1687627.1687690). Biased positive labeling is addressed by [Bekker and Davis, 2018](https://proceedings.mlr.press/v94/bekker18a.html) and [Kato et al., ICLR 2019](https://openreview.net/pdf?id=rJzLciCqKm). Merely combining deduplication and a weighted PU objective does not establish novelty. Our local duplication invariance is also obtained by ordinary deduplication. A and B below change the research objective rather than promising the same weighting mechanism will work with more seeds.

**Choosing whether to clean identities or verify edges: more prior overlap than the original pitch recognized.** [ActiveEA, EMNLP 2021](https://aclanthology.org/2021.emnlp-main.270.pdf) accounts for graph dependencies when choosing alignment labels. [ActiveClean, VLDB 2016](https://activeclean.github.io/files/activeclean-vldb16.pdf) prioritizes cleaning for model benefit. [NYLON, WWW 2024](https://github.com/UM-Data-Intelligence-Lab/NYLON_code) already combines robust hyper-relational prediction with active checking of fact elements. Mixed actions alone are not a sufficient contribution. The local grouping control also explains much of the prototype's apparent benefit.

## RNA methods that constrain every proposal

- [RNA-KG v2.0](https://rna-kg.biodata.di.unimi.it/) already supplies an RNA-centered graph with contextual properties and sequence attributes. Adding context, provenance, or sequences is not an adequate primary novelty claim.
- [DeepLMI's author repository](https://github.com/Hhhzj-7/DeepLMI) documents RNA-FM representations, graph modeling, blind lncRNA/miRNA/both tests, and independent testing. RNA-FM plus a GNN and cold-start evaluation is already a close precedent.
- [MiRInter-Trans, 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC13268801/) predicts miRNA interactions using sequence representations. It is a relevant sequence comparator on compatible pair types.
- [RIME, Nature Communications 2026](https://www.nature.com/articles/s41467-026-68356-w) uses contextual nucleotide embeddings and contact windows for duplex prediction, with evaluation across experimental sources. Its main cohort excludes small RNAs, including miRNAs and snoRNAs. It is not automatically a direct comparator for every NPInter pair.
- [CheRRI, 2024](https://academic.oup.com/gigascience/article-pdf/doi/10.1093/gigascience/giae022/60705088/giae022.pdf) already assesses putative interaction sites using experimental interactome data. A site-classification head is not a new problem by itself.

Comparisons must use a common eligible endpoint and candidate universe. Published scores from unlike cohorts cannot establish our improvement.

## A. Predictions that survive the loss of an entire experiment

**Working title:** *Source-group robustness for scientific knowledge-graph prediction.*

**Plain-language question.** If one experiment is unreliable or unavailable, which predicted interactions still have useful support? Removing one experiment can change many edges together, including copies imported by several databases.

**Proposed technical object.** Construct a graph from evidence witnesses, each linked to an underlying experiment where known. An edge supported by two independent experiments remains available when one is removed. Copies of one experiment are the same witness. Define an admissible family of failures: at most a specified number or cost of source groups, with a separate case for incomplete lineage. Learn a predictor against these coupled changes and bound its ranking margin under every admissible failure.

A first formulation is a fixed-parameter margin bound:

`lower_margin(q, r) = min over admissible source failures F of [score(q, G without F) - score(r, G without F)]`.

This certifies an ordering only if the bound is positive. It does not certify biological truth. A practical algorithm must exploit the overlap between source groups and the graph's dependency structure to avoid enumerating every failure combination. The interesting contribution would be substantially tighter or faster bounds than generic edge-budget certificates, alongside training that preserves useful prediction quality. This formulation is a design target, not a proved result.

**Nearest prior work and novelty boundary.** [Provenance Semirings, PODS 2007](https://www.cs.ucdavis.edu/~green/papers/pods07.pdf) already formalizes evidence lineage. [RGIB, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/435986a8cc3e0667648df5d1c2d55c83-Abstract.html) handles noise affecting both graph inputs and link labels. [Group DRO](https://arxiv.org/abs/1911.08731) optimizes worst-group losses. [Collective graph certification, ICML 2024](https://proceedings.mlr.press/v235/lai24a.html) already exploits shared perturbations. [HDiff, Findings of EMNLP 2025](https://aclanthology.org/2025.findings-emnlp.391/) addresses structured noise in hyper-relational graphs. [RKGE, ESWC 2026](https://borg.kaust.edu.sa/publications/robust-knowledge-graph-embedding-denoising) includes embedding-space robustness certification. [Kelpie](https://www.andrearossi.io/introducing-kelpie/) explains predictions through influential facts.

Therefore, neither robustness, structured noise, certificates, nor evidence deletion is new in isolation. The candidate gap is **ranking under overlapping, lineage-defined source failures with alternative surviving witnesses**. It needs a technical result beyond putting papers into groups and running existing DRO or deletion explanations. This audit did not establish that an existing method already covers that exact formulation, but it remains an open priority question.

**Why it differs from our failed pilot.** The old method tried to infer capture probabilities and improve average AP. This method asks how much a decision depends on a small set of evidence sources, without estimating a latent capture propensity.

**Decisive experiment.** First freeze a predictor and evaluate source removal at inference, then separately evaluate robust training. Use held-out publication/experiment targets. Compare deduplicated ERM, source dropout, edge dropout matched for removed-edge count, regularized group DRO, RGIB, and applicable certificate/explanation methods. Include a sequence-only model: it is automatically invariant to graph deletion and exposes trivial robustness. On small graphs, enumerate failures to check bound soundness; on larger graphs, measure tightness and runtime. Report useful correctly recovered positives with certified ordering, clean retrieval, worst-case retrieval, and certificate coverage jointly.

**Critical scope rule.** A frozen-model certificate does not erase information learned from a deleted training source. Claims about training-source removal require retraining or a separately justified unlearning analysis. Do not label inference perturbation as protection against contaminated training labels.

**Feasibility and stop rule.** The existing evidence ledger is useful, but a PMID is not automatically an independent experiment. Audit underlying accessions and evidence overlap first. Stop if lineage is too incomplete, certificates are nearly always vacuous, or source dropout/group DRO matches the proposed method at the same clean quality and cost. If the sequence-only control wins, the graph-dependent method has not justified its complexity.

**Assessment:** first choice for project fit; moderate unresolved novelty risk; substantial algorithmic work required.

## B. Ranking interactions without pretending observation bias is known

**Working title:** *Partially identified discovery ranking in positive–unlabeled scientific graphs.*

**Plain-language question.** Which recommendations remain reasonable when we do not know how strongly research attention favors some RNAs over others?

**Proposed technical object.** Separate a true endpoint `Y` from its recorded-positive indicator `O`. Under clean positive labels, let `eta(x) = P(Y=1|x)` and `e(x) = P(O=1|Y=1,x)`. Then `P(O=1|x) = eta(x)e(x)`. The product alone generally does not identify its factors. Instead of fitting a single allegedly correct `e`, define externally justified bounds or a sensitivity family for it. Return stable pairwise orderings, or a budget-K shortlist that maximizes its worst-case expected true-positive count across the resulting joint uncertainty set.

The hard part must be **coupled uncertainty**: one source-selection mechanism changes many related pairs together. Independent intervals followed by sorting lower bounds are an essential baseline, not enough for a new paper. A defensible contribution could characterize when source overlap identifies rankings even though probabilities remain unidentified, and give an efficient algorithm for the cases that remain ambiguous. Whether useful assumptions permit such a result is unresolved.

**Nearest prior work and novelty boundary.** Kato et al. already study partial identification and posterior ordering under selection bias ([paper](https://openreview.net/pdf?id=rJzLciCqKm), [author explanation](https://masakat0.github.io/papers/pu-learning-selection-bias.html)). Bekker and Davis already relax constant labeling propensity. [Robust conformal sensitivity analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC9963599/) already considers uncertainty over selection assumptions in another setting. [Marandon, TEST 2024](https://link.springer.com/article/10.1007/s11749-024-00934-w) already addresses link discovery with FDR control. [Du et al., 2026](https://arxiv.org/html/2507.07025v2) covers unstructured missingness under an explicit assumption that the missingness pattern is independent of the network. Its guarantee does not cover arbitrary outcome-dependent observation simply because missing rates are unknown.

Thus neither PU learning, partial identification, nor conformal link selection is new. The surviving opportunity concerns graph-coupled selection uncertainty and useful robust decisions under weaker, stated assumptions. If existing partial-identification methods directly solve it, this is an application paper rather than the intended general methods paper.

**Why it differs from our failed pilot.** The old pilot supplied a class prior and simulated independent capture channels. This proposal exposes the uncertainty in those assumptions and asks which decisions survive it. It does not promise a more accurate estimated propensity.

**Decisive experiment.** Use synthetic networks with known biological labels and controlled source dependence for mathematical validity and regret, then evaluate rankings against genuinely independent assay outcomes where available. Hold the predictor fixed first. Compare nnPU, selection-biased PU, propensity weighting, ordinary lower-bound sorting, and standard robust ranking. Sweep prespecified observation-bias families and prevalence ranges. Report utility versus assumption strength, ranking reversals, and empty or uninformative outputs. Add a second domain with documented observation processes before claiming generality.

**Critical scope rules.** A balanced positive/unlabeled case-control sample does not identify the population recorded-positive probability without sampling correction. The lower-bound identity is not a calibration theorem. Unrestricted observation bias yields weak or vacuous conclusions; assumptions must come from independent information, not test-set tuning. Assay non-detection is not necessarily biological noninteraction. FDR guarantees would be a separate result requiring appropriate labels and assumptions; they are not automatically obtained from robust rankings.

**Feasibility and stop rule.** Start with a small identifiability example and a proof/counterexample before training a new model. Stop if useful bounds require implausibly precise propensities, if all recommendations become indeterminate, or if simple interval sorting performs equivalently. Without independently informative outcomes, limit the empirical claim to simulation and observed-positive recovery.

**Assessment:** strongest theory-oriented alternative; highest risk of uninformative guarantees and insufficient validation data.

## C. Spend computation where it improves a whole batch of predictions

**Working title:** *Adaptive computation with shared costs for relational prediction.*

**Plain-language question.** With a fixed GPU budget, should the system encode another region of one long RNA, evaluate a particular RNA pair more deeply, or stop? Computing one RNA representation may help many pairs at once.

**Proposed technical object.** Model available computations as a dependency graph. An RNA-window embedding is reusable across incident candidate pairs; a pairwise contact computation may require two such embeddings. Costs depend on what is already cached. Optimize the quality of the final batch ranking, with decisions based on the evidence already computed. The technical target is a policy that handles both shared reuse and complementary prerequisites, where a single expensive feature may be useless until a second one is acquired.

This could justify a new optimization or approximation result for a defined problem class, or a learned value-of-computation method with a demonstrable advantage over strong policies. Writing an RL controller or applying uncertainty sampling to windows is insufficient. Diminishing-return assumptions must be proved or tested; complementary prerequisites can violate them.

**Nearest prior work and novelty boundary.** [Thahir et al., 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3504800/) already applies active feature acquisition to PPI prediction. [Ramanan et al., 2023](https://ml-research.github.io/papers/ramanan2023codscomad.pdf) considers acquiring relational features. [Classification with costly features in hierarchical deep sets, 2024](https://link.springer.com/article/10.1007/s10994-024-06565-4) handles structured costly observations. [Learning to select computations, UAI 2018](https://www.auai.org/uai2018/proceedings/papers/269.pdf) already learns computational allocation. RIME already uses sequence/contact windows.

The possible gap is consequently narrow: **batch ranking with shared, cached, prerequisite-dependent computations**, rather than generic active acquisition or windowed RNA encoding. An explicit reduction to an existing acquisition problem is a serious novelty threat and should be sought first.

**Why it differs from our old active-verification idea.** Actions reveal computational features, not hidden biological labels or correct identities. Costs can be measured on hardware. But the same simple-grouping failure mode remains relevant, so the prior negative control must directly influence this design.

**Decisive experiment.** Establish that a more expensive predictor has a worthwhile accuracy advantage on a relevant cohort before learning any policy. Compare prefix-only prediction, uniform windows, all windows, cheap candidate screening plus a fixed expensive reranker, per-pair adaptive computation with ordinary caching, degree/group-size scheduling, and a reusable-computation greedy policy. Every baseline receives the same cache implementation and raw inputs. Measure AP or held-out-positive retrieval versus measured wall-clock/GPU time, including policy overhead, data movement, and feature computation. Report one-off inference and repeated-query amortization separately.

Use a small exhaustively solvable instance for policy regret and a realistic large candidate batch for scaling. Ablate reuse, prerequisites, and partner-dependent utility one at a time. Include a second relational task if targeting a broad AI contribution.

**Feasibility and stop rule.** The project already has sequence data and encoder work, but full-window mean pooling did not consistently help. A richer pair-conditioned computation may help, but that has not been measured. Stop if expensive inference adds no useful quality, if a cached two-stage cascade matches the frontier, or if the gain vanishes after controller overhead. Do not inflate savings by denying caching to baselines.

**Assessment:** most accessible alternative for a compute-focused project; high prior-art overlap and a mandatory value-of-extra-computation gate.

## D. Predict disruption and rescue, rather than only an existing edge

**Working title:** *From observational RNA graphs to generalization across interaction perturbations.*

**Question.** Can a model predict the responses of four related sequence pairs: original/original, mutant/original, original/mutant, and mutant/mutant? A useful model should distinguish mutations that disrupt a measured interaction from compensatory changes that restore it, under a specified assay and context.

**Prior-art collision.** [CopomuS, 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7311995/) already ranks compensatory mutations with IntaRNA and evaluates experimental examples. [SilentMutations](https://pmc.ncbi.nlm.nih.gov/articles/PMC7172452/) already proposes disruptive and compensatory changes. [RNA mutational-effect learning, 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9421044/) predicts higher-order mutation outcomes in an RNA enzyme. Therefore, mutation scoring or rescue design alone is not new.

**Candidate contribution.** Learn transfer from an observational interaction graph to a scarce intervention-response task, with a representation/objective that separates wild-type network popularity from sequence-pair response. Test whether graph supervision improves transfer to unseen interaction families over sequence and thermodynamic predictors. A simple auxiliary loss or synthetic complementarity regularizer is unlikely to clear the novelty bar.

**Decisive test.** Collect measured four-condition outcomes, including failed rescue designs, not only published successful examples. Hold whole parent pairs, homologous families, and experimental sources together. Compare IntaRNA/CopomuS, a sequence predictor, that predictor with graph supervision, and matched shuffled graph supervision. Evaluate assay-normalized response prediction and four-condition ordering; do not mix heterogeneous response scales without an explicit model.

**Stop rule.** Stop if there are insufficient independent measured outcomes, if the apparent gain disappears under family-held-out evaluation, or if training labels and evaluation truth both come from the same thermodynamic simulator. Synthetic rescue data can test software behavior; it cannot establish biological understanding. Rescue failure alone also need not disprove physical pairing because mutations can affect accessibility or other mechanisms.

**Assessment:** meaningful biological alternative, but lower near-term feasibility and a weaker direct fit to the current NPInter labels. More promising with an experimental collaborator; no such collaboration is assumed.

## E. Separate experimental detection from biological context

**Working title:** *Identifiable transport across assays in scientific relationship prediction.*

This refines the earlier association-to-duplex proposal. It is not a fifth wholly independent invention.

**Question.** Can a predictor separate a change in the assay from a change in the cell state, so that transfer targets a well-defined biological or assay endpoint?

**Prior-art collision.** [Lu and Leslie, 2016](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005026) already combine duplex prediction with shared/context-specific AGO preferences. RIME already tests across experimental sources. [The 2023 protein–RNA benchmark](https://pmc.ncbi.nlm.nih.gov/articles/PMC10516373/) demonstrates protocol and cell-context effects. Multitask heads, context embeddings, and a new assay split are therefore insufficient.

**Candidate contribution.** Specify a measurement model with crossed assay-by-context observations or justified anchors, characterize which latent endpoint is identifiable, and predict the held-out assay/context combinations. Assay and cell line cannot be disentangled from data where each assay appears in only one cell line without additional restrictions. This is a feasibility condition, not something an adversarial loss fixes.

**Decisive test and stop rule.** Inventory paired measurements and metadata first. Compare pooled training, assay-specific models, multitask learning, and transfer baselines with equal data. Evaluate a prespecified outcome in held-out crossed cells. Stop if the required overlap is absent or if ordinary multitask learning suffices. Distinguishing direct from protein-mediated association requires evidence that supports that distinction; observational patterns alone cannot establish mediation.

**Assessment:** reserve option with a serious identifiability and data burden.

## What I would reject as primary IJCAI pitches

1. Another RNA-FM/GNN/attention combination without a new capability and a strong common-cohort comparison.
2. A provenance-weighted PU loss whose justification is duplication invariance alone.
3. Hierarchical abstention relabeled as molecular specificity without resolving the direct HSC overlap.
4. Active verification compared only with random, score-first, or resolve-all-first policies.
5. A method advertised as calibrated biological discovery using random unlabeled pairs as verified negatives.
6. Full-length pooling, a newer encoder, or a temporal split as the entire contribution.
7. A claimed causal mechanism inferred solely from graph explanations or mutation scores.

## Shared experimental contract for any surviving direction

These are pre-experiment requirements, not experiments already performed:

1. Write one falsifiable primary hypothesis and one minimum meaningful effect before test access. A: better useful robustness than source dropout/DRO; B: better valid decisions under bounded bias than ordinary partial-identification baselines; C: a better end-to-end quality/cost frontier than cached cascades; D/E: transfer beyond matched sequence/multitask controls.
2. Hold data, candidate universe, predictor capacity where relevant, tuning effort, compute accounting, and evaluation code constant. First isolate the decision rule on frozen scores where possible; separate predictor changes from policy changes.
3. Audit usable cohort sizes, missing metadata, independent sources, and required labels before setting a run matrix. The existing ledger's 4,776 eligible provenance-backed positive pairs are not 4,776 independent experiments.
4. Freeze new development/validation/test allocations by evidence group. Keep all copies, aliases, both orientations, and shared experiment accessions together. Add a distinct family/entity-held-out evaluation when the claim requires it. Prevent target labels from entering topology or source-derived features.
5. Choose split ratios from source-group counts before scores and record actual counts. A connected evidence component may make balanced fractions impossible. Existing inspected partitions are development evidence, not a fresh confirmation set.
6. Prespecify the endpoint, candidate eligibility, negative/unlabeled protocol, and primary metric. AP against observed/unlabeled labels is not population precision. Later publication recovery is an observation endpoint, not proof of biological truth.
7. Use at least three initialization seeds for feasibility and five for a fuller comparison if justified by pilot variability. More seeds do not replace independent biological sources. Determine confirmatory sample size and practical thresholds using development data.
8. Report paired uncertainty at the independent experiment/source level and sensitivity to shared RNA families. Overlapping split seeds do not create independent datasets; few large groups limit inferential claims.
9. Include the simple baseline most likely to explain the mechanism: source dropout for A, interval sorting for B, cached grouping for C, thermodynamic predictions for D, and multitask learning for E. Report null outcomes and computational costs.
10. Save YAML configs, input hashes, evidence mappings, source dates, split manifests, predictions, logs, checkpoints, exact commands, environment, summary.json, and links_report.txt under a new results/runs/<run_name> directory. Preserve prior studies. Follow RNA-FM coverage, seed, logging, testing, and raw-data rules when implementation begins.

## First decision, before another large run

For A, inventory source lineage and implement an exact small-graph reference calculation. Determine whether a conventional source-dropout model and a sequence-only predictor already explain the available performance. Only proceed to scalable bounds and a larger training study if the source-level problem is both real and computationally nontrivial.

For B, write the observation model and construct two observationally indistinguishable worlds with different rankings. Identify what additional assumption/data eliminates the ambiguity. If no defensible assumption does, reject the promise of reliable ranking.

For C, compare cheap and expensive inference on development data with equal caching. If no meaningful quality/cost tradeoff exists, do not build an acquisition policy.

My current choice remains **A**, with **B** if the desired contribution is statistical theory and **C** if measured computational efficiency is preferred. D and E should remain conditional on a data inventory. None warrants a fresh large GPU matrix on the strength of an appealing title alone.

## Representative search trail and remaining audit work

Queries included: RNA-RNA interaction prediction 2025/2026; hierarchical selective classification conformal prediction; knowledge graph identification; positive unlabeled partial identification; selection-biased PU learning; conformal link prediction FDR; conformal sensitivity analysis; provenance source dependence; robust link prediction bilateral edge noise; collective certified graph robustness; source deletion knowledge graph; noisy hyper-relational link prediction; active feature acquisition shared/relational costs; adaptive computation link prediction; rational metareasoning; RNA compensatory mutation prediction; RNA assay transportability; and exact-title follow-ups for the closest papers.

Before asserting methodological novelty in a submission: compare the final algorithm and assumptions line by line with the closest cited methods; inspect their supplements and code; extend backward/forward citation searches around that exact formulation; verify a second appropriate dataset; and repeat the recent-literature search at manuscript freeze. The current audit supports choosing a research question, not writing “the first method” in an abstract.



---

# Appendix 21: docs/rna_candidate_pilot_plan.md

Original file: `docs/rna_candidate_pilot_plan.md`.

# First candidate-discovery pilot — November 3, 2026

Purpose: turn existing saved predictions into an auditable first shortlist of
RNA–RNA association hypotheses absent from the current observed graph and a
broader local NPInter assertion export. This is hypothesis generation, not a
new predictive-performance experiment or proof of biological novelty.

Use all sampled unlabeled test candidate pairs from the three frozen
`rna_cold_training_20261102_v1` partitions. No model retraining, checkpoint
selection, test-metric tuning or new negative sampling. Average genuine-pairing
scores across seeds 11/23/37 within each partition; preserve baseline/shuffled
scores and seed variation. Scores are not calibrated interaction probabilities.

Exclude observed RNA graph edges, any RNA–RNA pair in the broader local
assertions, self-pairs and exact same-name aliases after the existing registry
display-name corrections. This does not resolve every gene/transcript alias.
Record original IDs and stable accessions for every output row.

Rank by within-partition score percentile, followed by mean score, and retain
one representative row per unordered stable-ID pair. A top-20 reading shortlist
has a maximum of three pairs per RNA, applied as a transparent diversity rule;
export all eligible ranked pairs too. Repeated pairs across partitions have
separate raw records; scores from different graph contexts are not averaged.

Provide existing RNA-neighbor and shared-protein context as explanatory paths.
This context is read from the observed full graph after scoring, is not an
additional predictor input, and does not establish direct binding. Preserve
source hashes, candidate provenance, checkpoint/prediction hashes, exclusion
counts, logs, summary.json and links_report.txt under the versioned run.

Check top candidates against accessible literature and databases, including
identifier and miRNA-arm ambiguity. Classify positive published evidence as
already reported; negative searches mean only that evidence was not located
within those searches. Never label absence from this graph as global novelty.

Limit: this is a first pilot from an evaluation-sampled candidate pool. It is
not an exhaustive or prospective screen of all approximately 48 million RNA
pairs. Candidate quality and biological discovery remain unvalidated; follow-up
should define a broader candidate universe and independent evidence checks.



---

# Appendix 22: docs/rna_candidate_pilot_results.md

Original file: `docs/rna_candidate_pilot_results.md`.

# First link-prediction candidate pilot — November 3, 2026

**Correction after the raw-source novelty audit:** the leading
miR-106a–CTD-2651B20.6 pair is already in NPInter as `ncRI-40001062`, PMID
25531890. Its unversioned `NONHSAG016771` accession was missed by the initial
literal-ID screen against `NONHSAG016771.2`. The CASC21 candidate is quarantined
for unresolved sequence identity. The source audit flagged 94 of 3,595 pairs
for prior raw evidence and two more for the CASC21 identity issue.
[The corrected novelty audit](rna_novelty_audit_results.md) supersedes the initial
absence-based interpretation below; the pilot export remains historical evidence.

The previous studies evaluated recovery of known held-out associations and
compared predictors. They did not complete a literature-checked discovery
shortlist. This pilot begins that missing step using saved, verified predictions.

Scanned 3,782 sampled unlabeled candidate records from three partitions. One
same-display-name pair was excluded; 3,781 records remained, representing
**3,595 unique RNA pairs**. A **20-pair reading shortlist** limits any one RNA to
three entries. Every exported pair is absent by exact accession from both the
covered RNA graph and the broader local NPInter RNA–RNA assertion set. A
secondary exact-name alias check found no matching broader-source pair among
the shortlisted entries. Complete alias, transcript and mature-arm resolution
remains unfinished.

All prediction vectors and checkpoints were checksummed; every contributing
checkpoint had passed CPU/GPU replay. The exporter passed its tests, and the
full repository suite passed **412 tests**.

## Initial findings

- **miR-106a–CTD-2651B20.6**, `MI0000113`–`NONHSAG016771.2`, is the first ranked
  entry in this limited pool. Its mean genuine-pairing logit is **4.195**, with
  seed sample SD **0.137**; the baseline mean is **0.043** and shuffled-control
  mean is **−0.439**. Exact-name searches did not locate direct pair-specific
  evidence. **Superseded: raw NPInter evidence subsequently established that this
  association was already catalogued. Do not present it as a novel hypothesis.**
- **CASC21–miR-106a**, `NONHSAG051250`–`MI0000113`, is another shortlisted
  hypothesis without direct evidence located in the initial exact-name search.
  Its genuine-pairing mean logit is **3.553**; baseline and shuffled models score
  it higher (**3.902**, **3.920**). It is not evidence of a pairing-specific gain.
  **Subsequent sequence-reference review quarantined this node's CASC21 identity.**
- **OIP5-AS1–miR-126**, `NONHSAG016639`–`MI0000471`, illustrates a missing local
  association that is **already reported at the gene/miRNA level**. A primary
  study reports the OIP5-AS1/miR-126/PLK2 axis in human SH-SY5Y cells. This is a
  recovery candidate, not a biological novelty claim. Exact accession and arm
  correspondence still requires checking. [Song and Xie, PMID 33161106](https://pubmed.ncbi.nlm.nih.gov/33161106/).
- **CRNDE–miR-485** has already appeared as a computational candidate at the
  gene level in Table 4 of Hu et al. (2019). That is prior prediction, not proof
  of a biological interaction. It should not be presented as a new hypothesis
  without resolving the accession/arm details. [Primary paper PDF, Table 4](https://pdfs.semanticscholar.org/516f/033641976da0b9e4a46ffe1c1cdc788ae24a.pdf).
- **MALAT1–miR-6867** remains unresolved. Both names appear in a published
  computational network figure, but that alone does not establish that its
  exact pair was reported. The figure edges and mature-arm correspondence need
  inspection before any novelty label. [Primary network paper, Figure 7](https://pubs.aip.org/aip/apb/article-pdf/doi/10.1063/5.0252297/20689769/036117_1_5.0252297.pdf).

These comparisons describe outputs of separately trained conditions. They are
not causal explanations for individual pairs. **Scores are logits, not
calibrated probabilities or binding measurements.** Seed-motif matches can
arise by chance; precursor-level labels do not identify a unique mature arm.

## Scope and remaining discovery work

This is a pilot from an **evaluation-sampled candidate pool**, not an exhaustive
screen of all possible RNA pairs or a prospective validation. Ranking uses
within-partition percentiles, retains one representative per unordered pair,
and preserves the raw per-partition records on SSH. Selection of candidate
hypotheses after seeing scores does not create a new held-out performance test.

The shortlist still needs broader alias-aware database and literature review,
biological context and sequence-site inspection. A broader inference screen
should define its candidate universe explicitly. No new biological interaction
has been confirmed. No predicted edge has been inserted into the observed KG.

## Artifacts

- [20-pair shortlist](completed_experiments/rna_candidate_pilot/shortlist.csv)
- [Shortlist with score variation and graph context](completed_experiments/rna_candidate_pilot/shortlist.json)
- [Initial literature-check record](completed_experiments/rna_candidate_pilot/literature_review.json)
- [Exact-name alias check](completed_experiments/rna_candidate_pilot/exact_name_alias_check.json)
- [Export counts and scope](completed_experiments/rna_candidate_pilot/summary.json)
- [Fixed pilot plan](rna_candidate_pilot_plan.md)

Full ranked data and source/checkpoint manifests remain under
`/home/tkadam/rna_remote/results/runs/rna_candidate_pilot_20261103_v1/` on seeklab
and the Git-ignored local `results/runs/rna_candidate_pilot_20261103_v1/`.



---

# Appendix 23: docs/rna_cold_training_plan.md

Original file: `docs/rna_cold_training_plan.md`.

# Label utilization and cold-query training: fixed follow-up

1. **Hypothesis:** More eligible training-side evidence labels and training queries with withheld neighborhoods improve cold-RNA link AP beyond the existing pairing predictor, while genuine pairing still outperforms equally tuned unary and shuffled controls.
2. **Falsification:** No positive original-cohort AP change over the frozen previous ensemble fails to establish a further gain. Lack of consistent gains against controls across the two additional internal partitions weakens generalization. Report every null/negative ablation and partition.
3. **Factors:** A 2x2 factorial uses legacy labels versus all eligible warm evidence labels, and intact versus cold-query-masked training neighborhoods. Preserve the RNA-FM/full-unary/pairing features and existing PairingPredictor architecture. The original partition has4483 eligible warm evidence pairs, but1243 saved supervised pairs; exact retained expansion depends on strict negative availability.
4. **Common structure and candidates:** Start from the existing source protocol. Remove every eligible warm primary-evidence pair from message-passing edges for **both** label regimes. Thus graph topology is identical across label-amount conditions, and extra labels never appear as message edges. Legacy positives/negatives are preserved exactly. Expanded supervision appends strictly matched unique negatives for additional eligible warm positives, excluding all known RNA-RNA positives and every saved train/validation/test negative. Preserve validation/test candidates unchanged. No relaxed matching or synthetic embeddings.
5. **Data appropriateness:** Human sequence-covered RNA graph, source experimental_direct/literature_curated primary labels only. Source tags are not wet-lab certification. Prediction-only positives are excluded from primary supervision and forbidden negatives, but eligible existing warm prediction edges can remain RNA message context. No protein context is used in this study.
6. **Partitions:** Develop exclusively on partition20261117 training/validation, identical to the prior study. Freeze two additional partitions20261119 and20261120 before development; use the same approximate CD-HIT representative cluster grouping and85/5/10 node-group fractions. Compute their train/validation features during preparation but no test features/predictions. These are new internal partitions on a reused corpus, not independent external datasets. The original test was already inspected.
7. **Leakage controls:** Exclude held-out RNA IDs/groups from training graph and candidates. Fit unary feature normalization on warm nodes per partition. Fit pairing-channel normalization on the saved legacy training subset per partition for **all** label regimes, so normalization is held constant in the factorial. All known positives are forbidden negatives. Preserve raw reference, feature, protocol, code, config and checkpoint hashes.
8. **Training-query matching:** Each epoch sample a Bernoulli0.25 mask over warm RNA nodes. Use only training positive/negative query blocks whose shared head is masked. Ensure at least one eligible head in tiny fixtures. Both intact and masked recipes use the same head sampling and optimizer budget. Only the masked recipe removes every message edge incident to the sampled mask before encoding. This exposes the model to a training query with no RNA neighbors, like a cold held-out query. At validation/test use the fixed training graph with held-out IDs absent. No test edges are added.
9. **Baselines and fairness:** Three feature conditions: unary, raw_seed, decoy_seed. Raw pairing was the genuine variant selected by validation in both preceding studies; no post-test switch to excess pairing. Every condition receives exactly the same eight development configurations: two label regimes x two neighborhood recipes x hidden64/128, dropout0.3 fixed from earlier validation. Seeds11/23/37. Adam0.001, two GraphSAGE layers, <=250 epochs, min30, patience30. Seventy-two development fits plus individual smoke tests. No ensemble search in this study.
10. **Selection and gate:** Choose configuration per condition by mean development validation AP, tie-breaking by lower width, legacy labels, then intact recipe. Lock before any new test feature computation. Continue only if raw pairing exceeds the prior frozen ensemble's development validation AP by >0.002 and both equally selected controls by >0.01. Otherwise save a development stop; no additional grid. Save best validation score vectors with checkpoints, not just an AP scalar.
11. **Ablations and replication:** For each partition evaluate all four raw-pairing factorial cells at the selected raw width (secondary ablations), plus each selected control configuration. On the two extra partitions train only these frozen configurations, with checkpoint early-stopping on each partition's validation data but no hyperparameter reselection. This adds36 full fits, for108 planned full fits. Evaluate all partitions only after every required fit completes. The selected raw cell remains primary regardless of other test outcomes.
12. **Metrics:** Primary mean per-initialization AP on each partition's observed/paired-unlabeled candidate set; secondary AUROC and validation-threshold F1. Report each seed and sample SD. Compare original-cohort scores with both frozen prior raw single-configuration and ensemble scores. Different partitions are not directly comparable absolute benchmarks. Report mean of three partition means, with split variability and dependence disclosed; do not pretend nine seed results are independent datasets.
13. **Uncertainty and failure classification:** Predeclare1000 paired query-head-cluster bootstrap replicates, RNG19003, positive/negative blocks together, for selected raw against both selected controls per partition and prior ensemble on the original partition. Descriptive percentile95% intervals omit some shared-tail/source dependence. A stronger additional-internal-gain claim requires positive original-cohort paired changes for all three seeds and an interval above zero versus prior ensemble, plus positive mean changes against both controls on each added partition. Otherwise use the weaker measured finding. Ablations describe factor effects and cannot choose a replacement primary method.
14. **Execution:** Confirm genuine RNA-FM provenance, run repository tests, then independent per-GPU smoke-to-full jobs on all available L40S devices, at most one active job per GPU. Configs drive every fit. Detached queue performs selection, fixed replication and evaluation automatically. No silent CPU fallback or truncation. CPU reference inference is an explicit verification pass, not primary execution.
15. **Artifacts:** New results/runs/rna_cold_training_20261102_v1 directory, immutable plan and selection, saved candidate arrays and per-partition features, logs/history/config/checkpoint/validation scores for every trial, test predictions, checkpoint and CPU/device score replay, per-seed/partition/ablation metrics, bootstrap intervals, source/evidence package and report. Preserve prior positive, negative and failed experiments. Save failures and stop conditions.
16. **Alternative explanations and scope:** More labels, context matching and checkpoint variation are distinct effects; factorial controls identify their contribution within the common graph/sampler. Comparisons to older checkpoints also change graph context and head sampling, so do not attribute the entire historical difference to one factor. GraphSAGE and neighborhood dropout have prior work: [GraphSAGE](https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html), [DropEdge](https://arxiv.org/abs/1907.10903). This is a task-specific training refinement, not invention of graph dropout. No global-priority, calibrated-binding-probability, SOTA, independent wet-lab or external-generalization claim. No proposal changes.



---

# Appendix 24: docs/rna_cold_training_results.md

Original file: `docs/rna_cold_training_results.md`.

# More labels and cold-query training: completed follow-up

Finding: **stronger_internal_improvement**.

On the original cohort, the frozen selected predictor reached **AP 0.77535**, versus **0.75705** for the previous ensemble: **+1.83 AP percentage points**, positive on all three initialization seeds; descriptive 95% interval **[0.49, 3.38] pp**. It uses one width64 network per seed rather than a four-network ensemble per seed.

The study tests two separate factors: additional eligible warm-node evidence labels and masking training-query neighborhoods to resemble cold RNAs. It keeps message topology identical between label regimes, removes every eligible supervised evidence pair from that topology, and holds pairing-channel normalization fixed on the legacy training subset. Each condition receives the same search effort.

## Locked validation choices

- **RNA baseline:** expanded labels / masked neighborhoods / width64; mean development validation AP **0.74643**.
- **Genuine pairing:** expanded labels / masked neighborhoods / width64; mean development validation AP **0.78446**.
- **Shuffled pairing:** expanded labels / masked neighborhoods / width64; mean development validation AP **0.74838**.

Frozen previous raw-pairing ensemble validation AP: **0.76372**. The new raw model must exceed this by >0.002 and both equally selected controls by >0.01 before further test evaluation.

![Study outcome](completed_experiments/rna_cold_training/study_result.png)

## Available supervision and topology

- Partition **20261117**: 4483 eligible warm evidence pairs; legacy 1243 vs expanded 4216 retained labels; 267 additional pairs lack a strict matched negative. Common message graph 37942 edges; validation/test observed pairs 623/977.
- Partition **20261119**: 4841 eligible warm evidence pairs; legacy 1398 vs expanded 4569 retained labels; 272 additional pairs lack a strict matched negative. Common message graph 38604 edges; validation/test observed pairs 500/814.
- Partition **20261120**: 3597 eligible warm evidence pairs; legacy 1010 vs expanded 3371 retained labels; 226 additional pairs lack a strict matched negative. Common message graph 38792 edges; validation/test observed pairs 432/1991.

## Held-out outcomes

- Partition 20261117, **RNA baseline:** AP **0.74838 +/- 0.00229**.
- Partition 20261117, **Genuine pairing:** AP **0.77535 +/- 0.01068**.
- Partition 20261117, **Shuffled pairing:** AP **0.74818 +/- 0.00521**.
- Partition 20261119, **RNA baseline:** AP **0.78939 +/- 0.00390**.
- Partition 20261119, **Genuine pairing:** AP **0.80830 +/- 0.01018**.
- Partition 20261119, **Shuffled pairing:** AP **0.78361 +/- 0.00998**.
- Partition 20261120, **RNA baseline:** AP **0.62203 +/- 0.00368**.
- Partition 20261120, **Genuine pairing:** AP **0.64049 +/- 0.01502**.
- Partition 20261120, **Shuffled pairing:** AP **0.62366 +/- 0.01030**.

Across the three overlapping partitions (mean of partition means +/- sample SD of those means):

- RNA baseline: **0.71993 +/- 0.08723**. This describes split variability, not independent external replication.
- Genuine pairing: **0.74138 +/- 0.08891**. This describes split variability, not independent external replication.
- Shuffled pairing: **0.71848 +/- 0.08401**. This describes split variability, not independent external replication.

## Paired differences for selected genuine pairing

- Partition 20261117 vs **unary**: **+2.70 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.31, 4.06] pp.
- Partition 20261117 vs **decoy_seed**: **+2.72 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.22, 4.04] pp.
- Partition 20261117 vs **prior_ensemble**: **+1.83 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [0.49, 3.38] pp.
- Partition 20261117 vs **prior_single**: **+2.36 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.11, 3.85] pp.
- Partition 20261119 vs **unary**: **+1.89 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [0.64, 3.29] pp.
- Partition 20261119 vs **decoy_seed**: **+2.47 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.19, 3.78] pp.
- Partition 20261120 vs **unary**: **+1.85 AP percentage points**; 2/3 positive seeds; descriptive 95% interval [0.20, 5.99] pp.
- Partition 20261120 vs **decoy_seed**: **+1.68 AP percentage points**; 2/3 positive seeds; descriptive 95% interval [-0.41, 6.35] pp.

**Scope of replication:** additional-partition mean gains are positive against both controls, but individual-seed and interval support is weaker on the harder partition. Specifically: partition 20261120 vs unary: 2/3 positive seeds, lower descriptive bound 0.20 pp; partition 20261120 vs decoy_seed: 2/3 positive seeds, lower descriptive bound -0.41 pp. Do not describe every split/control comparison as conclusive. The large absolute AP variation across partitions also rules out a claim of uniformly high generalization.


All four genuine-pairing factorial cells at the selected width are disclosed as secondary ablations. They cannot replace the validation-selected primary cell after test. Their matched graph and sampler isolate label utilization and query masking; historical comparisons also change topology/sampling, so the entire historical difference cannot be assigned to a single factor.

## What the factorial comparison explains

- Partition 20261117: adding cold-query masking to expanded-label training changes AP by **+2.71 points**, with 3/3 positive seeds at the same width and graph.
- Partition 20261119: adding cold-query masking to expanded-label training changes AP by **+2.82 points**, with 3/3 positive seeds at the same width and graph.
- Partition 20261120: adding cold-query masking to expanded-label training changes AP by **+2.51 points**, with 3/3 positive seeds at the same width and graph.

Full conditional effects for both factors are exported in [factorial_effects.csv](completed_experiments/rna_cold_training/factorial_effects.csv). Masking with only the legacy label set does not improve every partition, so the result supports the combined recipe rather than a universal standalone masking benefit.


## Method, verification and limits

Every epoch samples a mask over warm nodes (fraction0.25) and keeps positive/negative query blocks with a masked head. Both recipes use these same blocks. The masked recipe additionally removes all message edges incident to the sampled mask; the intact recipe retains the common graph. Features, model architecture, optimizer budget and head-sampling rule are shared. The fixed graph already excludes validation/test RNA nodes. No protein features or fabricated embeddings are introduced.

The original partition test was previously inspected. The two extra partitions were fixed before development, and only frozen configurations are repeated there. They still reuse the same corpus and overlapping RNA/source evidence; they are not external independent confirmation. CD-HIT groups are representative prefix-sequence clusters, not guaranteed family/homology disjointness. Source tags are not independent wet-lab certification; negatives are unlabeled; AP on matched balanced candidates is not all-pairs precision or classification accuracy.

Training ideas have established antecedents: [GraphSAGE](https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html) and [DropEdge](https://arxiv.org/abs/1907.10903). The project-specific contribution remains mature-miRNA evidence integration with controlled ncRNA link learning; no claim to invent neighborhood dropout or establish global novelty.

Audit: **108 full fits and individual smokes checked**, **54 final prediction sets independently recomputed**, **381 repository tests passed**. Selected checkpoints are replayed against saved canonical validation scores, a fresh device reload and an explicit CPU reference at score atol=rtol2e-5. Source, plan, split, model and selection hashes are preserved.

- [Audited result](completed_experiments/rna_cold_training/audited_results.json), [all fits](completed_experiments/rna_cold_training/training_trials.csv), [locked selection](completed_experiments/rna_cold_training/selection.json), [evidence manifest](completed_experiments/rna_cold_training/evidence_manifest.json), [source and prediction archive](completed_experiments/rna_cold_training/verified_evidence.zip).
- [Fixed experiment plan](rna_cold_training_plan.md), [original positive pairing study](rna_pairing_results.md), [previous ensemble study](rna_pairing_ensemble_results.md). Prior negative/failed studies are retained. Your proposal remains unchanged.



---

# Appendix 25: docs/rna_compositional_direction_20261104.md

Original file: `docs/rna_compositional_direction_20261104.md`.

# New direction: compositional generalization of RNA recognition

**Superseded by the subsequent novelty gate on November 4, 2026:** this proposal
fails promotion as currently specified. The ingredients overlap prior methods
and a distinct algorithm remains undefined. See
[the decision and five replacement hypotheses](novelty_gate_and_five_alternatives_20261104.md).
The original brief below is preserved as research history; no model was trained.

Decision date: November 4, 2026. Status: **recommended for a bounded feasibility pilot, not an established novel method or supported IJCAI claim**. No predictor was trained during this search.

## Recommendation

Investigate whether a model trained on natural miRNAs can predict the binding preferences of engineered miRNAs assembled from familiar sequence regions. The central question is whether learned interaction rules transfer when their components are recombined or repositioned.

This changes the scientific endpoint from database-edge recovery to quantitative recognition in controlled biochemical experiments. It avoids making another improvement claim on our repeatedly inspected NPInter partitions. It also gives us a meaningful low-cost baseline: reconstruct the published mechanistic prediction from training molecules before building a larger model.

The user prefers to retain the existing knowledge graph when useful, but permits a broader RNA direction. Retain the KG as the evidence and candidate-navigation layer. Its predictive contribution is a separate optional hypothesis; do not force it into the core method or rename a molecular structure graph as reuse of our existing KG.

## Why this candidate survived the search

The public study contains three natural guides and four engineered variants, including reciprocal seed/3-prime-region chimeras and positional shifts. Its authors already demonstrate modular effects and fit pairing/offset/mismatch models. Thus discovering modularity, using these variants, or fitting that same model would be replication, not our novelty. The opportunity to investigate is **predictive transfer to withheld combinations without fitting their responses**, with a method that improves on direct recombination of the established factors. [McGeary et al., eLife 2022](https://elifesciences.org/articles/69803).

The availability check is concrete. Downloaded eight affinity-estimate tables and two native-guide coefficient tables from [GEO GSE174715](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE174715). Metadata lists 56 sequencing samples and 94 supplementary files. Each downloaded table has an identifier, MLE, LowerCI and UpperCI. The eight affinity tables contain 258,675 data rows before filtering, including overlapping sites and a second let-7a purification. They represent seven guide sequences, not 258,675 independent biological experiments. Affinities are inferred from experimental counts, not individually measured dissociation constants for every row.

The inspected labels are relative affinity estimates, not organism-level interaction truth, expression effects or mutation-rescue outcomes. Site counts remain downloadable but were not downloaded in this inventory. No label-quality, site-reconstruction or split-coverage gate has yet passed.

## What could become the methods contribution

Working question: **Can reusable sequence-interaction factors predict recognition after their sequence context changes, while retaining the coupling terms needed when simple recombination fails?**

A candidate model would share functions of paired nucleotide identity, pairing position, mismatch and offset across guides; marginalize over permitted alignments; and learn only the additional couplings justified by training data. For example, a structured model can score alternative binding configurations and combine their contributions rather than compressing the entire RNA into one pooled vector. These are design ingredients, not newly invented techniques.

The potential technical contribution would have to be a specific transferable representation or learning constraint that succeeds on withheld compositions where the published factor model, comparable generic sequence models, and existing mechanistic-learning methods fail. A standard factor model plus a residual network is not sufficient by itself. Do not call fitted factors identifiable molecular energies without a separate argument.

This is related to the broad biological motivation of the retired mutation idea, but does **not** revive its claim: there is no KG-to-mutation transfer hypothesis, no four-outcome rescue endpoint, and no synthetic oracle substituting for experimental outcomes. The new object is generalization across measured sequence compositions.

## Novelty audit and hard objections

**Biochemical factorization is already known.** The originating paper is the strongest objection and first baseline. Target-specific coefficient files would leak held-out measurements; reconstruct transfer from native training guides only. Published figures are background knowledge, so this is a retrospective benchmark, not a prospective biological discovery.

**Sequence-based affinity and repression prediction already exist.** The McGeary 2019 CNN is a required quantitative comparator where its input and target definitions apply. scanMiR packages this biochemical prediction framework; a different encoder alone is not a contribution. [scanMiR, 2022](https://academic.oup.com/bioinformatics/article/38/9/2466/6533438).

**Modern miRNA predictors are strong competing explanations.** miRBind2 includes binding-site and repression predictors with released code/models; MiRformer predicts interactions and sites. Both must be considered on compatible inputs. Their classification or repression scores cannot be reported as calibrated affinity estimates without training-only calibration. Record model versions and training-data overlap before any zero-shot claim. [miRBind2 author repository](https://github.com/BioGeMT/miRBind_2.0), [MiRformer primary article](https://pubmed.ncbi.nlm.nih.gov/42412822/).

**Compositional evaluation in RNA is not new.** mRNABench already studies it for mRNA representations. Merely replacing a random split with a compositional split is not a sufficient general AI contribution. Our proposed distinction is measured two-molecule recognition with explicit engineered recombinations, not the concept of compositional testing. [mRNABench author repository](https://github.com/morrislab/mRNABench), [primary preprint](https://www.biorxiv.org/content/10.1101/2025.07.05.662870v1).

**Mechanistic networks and higher-order couplings are established.** MAVE-NN handles sequence-to-phenotype maps and measurement nonlinearities; MoCHI fits mechanistic and epistatic models, including RNA examples. Compare compatible additive and pairwise forms; sparse couplings, interpretability or a thermodynamic layer cannot be claimed as new alone. [MAVE-NN](https://link.springer.com/article/10.1186/s13059-022-02661-7), [MoCHI](https://link.springer.com/article/10.1186/s13059-024-03444-y).

**Verdict:** data availability is supported; experimental usefulness and methodological novelty remain unverified. This search found a testable question, not a clear priority claim. A full code/theorem comparison is still required if the pilot produces a signal. Seven guides from one study cannot establish broad molecular generalization.

## Other directions screened out

- **Popularity-free partner assignment.** Comparing two pairings of the same endpoints cancels additive endpoint scores, but conditioning away degree heterogeneity has a classical precedent in tetrad logit. Modern entity-balanced evaluation and training also directly address shortcut reliance. Useful control, weak standalone novelty. [Graham, Econometrica 2017](https://bryangraham.github.io/econometrics/downloads/publications/Econometrica_v85n4_2017/BSG_Econometrica_v85n4_2017.pdf), [UnbiasNet study, 2026](https://doi.org/10.1093/bib/bbag376).
- **A new RNA shortcut benchmark.** miRBench already targets miRNA frequency class bias, and negative-set construction has dedicated benchmarking. An additional balanced dataset alone is insufficient. [miRBench, 2025](https://academic.oup.com/bioinformatics/article/41/Supplement_1/i542/8199406), [negative-generation benchmark, 2024](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1012385).
- **Pair-conditioned long-RNA windows.** RIME already predicts duplex contact windows. We also lack a consistent advantage for our existing expensive window branch. A new pooling/attention block is a weak next investment. [RIME, 2026](https://www.nature.com/articles/s41467-026-68356-w), [local five-idea results](rna_five_ideas_results_20261104.md).
- **Generic RNA affinity prediction with language models.** There are already sequence/structure affinity methods, such as CoPRA and ZeroFold for protein-RNA binding. Changing the molecular pair type or attaching our KG does not itself establish novelty. [CoPRA author repository](https://github.com/hanrthu/CoPRA), [ZeroFold preprint](https://arxiv.org/abs/2603.23583).

These rejections concern the broad pitches, not every possible future contribution in those areas. The audit used primary papers, proceedings, author repositories and GEO. Some pages were inaccessible through browser retrieval; the GEO text endpoint was read directly. Search-result publication labels were not used as authoritative dates. This was a targeted audit, not a systematic-review claim.

## Bounded pilot plan

This is a design brief. Freeze the executable YAML, parser rules and split manifests after the data-eligibility inspection, before fitting or comparing any model. Do not silently relax these gates after results arrive.

1. **Hypothesis and variable.** Sharing a structured recognition rule across sequence components improves affinity ordering on withheld guide recombinations relative to the strongest training-selected baseline. The independent variable is the interaction representation/constraint, with identical labels and split membership.
2. **Data gate.** Reconstruct the exact guide and target-site architecture for each usable record from the author definitions. Verify orientation, mismatch encoding, relative-Kd normalization, confidence limits, duplicate aggregates, detection limits and replicate dependence. Require at least 100 usable architecture groups in each reciprocal chimera with their constituent categories covered in training. This threshold is a practical pilot gate, not a power calculation. If reconstruction or adequate support fails, stop before training.
3. **Splits.** Train on the three native guides. Select models using grouped held-out architecture combinations within those guides. Both reciprocal chimeras and the two shifted guides remain entirely excluded from fitting and selection. Keep overlapping target architectures, duplicate count aggregates and purification replicates together. Reserve the second let-7a purification for a measurement-consistency diagnostic, not another independent test domain.
4. **Leakage controls.** Never use engineered-guide fitted coefficients, target-derived alignment preferences, target-label normalization fits or their graph edges as training features. Deduplicate by reconstructed sequence/architecture rather than table identifier alone. Audit foundation-model exposure and supervised overlap. This is intended transfer of known components, so a blanket removal of all component overlap would change the question; report component exposure explicitly.
5. **Baselines.** Training-only recombination of the original factor model; additive and pairwise models; a small one-hot pair CNN with matched search budget; thermodynamic pairing where compatible; and applicable frozen/published sequence predictors with train-only calibration. Include MAVE-NN/MoCHI formulations when their input requirements are met. Reproduce expected training/native-guide behavior before trusting a comparison.
6. **Primary metric.** Spearman correlation between predicted and experimental log relative Kd, computed separately for each reciprocal chimera and macro-averaged. Preserve direction: lower Kd means stronger binding. Shifted guides are a separate prespecified stress test. Quantitative log-Kd error is secondary only if reference scales are demonstrably comparable; do not fit an intercept on test labels to improve it.
7. **Pilot continuation gate.** At least +0.10 macro Spearman over the strongest validation-selected comparator, positive improvement on both reciprocal chimeras, and no more than 0.05 mean-correlation loss on the two shifts. These are deliberately chosen screening thresholds, not predicted outcomes. A gain against a weak CNN but not the factor baseline fails.
8. **Ablations.** Remove learned coupling terms; remove alignment marginalization; compare equally sized unstructured pair models; shuffle donor-to-component correspondence while preserving length/composition; and inspect support-matched performance. A gain explained entirely by capacity or donor identity does not support the mechanism.
9. **Seeds and compute.** Five initializations (11, 23, 37, 53, 71) for stochastic models; fixed architecture folds and equal validation trial counts. Fit linear/factor baselines on CPU first. Neural work begins only after schemas, baseline transfer and nontrivial headroom are verified. No RNA-FM training or new GPU job was launched in this search.
10. **Uncertainty and failure.** Report each guide, initialization and architecture-group result. Bootstrap architecture groups only as conditional within-study uncertainty; two chimeras cannot support a population-level generalization interval. Check consistency against the repeat purification and inspect uncertain/censored labels separately. If the existing model already transfers well, or new gains disappear under support matching, retire this methods pitch.
11. **Artifacts.** Save config, source/code hashes, mapping decisions, eligibility exclusions, training-only statistics, grouped splits, checkpoint selection, predictions, metrics and exact commands under a fresh results/runs directory, with summary.json, links_report.txt and logs. Preserve all negative runs.
12. **Paper gate.** Even a successful pilot requires a distinct algorithmic contribution plus a separately acquired experiment or substantially different molecular system. Another split of these seven guides is not external validation. Do not promise IJCAI readiness from this dataset alone.

## How the existing KG is retained

Use the existing graph to connect eligible natural miRNAs and their supported candidate partners to sequence, identity and publication evidence. If the binding model passes its biochemical gate, candidate pages may show its site-level score as an explicitly experimental hypothesis alongside the existing evidence. Mapping synthetic guides onto natural KG nodes is inappropriate. AGO-mediated affinity measured in vitro is not automatically a calibrated score for every ncRNA pair or evidence of repression.

A later predictive KG extension would compare the same sequence model with and without training-only KG context, plus degree-only and degree-preserving randomized-graph controls, on compatible natural-RNA endpoints. Remove target evidence and overlapping publication records before embedding. Keep this optional until suitable evaluation data exist. If there is no benefit, the KG remains a useful project artifact without being claimed as the source of predictive improvement.

## Saved source check

- Config: [rna_composition_source_audit.yaml](../configs/rna_composition_source_audit.yaml).
- Acquisition helper: [audit_composition_sources.py](../tmp/audit_composition_sources.py).
- Receipt: [summary.json](../results/runs/rna_composition_source_audit_20261104_v1/summary.json); hashes, filenames, byte counts and table shapes are recorded.
- Raw downloads: ignored data/raw/rna_composition_source_audit_20261104_v1. No raw data were committed.
- Completed: source acquisition and shape inspection, literature audit, proposed falsification plan. Pending: eligibility parsing, baseline reconstruction, all model experiments and external validation.

The initial SuperSeries supplementary-directory request returned 404 because the files live under its SubSeries. A metadata-display attempt also failed on Windows console encoding, then succeeded with UTF-8 output. The final saved source audit downloaded all 11 requested items successfully. No prediction-performance result is implied by that status.



---

# Appendix 26: docs/rna_encoder_comparison_plan.md

Original file: `docs/rna_encoder_comparison_plan.md`.

# Frozen RNA encoder comparison — November 3, 2026

Hypothesis: replacing frozen RNA-FM features with RiNALMo or RNAErnie features
improves RNA–RNA cold-node link prediction, measured by paired held-out average
precision (AP), under the same downstream training and candidate protocol.

The hypothesis fails for an alternative if its mean paired AP change is zero or
negative. A positive point estimate alone is inconclusive when its descriptive
query-cluster bootstrap interval includes zero or partition results disagree.

## Fixed comparison

- Encoders: RNA-FM, RiNALMo giga-v1, and the already downloaded RNAErnie checkpoint.
- Cohort: the same 9,835 sequence-covered RNAs, explicitly aligned by original
  node IDs; require finite, complete, checksummed embeddings for every encoder.
- Primary treatment: first 1,022 nucleotides. Secondary treatment: existing
  overlap-corrected full-sequence windows (length 1,022, stride 768). Compare
  encoders within each treatment; compare treatments within each encoder.
- Use the exact saved protocols, matched unlabeled candidates, message edges,
  unary composition, RNA types, pairing channels, and mature-RNA flags from
  `rna_cold_training_20261102_v1`. No disease labels or protein edges are added.
- Use its validation-selected expanded-label, masked-neighborhood recipe,
  genuine pairing channel, two-layer mean GraphSAGE, hidden width 64, dropout
  0.3, Adam learning rate 0.001, at most 250 epochs, minimum 30, patience 30.
  Architecture and tuning budget are fixed across encoders. Input projection
  parameter counts necessarily vary with encoder dimension; record them.
- Initialization seeds: 11, 23, 37. Saved partitions: 20261117, 20261119,
  20261120. This produces 54 full fits and 54 individual smoke tests.
- Fit normalization using warm training nodes only. Preserve all other input
  columns exactly. Checkpoint selection uses validation AP only; freeze all
  completed checkpoints in a selection manifest before any new test scoring.
- Recompute validation predictions, replay each selected checkpoint on GPU and
  CPU with different scoring batch sizes, and calculate test AP and AUROC from
  saved predictions. Compare the RNA-FM prefix baseline with historical scores.
- Report each seed, mean and sample SD within each partition, paired changes
  against RNA-FM, and 95% descriptive query-head-cluster bootstrap intervals
  (1,000 replicates). Do not treat seeds/partitions as independent datasets.

## Integrity and limitations

Exact train/validation/test pairs are reused rather than resampled. Existing
protocol auditing must pass; supervised evidence pairs are excluded from message
topology and validation/test query nodes are excluded from training topology.
Original sequence clusters are representative prefix clusters, not proof of
family or full-sequence homology separation. Full-window features may expose
homology beyond those prefixes; disclose this limitation.

The original test results have already been inspected. All three partitions
reuse the same corpus and overlapping sources. This is an exploratory internal
comparison, not an external confirmation or biological validation. Missing
database links are unlabeled candidates, not confirmed biological negatives.
Frozen encoders have different pretraining corpora, sizes, and possible corpus
overlap; this study compares representations, not equal pretraining compute.

Keep all null/negative outcomes. Inspect row alignment, checksums, normalization,
checkpoint replay, seed variation, and partition sensitivity before accepting
an improvement. Do not retune after inspecting test results.

Save versioned YAML, this plan, source/input/embedding hashes, resolved job
settings, GPU identity, commands, smoke/full logs, histories, checkpoints,
predictions, frozen selection, metrics, and replay receipts beneath
`results/runs/rna_encoder_comparison_20261103_v1/`. Preserve historical runs and
failed extraction attempts. Observe the existing 20 GB shared-disk reserve.

RiNALMo compatibility repair: its official attention implementation expects four
`unpad_input` outputs, while the installed FlashAttention release adds a fifth
used-sequence-length output. A process-local adapter retains the first four
outputs, preserving the official attention kernels and pretrained weights.
Source references: https://github.com/lbcb-sci/RiNALMo/blob/main/rinalmo/model/attention.py
and https://github.com/Dao-AILab/flash-attention/blob/v2.7.4.post1/flash_attn/bert_padding.py.
The adapter hash is recorded in every new RiNALMo extraction receipt.



---

# Appendix 27: docs/rna_encoder_comparison_results.md

Original file: `docs/rna_encoder_comparison_results.md`.

# RNA encoder comparison — completed November 3, 2026

All runs completed on `seeklab`, independently of the local PC:

- RNA-FM, RiNALMo giga-v1 and RNAErnie.
- The same 9,835 RNAs, three saved partitions and three initialization seeds.
- Two treatments: 1,022-nucleotide prefix and full-sequence window pooling.
- 54 full fits, 54 smoke tests and 54 CPU/GPU checkpoint replays.
- Independent AP recalculation and artifact audit passed; all 410 repository tests passed.

**Neither alternative consistently improved on RNA-FM under the fixed downstream
recipe. Keep RNA-FM as the project's main encoder.** This is an internal,
exploratory comparison, not a claim that RNA-FM is universally the best encoder.

For the primary prefix comparison, mean held-out average precision across three
initialization seeds was:

- Partition 20261117: RNA-FM **0.77733**, RiNALMo **0.76539**, RNAErnie **0.74934**.
- Partition 20261119: RNA-FM **0.80643**, RiNALMo **0.81007**, RNAErnie **0.78542**.
- Partition 20261120: RNA-FM **0.64026**, RiNALMo **0.64089**, RNAErnie **0.63753**.

RiNALMo's small positive estimates on the latter two partitions have descriptive
bootstrap intervals crossing zero. Full-sequence windows did not produce a
consistent advantage either.

The RNA-FM control was retrained from the new extracted inputs. Its results are
not identical to the historical baseline: the largest individual-seed AP change
was 0.01459, despite small normalized-feature differences. These changes are
recorded in the evidence and are not claimed as a new improvement. Encoder
comparisons above use the new matched RNA-FM control throughout.

![Held-out AP by encoder, partition and pooling treatment](completed_experiments/rna_encoder_comparison/encoder_comparison.png)

[Full report with variation and paired intervals](completed_experiments/rna_encoder_comparison/report.md),
[verified results](completed_experiments/rna_encoder_comparison/verified_results.json),
[audit receipt](completed_experiments/rna_encoder_comparison/audit.json),
and [per-seed results](completed_experiments/rna_encoder_comparison/per_seed.csv).

Remote run: `/home/tkadam/rna_remote/results/runs/rna_encoder_comparison_20261103_v1/`.
Checkpoints, prepared features, logs, predictions, configuration and manifests
remain there. A local evidence archive is saved under
`docs/completed_experiments/rna_encoder_comparison/verified_evidence.zip` and is Git-ignored.
Its SHA-256 is `e222a48dd92951911d5e66c55ce8fd665e1e115f94698094287495a269973891`.



---

# Appendix 28: docs/rna_five_ideas_results_20261104.md

Original file: `docs/rna_five_ideas_results_20261104.md`.

# Five research ideas: pilot results and claim assessment

November 4, 2026. **None of the five broader research claims is currently established.** The source-robustness structural prototype and the full-window branch failed their planned practical gates. Observation-bias optimization has a positive result only under constructed assumptions. Mutation transfer and assay/context transport could not reach a performance test because the checked sources lack the required outcome/design information.

This completes the feasible pilot and data checks, not five full neural-method studies. No new GPU model was trained. SSH to `seeklab` timed out; local CPU mechanism tests, source reconstruction, and archived prediction replays were used explicitly. It would be inaccurate to describe any of these as a successful IJCAI method or a verified biological discovery.

## Evidence and execution

- Design: [frozen test plan](rna_five_ideas_test_plan_20261104.md).
- Executed configuration: [rna_five_ideas_v2.yaml](../configs/rna_five_ideas_v2.yaml).
- Run: `results/runs/rna_five_ideas_20261104_v2/`.
- [Run summary](../results/runs/rna_five_ideas_20261104_v2/summary.json), [input/code manifest](../results/runs/rna_five_ideas_20261104_v2/manifest.json), and [artifact verification](../results/runs/rna_five_ideas_20261104_v2/verification.json).
- [Source download receipts](../results/runs/rna_five_ideas_20261104_v1/source_receipts.json). Four official NPInter dumps, the primary CopomuS article XML, and RIME release metadata were retrieved. ZIP/gzip magic was checked rather than assuming NPInter's `.gz` files are gzip streams.

The first attempt was preserved as failed: its 3,000-example guard excluded an archived partition containing 3,982 examples. Version 2 raises that resource guard to 5,000, retains all examples, and leaves hypotheses, policies, seeds and success thresholds unchanged. Its smoke and full feasible stages completed. This was an execution repair, not selection of a more favorable cohort.

The source preparation scanned **2,733,193 records** and retained **8,292 eligible publication-backed ncRNA pairs**. It excluded the configured quarantine and pairs touching conflicting RNA-type identifiers. These counts refer to a newly reconstructed, literal-identifier cohort, not the earlier sequence-covered 4,776-pair pilot. Alias adjudication, sequence-family independence and historical temporal freezing were not established here. Metrics must not be compared as a common leaderboard with earlier runs.

## 1. Source-group robustness

**Verdict: the tested structural prototype is UNSUPPORTED; the broader learned-method claim remains UNVERIFIED.**

Implemented a source-aware common-neighbor lower score that preserves an edge when another publication witness survives. Compared it with common neighbors, degree-product ranking, and a label-independent constant/tie control. Each of three publication-separated partitions was tested under thirteen scenarios: the original graph, deletion of each of its six largest publication witnesses, and deletion of six seeded random other witnesses. The worst result across these scenarios is a finite stress-test minimum, not a universal worst-case retrieval guarantee.

At K=20, worst-evaluated observed-positive recovery was:

- Partition 20261104: source-aware **4.487%**, common neighbors **4.487%**, degree-product **6.090%**.
- Partition 20261105: source-aware **2.989%**, common neighbors **3.261%**, degree-product **5.435%**.
- Partition 20261106: source-aware **2.186%**, common neighbors **2.186%**, degree-product **5.191%**.

The source-aware score improved in **0/3 partitions**. Its mean difference from common neighbors was **−0.091 percentage points**, below the planned +1-point gate. Scores were often zero, exposing limited graph signal rather than evidence for useful robust prediction. The constant control was comparable to the source-aware ranking in these stress minima.

The mathematical implementation behaved as intended on ten reference conditions: five generated graphs with one- and two-source failure budgets. All bounds were sound against complete enumeration; the one-source lower bound was exact. This supports the narrow implementation property. It does not establish a new certificate for a trained GNN, comparative novelty, or biological truth. Publication IDs are also proxies for evidence groups; they were not independently adjudicated as separate experiments.

The pilot stops at a negative structural mechanism result. Source-dropout training, group DRO, a sequence-only comparator, learned-model certificates, and independent experiment replication remain untested. Equal-edge-count random perturbations were not executed. The result is consequently insufficient for the stronger methods claim, regardless of bound correctness.

Evidence: [partition metrics](../results/runs/rna_five_ideas_20261104_v2/A/20261104/metrics.json), corresponding folders for 20261105 and 20261106, and the `A_reference` field in the run summary.

## 2. Ranking under uncertain observation bias

**Verdict: conditional optimization behavior is SUPPORTED WITH CAVEAT; reliable RNA-discovery ranking remains UNVERIFIED.**

Evaluated 200 finite-world problems: five seeds × twenty problems × two uncertainty families. Every method received the same observation probabilities, source memberships and shortlist budget. Compared exact maximin selection with recorded-positive ranking, mean-world ranking and sorting marginal lower bounds.

Under the deliberately coupled model, the exact optimizer improved worst-case expected positive yield per selected item over marginal lower-bound sorting by **0.04254**, or **4.254 percentage points** on that expected-yield scale. Under rectangular uncertainty, the improvement was zero up to floating-point precision, as expected: lower-bound sorting was already optimal.

All 200 optimizations were checked independently by exhaustive evaluation of **1,820 possible four-item subsets per problem**. Thus the optimization result is real for the specified finite worlds. Its advantage depends on the constructed coupling: exactly one source group has low capture propensity in each coupled world. The data did not identify that assumption. An existing generic robust optimizer can exploit the same information; this experiment does not establish methodological novelty.

A separate two-world counterexample had identical recorded-positive probabilities but reversed true interaction rankings. It demonstrates why unrestricted observation bias cannot be resolved from recorded positives alone.

The archived nnPU sensitivity diagnostic was also recomputed across all fifteen old partition/initialization combinations. Changing the supplied prior among 0.3/0.5/0.7 gave a mean AP range of **3.384 percentage points**; on average only **4.93 of the top twenty candidates** appeared under all three priors. This is old-model sensitivity, not evaluation of the new selection rule. The saved verification permutation was applied before aligning labels to model scores.

This idea has a valid conditional mechanism, but no identified RNA probabilities, population calibration, external outcome evaluation, new identifiability theorem, or demonstrated new algorithm. It cannot currently support the broader claim.

Evidence: [finite-world results](../results/runs/rna_five_ideas_20261104_v2/B_worlds.json), [observational-equivalence example](../results/runs/rna_five_ideas_20261104_v2/B_nonidentifiability.json), [exact subset checks](../results/runs/rna_five_ideas_20261104_v2/verification/B_exhaustive_checks.json), and [archived sensitivity](../results/runs/rna_five_ideas_20261104_v2/B_archived_sensitivity.json).

## 3. Shared adaptive computation

**Verdict: the tested full-window branch is UNSUPPORTED as a consistently better expensive predictor; the proposed general computation policy remains UNVERIFIED.**

Recomputed the nine matched RNA-FM prefix/full-window model comparisons against their archived labels. Full minus prefix AP, averaged over three initialization seeds within each partition, was:

- Partition 20261117: **−2.575 percentage points**.
- Partition 20261119: **+1.101 percentage points**.
- Partition 20261120: **−0.100 percentage points**.

The mean was **−0.525 percentage points**, with a positive mean in only one of three partitions. It failed both the +1-point mean-gain requirement and the two-positive-partitions requirement. These partitions were previously inspected; this is a development gate, not a new external confirmation.

Also ran **108 shared-node acquisition replays**: nine matched model pairs × three budgets × four policies. Expensive pair scores became available only after both endpoints were acquired. Uncertainty scheduling, group-size scheduling, a cheap-score cascade and random scheduling received identical caching and node budgets. Policy choices never received expensive scores or test labels.

At each tested budget, every policy's mean AP change from prefix-only prediction was negative. This supplies no overall advantage for deploying the existing full-window branch selectively. It does not rule out a different pair-conditioned computation.

The replay used one proxy cost unit per RNA and archived scores from separately fitted models. It did not execute partially acquired window embeddings, measure actual GPU savings, or retrain a predictor that handles mixed feature availability. A real end-to-end speed/quality claim is therefore unverified. All eighteen relevant saved checkpoint hashes, the nine AP comparisons and all 108 visibility/cost/score replays were checked.

Evidence: [matched-model values](../results/runs/rna_five_ideas_20261104_v2/C_matched_models.json), [acquisition replay metrics](../results/runs/rna_five_ideas_20261104_v2/C_acquisition_replay.json), and saved per-replay arrays under `C/`.

## 4. Mutation disruption and rescue

**Verdict: UNVERIFIED because the checked labels are insufficient; no graph-transfer model was trained.**

Parsed the primary CopomuS article's mutation-design tables. They contain **59 parent-pair designs across fourteen sRNA families**. However, these are published successful designs, not a table of four measured response values per design with unsuccessful-rescue outcomes.

The source itself discusses the lack of unsuccessful/comparable experimental outcomes as a limit on ranking evaluation. See [CopomuS, Section 5 and Appendix A](https://pmc.ncbi.nlm.nih.gov/articles/PMC7311995/). The retrieved examples are bacterial sRNA–mRNA interactions; direct transfer from our human ncRNA graph is also not an established eligible setup.

The design-count screen passes, but the measured-outcome screen fails. No thermodynamic energies were substituted for experimental measurements. This does not show that the biological idea fails; it means the tested source cannot establish the proposed graph-to-intervention advantage. Other primary experimental datasets remain a possible future route.

Evidence: [mutation inventory](../results/runs/rna_five_ideas_20261104_v2/D_mutation_inventory.json) and the checksummed primary XML receipt.

## 5. Separating assay effects from cell context

**Verdict: UNVERIFIED; the checked metadata did not meet the prespecified paired-design screen, and no transport model was fitted.**

The eligible NPInter ledger contains **2,231 distinct method-annotation/context cells**, involving 936 method strings and 1,662 context strings. These form 545 disconnected components. The additive incidence design has rank 2,053. These counts are annotation groups, not verified counts of independent assays or distinct biological states.

Although aggregate metadata contain 1,076 two-by-two rectangles, **zero individual RNA pairs had a complete two-assay/two-context rectangle**. Only 197 pairs had more than one annotated method/context cell. Thus aggregate crossings do not supply the repeated measurements required by this pilot's conservative thirty-pair screen. That screen is a feasibility choice for this proposed setup, not a theorem that every possible transport model requires thirty crossed pairs.

The checked records also lack systematic measured non-detections and quantitative responses. Treating absent database rows as assay failures would invent outcome labels. RIME release metadata were retrieved and inventory-checked; its 70 MB dataset archive and neural models were not run as a substitute for the missing paired outcome cohort.

The design/connectivity routines distinguish confounded and fully crossed fixtures correctly, but that software property cannot establish latent biological identifiability or predictive transport performance.

Evidence: [assay-design inventory](../results/runs/rna_five_ideas_20261104_v2/E_assay_design.json).

## Verification, tests, and limits

The verification script independently recalculated source-score AP/recovery and publication separation, exhaustively checked finite-world optimization, verified archived checkpoint hashes, and reconstructed every acquisition replay. Source downloads, archives, code and configuration hashes were checked. This is a main-agent artifact audit, not an independent external scientific review. The [verification receipt](../results/runs/rna_five_ideas_20261104_v2/verification.json) records the checks and repository-test outcome.

[Descriptive uncertainty](../results/runs/rna_five_ideas_20261104_v2/descriptive_uncertainty.json) retains all partition/seed means. Resampling gives intervals of −0.272 to 0.000 percentage points for A, +3.714 to +4.767 points for B's constructed-world yield gain, and −2.575 to +1.101 points for C. These are descriptive ranges from 1,000 resamples, not confidence in biological generalization: A/C partitions overlap, and B's worlds are constructed. The three effects also use different metrics and must not be compared as one performance scale.

All **14 new tests passed**. They cover alternative surviving witnesses, exhaustive source-failure bounds, duplicate invariance, exact robust selection, nonidentifiability, shared-cache visibility, crossed-design rank, mutation parsing, AP ties, safe ZIP handling and source-ledger construction. The full repository suite was attempted: **345 passed, 21 failed, 2 errored and 92 skipped**. It is not wholly green. The failures/errors concern optional author-model paths requiring their pinned Transformers environment, complete author repositories and libraries such as `torch_sparse`, DGL and OGB, including mismatched/missing author APIs. Their errors/failures are preserved, and no tests were weakened to conceal them. See [final repository test artifact](../results/runs/rna_five_ideas_20261104_v2/repository_tests_final.xml).

Raw source data and generated graphs remain in ignored directories. The user's original presentation and historical experiments were preserved. No new interaction has been biologically verified, and experiment performance alone cannot prove global novelty.

## Decision

These checks do **not** justify promoting any of the five ideas to a supported paper claim. Idea 2 has a conditional mathematical mechanism worth considering only if realistic source constraints can be justified. Idea 1 requires a stronger model and useful robust signal beyond the current structural score. Idea 3 requires an expensive branch that improves quality before designing a sophisticated scheduler. Ideas 4 and 5 first require suitable measured cohorts.

The earlier recommendation to investigate source robustness was a research bet. Its simplest tested prototype did not support that bet. Retain the existing KG and evaluated link-prediction deliverable; do not describe these five feasibility checks as five successful new methods.

## Reproduction

Use a Python 3.11 environment with NumPy, SciPy, scikit-learn and PyYAML. The recorded execution used the available local CPU environment; full repository tests additionally used an ignored `.five_ideas_deps/` overlay. Its missing optional author dependencies remain documented.

```powershell
python scripts/fetch_five_ideas_sources.py --config configs/rna_five_ideas.yaml
python scripts/test_five_research_ideas.py --config configs/rna_five_ideas_v2.yaml --smoke
python scripts/test_five_research_ideas.py --config configs/rna_five_ideas_v2.yaml
python scripts/verify_five_ideas.py --config configs/rna_five_ideas_v2.yaml
```

Completed run directories refuse overwrite. For replication, change only the run name in a copied YAML and preserve the original artifacts. The saved prediction archives are required for B's diagnostic and C's replay. The verifier also expects the recorded repository-test XML or a new corresponding test run.



---

# Appendix 29: docs/rna_five_ideas_test_plan_20261104.md

Original file: `docs/rna_five_ideas_test_plan_20261104.md`.

# Five-idea feasibility and claim tests

Frozen before new experimental results on November 4, 2026. Config: `configs/rna_five_ideas.yaml`. This is a staged pilot, not five finished novel methods or a confirmatory paper study. Existing inspected partitions are development data. The earlier generic recommendation cannot be certified by software tests alone.

Execution amendment: the first full attempt was preserved as failed because the 3,000-example resource guard excluded the third archived partition, which has 3,982 examples. `configs/rna_five_ideas_v2.yaml` raises only that guard to 5,000 and uses a new run directory, retaining all original examples. Hypotheses, metrics, seeds, policies and success thresholds are unchanged. The corrected runner checks all partition sizes before starting.

The SSH preflight timed out. Local CPU work is explicitly planned; it is not an undisclosed fallback from GPU training. A complete empirical claim requires inputs and labels appropriate to that claim. Missing data produce UNVERIFIED, not a failure or a successful experiment.

## A — Source-group robustness

Hypothesis: source-aware scoring preserves held-out-positive retrieval under loss of a publication witness better than clean common-neighbor ranking at fixed K. Retrieve official NPInter source tables, retain configured organism/types/evidence, and group connected publication IDs before train/validation/test assignment. Use training positives as the graph; validation and test pairs are excluded from it. Unlabeled pairs exclude every known source pair. Exact identifiers and names with no ID are distinguished; no identity reconciliation claim is made.

Implement a deliberately small structural prototype: lower-bound the common-neighbor count after deletion of one publication witness; retain an edge while another witness survives. Compare clean common-neighbor, degree-product, and source-robust lower-count rankings on exactly the same pairs. The lower count alone is an absolute score bound, not a certificate of biological truth. Check pairwise-margin and top-K claims only when mathematically implied by lower/upper scores. Separately enumerate all one/two-group failures on small random graphs and verify the bounds. Synthetic checks establish implementation correctness only.

The practical gate is a mean 0.01 improvement in worst-evaluated-scenario observed-positive recovery fraction, positive in at least two of three publication splits. The stress set contains the six largest training publication groups and six seeded random other groups; the minimum over this finite set is not a global worst-case retrieval guarantee. Recompute each scoring rule on each disturbed graph. Include a trivial graph-independent constant predictor/tie control. Report clean quality, source concentration, coverage, and equal-edge-count perturbation where feasible. No learned GNN/certificate superiority is established by this structural prototype; that broader claim remains unverified even if a mechanism gate passes. With insufficient source data, run only the exact reference and mark the RNA claim unverified.

## B — Observation-bias ranking

Hypothesis: a jointly constrained uncertainty set improves worst-case expected shortlist yield over marginal lower-bound sorting. Run exact finite-world optimization against recorded-positive ranking, mean-world ranking, and marginal lower-bound ranking. Use the same known observation probabilities, worlds, source groups and shortlist budget for all policies. Test rectangular uncertainty, where lower-bound sorting is optimal, separately from a constructed coupled uncertainty set. Never conceal that the latter assumption creates the optimization opportunity. Evaluate all worlds, not a chosen favorable world. Record a two-world observational-equivalence counterexample where the true ranking reverses.

Five seeds times twenty independently generated toy problems provide a mechanism screen; they are not biological replicates. Minimum gain is 0.01 worst-case expected positives per selected item over the marginal baseline. Report model dependence and solver optimality. Recompute archived nnPU class-prior sensitivity as an exploratory diagnostic only, using all 15 saved partition/seed combinations. This does not test the new method or population calibration. Lack of identified biological labels/propensities prevents a broad RNA-discovery claim.

## C — Shared computation

Hypothesis: more expensive full-window prediction offers a useful quality improvement, and a batch policy can recover it under a shared-node budget. Recompute AP for matched prefix/window predictions from the existing RNA-FM archive, checking alignment to saved protocol labels and comparing all nine partition/seed pairs. Primary first gate: mean full-minus-prefix AP >=0.01 and positive means in at least two of three partitions. This gate was chosen despite prior knowledge that mean pooling had not consistently helped; these are development analyses.

Replay shared-node acquisitions with a proxy cost of one unit per node. Expensive pair scores are revealed only after both endpoint nodes are acquired. Compare uncertainty-based pair acquisition, degree/group-size scheduling, random scheduling, a fixed cheap-score cascade, prefix-only and all-full predictions, with identical caching. Select no policy using test labels. Report AP by budget, full predictions revealed and proxy costs. Archived full-model scores and uniform node costs cannot establish real GPU savings, partial-window inference, or a new acquisition algorithm. A failed full-quality gate rejects this particular pooling implementation as the expensive branch; it does not rule out richer pair-conditioned computation.

## D — Mutation disruption/rescue

Retrieve the primary CopomuS article XML and inventory parent pairs, RNA families, mutation designs, sequences and measured outcomes. Existing successful mutation designs are not four measured response values. The claim requires measured original/original, single-mutant/original, original/single-mutant, and double-mutant outcomes, including unsuccessful rescues. A minimum of 30 parent pairs and five families is a feasibility screen, not a power calculation. Test the parser on controlled fixtures. If outcome labels are absent, record the exact missing fields and do not substitute thermodynamic predictions for experimental truth. The proposed graph-to-intervention transfer remains unverified unless appropriate labels and an eligible graph are available.

## E — Assay versus biological context

Inventory method/context fields in retrieved NPInter records and public RIME metadata. Count observed assay/context cells, connected components of their bipartite incidence graph, design-matrix rank, same-pair repeated cells, and crossed rectangles. Use raw method annotations as annotation groups, not automatically independent assays. Test rank and crossed-design detection on confounded and crossed fixtures. A necessary design condition is at least two assays per relevant context and two contexts per assay, with at least 30 same-pair crossed measurements. Non-detection/absence of a record is not a negative assay result. Even a crossed design does not identify a latent biological endpoint without a measurement model and outcome data. Missing measurements leave transport performance unverified.

## Shared controls and artifacts

- Hold candidate universe, graph, failure sets, budgets and input arrays fixed across methods within a comparison. Record source and archive hashes, code/config hashes, commands, seeds, software and CPU device.
- No target edges, reverse edges or same-publication evidence enter the training graph. Source grouping and label sampling occur before prediction. Biological negatives remain unavailable unless explicitly measured.
- Prespecify all thresholds above. Preserve nulls and failures. Do not tune methods/thresholds after testing to turn a gate positive.
- Report paired per-seed/per-partition values. For archived analyses, average initialization seeds within partitions before summarizing; overlapping partitions are not independent datasets. Bootstrap intervals are descriptive and not publication-level evidence.
- Smoke each stage before the full run. Validate mathematical routines against enumeration and independently recompute reported metrics. Run the repository test suite; record any environment failure separately.
- Save logs, raw metrics, run status, `summary.json`, `links_report.txt`, source receipts and the exact resolved configuration under the new run. Raw downloads remain under `data/raw/`; large artifacts remain ignored. No old run or presentation is overwritten.
- Final claim labels follow the results-audit skill: SUPPORTED, SUPPORTED WITH CAVEAT, OVERSTATED, UNSUPPORTED or UNVERIFIED. Passing a software/mechanism test cannot promote the broader research claim by itself.



---

# Appendix 30: docs/rna_novelty_audit_results.md

Original file: `docs/rna_novelty_audit_results.md`.

# Candidate novelty audit — November 3, 2026

**The leading miR-106a–CTD-2651B20.6 candidate is already catalogued in the
original NPInter downloads. Its novelty suggestion is withdrawn. The CASC21
candidate is quarantined because its sequence-to-gene identity is unresolved.**

The initial pilot checked literal accession pairs in mapped exports. That was
insufficient: it missed an unversioned source identifier corresponding to a
versioned graph identifier. The broader raw-source audit below supersedes the
initial absence-based interpretation. Model scores and frozen historical runs
are preserved; no new biological interaction has been established.

## 1. CTD-2651B20.6: prior source evidence found

The raw NPInter record **ncRI-40001062** identifies:

- CTD-2651B20.6, source accession `NONHSAG016771`.
- `hsa-miR-106a-3p`, source accession `MI0000113`.
- CLIP evidence, human HeLa context, PMID **25531890**.

It occurs in both `lncRNA_interaction.txt` and `miRNA_interaction.txt` in the
existing downloads. The pilot used graph accession `NONHSAG016771.2`; the mapped
assertion export and literal-ID novelty screen did not recover this source row.
The database's arm label is not independent proof of an arm-specific mechanism:
`MI0000113` is a precursor accession, and the cited study describes a pre-miR-106a
capture experiment. [Primary study: Imig et al., published online December 22,
2014; 2015 journal issue](https://doi.org/10.1038/nchembio.1713).

The actual 308-nt feature sequence exactly matches active RNAcentral record
`URS000006E1E3` and Ensembl canonical transcript `ENST00000563103.1` of
`ENSG00000260035`. It contains `CAUUGCAA` at sequence positions **75–82**,
matching the model's miR-106a-3p 8-mer construction. This sequence observation
does not establish binding at that site and does not restore the novelty claim.
[RNAcentral sequence](https://rnacentral.org/api/v1/rna/URS000006E1E3),
[Ensembl record](https://rest.ensembl.org/lookup/id/ENSG00000260035?expand=1&content-type=application/json).

Claim classifications:

- Previously catalogued association: **SUPPORTED** by the raw record and PMID.
- Previously unknown interaction: **UNSUPPORTED**; prior source evidence exists.
- Sequence 8-mer at the stated position: **SUPPORTED**, as a sequence finding.
- Experimentally established 3p-specific binding at that site: **UNVERIFIED**.

## 2. CASC21: identity quarantine

The graph node is named CASC21 (`NONHSAG051250`), but the stored feature sequence
is **2,938 nt**, exactly matching `URS0002338A7B` / LncBook transcript
`HSALNT0143599` / NONCODE transcript `NONHSAT216395.1`. RNAcentral also links
that sequence to `ENSG00000309748`. Its LncBook gene group lists both PCAT1 and
CASC21 over a broad locus; this is not a transcript-specific equivalence.
[Stored sequence cross-references](https://rnacentral.org/api/v1/rna/URS0002338A7B/xrefs),
[LncBook gene group](https://ngdc.cncb.ac.cn/lncbook/gene?geneid=HSALNG0068395).

The NCBI CASC21 RefSeq `NR_117099.1` is **585 nt** and matches RNAcentral
`URS000075BF52`. It is not identical to, or a full substring of, the stored
2,938-nt sequence. Different transcript lengths alone do not prove an error;
the accession-to-gene relationship requires reconciliation before this score
can be interpreted as a CASC21 prediction.
[NCBI CASC21](https://www.ncbi.nlm.nih.gov/datasets/gene/103021164/),
[RefSeq sequence](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=NR_117099.1&rettype=fasta&retmode=text).

The stored sequence contains only a 6-mer miR-106a-5p motif at position 1,533,
with no corresponding 7-mer or 8-mer found. Baseline and shuffled models also
score this candidate highly. These observations do not establish a specific
pairing mechanism. Named CASC21 association and biological novelty are both
**UNVERIFIED**. All pilot pairs involving this node are quarantined from the
source-screened follow-up queue.

## 3. Broader correction to the pilot

A conservative source audit scanned **2,734,562 raw records** across the five
configured NPInter interaction files. It checks literal accessions, selected
accession-version variants and names without merging graph nodes or stripping
punctuation from clone names.

Of **3,595** unique pilot pairs:

- **94** have raw-source evidence under conservative identifier/alias matching.
  These are excluded from novel-candidate follow-up; ambiguous matches still
  require individual identity review.
- **2** additional pairs involve the quarantined CASC21 node.
- **3,499** were not matched in these checked raw sources. This is a follow-up
  pool, not a count of novel interactions. Some already have external literature
  evidence, including the previously discussed OIP5-AS1/miR-126 and prior
  computational CRNDE/miR-485 candidates.

The original unlabeled pool therefore includes known-source associations missed
by mapping/filtering. Historical metrics remain measurements against their
saved candidate labels; they should not be interpreted as performance against
biologically verified negatives. Alias-aware negative filtering and a fresh,
versioned evaluation are needed before stronger biological-generalization claims.
No model-performance effect of this correction has yet been measured.

All **415 repository tests passed**, including regression tests for versioned
NONCODE matching and preservation of clone-name punctuation. No historical
graph, checkpoint, split or result was overwritten.

## Search coverage and limits

Exact-name and alias-aware Europe PMC searches were performed. The CTD query
returned zero indexed co-occurrence hits despite the positive raw NPInter row:
this directly illustrates why a negative literature search cannot certify
novelty. The CASC21 query returned seven co-occurrence records; inspected text
did not establish the requested interaction. Open-access full text was fetched
where available; one full-text request failed.

ENCORI's miR-106a-5p query returned a valid table without either queried target.
Its miR-106a-3p query returned an unavailable/invalid-miRNA message, which is a
coverage failure, not an absence result. LncBase v2 is deprecated and its
filtered pages cannot substitute for a complete current-v3 search. These limits
are retained in the evidence receipts. None can override positive raw evidence.

## Evidence and safe presentation wording

- [Structured audit findings](completed_experiments/rna_novelty_audit/audit_findings.json)
- [Exact raw NPInter witness](completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json)
- [Original shortlist with source-audit statuses](completed_experiments/rna_novelty_audit/original_shortlist_reviewed.json)
- [All pilot-pair source classifications](completed_experiments/rna_novelty_audit/pair_classifications.csv)
- [Raw-source audit summary](completed_experiments/rna_novelty_audit/source_audit_summary.json)
- [Raw-source-screened follow-up list; novelty unverified](completed_experiments/rna_novelty_audit/remaining_shortlist.json)

"An alias-aware source audit identified previously catalogued associations among
our initial predictions. We distinguish recovery of missing graph knowledge from
unvalidated candidate discovery, and quarantine unresolved sequence identities."

Full source responses, failures and checksums are retained in
`results/runs/rna_novelty_audit_20261103_v1/` on seeklab. The reproducible
candidate-source screen is defined by `configs/rna_candidate_source_audit.yaml`.



---

# Appendix 31: docs/rna_pairing_analysis_plan.md

Original file: `docs/rna_pairing_analysis_plan.md`.

# Additional uncertainty analysis, fixed before final test access

Use 1,000 grouped paired bootstrap replicates with RNG seed 19001. A resampling unit is the CD-HIT cluster of the held-out RNA query head. Every retained positive query and its saved matched negative stay together. Sample query-head clusters with replacement, concatenate all their query blocks, compute AP separately for each of the three preselected initialization checkpoints, then average the paired AP differences. Report percentile 2.5%/97.5% intervals against the tuned unary and decoy controls.

All checkpoints and the genuine-pairing variant are selected by validation before this calculation. This calculation must not select a new method, seed, checkpoint or hyperparameter. A positive result needs a positive mean difference on all training seeds and a descriptive interval above zero against both controls. Otherwise report that stronger confirmation was not established. Preserve all prior negative studies.

The interval conditions on one internal test split and reference mapping. It captures variation across query-head groups, not every graph dependence: reused tail RNAs, source studies and encoder pretraining can induce correlations across groups. It is a descriptive robustness check, not an external replication or a claim of universal statistical significance. No biological validation is inferred from source evidence tags or unlabeled nonedges.



---

# Appendix 32: docs/rna_pairing_development_plan.md

Original file: `docs/rna_pairing_development_plan.md`.

# Validation-led RNA pairing development

This is a new development study after the inspected negative protein-context experiments. Those results remain unchanged. Positive findings are sought, not assumed. The proposal is outside scope.

1. **Hypothesis:** Mature-miRNA pairing evidence across full resolved target sequences improves held-out, evidence-labeled RNA-RNA AP over the same model supplied only unary sequence information and over a composition-preserving decoy-pairing control.
2. **Falsification:** No positive paired AP change against either control, or inconsistent training-seed changes, fails to establish the proposed benefit. Do not select, hide or relabel test outcomes. A development failure may stop before final test evaluation.
3. **Rationale:** The existing RNA-FM inputs are pooled 1,022-base prefixes. The graph is dominated by miRNA-target labels; pooled prefixes can omit positional seed evidence elsewhere in long RNAs. Protein-path penalties did not resolve this RNA-specific limitation.
4. **Prior work:** Seed complementarity is established, including TargetScan (https://elifesciences.org/articles/05005) and IntaRNA (https://github.com/BackofenLab/IntaRNA). The candidate contribution is a decoy-referenced mature-arm pairing branch fused with RNA-FM/GraphSAGE features, not invention of seed matching or a claim of global priority. Compare real seed evidence, raw evidence without normalization, decoy evidence, and a matched unary branch.
5. **Data:** Reuse the verified 9,835-RNA sequence-covered corpus and 9,276 existing CD-HIT representative clusters. Frozen RNA-FM features; real full resolved RNA sequences. Obtain official mature sequences and precursor-to-mature relationships from miRBase FASTA/GFF. Downloads may be HTML-wrapped; preserve raw hashes, decode text explicitly, validate format, and never treat an HTML page as a successful FASTA silently.
6. **Target labels:** Primary supervision/evaluation retains source edges with a non-prediction evidence annotation (`experimental_direct` or `literature_curated`). The integrated tags are source-derived labels, not independent wet-lab certification; per-edge PubMed provenance is unavailable. Preserve all graph positives as forbidden negatives. Report exact cohort sizes. The large prediction-only tier is not the primary success criterion because complementarity could reproduce its original label-generation mechanism.
7. **Split:** Fixed new sequence-cluster partition seed 20261117, approximately 85/5/10 train/validation/test cluster groups. Reuse the existing disjoint 70/30 message-passing/supervision convention and remove all held-out RNA IDs from training structure/labels/negatives. Filter positive/paired-negative records consistently to the evidence-labeled target. Save all candidates once. A new split on a previously studied corpus is an internal follow-up, not an independent external dataset.
8. **Features:** Full-sequence RNA length, nucleotide/3-mer composition, and mature-arm availability are supplied to every condition. Pairing channels use canonical 6mer, 7mer-m8, 7mer-A1 and 8mer matches, including matches beyond the encoder prefix. Aggregate across accession-linked mature arms; never guess a mature arm from precursor coordinates or legacy aliases. Count/density channels and excess relative to fixed dinucleotide-preserving mature-sequence decoys are explicit features, not p-values or accessibility/free-energy estimates.
9. **Independent variables:** `unary` zeros all pairing channels but retains unary/availability inputs; `raw_seed` uses real raw counts with excess channels zeroed; `decoy_seed` uses an independently generated decoy observation with other decoys as reference; `excess_seed` uses real and decoy-referenced evidence. All use the same parameter shapes, RNA backbone, decoder and training candidates. Composition and mature-availability shortcuts are controlled.
10. **Development:** First run a training/validation-only diagnostic with transparent linear/tree models. Do not read test labels/scores during feature or model selection. Proceed only if a genuine pairing condition (raw or excess) exceeds both unary and decoy validation AP by more than .01 in a declared diagnostic family. Otherwise record a development stop without opening test. Use a bounded common grid: hidden widths 64/128 and dropout .1/.3, Adam lr .001, <=250 epochs, min30, patience30, across initialization seeds 11/23/37. Every condition receives the same four hyperparameter configurations. The genuine-pairing family has two declared variants; this extra family-level choice is disclosed. No additional grid after test access.
11. **Selection:** Choose one hyperparameter configuration per condition by mean validation AP across the three initialization seeds, tie-breaking by lower width then lower dropout. Also select the genuine pairing variant (raw or excess) using that validation mean only. Freeze the selection record and hashes before test feature construction/scoring. Proceed to test only if the selected genuine variant exceeds both tuned controls by more than .01 validation AP. The primary final comparison uses this preselected variant; the normalization contrast is secondary. Do not pick the best test seed or switch configurations/variants after test.
12. **Metrics:** Primary matched-negative AP on the evidence-labeled held-out cohort; secondary AUROC, validation-threshold F1 and per-evidence/miRNA-role breakdowns. Report each initialization seed, mean/sample SD and paired changes; the shared test partition means this is training variation, not three independent datasets. Nonedges are unlabeled. Use grouped bootstrap only if its resampling units and limitations are explicitly documented; no automatic significance assertion.
13. **Resources/execution:** At most one independent smoke-to-full job per idle L40S, across all eight GPUs when available. Separate bounded smokes from full runs. Feature diagnostics use CPU. Confirm real encoder provenance and input/source/code/config/candidate hashes. No silent device fallback.
14. **Artifacts:** Store raw/decoded reference source hashes, mapping coverage, exact groups/candidates, feature hashes, development diagnostics, every search trial, selection manifest before test, checkpoints/histories/logs, held-out scores, metric recomputation and checkpoint replay under results/runs/<run_name>/. Preserve failed and negative attempts.
15. **Alternative explanations:** Controls address additional unary information, sequence composition, arm mapping, target length, degree/subtype imbalance, feature-label circularity, hyperparameter effort and seed luck. Source-study overlap, imperfect transcript assignment, prefix-based representative grouping, pretrained sequence exposure and unlabeled false negatives remain limitations.
16. **Claims:** A positive result must be an observed gain against relevant matched controls, with uncertainty and scope stated. It does not prove a first-in-literature method, functional RNA binding, a calibrated probability, universal protein-context benefit or instructor acceptance. Positive results from older studies may be reported within their original scope, not as success of this new mechanism.



---

# Appendix 33: docs/rna_pairing_ensemble_numerical_v2.md

Original file: `docs/rna_pairing_ensemble_numerical_v2.md`.

# Numerical verification addendum, before any new ensemble test scoring

The original [bounded ensemble plan](rna_pairing_ensemble_plan.md) remains the scientific design. Its first execution stopped in validation replay: raw_seed/width128/dropout0.3/seed11 had historical AP0.7539626978211968 versus reloaded AP0.753961382215472, an absolute difference of1.3156e-6. The historical scalar guard was1e-6. The historical value lay inside the unchanged2e-5 absolute/relative score-tolerance envelope [0.7539279566,0.7539861375]. The failed v1 directory, sources and weights are preserved. No new ensemble test scores or selection existed when this addendum was written.

Version2 keeps every model, candidate, feature, label, weight, K grid and selection objective unchanged. It separates exact scalar reproduction from numerical compatibility rather than calling the failed historical scalar check passed. Every new primary-device score vector is checked against both a fresh checkpoint reload and an additional CPU backend at the original score tolerance (atol=rtol=2e-5). Historical AP must fall inside the score-tolerance-induced AP interval, whose width must be <=0.001 (half the required0.002 additional validation gain). Preserve every discrepancy and the legacy check status.

Version2 adds a stricter validation gate: propagate logit tolerance through the sigmoid using its global0.25 Lipschitz bound, average constituent probability errors, and obtain worst-direction AP envelopes. The genuine candidate's lower validation envelope must exceed the original raw reference's upper envelope by >0.002 and both equally selected controls' upper envelopes by >0.01. This prevents floating-point uncertainty from deciding whether the experiment proceeds. Configuration/size selection remains point validation AP, disclosed as adaptive development, with no new selection after test.

Primary execution stays on CUDA; the CPU pass is explicit independent-backend verification, not a silent training/inference fallback. Version2 uses a fresh run directory and source/config hashes. If these stronger vector checks or conservative gates fail, stop and report it. Test interpretations remain exploratory because the original test was previously inspected. No additional model search is introduced to repair a disappointing test result.



---

# Appendix 34: docs/rna_pairing_ensemble_plan.md

Original file: `docs/rna_pairing_ensemble_plan.md`.

# Bounded ensemble follow-up to the positive pairing result

1. **Hypothesis:** Averaging complementary, already-trained pairing predictors improves cold-node AP relative to the original validation-selected raw-pairing model, while retaining gains over equally searched unary and shuffled-pairing ensembles.
2. **Falsification:** No held-out AP gain over the original raw-pairing reference fails to establish additional performance. A gain against only a weakened control is insufficient. Report seed inconsistency and intervals crossing zero rather than declaring robust improvement.
3. **Independent variable:** Equal-weight probability averaging of the top K neural width/dropout configurations within each initialization seed, K in {1,2,4}. Rank configurations using original mean validation AP only. No new feature, label, checkpoint, training epoch or temperature parameter is introduced.
4. **Controls:** Apply exactly the same K grid and selection rule to unary, raw_seed, decoy_seed and excess_seed. K=1 retains each condition's strongest original neural configuration. Keep seeds11/23/37, data, candidates, features, preprocessing and all checkpoint weights fixed. The tree references remain disclosed in the original study; all original selected families were neural.
5. **Data appropriateness:** Reuse the source study's evidence-annotated RNA cohort, including 977 observed test pairs and their matched unlabeled nonedges. This tests candidate ranking for held-out RNA IDs on the existing corpus, not all-pairs precision or confirmed physical binding.
6. **Split:** Reuse the fixed cluster split and saved candidate arrays exactly. Preserve original source and protocol hashes. No new resampling of negatives, RNA groups or split seeds.
7. **Leakage boundary:** The original test outcome has already been inspected. This entire follow-up is therefore exploratory internal development, not an untouched confirmation. The implementation must nevertheless compute new choices from validation scores only, save an immutable decision before scoring new ensembles on test, and never switch after test. No repeated expansion if the result is disappointing.
8. **Baselines:** Compare against both equally selected ensemble controls and the original fixed raw_seed reference from the positive study. Show every development candidate and every final seed, including the secondary genuine variant. Do not replace the primary variant using final test AP.
9. **Fairness:** Each condition gets three ensemble sizes built from the same four available configurations, with the same three seeds. More members cost more inference; report model counts. The raw/excess family-level choice is retained and disclosed as in the original study.
10. **Metrics:** Select K per condition by mean validation AP across the three per-seed ensembles; tie-break by smaller K. Select genuine raw/excess variant by validation AP, lexical condition tie-break. Equal probability averages use sigmoid(logit), without learned calibration. Primary final outcome is mean per-seed AP; secondary AUROC and validation-threshold F1. Average AP is not AP of an average predictor.
11. **Ablation:** K=1 is the constituent reference, and the full K search remains visible. A fixed, secondary deployment predictor averages the three selected per-seed ensemble probabilities; evaluate the controls identically. It is one pooled predictor, not three independent replicates, and must not select a replacement primary method.
12. **Seeds:** Preserve the three original initializations, no seed selection. Report paired AP changes against corresponding original and control seeds. They share a split and data, and ensemble members are correlated.
13. **Uncertainty:** Use 1,000 paired query-head-cluster bootstrap samples, RNG19002, with each observed query and its saved negative together. Compute mean per-seed AP differences against unary, decoy and previous raw. Report descriptive percentile95% intervals. The pooled predictor gets point metrics only; no false independent-seed SD.
14. **Gate and execution:** First reproduce all48 neural validation score sets from serialized checkpoints on an available GPU, following a tiny forward smoke and score-batch replay. Proceed to final ensemble scoring only if the selected genuine ensemble exceeds the original raw mean validation AP by >0.002 and exceeds both selected controls by >0.01. Otherwise stop development without new test scoring. At most one bounded search; no new training sweep. CPU execution is allowed only in explicitly configured synthetic tests.
15. **Artifacts:** New run directory, never modify the original. Save config/source/data/checkpoint hashes, commands/device, smoke and validation replay receipts, all validation scores/search choices, selection manifest before test, individual and ensemble scores, metrics, every used checkpoint replay, descriptive intervals, model counts, report and figure. Check all original provenance and genuine RNA-FM coverage. Preserve negative outcomes.
16. **Alternative explanations and claim:** Ensembling is established, including [Lakshminarayanan et al., NeurIPS2017](https://proceedings.neurips.cc/paper/2017/hash/9ef2ed4b7fd2c810847ffa5fa85bce38-Abstract.html); it is an engineering refinement, not a new methodological novelty. Any gain may reflect variance reduction and validation adaptation rather than new biology. Approximate prefix clusters, reused source studies/tails, unlabeled negatives and encoder exposure remain limitations. Claim robust additional internal improvement only if mean and all seed differences versus all three comparators are positive and all three descriptive interval lower bounds exceed zero. Otherwise state the weaker measured outcome. New external or independently locked data would be needed for stronger confirmation.



---

# Appendix 35: docs/rna_pairing_ensemble_results.md

Original file: `docs/rna_pairing_ensemble_results.md`.

# ncRNA pairing: bounded ensemble follow-up

The validation-selected **raw_seed** ensemble reached mean held-out AP **0.75705**, compared with **0.75179** for the previous single-configuration pairing model. Across-initialization sample SD decreased from **0.01363** to **0.00695**. Finding: **observed_gain_not_robust**. The point estimate increased, but the predeclared seed/interval checks do not establish robust additional improvement.

**This is exploratory reuse of a previously inspected test split, not independent confirmation.** Ensemble size and genuine-pairing variant were selected using validation only and locked before their new test scores were computed.

## Measured outcomes

- **Shuffled pairing ensemble**: mean AP 0.71948 +/- 0.00666; AUROC 0.70959; 4 models per initialization group.
- **Decoy-referenced ensemble**: mean AP 0.75868 +/- 0.00482; AUROC 0.74547; 4 models per initialization group.
- **Genuine pairing ensemble**: mean AP 0.75705 +/- 0.00695; AUROC 0.74589; 4 models per initialization group.
- **RNA baseline ensemble**: mean AP 0.73711 +/- 0.00461; AUROC 0.72500; 4 models per initialization group.

- Versus **RNA baseline ensemble**: +1.99 AP percentage points; 3/3 positive initialization groups; descriptive 95% interval [0.54, 3.51] pp.
- Versus **Shuffled pairing ensemble**: +3.76 AP percentage points; 3/3 positive initialization groups; descriptive 95% interval [2.35, 5.18] pp.
- Versus **Previous raw-pairing model**: +0.53 AP percentage points; 2/3 positive initialization groups; descriptive 95% interval [-0.05, 1.07] pp.

![Result figure](completed_experiments/rna_pairing_ensemble/ensemble_result.png)

AP is average precision, not accuracy. The metric is measured on 977 observed pairs and 977 saved unlabeled nonedges, so it is not precision across all possible KG pairs. The reported SD is across three correlated initialization groups on one split. Bootstrap intervals resample 403 query-head clusters; shared tails, source studies and corpus reuse remain dependencies.

## What changed

No new training or feature changes were made. The existing four width/dropout configurations per condition are ranked by their original mean validation AP. Within each initialization seed, average their sigmoid probabilities for K=1,2,4. Select K per condition by mean validation AP, with identical search for unary, shuffled, raw and decoy-referenced conditions. Select the genuine raw/excess variant using validation only. All K candidates remain in the exported search. The old source trials and the first positive report are unchanged.

The selected ensembles use decoy_seed: K=4, excess_seed: K=4, raw_seed: K=4, unary: K=4. Averaging four networks entails more inference work than one; no claim of equal inference cost is made. The benefit is a predictive engineering refinement, while the small biological project contribution remains the accession-linked mature-miRNA pairing branch. Ensembling itself is established [prior work](https://proceedings.neurips.cc/paper/2017/hash/9ef2ed4b7fd2c810847ffa5fa85bce38-Abstract.html).

## Fixed secondary deployment predictor

- Shuffled pairing ensemble: AP 0.72209, AUROC 0.71101, 12 constituent models.
- Decoy-referenced ensemble: AP 0.76274, AUROC 0.74841, 12 constituent models.
- Genuine pairing ensemble: AP 0.76040, AUROC 0.74854, 12 constituent models.
- RNA baseline ensemble: AP 0.74157, AUROC 0.72834, 12 constituent models.

Each number above is AP of one predictor pooling all three initialization groups. It is a different aggregation from mean per-group AP, has no independent-seed SD, and does not select a replacement primary model. Controls receive the same pooling. More models do not constitute a new biological method.

## Verification and numerical boundary

All 48 source checkpoints were hashed; 48 validation and 48 selected test constituent score vectors were replayed. Every primary-device vector also agreed with an additional CPU backend at atol=rtol=2e-5. Maximum CPU/device score difference: 2.3841858e-06. The 12 final ensemble vectors and their metrics were independently recomputed using SciPy sigmoid. **378 repository tests passed**.

The preserved first attempt stopped on a historical scalar AP drift of 1.3156e-6. All 48 historical validation AP scalars matched their source values exactly in the completed run. The earlier failed-attempt receipt remains separately recorded as failed. Historical AP is required to be inside the bounded score-tolerance envelope, CPU/backend vector checks must pass, and the new validation gate uses conservative AP lower/upper bounds. See the [numerical addendum](rna_pairing_ensemble_numerical_v2.md). No additional model search or test-driven switch was introduced.

## Artifacts and scope

- [Audited results](completed_experiments/rna_pairing_ensemble/audited_results.json), [per-group scores](completed_experiments/rna_pairing_ensemble/per_seed.csv), [validation search](completed_experiments/rna_pairing_ensemble/validation_search.csv), [locked selection](completed_experiments/rna_pairing_ensemble/selection.json).
- [Evidence manifest](completed_experiments/rna_pairing_ensemble/evidence_manifest.json) and [source/prediction archive](completed_experiments/rna_pairing_ensemble/verified_evidence.zip). Source checkpoints and large inputs remain on seeklab; no training weights were changed.
- [Original positive pairing result](rna_pairing_results.md) and [experiment plan](rna_pairing_ensemble_plan.md). Preserve the earlier negative protein-context studies. The original mapped-arm/literature-curated scope and lack of experimental-direct subset improvement remain relevant; this refinement does not establish wider biological generalization.

No external, wet-lab, calibrated-probability or global-novelty claim is made. An independently locked new cohort would be needed to strengthen the next project claim. The proposal was left unchanged.



---

# Appendix 36: docs/rna_pairing_family_selection.md

Original file: `docs/rna_pairing_family_selection.md`.

# Validation-stage family comparison, before final test access

The training/validation diagnostic found that HistGradientBoosting using genuine pairing features exceeded both matched controls, and was stronger than the linear reference. No final test features or scores have been generated. This documented development extension compares that strong tree reference with the already specified neural grid; it does not select a winner using test data.

Keep the v1 data, candidate, mature-arm mapping and feature definitions frozen. Each of the four feature conditions receives exactly the same model-family search: the four neural width/dropout configurations with three initialization seeds, plus one fixed HistGradientBoosting configuration (150 iterations, seven leaves, L2=1, no internal early-stopping split) with the same three seed values. This makes 60 development fits, not 60 independent data splits. The tree algorithm is scikit-learn's standard implementation, not an original algorithm; the custom contribution is the accession-linked full-sequence/decoy feature formulation and its controlled integration.

For each condition choose the family/configuration with highest mean validation AP; tie-break by lower width/dropout for neural models and then lexical family name. Choose the genuine pairing variant (raw or decoy-referenced excess) by validation only. The strongest validation-selected unary and decoy controls may use a different family, preventing a deliberately weak neural baseline. Both genuine variants are declared development choices and all their results will remain visible.

Only if the selected genuine candidate exceeds both selected controls by >0.01 validation AP will the final test be opened. Save an immutable family-selection manifest, every selected checkpoint hash, the decision-file hash and the v1 source-plan hash before constructing final test features. No further development is allowed after that manifest exists. Evaluate all four selected conditions and all three checkpoints, preserve per-seed scores, recompute metrics, replay each selected model and run the predeclared query-group bootstrap. No switch after test outcomes.

This is adaptive validation development on a reused corpus. It is not fully preregistered before validation, an external confirmation, proof of biological binding, or proof that every component is novel. The RNA-only/protein negative studies remain unchanged. A positive final claim requires the genuine feature model to improve over the best tuned unary and decoy controls, with seed consistency and descriptive uncertainty. If the held-out result fails, report that failure rather than returning to tuning on the same test.



---

# Appendix 37: docs/rna_pairing_results.md

Original file: `docs/rna_pairing_results.md`.

# Positive internal result: sequence pairing for cold ncRNA link prediction

The validation-selected genuine-pairing model improved held-out AP over both the tuned RNA baseline and shuffled-sequence control. All 60 development fits completed; the 12 selected checkpoints were replayed and all saved prediction metrics recomputed. This is a positive internal follow-up, with a bounded project contribution.

## Main result

- **RNA baseline:** AP 0.72835 +/- 0.00401; AUROC 0.71953 +/- 0.00247.
- **Genuine pairing (selected):** AP 0.75179 +/- 0.01363; AUROC 0.74414 +/- 0.00834.
- **Shuffled pairing control:** AP 0.70988 +/- 0.01472; AUROC 0.70110 +/- 0.01391.
- **Decoy-referenced pairing:** AP 0.75413 +/- 0.00215; AUROC 0.74139 +/- 0.00591.

- Versus rna baseline: **+2.34 AP percentage points**, positive on all three initializations; descriptive 95% interval **[0.58, 4.19] pp**.
- Versus shuffled pairing control: **+4.19 AP percentage points**, positive on all three initializations; descriptive 95% interval **[2.59, 5.91] pp**.

AP is average precision, not classification accuracy. These numbers use a balanced candidate set and do not estimate precision across all possible KG pairs. Error values above are sample SD across training initializations on one shared test split.

![Presentation-ready result figure](completed_experiments/rna_pairing/positive_result.png)

## What was added

An accession-linked mature-miRNA pairing branch augments genuine RNA-FM sequence features and an RNA-only GraphSAGE encoder. Official miRBase FASTA/GFF links precursors to mature arms; no arm is guessed from a legacy display name. The branch counts canonical seed matches across full resolved target sequences, including sites beyond the 1,022-base encoder prefix. Both directions and all mapped arms are considered. Every condition also receives identical full-sequence length/composition and mature-availability information.

The small project contribution is this RNA-specific integration and its controlled cold-node evaluation. Seed complementarity, GraphSAGE, gating and gradient boosting are established methods. The result supports useful genuine pairing information in this formulation; it does not establish global methodological novelty. A prefix-only pairing ablation was not run, so the separate causal benefit of scanning beyond the prefix is not isolated.

## Selection, split and controls

The sequence-covered RNA graph has 9,835 nodes. A fixed new partition uses the existing 9,276 CD-HIT representative clusters of encoder prefixes (90% identity, 80% coverage). Warm/validation/test node counts are 8,364/488/983. These are approximate sequence clusters, not guaranteed family- or homology-disjoint groups. The inherited exact-sequence wording in frozen protocol.json is corrected here without rewriting the historical file.

Training structure contains 41,098 RNA-RNA edges; the primary supervised cohort contains 1,243 observed training pairs, 623 validation pairs and 977 test pairs, each with one saved matched unlabeled nonedge. Positives retain source experimental_direct/literature_curated annotations; prediction-only edges are excluded from primary labels. All known graph positives, including prediction-only edges, are forbidden negatives. Every held-out RNA ID is absent from training structure and training candidates. The encoder uses no RNA-protein or protein-protein edges in this study.

Four conditions receive an equal search: four neural width/dropout settings times three seeds, plus a fixed HistGradientBoosting reference times three seeds, totaling 60 fits. For each condition, the strongest family/configuration is selected by mean validation AP. The linear/tree diagnostic and family extension were adaptive development choices documented before final test access. The validation-selected models were all neural: baseline and shuffled control use width128/dropout0.3; genuine and decoy-referenced pairing use width64/dropout0.3. Adam lr0.001, at most250 epochs, patience30, two GraphSAGE layers; seeds11/23/37. See the complete development CSV for all choices.

**Raw genuine pairing was selected before test access.** Decoy-referenced pairing has slightly higher mean test AP (0.75413 versus0.75179), but remains a disclosed secondary result. We do not switch the primary winner after observing test. This experiment does not establish an additional benefit from decoy normalization.

The genuine candidate beat both controls by the >0.01 validation gate. Its selected checkpoint hashes and decision-file hashes were saved before test features were constructed. A paired 1,000-replicate bootstrap resampled 403 query-head clusters with positive/negative blocks kept together. These descriptive intervals condition on this split and do not capture every shared-tail/source correlation.

## Where the gain appears

- **Mapped mature arm (655 observed pairs + their saved negatives):** baseline AP 0.756, genuine pairing 0.783, shuffled control 0.726.
- **No mapped mature arm (322 observed pairs + their saved negatives):** baseline AP 0.663, genuine pairing 0.663, shuffled control 0.666.
- **Literature-curated source annotation (667 observed pairs + their saved negatives):** baseline AP 0.757, genuine pairing 0.784, shuffled control 0.726.
- **Experimental-direct source annotation (310 observed pairs + their saved negatives):** baseline AP 0.655, genuine pairing 0.658, shuffled control 0.666.

These are fixed descriptive breakdowns, not additional model selection or independent confirmations. The gain concentrates in pairs with mapped mature arms and literature-curated annotations. The experimental-direct subset does not beat the shuffled control, and the unmapped-arm subset shows essentially no baseline gain. Present the positive overall cohort result with this biological scope; do not claim a general benefit for every RNA pair or direct-binding assay.

## Presentation wording

> We built an evidence-annotated ncRNA knowledge graph and added mature-miRNA sequence-pairing evidence to an RNA-FM/GraphSAGE predictor. On an internal sequence-cluster-held-out cohort, the validation-selected model improved average precision from 0.728 to 0.752, with gains on all three initialization seeds and against a shuffled-sequence control.

The graph demo remains a separate construction deliverable: 9,835 RNA nodes + 10,746 proteins and 299,277 source-supported pairs. Predicted scores are research candidates and are not automatically inserted as confirmed biological edges. The earlier protein-context/distillation and protein-residual studies remain negative and are retained as ablations/background; their results have not been rewritten.

## Evidence and limitations

- [Audited metrics and provenance](completed_experiments/rna_pairing/audited_results.json), [per-seed metrics](completed_experiments/rna_pairing/per_seed.csv), [all 60 development fits](completed_experiments/rna_pairing/development_trials.csv), and [fixed secondary breakdowns](completed_experiments/rna_pairing/secondary_groups.csv).
- [Frozen selection](completed_experiments/rna_pairing/family_selection.json), [evidence manifest](completed_experiments/rna_pairing/evidence_manifest.json), and [prediction/source evidence archive](completed_experiments/rna_pairing/verified_evidence.zip). Checkpoints and large inputs remain on seeklab under results/runs/rna_pairing_20261102_v1 and its trial directories.
- This reused corpus and new internal split are not independent external confirmation. Source annotations are not independently certified wet-lab evidence; exact per-edge publication provenance is unavailable. Some unmapped arms/isoforms, encoder exposure and unlabeled false negatives remain unresolved. There is no claim of universal binding prediction, SOTA or professor acceptance.
- Related primary sources: [TargetScan seed biology](https://elifesciences.org/articles/05005), [IntaRNA implementation](https://github.com/BackofenLab/IntaRNA), and [official miRBase downloads](https://www.mirbase.org/download/).

Preflight: **370 repository tests passed**; 60 development checkpoints/48 neural smokes checked; 12 selected checkpoints replayed and 12 score sets independently recomputed. The proposal remains outside scope.



---

# Appendix 38: docs/rna_pivot_controls_plan_20261107.md

Original file: `docs/rna_pivot_controls_plan_20261107.md`.

# Post-pilot optimization controls

Written November 7, 2026 after the first 100 GPU fits, before these additional control fits. The initial contact triple model was worse than pairwise, and the folding MLP improved over Adam-trained linear regression by only about 1.4%. These are explicitly post-pilot diagnostics, not a fresh untouched confirmatory test.

Alternative explanation to check: finite Adam optimization may underfit the controls. Freeze the existing data, splits, vocabularies, scopes and primary metrics. Add exact-normalization, double-precision GPU L-BFGS with strong-Wolfe line search to all three contact orders (up to 500 iterations), using four regularization settings selected solely by the existing validation histogram. Record gradient norm and optimizer calls. This is a convex linear exponential-family objective with redundant parameters; deterministic optimization does not need five nominally different seeds. Replay each selected checkpoint and recompute test likelihood from saved probabilities.

For folding add closed-form GPU ridge regression on precisely the existing train-standardized features, with four regularization settings, an unpenalized intercept and a pseudoinverse for redundant features. Select by condition-macro validation MAE. Replay selected coefficients and save all test predictions. Compare to the existing five-seed MLP and simple controls without retraining/selecting from test scores. Do not strengthen the original claims: independent-library contacts and multi-sequence schedule transfer remain untested. If the stronger controls erase a gain, report that plainly.

The inherited assay preparation hashes and source receipts identify the data. New config, source hashes, environment, exact command, checkpoints, metrics and script logs go into `results/runs/rna_pivot_controls_20261107_v1/`. Run a tiny synthetic CUDA normalization/solve smoke before the source-data fits. Synthetic smoke values are not research outcomes.



---

# Appendix 39: docs/rna_pivot_screen_plan_20261107.md

Original file: `docs/rna_pivot_screen_plan_20261107.md`.

# Five-direction feasibility and baseline screen

Frozen initial design: November 7, 2026, before response data inspection or model fitting. User authorized testing all five directions on Seeklab. Configuration: `configs/rna_pivot_screen_20261107.yaml`. These are bounded pilot gates, not publication-power claims or a new novelty certification.

## Shared protocol

First audit actual source tables and biological units for every direction. Exclude the retracted Liang et al. Cell study (retraction PMID 41344327), which the earlier brief incorrectly treated as an eligible source. Archive sources, failures, hashes, commands, resolved config and eligibility decisions. No labels may be invented to make an unavailable experiment runnable. Synthetic identifiability checks, if used, are diagnostics only.

Before predictive training confirm the existing feature coverage receipt has `rna_fm_used: true`, verify CUDA explicitly and save device/library versions. Models for new assays may use assay-specific features; that receipt does not imply all new assay RNAs have RNA-FM coverage. Smoke fits precede full fits, and there is no CPU fallback for GPU fits. GPU 0 initially; avoid GPU 5, which was occupied at inspection. CPU ingestion and statistical controls are legitimate and will be reported separately from GPU learning.

For eligible datasets use whole biological groups for 60/20/20 train/validation/test partitions (seed 20261107), identically across methods, and five initialization seeds (11/22/33/44/55). Fit normalization, filtering and nuisance parameters on training only. Compare validation-selected models with equal four-setting budgets (two learning rates by two weight decays), same optimizer/epochs/features. Select by the primary validation metric; access test predictions once after selection. Preserve split identifiers and raw predictions/checkpoints; re-evaluate saved checkpoints. Report individual seeds and paired group-bootstrap 95% intervals (2,000 draws); seeds are not biological replication. Require the stated practical gain and a lower confidence bound above zero for a continuation signal. A pilot pass supports further investigation only.

## 1. RNA versus locus intervention

Hypothesis: distinct transcript/locus modeling improves prediction of held-out intervention contrasts over a modality-conditioned model, measured by contrast MAE. Independent variable: explicit local-locus component; same features and budgets otherwise. Controls: expression, genomic distance and neighbor essentiality, RNA-targeted response where observed, modality-conditioned regression; no-KG and degree/randomized-KG controls if usable matched graph features exist. Never use the target locus's CRISPRi label as an input to its contrast prediction.

Eligibility: at least 50 matched loci in each of two compatible cell contexts, quantitative effects in both modalities, common outcome direction, timing and reagent efficacy metadata sufficient to bound confounding. These minima are screening rules, not a power calculation. Hold whole loci out and reserve a study holdout when two independent studies support it. Primary contrast is defined only after common-scale comparability is verified; cross-study standardized differences alone are not causal effects. Fail eligibility if this cannot be established. Continuation: at least 5% lower contrast MAE than the strongest control with positive paired confidence interval; no claim of causal identification from disagreement alone.

## 2. Multi-RNA contacts

Hypothesis: higher-order residual terms improve held-out molecular-set likelihood beyond a pairwise maximum-entropy model by at least 0.01 nats per cluster. Independent variable: higher-order terms, with identical molecule vocabulary, cluster-size conditioning and train-estimated abundance/detection controls. Reproduce the originating paper's null where code/data permit; otherwise declare that comparison incomplete. Compare abundance-only, pairwise maximum entropy, and regularized higher-order residual; generic set/MATCHA baselines required before a methods claim.

Eligibility: actual barcode-resolved RNA sets from at least three independent libraries, at least eight recurring molecule identities, biological replicate labels and compatible molecule annotations. Hold entire libraries out; never divide a cluster's triples across subsets. For a small predefined vocabulary enumerate all binary sets to normalize likelihood exactly; condition on observed set size. Validation tunes regularization. Assess replicate-consistent residual enrichment separately with cluster-level resampling. Failure: no residual after pairwise/marginal controls, unavailable clusters, or no independent replication. Proximity is not binding; mouse contacts do not validate a human KG.

## 3. ASO direct versus downstream effects

Hypothesis: sequence-constrained direct effects plus a shared intended-target response predict held-out reagent dose curves with at least 5% lower gene-averaged MAE than independent dose models and shared factors. Independent variable: direct/shared decomposition; controls include sequence-only compatibility and a DEMETER-style factor adaptation. Whole reagent/target holdouts prevent dose-row leakage. Fit library normalization and gene selection using training controls only. Use achieved target suppression only when it is available at the prediction time being claimed.

Eligibility: at least three distinct ASOs per intended target across at least two targets, multiple doses, biological replicates, sequences and intended-target identities. Direct attribution additionally requires independent cleavage/direct-effect truth; expression response alone supports prediction, not mechanistic attribution. Fail the original mechanistic claim if independent truth or identifying intervention diversity is absent; a response-prediction pivot must be labeled as a narrower endpoint.

## 4. Joint binding outcomes

Hypothesis: joint outcome constraints improve prediction of both target response and miRNA turnover under held-out interventions by at least 5% standardized MAE relative to independent/multi-output regressors. Independent variable: mechanistic coupling. Controls: TDMDfinder-like geometry, binding plus expression, ordinary multi-output regression, no-KG. Do not force exclusive fates.

Eligibility: at least 50 experimentally paired interaction/outcome records across five miRNA families, matched translation/other intervention conditions and non-positive-only sampling. Keep guide families and trigger transcripts disjoint; reserve independent study where available. Normalize outcomes using training scales and average the two outcome errors equally. Failure: missing paired measurements, uncontrolled family leakage, only positive trigger candidates, or simple geometry suffices. Static CLASH hybrid counts are not joint degradation labels.

## 5. Folding history

Hypothesis: a constrained latent dynamical model predicts held-out measured reactivities under an unseen transcription schedule with at least 5% lower MAE than a fixed kinetic simulator and unconstrained state-space model. Independent variable: learned transferable rate corrections; identical sequence/measurement inputs. Controls: prefix equilibrium folding, DrTransformer and appropriate R2D2 reconstruction, persistence and unconstrained dynamics.

Eligibility: at least five distinct sequence constructs with at least two controlled pause/speed schedules, replicate probing observations and actual schedule metadata. Hold whole sequences and schedules out; nucleotide/length rows are correlated. Length-indexed stopped-transcript assays alone fail this schedule-transfer endpoint. If only ligand-condition matrices exist, report that narrower opportunity separately. A simulator identifiability counterexample can reject an interpretation but cannot demonstrate biological success.

## Interpretation and artifacts

### Pre-fit amendment: narrower diagnostics

After inspecting metadata and file formats, before any fitting, add two explicitly weaker diagnostics. They do not relax or pass the original eligibility gates.

Contact diagnostic: use DMSO and actinomycin-D processed clusters, whole-barcode hash partitions (60/20/20), and a ten-RNA vocabulary chosen solely by DMSO-training cluster frequency. Only unambiguous noncoding RNA annotations count. Exclude clusters with more than 1,000 reads; condition likelihood on full-cluster read-count bin and the number of selected RNAs. Retain selected-set cardinalities 2–6. Enumerate all 1,024 states for exact normalization. Fit one-body, pairwise and pairwise-plus-triple log-linear models with identical one-body bin effects, four equal optimizer settings and five seeds. Tune on DMSO validation; evaluate DMSO test and ACTD test once. Test likelihood gain over pairwise and inspect transfer. Shared treatment sources do not establish independent replicate validation, and barcode-bootstrap intervals quantify conditional sampling uncertainty only. Replication and the originating null remain required before promoting the original idea. No mouse-to-human KG claim is allowed.

Folding diagnostic: forecast the next length-indexed, background-corrected HQ reactivity using the preceding three observed unsmoothed profiles. Use BzCN assays from the three family directories and each ligand condition; train on replicate 1's earliest 60% of lengths, tune on its next 20%, and evaluate only replicate 2's final 20%. Replicate 2's prior profiles are legitimate forecast inputs, not training targets. Exclude low-depth/nonfinite rates, cap absolute rate at 0.1, and fit feature/target scales on training only. Baselines: previous profile, training-mean and linear autoregression; compare a 32-unit MLP with the same four optimizer settings and seeds. Metric is MAE in raw background-corrected reactivity units, averaged equally over assay conditions. Report condition/family errors; no broad confidence claim from three families. This tests measured length-profile forecasting, not folding-state identification, equilibrium structures or unseen speed schedules. Existing kinetic simulators are not directly comparable to this narrower measurement-forecast task and remain mandatory for the original claim.

Alternative explanations include assay/study-scale differences, reagent efficacy, abundance/detection biases, related sequence leakage, shared controls and indirect labels. Eligibility checks and group splits address these only to the extent metadata permit. Record unresolved confounds explicitly. No pilot winner becomes an IJCAI contribution without a separate algorithmic novelty audit and stronger external validation.

Every run writes under `results/runs/<run_name>/` with `summary.json`, `links_report.txt`, script logs, input receipts, environment and the exact commands. Failures remain preserved. Amendments required by actual formats must be written before fitting, with the rationale; never silently relax eligibility after seeing results.



---

# Appendix 40: docs/rna_reliable_discovery_plan.md

Original file: `docs/rna_reliable_discovery_plan.md`.

# Reliable discovery pilots: locked design

Written November 3, 2026 before new experiment outcomes. Configuration:
`configs/rna_reliable_discovery.yaml`. These implement the latest three proposals:
claim specificity under identity ambiguity; provenance/observation-aware learning;
and joint identity/edge verification. They are feasibility pilots, not complete
IJCAI evidence or experimentally confirmed biology.

## Data and scope

Rescan existing NPInter source tables against sequence-covered RNA nodes. Exact
accessions and conservative version normalization precede name fallback; ambiguous
or conflicting matches and quarantined nodes are excluded. Retain all mapped pairs
as forbidden unlabeled samples, including predicted-only pairs. Primary positives
require a configured evidence tier and a PMID. Retain source witnesses, distinguish
copies of the same interaction/publication from independent publications, and keep
all PMIDs of a positive pair in a single publication-connected split component.
Assign whole components independently to train/validation/test with configured
categorical probabilities and seeds; report realized sizes rather than forcing
large components into the same phase to achieve nominal ratios.
Report actual imbalance, largest components, and minimum-count failures. A failed
real-data feasibility gate remains a failure; do not silently substitute random
edge splits. Publication-grouped splits can share RNA entities and sequence
families; they do not establish cold-family generalization.

Training positives are divided into message topology and supervised labels. All
supervised targets are absent from topology. No held-out publication supplies
topology. Match one type/degree-stratum unlabeled pair per positive where feasible,
with all source-known pairs forbidden and candidate sets disjoint across phases.
Absence from NPInter is not a negative biological truth. Evaluation concerns this
observed-versus-unlabeled benchmark, whose nominal positive prevalence is 0.5.

## Shared training and selection

Use verified RNA-FM features with one fixed two-layer GraphSAGE pair predictor.
The representation receives no publication IDs, witness counts, synthetic truth,
or evaluation labels. Normalize input features on training nodes only. Model
architecture, optimization budget and candidate sets are matched across evidence
conditions. Five seeds and three source partitions measure optimization and
partition sensitivity, not fifteen independent biological datasets. No tuning of
the architecture against these test results. Select checkpoints by validation AP.
Smoke each training condition before its full fit, require CUDA explicitly, save
state/optimizer/config/history/predictions, and replay the selected checkpoints.

## 1. Hierarchical claims under identity uncertainty

Hypothesis: a robust hierarchical policy yields greater mean claim specificity
at a fixed empirical error target than a hierarchical mean-score policy. Generate
same-type alternative identities using sequence-feature nearest neighbors, without
using interaction labels. Randomize their order and conceal the true original
identity. This is a controlled identity-corruption stress test; these alternatives
are not asserted to be real isoforms or naturally ambiguous accessions. The true
mapping is fixed per target node and shared across all its records. Candidate
alternatives receive shared node-level Dirichlet identity priors. The concealed
original identity is placed at an index sampled from that prior. This is an
explicitly calibrated synthetic prior, not a probability learned from biology;
the distractor generation uses the original sequence to create difficult cases.

Broad claims identify a record-level association; fine claims additionally name
the correct molecular identity. Compare canonical, mean/max abstention, mean
hierarchical and robust hierarchical policies with the same action options where
applicable. Calibration uses validation only, risk target 0.1, utility 1 for broad
and 2 for fine claims, minimum validation sample count reported. Score positive
correctness against frozen benchmark labels and identity correctness against the
concealed mapping. Report errors, coverage, utility and fine-claim fraction, plus
candidate-size/identity-confidence strata. No finite-sample biological risk
guarantee is claimed from an empirical validation threshold.

Reject the improvement claim if paired utility gain over hierarchical mean is
below 0.01, positive in fewer than 80% of runs, its descriptive paired interval
includes zero, or empirical test error exceeds target +0.02. A positive simulation
result supports only this corruption mechanism. Natural identity adjudication is
a separate unmet gate for a paper claim.

## 2. Dependent and incompletely observed evidence

Hypothesis: publication-deduplicated, capture-propensity-adjusted PU learning
improves held-out benchmark AP over both deduplicated BCE and ordinary nnPU,
while remaining invariant to additional copies of the same witness.

Use the real publication ledger for counts and overlap diagnostics. Because
unobserved biological truth and observation probabilities are not identified by
this ledger, run an explicit controlled capture experiment: two simulated
conditionally independent observation channels capture annotated positive
training records with covariate-dependent probabilities. Original sampled
nonedges are benchmark negatives only. Mask uncaptured positives into the
unlabeled pool. A fixed composition-derived covariate controls capture without
using test labels. Repeated record copies have one underlying event identity.

Include a fully observed benchmark-label reference for the identity and
verification studies, separate from the observation-process comparison.
Compare naive record-weighted BCE, publication-deduplicated BCE, standard nnPU,
stratified capture-recapture propensity-adjusted nnPU, and an oracle-propensity
reference. Propensity estimates use training capture overlaps only, never the
hidden true class of unlabeled examples. The benchmark class prior is supplied
and prior sensitivity is evaluated at 0.3/0.5/0.7; no claim that this is the
unknown biological prevalence. Cap propensity weights using the configured
floor. Sparse-overlap strata use a documented pooled training estimate.

Run duplicate multipliers 1/5/20 on saved-event pooling and verify exact
invariance of deduplicated objectives/gradients, alongside naive sensitivity.
This property is shared by a simple dedup baseline and is not an improvement
claim by itself. Primary AP is evaluated on untouched source-held-out data.
Controls share each capture realization, random initialization, architecture,
training budget and validation cohort. Report effective positive/unlabeled counts,
estimated/true propensities (truth diagnostic only), AP, top-K recovery and losses.

Reject predictive-gain claim if it fails either named baseline by 0.01 AP, 80%
positive runs, and an interval excluding zero. A positive result is conditional
on the simulated capture assumptions; unknown real source dependence and noisy
positive labels remain unresolved. No probability of biological truth is certified.

## 3. Joint identity/edge verification

Hypothesis: a mixed-action lookahead policy recovers more correctly identified
benchmark-positive records per budget than the best fixed alternative policy.
Use the same hidden identity mappings and frozen predictor as Idea 1. A simulated
edge query reveals the benchmark association label of one record; an identity
query resolves the target-node mapping shared by several records. A verified
specific positive requires both the positive label and resolved identity. Oracle
labels/identities are accessible only after selecting and paying for an action.

Compare score-first (verify then resolve positives), uncertainty, random,
resolve-first and two-step expected-yield lookahead, under identical available
actions, costs, records and budgets. Identity cost varies 0.5/2/5, edge cost 1,
budgets 20/50/100. Score acquisition depends only on visible beliefs and prior
query results, never unrevealed truth. Select no policy using test results.
Save all actions/outcomes, cumulative cost and verified-positive discovery curves.
Resolving identity updates unqueried records with the corresponding candidate
score. Each budget is replayed separately because the action policy depends on
remaining budget. Normalized curve area divides by total budget and by the
number of benchmark-positive records in the evaluation pool; this denominator
is used for evaluation only and is invisible to acquisition.
The oracle is a retrospective simulator, not a wet-lab experiment or an annotation
cost measurement. Frozen benchmark-negative labels do not establish nonbinding.

Reject the budget-efficiency claim if average normalized discovery-curve area
fails the strongest alternative by 0.01 with 80% positive runs and a paired
interval excluding zero, or gains reverse across most cost settings. Report every
budget and cost; no favorable cost-setting selection after test access.

## Uncertainty, reproducibility and claim gates

Save per-seed/per-partition results and paired contrasts. Use publication-component
bootstrap sensitivity for predictive metrics where enough groups exist; report
descriptive run-level intervals without pretending overlapping runs are independent
experiments. Sparse source groups or unbalanced splits restrict external claims.
Alternative explanations: synthetic-prior correctness, candidate-set difficulty,
large publication dominance, observation mechanism misspecification, class-prior
choice, test reuse, and action costs. Report them and all failed/null controls.

Every run writes `results/runs/<run_name>/summary.json`, `links_report.txt`, logs,
input/config/code hashes, split manifests, feature checks, source ledger, predictions,
checkpoints, replay receipts, metrics and claim classifications. Main-paper claims
require natural identity truth, independently sampled biological evidence, strong
published comparator implementations and broader datasets; these pilots cannot
clear those gates. Preserve all frozen historical graphs/checkpoints. No training
begins until the plan/config hashes and preflight result are recorded.



---

# Appendix 41: docs/rna_reliable_discovery_results.md

Original file: `docs/rna_reliable_discovery_results.md`.

# Three reliable-discovery ideas: implementation and results

Completed November 3, 2026 on `seeklab`. **All three minimal prototypes were
implemented and tested. None currently supports the stronger proposed paper
contribution under the completed controls.** This conclusion concerns these
implementations and datasets; it does not establish that the broader questions
are unproductive or that a more substantive method could not work.

The final assessment incorporates the extra controls. The original report's
positive verification gate is retained as historical evidence and is superseded
by the stronger-baseline assessment for claims about incremental value.

## Execution and verification

- 150 full GPU fits, 150 smoke tests and 150 selected-checkpoint replays.
- Three publication-separated partitions, five initialization seeds and ten
  objective/class-prior combinations per partition/seed.
- 15 identity simulation runs; 75 identity-policy evaluations.
- 945 verification histories: 675 initial evaluations plus 270 stronger controls.
- **442 repository tests passed; zero failures, errors or skips.**
- Metrics were recomputed from saved predictions; split overlap, checkpoint
  hashes, validation selection, shared observation draws and oracle budgets were
  checked. This was an author audit, not an independent external review.

Training and initial reporting completed detached from SSH on GPUs 0, 1 and 4.
Both studies finished; no remaining training is queued for these pilots.

## 1. Choosing the specificity of a prediction — unsupported

Implemented canonical identity selection, mean/max-score abstention, a mean-score
hierarchical policy and a conservative hierarchical policy. Fine claims require
the correct concealed identity; broad claims require only the record-level
benchmark association. Thresholds were selected on validation against an empirical
10% error target. Alternatives were same-type sequence-feature neighbors with
explicitly generated identity priors, not naturally adjudicated isoforms.

The conservative method's mean specificity utility was **0.001994**, versus
**0.002137** for hierarchical mean. It improved utility in **0/15 runs**. It made
only **7 claims across all runs, of which 3 were incorrect**. Its mean retained
coverage was about **0.10%**; the highest run-level claim error was 50%.

The pooled 3/7 error rate is different from the original plot's unweighted mean
run error of 6%, which assigns zero error to runs making no claims. Neither
quantity establishes reliable high-coverage prediction. The method mostly
abstained and did not meet the improvement criterion.

## 2. Learning from dependent/incompletely observed evidence — unsupported

Implemented copied-record BCE, deduplicated BCE, standard nonnegative PU risk,
capture-propensity-adjusted PU risk and an oracle-propensity reference. A fully
observed benchmark-label reference supplies the other studies' fixed predictor.
All learned models share the same architecture, data and training budget.

For the fixed primary supplied class prior of 0.5, mean held-out AP was:

- Fully observed reference: **0.68013**.
- Copied-record BCE: **0.65919**.
- Deduplicated BCE: **0.66396**.
- Standard nnPU: **0.67209**.
- Provenance-adjusted PU: **0.66599**.
- Oracle-propensity PU: **0.66302**.

Provenance PU improved on deduplicated BCE by only **0.20 AP percentage points**,
with a descriptive interval spanning zero, and was **0.61 points below standard
nnPU**. Only 4/15 and 3/15 runs, respectively, had positive differences against
these baselines. Publication-component bootstrap intervals also span zero in
every partition. The claimed predictive improvement is unsupported.

Deduplicated objective gradients were exactly invariant to 1/5/20 copies of the
same witness in the deterministic stress test. Ordinary deduplication shares
this property; it is an implementation check, not a novel predictive result.

Capture channels and record duplication were simulated over real RNA features.
Conditional capture independence and the supplied class prior are assumptions,
not identified biological quantities from NPInter. Sensitivity fits used class
priors 0.3/0.5/0.7; the primary result was not switched after testing.

## 3. Choosing identity versus interaction verification — initial positive did not survive stronger controls

Implemented score-first, random, uncertainty-based, resolve-first and joint
lookahead acquisition. An identity query resolves all candidate records sharing
that target; an interaction query reveals one benchmark label. A verified
specific positive requires both paid outcomes. Identity resolution costs were
0.5/2/5, interaction verification cost 1, and budgets 20/50/100.

The initial comparison favored joint lookahead over score-first: **+1.032
percentage points** in positive-count-normalized discovery-curve area, with
positive differences in all 15 runs. This passed the initial simulator gate.

A separate post-pilot study added two stronger controls without retraining or
tuning the proposed policy:

- **Cost-aware myopic:** joint lookahead gained **0.861 points**, descriptive
  interval **[0.647, 1.100]**, positive in 15/15 runs. This was below the fixed
  one-point practical improvement threshold.
- **Grouping only, all model scores set to 0.5:** joint gained only **0.083
  points**, interval **[−0.164, 0.319]**, positive in 8/15 runs. The difference
  does not establish added value from RNA prediction scores.

At budget 100, averaged over every partition, seed and identity cost, the mean
number of verified benchmark-positive records was **44.27** for joint lookahead,
**45.73** for grouping only, **37.76** for cost-aware myopic and **37.11** for
score-first. These final-budget counts are a different metric from curve area.

The gain appears largely attributable to sharing identity-resolution costs
across grouped records in this simulator. The stronger contribution of an
RNA-informed discovery policy remains unsupported. The literal resolve-all-first
baseline spent its budget resolving identities and recovered no verified records;
it is a weak baseline, not evidence for methodological superiority.

## What data was actually evaluated

The preparation scanned **2,734,562 NPInter rows**, retained 76,236 uniquely
mapped nonquarantined pairs in the evidence ledger, and selected **4,776 eligible
positive pairs with publication provenance**. Including inherited graph pairs
and conservative ambiguous alias exclusions, 105,122 pairs were forbidden as
unlabeled candidates. Quarantined records were excluded from positive labels.

All PMIDs connected by a primary interaction remain in one publication component.
There were 1,408 components; the largest contained 1,698 assertions. This creates
substantial imbalance, which was reported rather than repaired using test scores.

- Partition 20261130: 1,749 supervised training positives, 1,043 validation and
  234 test; 1,750 separate message edges.
- Partition 20261201: 2,188 / 199 / 200 positives; 2,189 message edges.
- Partition 20261202: 931 / 2,000 / 214 positives; 932 message edges. Validation
  positives were capped from 2,699 by the prespecified maximum.

Each phase uses one type/degree-matched unlabeled pair per positive. Source-known
pairs, ambiguous alias matches and previous-phase candidates were excluded.
Degree matching used the available whole-source degree distribution as a
candidate-sampling control, not as a predictor input. This is a source-held-out
benchmark, not a historically frozen temporal deployment simulation. RNA entities
and sequence families may overlap between phases. The three partitions themselves
overlap; fifteen runs are not fifteen independent biological datasets.

The GraphSAGE predictor uses genuine 640-dimensional RNA-FM features, sequence
composition and RNA types. It has two 64-wide layers and the fixed training recipe
in the configuration. The previously completed pairing-model gains use different
cohorts and protocols and must not be compared as a common leaderboard here.

## What the experiments permit us to say

“We implemented three reliability-oriented ncRNA discovery prototypes and tested
their mechanisms under controlled identity, observation and verification
simulations. The identity and provenance predictors did not meet their improvement
criteria. A promising verification-policy result was explained by a simple
grouping control, so we do not claim an established new AI method or biological
discovery.”

These are completed feasibility studies. The paper-level proposals additionally
need natural identity adjudication, independently sampled experimental outcomes,
strong published baselines, a substantive technical advance and broader datasets.
More initialization seeds alone would not resolve those gaps. For the course,
the corrected KG, reproducible evaluation and the strong-control lesson are
concrete deliverables.

## Artifacts and commands

- [Final combined assessment](completed_experiments/reliable_discovery/final_assessment.json).
- [Final figure including stronger controls](completed_experiments/reliable_discovery/final_results.png).
- [Original audited results](completed_experiments/reliable_discovery/audited_results.json).
- [Original verification receipt](completed_experiments/reliable_discovery/verification.json).
- [Stronger controls](completed_experiments/reliable_discovery/verification_controls/summary.json).
- [All 442 tests](completed_experiments/reliable_discovery/verification_controls/tests.xml).
- [Frozen pilot design](rna_reliable_discovery_plan.md) and [post-pilot control design](rna_verification_controls_plan.md).

Main configuration: `configs/rna_reliable_discovery.yaml`. Control configuration:
`configs/rna_reliable_verification_controls.yaml`. Original data-preparation
attempts v1/v2 were retained; the executed study is **v3**. Historical experiments
were not overwritten.

Remote directories:

`/home/tkadam/rna_remote/results/runs/rna_reliable_discovery_20261103_v3/`

`/home/tkadam/rna_remote/results/runs/rna_reliable_verification_controls_20261103_v1/`

The local final evidence archive is
`results/rna_reliable_discovery_20261103_final_evidence.zip`. It contains code
snapshots, predictions, histories, tests and claim receipts. Raw source tables,
large feature matrices and checkpoints remain on SSH. The original evidence
archive is also retained. Full archive SHA-256 is recorded in
`completed_experiments/reliable_discovery/verification_controls/final_package_receipt.json`.

Use a new run name for replication; completed outputs intentionally refuse
overwrite. The two tiny training-history versus reloaded-validation AP changes
(maximum 5.35e−7) are documented in the verification receipt. All saved metrics
match their saved prediction vectors.



---

# Appendix 42: docs/rna_verification_controls_plan.md

Original file: `docs/rna_verification_controls_plan.md`.

# Additional verification controls

This post-pilot stress test was specified after observing the original positive
joint-lookahead result. It does not replace or retune the frozen original study.
No new model training, test threshold selection or acquisition-parameter tuning
is permitted. Reuse all fifteen saved feature-score realizations, concealed
identities, benchmark labels, action costs and budgets.

Compare the original joint policy with (1) cost-aware myopic selection and
(2) the same joint algorithm using uniform 0.5 scores for every candidate and
record, while allowing paid outcomes to update visible state. The latter uses
group membership and revealed labels but no RNA feature information. It tests
whether cost sharing alone explains the policy's benefit.

Myopic edge value is p / (edge_cost + p * identity_cost) for unresolved targets
and p / edge_cost for resolved targets. A paid identity query with n already
confirmed positives has value n / identity_cost. Resolve identities only when
they have confirmed positives; do not anticipate future group queries. Allow
identical paid oracle answers and identity-conditioned score updates.

The joint superiority claim survives only if it improves mean positive-count-
normalized discovery-curve area by at least 0.01 over both added controls, is
positive in at least 80% of paired runs and has a descriptive interval excluding
zero. Report all costs/budgets. Overlapping seeds/partitions are not independent
biological replications. Controls and original results remain simulations.



---

# Original user-provided research-idea attachment

This appendix preserves the initial pasted idea brief supplied by the user; its claims are historical and require the later audits above.

For an IJCAI main-track target: one idea has the clearest potential, a second is conditional, and none is currently submission-ready. That is my research assessment, not an acceptance prediction.
IJCAI evaluates originality, correctness, significance and potential impact—not merely whether an application is new. Its published main-track criteria support that distinction. Official criteria.
Idea 2 — Prediction under uncertain molecular identity: strongest candidate
This could become a broader AI problem:
How should a graph model predict relationships when the identities of its nodes are uncertain?

RNA provides a concrete application: an accession can refer to a precursor, alternative transcripts, or conflicting sequence mappings.
For a competitive paper, we would need:
- A technical contribution beyond averaging alternative mappings or filtering ambiguous nodes.
- A precise distinction from existing entity-alignment and uncertainty methods.
- Evidence that it improves prediction reliability at comparable coverage.
- Multiple datasets or tasks demonstrating that the contribution extends beyond one local mapping problem.
Entity alignment is already an established IJCAI topic, so “resolve ambiguous entities” alone is insufficient. Our proposed distinction would be propagating unresolved identity uncertainty into downstream predictions and deciding what specificity of claim is justified. Example prior IJCAI work.
Verdict: worth developing toward IJCAI, subject to a deeper methods audit and data feasibility.
Idea 3 — Transfer from associations to duplex prediction: conditional candidate
This could become a general learning problem:
When can abundant, weak evidence improve prediction of a scarce, stronger experimental endpoint?

It would need a substantive method for handling different evidence-generating processes, with convincing improvements over pooling, weighting, multitask learning and existing weak-supervision approaches.
Simply separating edge types or adding another prediction head would be too incremental. A strong RNA-specific result could still make a good computational-biology paper without meeting the broader AI contribution we are targeting.
Verdict: possible, but requires substantially more methodological development.
Idea 1 — Mapping/provenance benchmark: strongest course project, weaker standalone IJCAI pitch
The current version is primarily a data-quality and evaluation study. It could become a substantial paper if it demonstrates a widespread failure mode that changes conclusions across resources and methods. Fixing our own pipeline and reporting corrected scores would not be enough.
Verdict: valuable foundation; I would not currently make it our primary IJCAI submission idea.
My recommendation is to combine their roles: use Idea 1 to establish a trustworthy benchmark, then develop Idea 2 as the central research contribution, keeping the ncRNA KG as the application and course demonstration.
That gives us one coherent paper direction: reliable link prediction when molecular identities are uncertain, with a course deliverable that remains useful even if the new method does not outperform its controls.

 
Tuesday 3:51 PM







I want 3 clearest potential ideas







3:56 PM






Worked for 1m 41s



I would replace the earlier shortlist with these three more focused proposals for an IJCAI-style paper. Each has a concrete AI problem, a proposed technical contribution, and an experiment that could establish its value. They are research bets—not three certified novel methods.
One correction matters: joint entity resolution and link prediction already appeared in Knowledge Graph Identification. Therefore, our first idea needs a narrower contribution than “handle uncertain identities.” Prior work.
1. Link prediction that chooses how specific a claim it can safely make
Research question: When molecular identity is ambiguous, can a model determine whether the evidence supports a gene-level, transcript-level, or mature-miRNA-level interaction?
Concrete example: A record supports an association involving a miRNA precursor, but its mature arm is unresolved. The model could predict a precursor-level association while withholding a specific 3p–transcript claim.
Proposed contribution: A prediction framework that jointly chooses the relationship and the resolution of its claim. Instead of forcing an identity choice or discarding the record, it returns the most specific supported prediction. The technical work would be an objective and decision rule controlling errors across these levels, under explicitly stated assumptions.
Decisive experiment: Compare against canonical mapping, averaging alternatives, ambiguity filtering, and ordinary uncertainty-based abstention. At the same error rate, does our method produce more useful, more specific correct claims?
What would make it paper-worthy: A general formulation, a substantive algorithm, and consistent gains on independently adjudicated RNA data plus another suitable KG task. Merely returning score intervals would be insufficient.
Course version: A small identity-resolved benchmark and a graph demonstration showing why some predictions can be transcript-specific while others cannot.
Main risk: Obtaining enough independently verified identity and interaction labels.
My assessment: strongest balance of methodological potential and connection to our project.
2. Link prediction that distinguishes repeated evidence from independent evidence
Research question: Can a model learn from incomplete scientific graphs without confusing database duplication and research popularity with biological support?
Concrete example: Five databases may repeat one experiment. A different interaction might have two genuinely independent experiments. Counting database occurrences can give the wrong impression of evidential strength.
Proposed contribution: A learning framework representing the chain:
experiment → publication → database record → graph edge
It would model both dependence between evidence records and the unequal likelihood that different interactions are studied or recorded. A useful design target is that copying an existing record into another database should not increase confidence, while independent corroboration can.
Positive–unlabeled learning and source-dependence modeling already exist. The contribution must address their interaction in graph prediction, with explicit assumptions about what can be inferred from observed records. PU learning precedent, dependent-source precedent.
Decisive experiment: Introduce controlled duplication and observation bias, then evaluate on independently held-out experiments. Compare with simple deduplication, evidence weighting, standard PU learning and source-aware baselines.
What would make it paper-worthy: Better generalization to independent evidence—not just insensitivity to duplicated rows—and an explanation of when the method can separate biological signal from observation bias.
Course version: A provenance graph, duplication stress test and matched model comparison.
Main risk: Biological interaction probability and observation probability may be impossible to separate without additional assumptions or independently sampled evidence.
My assessment: strongest reuse of our existing data and source-audit work.
3. A discovery system that decides whether to resolve an identity or test an interaction next
Research question: With a limited verification budget, which action produces the most reliable discoveries?
Concrete example: We could spend effort checking one predicted interaction, or first resolve an uncertain RNA identity that affects dozens of predictions. The highest-scoring edge is not necessarily the best next action.
Proposed contribution: A sequential decision method choosing between identity resolution and interaction verification, accounting for their different costs and their effects on other predictions. The objective is verified interaction recovery per budget, rather than uncertainty reduction alone.
Active entity alignment and budgeted information gathering already exist. The proposed distinction is jointly choosing between these action types to improve downstream discovery. ActiveEA, IJCAI information-gathering precedent.
Decisive experiment: Hide known identities and interaction outcomes in a curated benchmark. Compare against top-score selection, uncertainty sampling, resolve-all-identities-first, and cost-aware active-learning baselines. Measure verified positives recovered as budget increases.
What would make it paper-worthy: A decision algorithm that captures the value of resolving shared uncertainty and outperforms strong alternatives across realistic costs and imperfect verification outcomes.
Course version: A replayable discovery simulator over the KG. This demonstrates retrospective recovery, not new biological discovery.
Main risk: Artificial verification costs or unrealistic simulated outcomes could make the results unconvincing.
My assessment: clearest decision-making contribution, but requires the most new experimental infrastructure.
My first choice is Idea 1. Idea 2 is the most natural continuation of our existing work; Idea 3 is the strongest alternative if you prefer active learning and decision-making. I would pursue one, with the corrected KG and provenance audit serving as its experimental foundation.

 
3:58 PM


---

# Portable code and configuration inventory


## configs

- `configs/integrated_encoder_environment.yaml`
- `configs/integrated_encoder_environment_v2.yaml`
- `configs/integrated_encoder_environment_v3.yaml`
- `configs/integrated_ncrna_20261102.yaml`
- `configs/integrated_ncrna_20261102_v2.yaml`
- `configs/integrated_study_protocol.yaml`
- `configs/kg_explorer.yaml`
- `configs/leaderboard_variants.yaml`
- `configs/meeting_linkpred.yaml`
- `configs/protein_context_transfer.yaml`
- `configs/protein_residual.yaml`
- `configs/rna_candidate_pilot.yaml`
- `configs/rna_candidate_source_audit.yaml`
- `configs/rna_cold_training.yaml`
- `configs/rna_composition_source_audit.yaml`
- `configs/rna_embedding_audit.yaml`
- `configs/rna_encoder_comparison.yaml`
- `configs/rna_five_ideas.yaml`
- `configs/rna_five_ideas_v2.yaml`
- `configs/rna_interaction.yaml`
- `configs/rna_novelty_audit.yaml`
- `configs/rna_pairing.yaml`
- `configs/rna_pairing_ensemble.yaml`
- `configs/rna_pairing_ensemble_v2.yaml`
- `configs/rna_pivot_controls_20261107.yaml`
- `configs/rna_pivot_screen_20261107.yaml`
- `configs/rna_reliable_discovery.yaml`
- `configs/rna_reliable_verification_controls.yaml`

## scripts

- `scripts/aggregate_seeds.py`
- `scripts/analyze_features.py`
- `scripts/audit_leaderboard_variants.py`
- `scripts/audit_meeting_results.py`
- `scripts/audit_rna_candidate_sources.py`
- `scripts/audit_rna_embeddings.py`
- `scripts/audit_rna_pivot_eligibility.py`
- `scripts/build_disease_edges.py`
- `scripts/build_graph.py`
- `scripts/build_kg_explorer.py`
- `scripts/build_leaderboard_smore.py`
- `scripts/build_meeting_bundle.py`
- `scripts/build_meeting_protein_features.py`
- `scripts/build_mirna_families.py`
- `scripts/build_relation_embeddings.py`
- `scripts/cache_leaderboard_circles.py`
- `scripts/cache_leaderboard_pair_features.py`
- `scripts/cache_leaderboard_proposals.py`
- `scripts/cache_leaderboard_subgraphs.py`
- `scripts/cache_leaderboard_walks.py`
- `scripts/check_coverage_shortcut.py`
- `scripts/check_kg_explorer.mjs`
- `scripts/check_ready.py`
- `scripts/check_shortcuts.py`
- `scripts/consolidate_presentation_results.py`
- `scripts/develop_rna_pairing.py`
- `scripts/download_data.py`
- `scripts/execute_checkpoint_repair.py`
- `scripts/execute_gpu_pipelines.py`
- `scripts/execute_graphgpt_width_repair.py`
- `scripts/execute_leaderboard_auxiliary.py`
- `scripts/execute_leaderboard_batch.py`
- `scripts/execute_leaderboard_cache.py`
- `scripts/execute_leaderboard_cpu.py`
- `scripts/execute_leaderboard_extension.py`
- `scripts/execute_leaderboard_queue.py`
- `scripts/execute_leaderboard_verification.py`
- `scripts/execute_meeting_matrix.py`
- `scripts/execute_parallel_graphgpt.py`
- `scripts/export_rna_candidate_pilot.py`
- `scripts/extract_disease_features.py`
- `scripts/extract_integrated_embeddings.py`
- `scripts/extract_node_features.py`
- `scripts/extract_rinalmo_compatible.py`
- `scripts/featurize_graph.py`
- `scripts/fetch_five_ideas_sources.py`
- `scripts/fetch_rna_pivot_sources.py`
- `scripts/finalize_meeting_artifacts.py`
- `scripts/finalize_reliable_discovery.py`
- `scripts/generate_project_handoff.py`
- `scripts/generate_resource_report.py`
- `scripts/inspect_rna_pivot_sources.py`
- `scripts/inventory_leaderboard_variants.py`
- `scripts/launch_rna_pivot_diagnostics.py`
- `scripts/measure_family_leakage.py`
- `scripts/measure_tier_pair_overlap.py`
- `scripts/meeting_preflight.py`
- `scripts/meeting_sequence_sources.py`
- `scripts/package_reliable_discovery.py`
- `scripts/plot_kg_overview.py`
- `scripts/plot_reliable_discovery_final.py`
- `scripts/prepare_integrated_ncrna.py`
- `scripts/prepare_integrated_study.py`
- `scripts/prepare_meeting.py`
- `scripts/prepare_reliable_discovery.py`
- `scripts/prepare_rna_pivot_diagnostics.py`
- `scripts/queue_bounded_smokes.py`
- `scripts/queue_checkpoint_repair.py`
- `scripts/queue_gpu_pipelines.py`
- `scripts/queue_graphgpt_width_repair.py`
- `scripts/queue_leaderboard_remaining.py`
- `scripts/queue_parallel_graphgpt.py`
- `scripts/queue_protein_context_transfer.py`
- `scripts/queue_protein_context_transfer_v2.py`
- `scripts/queue_protein_residual.py`
- `scripts/queue_reliable_discovery.py`
- `scripts/queue_rna_pairing.py`
- `scripts/repair_leaderboard_queue.py`
- `scripts/repair_rinalmo_extraction.py`
- `scripts/replay_leaderboard_checkpoints.py`
- `scripts/report_links.py`
- `scripts/report_meeting_results.py`
- `scripts/report_reliable_discovery.py`
- `scripts/report_rna_cold_training.py`
- `scripts/report_rna_encoder_comparison.py`
- `scripts/report_rna_pairing.py`
- `scripts/report_rna_pairing_ensemble.py`
- `scripts/rna_pairing_families.py`
- `scripts/run_integrated_gpu_job.py`
- `scripts/run_integrated_pipeline.py`
- `scripts/run_leaderboard_ensembles.py`
- `scripts/run_leaderboard_eps.py`
- `scripts/run_leaderboard_heuristics.py`
- `scripts/run_leaderboard_native.py`
- `scripts/run_leaderboard_variant.py`
- `scripts/run_meeting_benchmark.py`
- `scripts/run_meeting_multitask.py`
- `scripts/run_pipeline.py`
- `scripts/run_protein_context_transfer.py`
- `scripts/run_protein_residual.py`
- `scripts/run_reliable_discovery.py`
- `scripts/run_rna_cold_training.py`
- `scripts/run_rna_encoder_comparison.py`
- `scripts/run_rna_pairing_ensemble.py`
- `scripts/run_rna_pairing_ensemble_v2.py`
- `scripts/run_rna_pivot_controls.py`
- `scripts/run_rna_pivot_diagnostics.py`
- `scripts/run_smoke_then_train.py`
- `scripts/run_verification_controls.py`
- `scripts/setup_integrated_encoders.py`
- `scripts/smoke_meeting_features.py`
- `scripts/test_five_research_ideas.py`
- `scripts/train_integrated_disease.py`
- `scripts/train_integrated_encoder_probe.py`
- `scripts/train_kg.py`
- `scripts/update_leaderboard_coverage.py`
- `scripts/verify_five_ideas.py`
- `scripts/verify_integrated_study.py`
- `scripts/verify_protein_context_transfer.py`
- `scripts/verify_protein_context_transfer_v3.py`
- `scripts/verify_reliable_discovery.py`
- `scripts/wait_leaderboard_dependency.py`

## src

- `src/__init__.py`
- `src/datasets/__init__.py`
- `src/datasets/disease_ontology.py`
- `src/datasets/evidence.py`
- `src/datasets/hmdd.py`
- `src/datasets/lncrna_disease.py`
- `src/datasets/npinter.py`
- `src/datasets/pivot_sources.py`
- `src/datasets/rfam.py`
- `src/datasets/rna_disease.py`
- `src/graph/__init__.py`
- `src/graph/build.py`
- `src/graph/cold_training.py`
- `src/graph/dedup.py`
- `src/graph/evidence.py`
- `src/graph/five_ideas.py`
- `src/graph/integrated_protocol.py`
- `src/graph/joint.py`
- `src/graph/mirna_families.py`
- `src/graph/protein_context.py`
- `src/graph/publication_paths.py`
- `src/graph/relations.py`
- `src/graph/reliable_discovery.py`
- `src/graph/splits.py`
- `src/graph/stats.py`
- `src/graph/verification_controls.py`
- `src/models/__init__.py`
- `src/models/author_linkpred.py`
- `src/models/graphgpt_author.py`
- `src/models/hetero_gnn.py`
- `src/models/leaderboard_remaining.py`
- `src/models/leaderboard_variants.py`
- `src/models/link_predictor.py`
- `src/models/meeting_linkpred.py`
- `src/models/node_embeddings.py`
- `src/models/pivot_diagnostics.py`
- `src/models/protein_context.py`
- `src/models/protein_residual.py`
- `src/models/publication_disease.py`
- `src/models/relation_encoder.py`
- `src/models/reliable_discovery.py`
- `src/models/rna_encoder.py`
- `src/models/rna_pairing.py`
- `src/models/rna_representations.py`
- `src/preprocessing/__init__.py`
- `src/preprocessing/id_normalization.py`
- `src/preprocessing/id_reconcile.py`
- `src/preprocessing/reference_sequences.py`
- `src/preprocessing/sequence_retrieval.py`
- `src/utils/__init__.py`
- `src/utils/cache.py`
- `src/utils/config.py`
- `src/utils/integrated_artifacts.py`
- `src/utils/integrated_metrics.py`
- `src/utils/logging_utils.py`
- `src/utils/seed.py`

## tests

- `tests/test_aggregate_seeds.py`
- `tests/test_author_linkpred.py`
- `tests/test_check_coverage_shortcut.py`
- `tests/test_cold_start_splits.py`
- `tests/test_cold_training.py`
- `tests/test_dedup.py`
- `tests/test_disease_id_norm.py`
- `tests/test_disease_ontology_parser.py`
- `tests/test_disease_parsers.py`
- `tests/test_encoders_fallback.py`
- `tests/test_evidence.py`
- `tests/test_featurize_graph.py`
- `tests/test_five_ideas.py`
- `tests/test_generate_resource_report.py`
- `tests/test_gpu_pipelines.py`
- `tests/test_graph_build.py`
- `tests/test_graphgpt_author.py`
- `tests/test_hetero_gnn.py`
- `tests/test_id_reconcile.py`
- `tests/test_integrated_evidence.py`
- `tests/test_integrated_metrics.py`
- `tests/test_integrated_protocol.py`
- `tests/test_joint_graph.py`
- `tests/test_kg_explorer.py`
- `tests/test_leaderboard_adapters.py`
- `tests/test_leaderboard_augmentation.py`
- `tests/test_leaderboard_ensembles.py`
- `tests/test_leaderboard_inventory.py`
- `tests/test_leaderboard_native.py`
- `tests/test_leaderboard_pair_features.py`
- `tests/test_leaderboard_proposals.py`
- `tests/test_leaderboard_queue.py`
- `tests/test_leaderboard_remaining.py`
- `tests/test_leaderboard_subgraphs.py`
- `tests/test_leaderboard_topology.py`
- `tests/test_link_predictor.py`
- `tests/test_meeting_models.py`
- `tests/test_meeting_protocol.py`
- `tests/test_meeting_sources.py`
- `tests/test_mirna_families.py`
- `tests/test_node_embeddings.py`
- `tests/test_npinter_parser.py`
- `tests/test_parallel_graphgpt.py`
- `tests/test_pivot_diagnostics.py`
- `tests/test_pivot_sources.py`
- `tests/test_protein_context_transfer.py`
- `tests/test_protein_context_verification.py`
- `tests/test_protein_residual.py`
- `tests/test_publication_paths.py`
- `tests/test_reference_sequences.py`
- `tests/test_relations.py`
- `tests/test_reliable_discovery.py`
- `tests/test_reliable_discovery_execution.py`
- `tests/test_replay_batches.py`
- `tests/test_rna_candidate_pilot.py`
- `tests/test_rna_candidate_source_audit.py`
- `tests/test_rna_encoder_comparison.py`
- `tests/test_rna_pairing.py`
- `tests/test_rna_pairing_ensemble.py`
- `tests/test_rna_pairing_ensemble_v2.py`
- `tests/test_rna_pairing_families.py`
- `tests/test_rna_pairing_report.py`
- `tests/test_rna_representations.py`
- `tests/test_sequence_coverage.py`
- `tests/test_sequence_retrieval.py`
- `tests/test_smoke_protocol.py`
- `tests/test_splits.py`
- `tests/test_train_kg_features.py`
- `tests/test_train_kg_guards.py`
- `tests/test_verification_controls.py`

## slurm

- `slurm/pipeline.slurm`
- `slurm/train_array.slurm`

## tmp

- `tmp/audit_composition_sources.py`
- `tmp/inspect_discovery_inputs.py`
- `tmp/ncRNA-additional-ideas-20261104.canvas.tsx`
- `tmp/ncRNA-five-ideas-results-20261104.canvas.tsx`
- `tmp/pivot_compact.py`
- `tmp/pivot_gate_inventory.py`
- `tmp/pivot_inspect.py`
- `tmp/pivot_tables.py`
- `tmp/RNA-composition-direction-20261104.canvas.tsx`
