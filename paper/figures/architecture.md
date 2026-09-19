# Paper figures and visualization plan

> **Project pivot:** primary task is **RNA–RNA** link prediction on the NPInter
> knowledge graph. Disease figures/tables below are deferred until
> `graph.include_disease` is enabled.

Final figures should be generated from `results/runs/*/train_kg_summary.json`
(and related logs). Dedicated `make_figures.py` / notebook generators are still
planned — until then, use the PNGs written by `scripts/train_kg.py` under each
run’s `linkpred_figures/`.

## Figure 1 — Architecture (schematic)

Boxes: Input RNA sequence → frozen RNA-FM (mean pool, truncate at max_len) →
projection → heterogeneous GNN (R-GCN / SAGE / HGT) over RNA–RNA typed edges →
relation-aware decoder (DistMult / MLP / …) → link score. Optional future
branch: disease nodes + text encoder when disease is enabled.

## Figure 2 — Data pipeline

Raw NPInter / Rfam → ID normalization → graph filter (organism, RNA types,
no mRNA by default) → optional sequence fetch (miRBase / Ensembl) →
featurize → train/val/test splits (random, cold_rna).

## Figure 3 — Embedding visualization

t-SNE / UMAP of RNA-FM embeddings colored by RNA type or Rfam family.
Compare against `noRNAFM` (random) ablation vectors on the same nodes.

## Figure 4 — Cold-start (RNA)

Grouped bars: AUROC / AUPRC under `random` vs `cold_rna` for rgcn / sage / hgt
and baselines. Expected story: topology-heavy methods degrade under cold_rna;
sequence features help held-out RNAs.

## Figure 5 — Ablations

`none` vs `noRNAFM` vs `noGraph` on the same split.

## Tables

Auto-generate later from `results/runs/*/train_kg_summary.json`. Do **not** cite
`results/archive/legacy_*` tables — those are from a prior disease-era pipeline
and are not reproducible with the current `train_kg.py`.

---

## Checklist before submission

- [ ] Confirm `feature_coverage.json` has `rna_fm_used: true` for reported runs
- [ ] Multi-seed aggregation (not yet in trainer — run seeds manually)
- [ ] All figures cite split + model + ablation
- [ ] Disease case studies only if disease layer is re-enabled
