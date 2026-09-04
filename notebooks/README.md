# Notebooks

Exploratory notebooks for the project.  Each notebook is self-contained and
imports from `src/`.  Run from the repo root with:

```powershell
python -m jupyter lab notebooks
```

## Planned notebooks

- `01_eda.ipynb` — EDA on the standardized datasets.  Use the CLI tool
  (`scripts/run_eda.py`) for quick checks; use the notebook when you want
  to iterate on figures and commentary interactively.
- `02_embedding_visualization.ipynb` — t-SNE / UMAP of RNA-FM embeddings,
  grouped by Rfam family, length, and disease association.  This notebook
  is the interactive counterpart to `scripts/make_figures.py`.
- `03_error_analysis.ipynb` — False positives / false negatives of
  RNAKGNet, grouped by disease category and by RNA length.  Useful input
  to the discussion section.
- `04_case_study.ipynb` — Top-10 predicted ncRNAs for 2–3 well-studied
  diseases; manual literature cross-check.

Notebooks should commit *outputs cleared* (via `jupyter nbconvert
--ClearOutputPreprocessor.enabled=True`) so that diffs are readable.
