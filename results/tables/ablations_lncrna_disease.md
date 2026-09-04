# Ablation results: lncrna_disease

Seeds: [0, 1, 2], num_epochs=100, hidden_dim=256, device=cuda

| Configuration | AUROC | AUPRC | n_seeds |
|---|---|---|---|
| RNAKGNet / random | 0.8568 ± 0.0902 | 0.5301 ± 0.1606 | 3 |
| RNAKGNet / cold_rna | 0.9354 ± 0.0024 | 0.7320 ± 0.0133 | 3 |
| RNAKGNet / cold_disease | 0.8682 ± 0.0926 | 0.5661 ± 0.1953 | 3 |
| RNAKGNet / cold_both | 0.9357 ± 0.1006 | 0.7576 ± 0.3716 | 3 |
| A1 no-RNA-FM (kmer) / random | 0.8082 ± 0.0904 | 0.4694 ± 0.1368 | 3 |
| A1 no-RNA-FM (kmer) / cold_rna | 0.9355 ± 0.0040 | 0.7345 ± 0.0066 | 3 |
| A2 no-graph (bilinear) / random | 0.8846 ± 0.0046 | 0.6610 ± 0.0094 | 3 |
| A2 no-graph (bilinear) / cold_rna | 0.8950 ± 0.0128 | 0.6874 ± 0.0213 | 3 |
| A3 no-DO-edges / random | 0.7628 ± 0.0098 | 0.4175 ± 0.0601 | 3 |
| A3 no-DO-edges / cold_rna | 0.9365 ± 0.0019 | 0.7395 ± 0.0045 | 3 |
| BASELINE random / random | 0.5088 ± 0.0095 | 0.1699 ± 0.0030 | 3 |
| BASELINE popularity / random | 0.9113 ± 0.0025 | 0.7086 ± 0.0117 | 3 |
| BASELINE matrix_factorization / random | 0.7824 ± 0.0122 | 0.4994 ± 0.0165 | 3 |
