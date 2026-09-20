## Table 1: random split, mean +/- std over 3 seeds (AUROC)

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| adamic_adar | 0.4978 +/- 0.0001 | 0.5005 +/- 0.0002 | 0.4851 +/- 0.0002 | 0.5002 +/- 0.0002 |
| cosine | 0.4405 +/- 0.0036 | 0.5022 +/- 0.0011 | 0.4685 +/- 0.0024 | 0.4975 +/- 0.0026 |
| deepwalk | 0.8299 +/- 0.0028 | 0.7859 +/- 0.0025 | 0.6556 +/- 0.0039 | 0.6508 +/- 0.0031 |
| kge_complex | 0.9900 +/- 0.0027 | 0.8745 +/- 0.0007 | 0.6639 +/- 0.0078 | 0.6317 +/- 0.0056 |
| kge_distmult | 0.9848 +/- 0.0026 | 0.8642 +/- 0.0064 | 0.6103 +/- 0.0122 | 0.5739 +/- 0.0148 |
| kge_rotate | 0.9319 +/- 0.0009 | 0.8211 +/- 0.0015 | 0.5570 +/- 0.0013 | 0.5346 +/- 0.0010 |
| matrix_factorization | 0.5282 +/- 0.0054 | 0.5230 +/- 0.0057 | 0.5117 +/- 0.0014 | 0.5091 +/- 0.0045 |
| node2vec | 0.8019 +/- 0.0111 | 0.7845 +/- 0.0063 | 0.6768 +/- 0.0036 | 0.6750 +/- 0.0061 |
| popularity | 0.9679 +/- 0.0006 | 0.7287 +/- 0.0013 | 0.5083 +/- 0.0004 | 0.5104 +/- 0.0005 |
| rgcn_distmult | 0.9879 +/- 0.0004 | 0.7784 +/- 0.0054 | 0.5920 +/- 0.0124 | 0.5518 +/- 0.0117 |

## Table 2: random split GNN ranking metrics, mean +/- std over 3 seeds

| scheme | MRR | Hits@1 | Hits@3 | Hits@10 | n_ranked |
|---|---|---|---|---|---|
| uniform | 0.1751 +/- 0.0056 | 0.0798 +/- 0.0050 | 0.1773 +/- 0.0055 | 0.3424 +/- 0.0139 | 5000 |
| type_matched | 0.0986 +/- 0.0058 | 0.0245 +/- 0.0039 | 0.0768 +/- 0.0056 | 0.2330 +/- 0.0122 | 5000 |
| degree_matched | 0.1311 +/- 0.0042 | 0.0550 +/- 0.0023 | 0.1167 +/- 0.0053 | 0.2616 +/- 0.0099 | 5000 |
| degree_and_type_matched | 0.1272 +/- 0.0068 | 0.0511 +/- 0.0056 | 0.1122 +/- 0.0069 | 0.2554 +/- 0.0106 | 5000 |

## Table 3: cold_rna split (single seed=0), AUROC

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| adamic_adar | 0.4969 | 0.5000 | 0.5000 | 0.5000 |
| cosine | 0.4422 | 0.4950 | 0.4576 | 0.5016 |
| deepwalk | 0.2982 | 0.3641 | 0.4982 | 0.4961 |
| kge_complex | 0.6236 | 0.4558 | 0.5101 | 0.5085 |
| kge_distmult | 0.5687 | 0.4447 | 0.5062 | 0.5053 |
| kge_rotate | 0.5198 | 0.4986 | 0.5047 | 0.5104 |
| matrix_factorization | 0.4951 | 0.4938 | 0.4950 | 0.4960 |
| node2vec | 0.2992 | 0.3706 | 0.5032 | 0.5003 |
| popularity | 0.7506 | 0.6176 | 0.5019 | 0.5018 |
| rgcn_distmult | 0.9299 | 0.6237 | 0.6674 | 0.5576 |

## Table 4: ablations (single seed=0, random split), degree_and_type_matched AUROC

| ablation | model_key | AUROC (degree_and_type_matched) |
|---|---|---|
| none (full model) | rgcn_distmult | 0.5498 |
| noRNAFM | rgcn_distmult_noRNAFM | 0.5160 |
| noGraph | rgcn_distmult_noGraph | 0.5471 |
| structureOnly | rgcn_distmult_structureOnly | 0.5206 |
| noRelText | rgcn_distmult_noRelText | 0.5524 |
| singleRelation | rgcn_distmult_singleRelation | 0.5473 |

## Table 5: coverage-stratified (seed0, random split, degree_and_type_matched)

| stratum | AUROC | n |
|---|---|---|
| both_encoded | 0.5511 | 22147 |
| exactly_one_encoded | 0.5613 | 3125 |
| neither_encoded | 0.5749 | 121 |

## Model selection info (seed0 full model)

{'scheme': 'degree_and_type_matched', 'best_epoch': 79, 'best_val_auroc': 0.5644414631193221, 'stopped_epoch': 94, 'requested_epochs': 150}
