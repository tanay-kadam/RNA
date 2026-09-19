# Ablation results: synthetic

Seeds: [0, 1, 2], num_epochs=50, hidden_dim=128

| Configuration | AUROC | AUPRC | n_seeds |
|---|---|---|---|
| RNAKGNet / random | 0.6490 ± 0.0183 | 0.2967 ± 0.0146 | 3 |
| RNAKGNet / cold_rna | 0.8957 ± 0.0138 | 0.4942 ± 0.0395 | 3 |
| RNAKGNet / cold_disease | 0.9221 ± 0.0274 | 0.6669 ± 0.0404 | 3 |
| RNAKGNet / cold_both | 0.9875 ± 0.0093 | 0.9088 ± 0.0736 | 3 |
| A1 no-RNA-FM (kmer) / random | 0.6489 ± 0.0167 | 0.2938 ± 0.0135 | 3 |
| A1 no-RNA-FM (kmer) / cold_rna | 0.8905 ± 0.0102 | 0.4723 ± 0.0270 | 3 |
| A2 no-graph (bilinear) / random | 0.4802 ± 0.0309 | 0.1613 ± 0.0152 | 3 |
| A2 no-graph (bilinear) / cold_rna | 0.5053 ± 0.0108 | 0.1700 ± 0.0028 | 3 |
| A3 no-DO-edges / random | 0.6432 ± 0.0079 | 0.2952 ± 0.0201 | 3 |
| A3 no-DO-edges / cold_rna | 0.8933 ± 0.0112 | 0.4907 ± 0.0181 | 3 |
| BASELINE random / random | 0.5019 ± 0.0347 | 0.1710 ± 0.0187 | 3 |
| BASELINE popularity / random | 0.3766 ± 0.0048 | 0.1393 ± 0.0043 | 3 |
| BASELINE matrix_factorization / random | 0.4994 ± 0.0267 | 0.1689 ± 0.0155 | 3 |
