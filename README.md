# Non-Coding RNA Knowledge Graph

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

## License

Research code; license TBD at release.
