# Ablation results: hmdd

Seeds: [0, 1, 2], num_epochs=100, hidden_dim=256, device=cuda

| Configuration | AUROC | AUPRC | n_seeds |
|---|---|---|---|
| RNAKGNet / random | 0.9373 ± 0.0059 | 0.7935 ± 0.0207 | 3 |
| RNAKGNet / cold_rna | 0.8100 ± 0.0624 | 0.3910 ± 0.1140 | 3 |
| RNAKGNet / cold_disease | 0.9373 ± 0.0168 | 0.7763 ± 0.0466 | 3 |
| RNAKGNet / cold_both | 0.8077 ± 0.0843 | 0.3906 ± 0.1118 | 3 |
| A1 no-RNA-FM (kmer) / random | 0.9380 ± 0.0040 | 0.7904 ± 0.0146 | 3 |
| A1 no-RNA-FM (kmer) / cold_rna | 0.9069 ± 0.0289 | 0.5622 ± 0.1406 | 3 |
| A2 no-graph (bilinear) / random | 0.8877 ± 0.0049 | 0.7101 ± 0.0125 | 3 |
| A2 no-graph (bilinear) / cold_rna | 0.8351 ± 0.0323 | 0.5877 ± 0.0634 | 3 |
| A3 no-DO-edges / random | 0.9344 ± 0.0019 | 0.7909 ± 0.0042 | 3 |
| A3 no-DO-edges / cold_rna | 0.7719 ± 0.0758 | 0.3270 ± 0.1203 | 3 |
| BASELINE random / random | 0.4983 ± 0.0047 | 0.1658 ± 0.0018 | 3 |
| BASELINE popularity / random | 0.9467 ± 0.0025 | 0.8404 ± 0.0050 | 3 |
| BASELINE matrix_factorization / random | 0.9451 ± 0.0029 | 0.8303 ± 0.0053 | 3 |
