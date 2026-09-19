# Legacy disease-era ablation tables

These files (`ablations_hmdd`, `ablations_lncrna_disease`, `ablations_synthetic`)
were produced by an older **RNA–disease / RNAKGNet** experiment path. They are
**not** reproducible with the current `scripts/train_kg.py` (which uses
`noRNAFM` = Gaussian noise, not k-mer features, and defaults to RNA–RNA).

Do not cite them as results for the RNA–RNA knowledge-graph project. New metrics
live under `results/runs/<run_name>/train_kg_summary.json`.
