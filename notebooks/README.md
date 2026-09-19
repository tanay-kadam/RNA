# Notebooks

Exploratory notebooks for the **RNA–RNA** knowledge graph. Each notebook should
import from `src/` and run from the repo root:

```bash
python -m jupyter lab notebooks
```

## Planned notebooks

- `01_eda.ipynb` — EDA on the built RNA–RNA graph (`nodes.tsv` / `edges.tsv`)
  and link-type distributions from `report_links.py` / `summary.json`.
- `02_embedding_visualization.ipynb` — t-SNE / UMAP of RNA-FM embeddings from
  `data/embeddings/rna_interactions/`, colored by RNA type / Rfam family.
- `03_error_analysis.ipynb` — False positives / negatives from
  `train_kg_summary.json`, grouped by RNA type and degree.
- `04_case_study.ipynb` — Hub RNAs and high-confidence predicted RNA–RNA links
  with literature cross-check.

Disease-association notebooks are deferred until `graph.include_disease` is on.

Notebooks should commit *outputs cleared* so diffs stay readable.
