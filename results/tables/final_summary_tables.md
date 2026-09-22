# Final summary tables

Legend: **split** = train/val/test partitioning strategy (`random`, `family_disjoint`,
`cold_rna`); **negatives** = the eval-time negative-sampling scheme
(`uniform` = random non-edges, `type_matched` = same node-type pair as a
real edge, `degree_matched` = same degree-decile endpoints, `degree_and_type_matched`
= both, the hardest/fairest scheme); **n seeds** = number of independent
training seeds averaged into `mean +/- std` (see per-table headers). See
`results/tables/leakage_report.md` for the full leakage/overlap
methodology and raw measurements behind Tables 3-3b.

## Table 1: split=random, negatives=all 4 schemes, n seeds=5, AUROC

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| adamic_adar | 0.4976 +/- 0.0002 | 0.5004 +/- 0.0002 | 0.4856 +/- 0.0007 | 0.5001 +/- 0.0002 |
| cosine | 0.4424 +/- 0.0038 | 0.5012 +/- 0.0018 | 0.4694 +/- 0.0023 | 0.4984 +/- 0.0024 |
| deepwalk | 0.8260 +/- 0.0068 | 0.7845 +/- 0.0027 | 0.6533 +/- 0.0045 | 0.6494 +/- 0.0040 |
| kge_complex | 0.9900 +/- 0.0025 | 0.8728 +/- 0.0036 | 0.6604 +/- 0.0105 | 0.6285 +/- 0.0117 |
| kge_distmult | 0.9864 +/- 0.0028 | 0.8618 +/- 0.0057 | 0.6098 +/- 0.0095 | 0.5722 +/- 0.0116 |
| kge_rotate | 0.9322 +/- 0.0015 | 0.8204 +/- 0.0020 | 0.5562 +/- 0.0014 | 0.5337 +/- 0.0014 |
| matrix_factorization | 0.5253 +/- 0.0055 | 0.5210 +/- 0.0053 | 0.5094 +/- 0.0033 | 0.5083 +/- 0.0038 |
| node2vec | 0.7976 +/- 0.0149 | 0.7821 +/- 0.0084 | 0.6777 +/- 0.0030 | 0.6755 +/- 0.0048 |
| popularity | 0.9677 +/- 0.0010 | 0.7284 +/- 0.0017 | 0.5081 +/- 0.0005 | 0.5103 +/- 0.0004 |
| rgcn_distmult | 0.9825 +/- 0.0108 | 0.7581 +/- 0.0431 | 0.5805 +/- 0.0227 | 0.5421 +/- 0.0225 |

## Table 2: split=random, GNN (rgcn_distmult) ranking metrics, n seeds=5

| negatives | MRR | Hits@1 | Hits@3 | Hits@10 | n_ranked |
|---|---|---|---|---|---|
| uniform | 0.1639 +/- 0.0265 | 0.0747 +/- 0.0160 | 0.1650 +/- 0.0289 | 0.3172 +/- 0.0517 | 5000 |
| type_matched | 0.0958 +/- 0.0138 | 0.0250 +/- 0.0052 | 0.0748 +/- 0.0149 | 0.2218 +/- 0.0399 | 5000 |
| degree_matched | 0.1223 +/- 0.0155 | 0.0492 +/- 0.0103 | 0.1049 +/- 0.0188 | 0.2469 +/- 0.0288 | 5000 |
| degree_and_type_matched | 0.1229 +/- 0.0100 | 0.0491 +/- 0.0060 | 0.1063 +/- 0.0120 | 0.2468 +/- 0.0213 | 5000 |

## Table 3: split=family_disjoint (miRNA-family train/test split, Task A.3), negatives=all 4 schemes, n seeds=5, AUROC

Same graph, same model configs as Table 1 -- only the split strategy changed
(entire miRNA seed-families are confined to a single partition, eliminating
the "sibling miRNA in train" leakage channel measured at 73% of test edges
under `random`; see `leakage_report.md`).

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| adamic_adar | 0.4971 +/- 0.0004 | 0.5002 +/- 0.0001 | 0.4952 +/- 0.0002 | 0.5002 +/- 0.0001 |
| cosine | 0.4414 +/- 0.0034 | 0.5026 +/- 0.0022 | 0.4378 +/- 0.0034 | 0.4758 +/- 0.0077 |
| deepwalk | 0.3504 +/- 0.0098 | 0.4496 +/- 0.0077 | 0.5167 +/- 0.0059 | 0.5154 +/- 0.0081 |
| kge_complex | 0.4319 +/- 0.0241 | 0.4297 +/- 0.0078 | 0.5144 +/- 0.0084 | 0.5186 +/- 0.0032 |
| kge_distmult | 0.4081 +/- 0.0154 | 0.4266 +/- 0.0086 | 0.5093 +/- 0.0042 | 0.5154 +/- 0.0036 |
| kge_rotate | 0.5991 +/- 0.0042 | 0.5362 +/- 0.0046 | 0.5062 +/- 0.0073 | 0.5081 +/- 0.0068 |
| matrix_factorization | 0.5014 +/- 0.0033 | 0.4994 +/- 0.0036 | 0.5008 +/- 0.0038 | 0.5013 +/- 0.0046 |
| node2vec | 0.3443 +/- 0.0127 | 0.4541 +/- 0.0082 | 0.5232 +/- 0.0077 | 0.5208 +/- 0.0089 |
| popularity | 0.7352 +/- 0.0016 | 0.5959 +/- 0.0016 | 0.5005 +/- 0.0002 | 0.5015 +/- 0.0002 |
| rgcn_distmult | 0.9550 +/- 0.0042 | 0.6581 +/- 0.0136 | 0.6556 +/- 0.0057 | 0.5418 +/- 0.0066 |

### Table 3b: rgcn_distmult, random vs family_disjoint, side by side (AUROC, n seeds=5 each)

| negatives | random | family_disjoint | delta |
|---|---|---|---|
| uniform | 0.9825 +/- 0.0108 | 0.9550 +/- 0.0042 | -0.0275 |
| type_matched | 0.7581 +/- 0.0431 | 0.6581 +/- 0.0136 | -0.1000 |
| degree_matched | 0.5805 +/- 0.0227 | 0.6556 +/- 0.0057 | +0.0751 |
| degree_and_type_matched | 0.5421 +/- 0.0225 | 0.5418 +/- 0.0066 | -0.0003 |

**Key finding:** under the hardest/fairest negative scheme
(`degree_and_type_matched`), removing family leakage changes AUROC by
essentially nothing (0.5421 -> 0.5418). The 73%-of-test-edges family leakage
measured in `leakage_report.md` mostly inflates the *easier* negative
schemes (`uniform`, `type_matched`) -- the same popularity/degree shortcut
that `degree_and_type_matched` negatives already control for. Under the
scheme designed to remove trivial shortcuts, `rgcn_distmult` was already
barely above chance (~0.54) before this fix; `family_disjoint` mainly
confirms that number rather than revealing a new drop. (`degree_matched`
alone moves the other way because it does not also control for relation
type, so it partially re-exposes a different popularity shortcut once
family-correlated node reuse is removed -- see `leakage_report.md` for
discussion of the two dependent shortcuts.)

## Table 4: split=cold_rna (unseen-RNA-node split), negatives=all 4 schemes, n seeds=3 (seeds 0-2), AUROC

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| adamic_adar | 0.497 +/- 0.000 | 0.500 +/- 0.000 | 0.500 +/- 0.000 | 0.500 +/- 0.000 |
| cosine | 0.440 +/- 0.005 | 0.498 +/- 0.004 | 0.457 +/- 0.001 | 0.494 +/- 0.006 |
| deepwalk | 0.277 +/- 0.016 | 0.356 +/- 0.006 | 0.499 +/- 0.003 | 0.498 +/- 0.004 |
| kge_complex | 0.645 +/- 0.042 | 0.463 +/- 0.019 | 0.518 +/- 0.006 | 0.512 +/- 0.004 |
| kge_distmult | 0.618 +/- 0.035 | 0.461 +/- 0.011 | 0.510 +/- 0.003 | 0.506 +/- 0.002 |
| kge_rotate | 0.529 +/- 0.007 | 0.500 +/- 0.005 | 0.508 +/- 0.003 | 0.508 +/- 0.002 |
| matrix_factorization | 0.497 +/- 0.002 | 0.496 +/- 0.002 | 0.496 +/- 0.001 | 0.496 +/- 0.001 |
| node2vec | 0.275 +/- 0.017 | 0.360 +/- 0.009 | 0.503 +/- 0.002 | 0.502 +/- 0.002 |
| popularity | 0.774 +/- 0.017 | 0.629 +/- 0.009 | 0.502 +/- 0.001 | 0.502 +/- 0.001 |
| rgcn_distmult | 0.946 +/- 0.012 | 0.644 +/- 0.016 | 0.645 +/- 0.020 | 0.543 +/- 0.018 |

`cold_rna` fully removes the family-leakage channel too (test RNAs are
entirely unseen in train), and `rgcn_distmult` at
`degree_and_type_matched` lands at 0.543 +/- 0.018 -- consistent with
Table 3's `family_disjoint` result (0.5418 +/- 0.0066) and Table 1's
`random`-split result (0.5421 +/- 0.0225). All three independent
leakage-control strategies converge on the same ~0.54 AUROC ceiling for
this model/scheme, reinforcing that the ~0.54 number (not the inflated
~0.76-0.98 numbers under easier negatives) is the honest estimate of this
model's discriminative power on this graph.

## Table 5: ablations, split=random, negatives=degree_and_type_matched, AUROC

| ablation | model_key | n seeds | AUROC (degree_and_type_matched) |
|---|---|---|---|
| none (full model) | rgcn_distmult | 3 (seeds 0-2) | 0.5518 +/- 0.0117 |
| noRNAFM | rgcn_distmult_noRNAFM | 3 (seeds 0-2) | 0.5043 +/- 0.0084 |
| noGraph | rgcn_distmult_noGraph | 3 (seeds 0-2) | 0.5411 +/- 0.0157 |
| structureOnly | rgcn_distmult_structureOnly | 3 (seeds 0-2) | 0.5162 +/- 0.0031 |
| noRelText | rgcn_distmult_noRelText | 1 (seed 0 only) | 0.5524 |
| singleRelation | rgcn_distmult_singleRelation | 1 (seed 0 only) | 0.5473 |

`noRNAFM`, `noGraph`, and `structureOnly` were rerun to 3 seeds for Task D;
`noRelText` and `singleRelation` remain single-seed (seed 0) and are not
directly comparable in variance terms. With 3 seeds, `noRNAFM` shows the
largest, most consistent drop (0.5518 -> 0.5043, -0.0475), confirming
RNA-FM sequence features are the most load-bearing ablated component.
`noGraph` and `structureOnly` both sit within ~1 std of the full model and
of each other, i.e. removing graph-topology features or restricting to
structure-only features does not clearly separate from the full model at
this seed count -- treat those two ablations' relative ranking as
inconclusive rather than a confirmed effect.

## Table 6: coverage-stratified (split=random, seed=0 only, negatives=degree_and_type_matched)

| stratum | AUROC | n |
|---|---|---|
| both_encoded | 0.5511 | 22147 |
| exactly_one_encoded | 0.5613 | 3125 |
| neither_encoded | 0.5749 | 121 |

Not rerun across seeds (out of scope for Tasks A-D); reported as-is from the
original seed-0 run.

## Model selection info

| split | n seeds | best_epoch | best_val_auroc | stopped_epoch | requested_epochs |
|---|---|---|---|---|---|
| random | 5 (0-4) | 75.2 +/- 38.9 | 0.555 +/- 0.021 | 90.2 +/- 38.9 | 150 |
| family_disjoint | 5 (0-4) | 7.4 +/- 2.9 | 0.559 +/- 0.006 | 22.8 +/- 2.5 | 150 |
| cold_rna | 3 (0-2) | 7.0 +/- 4.2 | 0.584 +/- 0.014 | 22.7 +/- 3.8 | 150 |

Notes:
- `random`-split seed 3 early-stopped at epoch 12 (val AUROC 0.517) and is
  chance on test (matched AUROC 0.501) -- it drives most of that row's
  large std and is the reason `family_disjoint`/`cold_rna` (which stop
  consistently around epoch 7-23 with much tighter std) look more stable:
  those splits simply converge faster and don't hit the same
  early-stopping/seed-sensitivity failure mode `random` seed 3 did.
- seed0 full model raw record: `{'scheme': 'degree_and_type_matched', 'best_epoch': 79, 'best_val_auroc': 0.5644414631193221, 'stopped_epoch': 94, 'requested_epochs': 150}`.

## Summary of findings (Tasks A-E)

1. **miRNA family leakage is real but was already masked by the fairest eval
   scheme.** 73% of `random`-split test edges have a sibling-family member's
   edge in train (`leakage_report.md`). Fixing it via `family_disjoint`
   (Table 3) or via the orthogonal `cold_rna` split (Table 4) both converge
   on the same ~0.54 `degree_and_type_matched` AUROC as the original
   (possibly-leaked) `random` split (Table 1) -- meaning the honest
   headline number for `rgcn_distmult` on this graph was always ~0.54, not
   the ~0.76-0.98 numbers visible under easier negative schemes. The
   leakage instead visibly inflates `uniform`/`type_matched` AUROC (Table
   3b), which double-count the same popularity/degree shortcut that
   `degree_and_type_matched` negatives were already built to remove.
2. **Cross-tier and identity-redundancy overlap (Task B) is small and
   mostly pre-resolved.** Only 0.30% of raw pairs carry more than one
   evidence tier, and the graph-build pipeline's existing `best_tier()`
   collapse already removes the specific contamination a planned
   provenance-shift experiment (train on `clip_anchored_prediction`, test on
   `literature_curated`/`experimental_direct`) would need dropped -- 9,127
   clean pairs remain, well above the ~500-edge feasibility floor. Reverse-
   edge duplication (0.27% of pairs) is harmless given the undirected graph
   representation. Transcript-vs-gene ID redundancy is negligible (2
   triples) because NPInter overwhelmingly reports NONCODE lncRNAs at gene
   granularity (11,358 gene IDs vs 7 transcript IDs in this graph).
3. **Ablations (Task D, 3 seeds) confirm RNA-FM sequence features are the
   single most load-bearing input** (-0.0475 AUROC when removed, the
   largest and most consistent ablation effect). `noGraph` and
   `structureOnly` are statistically inconclusive at 3 seeds relative to
   the full model and to each other.
4. **Net effect on the paper's story:** the model is not "secretly great
   and leakage-inflated down to mediocre" -- it is consistently mediocre
   (~0.54 AUROC) under the one negative-sampling scheme designed to remove
   trivial shortcuts, across three independent, non-overlapping ways of
   removing train/test leakage (`random`+matched-negatives,
   `family_disjoint`, `cold_rna`). That convergence across three
   independent methodologies is itself the strongest evidence in this
   report.
