# Non-Coding RNA Knowledge Graph

Construct a knowledge graph of **non-coding RNAs** from structured public
databases, featurize it with RNA/biomedical foundation models, and run link
prediction with heterogeneous graph neural networks. The core graph is
**ncRNA-ncRNA interactions** (NPInter); **RNA-disease** links (HMDD +
LncRNADisease, grounded to the Disease Ontology) are an optional, config-toggled
layer. No LLM and no web scraping are involved: everything comes from structured
downloads.

## Overview

1. Download **NPInter v5** per-RNA-type interaction tables (the source of actual
   RNA-RNA links).
2. Annotate RNA nodes with **Rfam** families (Rfam catalogs RNA *families*, not
   interactions; it only categorizes nodes).
3. Build an undirected ncRNA-ncRNA graph, dropping protein/DNA partners and (by
   default) coding mRNA partners.
4. *(Optional)* Fold in **RNA-disease** edges from HMDD and LncRNADisease, with
   disease names grounded to the **Disease Ontology** and RNA ids reconciled to
   existing graph nodes via an id crosswalk. Enable with `graph.include_disease`.
5. Featurize: RNA nodes with **RNA-FM** sequence embeddings, disease nodes with
   **PubMedBERT** text embeddings, and each link type with a curated
   **BioBERT** relation embedding.
6. Predict links with a **heterogeneous GNN** (R-GCN / GraphSAGE / HGT) and a
   relation-aware decoder, against classical and feature baselines, under random
   and cold-start splits.

The graph is RNA-RNA at its core; the disease layer is optional and off by
default. A separate sparse-links fallback (`fallback_disease.enabled`) can also
fold disease edges in only when RNA-RNA links are scarce.

## Repository layout

```
RNA/
├── configs/
│   └── rna_interaction.yaml   Single source of truth for a run
├── data/
│   ├── raw/                   Downloaded NPInter + Rfam files
│   └── processed/
│       └── rna_interactions/  nodes.tsv, edges.tsv, graph.graphml
├── src/
│   ├── datasets/
│   │   ├── npinter.py         NPInter parser -> normalized edge schema
│   │   ├── rfam.py            Rfam family catalog + node categorization
│   │   ├── disease_ontology.py  DO parser + name/synonym grounding index
│   │   ├── rna_disease.py     Shared association type + processed-dataset builder
│   │   ├── hmdd.py            HMDD miRNA-disease parser
│   │   └── lncrna_disease.py  LncRNADisease lncRNA/circRNA-disease parser
│   ├── graph/
│   │   ├── build.py           Filtering, dedup, disease merge, IO
│   │   ├── relations.py       Link-type vocabulary + curated descriptions
│   │   ├── splits.py          Random + cold-start splits, typed negatives
│   │   └── stats.py           Counts, hubs, components, example links
│   ├── models/
│   │   ├── rna_encoder.py     RNA-FM node embeddings (mean-pooled, cached)
│   │   ├── relation_encoder.py BioBERT/PubMedBERT text embeddings
│   │   ├── hetero_gnn.py      R-GCN / GraphSAGE / HGT + relation-aware decoders
│   │   └── link_predictor.py  MLP + DistMult predictor (homogeneous)
│   ├── preprocessing/
│   │   ├── id_normalization.py  RNA/disease id + type canonicalization
│   │   ├── id_reconcile.py    Disease-RNA id -> graph node crosswalk
│   │   └── sequence_retrieval.py miRBase/NONCODE/circBase/Ensembl fetcher
│   └── utils/                 Seeds, logging, config, cache
├── scripts/
│   ├── download_data.py            Fetch + extract NPInter, Rfam, (opt) disease
│   ├── build_disease_edges.py      Raw HMDD/LncRNADisease -> processed datasets
│   ├── build_graph.py              Build + save the KG (optional disease layer)
│   ├── report_links.py             Summarize the links
│   ├── extract_node_features.py    RNA sequences -> RNA-FM embeddings
│   ├── extract_disease_features.py Disease text -> PubMedBERT embeddings
│   ├── build_relation_embeddings.py Link-type descriptions -> embeddings
│   ├── featurize_graph.py          Assemble the integrated hetero bundle
│   ├── train_kg.py                 Heterogeneous GNN link prediction
│   └── run_pipeline.py             One entrypoint for all stages
├── slurm/                     HPC batch templates (pipeline + train array)
├── results/runs/<run_name>/   summary.json, *_summary.json, figures, logs
└── tests/                     Parser, graph, splits, encoder, GNN tests
```

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

## Quickstart

```powershell
# 1. Download NPInter v5 interaction tables + Rfam family.txt
python scripts\download_data.py

# 2. Build the ncRNA-ncRNA knowledge graph
python scripts\build_graph.py

# 3. Report the links found
python scripts\report_links.py
```

Outputs:

- `data/processed/rna_interactions/{nodes.tsv,edges.tsv,graph.graphml}`
- `results/runs/<run_name>/summary.json` and `links_report.txt`

## Featurization

Turn the descriptive graph into a featurized graph: categorize link types, embed
each RNA node from its sequence with **RNA-FM**, embed each disease node's
name + Disease Ontology definition with **PubMedBERT**, and embed each link
type's curated meaning with a **BioBERT** text encoder.

```powershell
# 4. RNA-FM node embeddings (sequences -> 640-d vectors, cached)
python scripts\extract_node_features.py

# 5. Disease-node embeddings (name + DO definition -> 768-d); no-op if disease off
python scripts\extract_disease_features.py

# 6. Relation embeddings (link-type descriptions -> 768-d vectors)
python scripts\build_relation_embeddings.py

# 7. Assemble the integrated, heterogeneous bundle
python scripts\featurize_graph.py

# 8. Real downstream analysis (figures + metrics, real-embedding nodes only)
python scripts\analyze_features.py
```

Sequence sources for node features: **miRBase** (local, miRNAs) and **Ensembl
REST** (batched `lookup` + `sequence` for ENSG ids and HGNC gene symbols),
giving ~50% real coverage; remaining nodes get deterministic fallback vectors
and are excluded from `analyze_features.py`.

Outputs (under `data/embeddings/rna_interactions/`):

- `node_features.npy` (N x 640) aligned to `node_index.tsv`, plus
  `feature_coverage.json`
- `relation_embeddings.npy` (R x 768), `relation_vocab.json`,
  `edges_relation.tsv`
- `integrated/` -- `nodes.tsv`, `edges.tsv`, `node_features.npy`,
  `relation_embeddings.npy`, `manifest.json`
- `results/runs/<run_name>/featurize_summary.json`

Honest limitations:

- RNA-FM weights are loaded from `~/.cache/torch/hub`. Sequence coverage is high
  for miRNAs (local miRBase) but partial for lncRNA/circRNA. Uncovered nodes get
  a deterministic per-id fallback vector so every node has features. Set
  `features.sequences.use_rnacentral: true` for fuller (but slow) coverage.
- Sequences longer than `features.rna_fm.max_len` (1024 nt) are truncated; the
  count is recorded in `feature_coverage.json`.
- If a model cannot be loaded offline, both encoders fall back to deterministic
  vectors and flag `*_used: false` in their outputs.

## Disease integration (optional)

The RNA-RNA graph is the core; disease links are opt-in. To include them:

```powershell
# 1. (once) build processed RNA-disease datasets from raw HMDD + LncRNADisease,
#    grounding disease names to the Disease Ontology
python scripts\build_disease_edges.py

# 2. enable disease in the config, then rebuild the graph
#    configs/rna_interaction.yaml -> graph.include_disease: true
python scripts\build_graph.py
```

`build_graph.py` reconciles each disease dataset's canonical RNA id
(`mirbase:hsa-mir-21`, `hgnc:HOTAIR`, ...) to an existing RNA node using
`src/preprocessing/id_reconcile.py` (miRBase name<->accession bridge + HGNC/name
matching). RNAs absent from the interaction graph are dropped (counted in the
build summary) rather than added as orphans, unless
`disease.add_unmatched_rna: true`. Set `graph.include_do_edges: true` to add the
Disease Ontology `is_a` backbone between disease nodes.

The resulting heterogeneous KG has `rna` and `disease` nodes and `rna_rna`,
`rna_disease`, and (optionally) `disease_disease` edges.

## Link prediction

`scripts/train_kg.py` trains a heterogeneous GNN on the integrated bundle and
compares it to baselines. It is fully config-driven with CLI overrides so one
script powers baseline and ablation sweeps:

```powershell
# RNA-RNA link prediction with R-GCN (defaults from configs/rna_interaction.yaml)
python scripts\train_kg.py

# RNA-disease target, HGT encoder, cold-start-on-disease split
python scripts\train_kg.py --target rna_disease --model hgt --split cold_disease

# Ablations
python scripts\train_kg.py --ablation noRNAFM   --run-name ablation_noRNAFM
python scripts\train_kg.py --ablation noGraph   --run-name ablation_noGraph
```

- **Encoders**: `rgcn` (relation-specific weights), `sage` (mean aggregation),
  `hgt` (type/relation-aware attention) -- pure PyTorch, no PyTorch Geometric.
- **Decoders**: `distmult` (BioBERT-conditioned), `dot`, `bilinear`, `mlp`.
- **Splits**: `random`, `cold_rna`, `cold_disease`, `cold_both`.
- **Baselines**: matrix factorization, popularity, Adamic-Adar, feature cosine.
- **Metrics**: AUROC, AUPRC, F1, MRR, Hits@10 -> `train_kg_summary.json`.

## Running on HPC

`scripts/run_pipeline.py` chains every stage (disease stages auto-skip when
`graph.include_disease` is false):

```bash
# data prep + featurization, then launch training as an array job
python scripts/run_pipeline.py --skip-download --to featurize_graph
```

SLURM templates are in `slurm/`:

```bash
sbatch slurm/pipeline.slurm      # RNA-FM + PubMedBERT featurization (GPU)
sbatch slurm/train_array.slurm   # model x split x ablation sweep (array job)
```

## Data sources (verify URLs at runtime; these change over time)

- **NPInter v5**: <http://bigdata.ibp.ac.cn/npinter5/download/>
  (files are ZIP archives served with a `.gz` suffix; the downloader handles this)
- **Rfam**: <https://ftp.ebi.ac.uk/pub/databases/Rfam/CURRENT/database_files/family.txt.gz>
- **miRBase** (miRNA sequences + crosswalk): <https://www.mirbase.org/download/>
- **HMDD v4** (miRNA-disease): <https://www.cuilab.cn/hmdd>
- **LncRNADisease** (lncRNA/circRNA-disease): <http://www.rnanut.net/lncrnadisease/>
- **Disease Ontology**: <https://github.com/DiseaseOntology/HumanDiseaseOntology>

Fetch optional sources with `python scripts/download_data.py --only mirbase,hmdd,lncrna_disease,disease_ontology`.

## Configuration

Everything about a run is defined in
[`configs/rna_interaction.yaml`](configs/rna_interaction.yaml): which sources to
download, which organisms and RNA types to keep, whether to include mRNA,
minimum node degree, the sparse-links threshold, and the disease fallback.

## Reproducibility

`src.utils.seed.set_seed` is called at every script entry. Each run writes its
config-driven outputs and logs under `results/runs/<run_name>/`.

## License

Research code; license TBD at release.
