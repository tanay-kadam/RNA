# All five candidates tested: November 10, 2026

**Decision:** the region-routing, conditional-specificity, reliable few-shot adaptation and CasRx contrast models did not pass their predefined validation gates. The split-audit candidate produced useful evidence and a stronger evaluation of the existing pairing contribution. None of these pilots establishes a new IJCAI method.

The practical one-week deliverable is the existing RNA-RNA KG and mature-miRNA pairing predictor, with the new grouping audit, controlled comparison and reproducible demo. Further architecture searches are not justified by these pilots.

## What actually ran

- Frozen design: [one_week_tests_plan.md](one_week_tests_plan.md); primary configuration: [rna_one_week_tests_20261110.yaml](../configs/rna_one_week_tests_20261110.yaml).
- Seeklab, real NVIDIA L40S GPUs, genuine RNA-FM receipt checked before every task. No new RNA-FM encodings were invented for CasRx genes: that pilot uses explicitly described assay/gene features.
- 260 fitted models: 30 region, 24 specificity, 90 adaptation, 2 frozen-prior candidates, 48 split-audit refits, 36 CasRx neural and 30 CasRx ridge fits. Hyperparameters and stopping epochs were selected on validation. Three initialization seeds were used for the declared neural comparisons; the common adaptation prior used one initialization with two decay choices.
- 474 repository tests passed, zero failures/errors/skips. Sixteen tests cover the new primitives, including parsing, graph constraints, symmetry, endpoint cancellation, outcome-feature separation and exact zero-support behavior.
- Saved-prediction AP/AUROC/MAE calculations reproduced for every selected result. Source hashes and gene/head/component partition invariants checked. Few-shot clean predictions replayed from the saved checkpoints with maximum score error 0. These are same-author checks, not independent review.
- The first leakage process failed because Biopython was unavailable. The failure is preserved. Biopython 1.88 was installed with no dependency changes in `.oneweek_deps`, and the same algorithm ran under a separate [environment-fix config](../configs/rna_one_week_tests_20261110_leakage.yaml).

## 1. Binding-region graph routing: no supported advantage

All conditions share node projection, one-hop whole-RNA context, pair channels and decoder dimensions. Pooled/no-graph conditions have unused attention parameters. Neighborhoods are capped at 16 label-free deterministically sampled partners per endpoint. Location support uses exact six-base seed matches from accession-linked mature arms, not experimentally measured sites. The prior cold-mask training recipe is not reproduced in this small pilot.

| Condition | Validation AP | Test AP |
|---|---:|---:|
| Pooled graph | 0.74184 | 0.72463 |
| Query attention | 0.74442 | 0.72904 |
| Region routing | 0.74082 | 0.73241 |
| Shuffled-location control | 0.74481 | 0.74191 |
| No graph | 0.72327 | 0.72246 |

Region routing falls below attention on validation, and shuffled locations perform better. Its test improvement over attention is only 0.00338 AP and cannot establish a location-specific contribution after the failed validation gate.

Location overlap applies to 769/8,432 training pairs, 31/1,246 validation pairs and 76/1,954 test pairs: respectively 9.12%, 2.49% and 3.89%. Thus this is also a weak-data test of the region mechanism. It does not refute a richer model with experimentally localized contacts.

## 2. Conditional partner specificity: a small task gain with a ranking tradeoff

Each split has 2,500 four-distinct-node blocks with subtype-compatible endpoint roles. Every swapped pair is absent from the known graph. These swaps are unreported, not confirmed noninteractions; blocks share RNAs and do not constitute 2,500 independent biological experiments.

| Scorer/objective | Validation block accuracy | Test block accuracy | Ordinary test candidate AP |
|---|---:|---:|---:|
| Ordinary linear | 0.69147 | 0.64733 | 0.60276 |
| Conditional linear | 0.69927 | 0.65893 | 0.59328 |
| Ordinary neural | 0.71580 | 0.66880 | 0.62026 |
| Conditional neural | 0.72380 | 0.67733 | 0.60643 |

The conditional neural scorer improves block accuracy by 0.80 validation percentage points and 0.85 test points over the ordinary neural scorer. This is below the predefined five-point validation gate. Ordinary candidate AP decreases by 1.38 points. The conditional objective modestly helps its own task, but it does not support replacing the predictor or claiming a new method. Endpoint-additive scores cancel exactly by construction, an established conditional-inference principle.

## 3. Reliable adaptation: simpler support transfer wins

The common cohort has 208 training heads, 16 validation heads and 28 test heads with enough known partners for all support budgets. Support/query partners are distinct and warm; train/validation/test heads are disjoint. The sequence/pairing prior is frozen. Zero support returns that prior exactly, with test AP 0.58761.

| Support links | Reliable model validation AP | Strongest simpler validation AP | Reliable model test AP | Simpler model test AP |
|---|---:|---:|---:|---:|
| 1 | 0.73024 | 0.73012, mean/nearest/attention | 0.58938 | 0.58638 |
| 3 | 0.72910 | 0.73908, nearest | 0.58877 | 0.59047 |
| 5 | 0.72632 | 0.74346, nearest | 0.58905 | 0.59385 |

No budget passes the 0.01 validation-AP gate. With one support, mean/nearest/attention are mathematically equivalent in their normalized aggregation. The count-shrinkage control shrinks pooled features by `count/(count+2)`; it is a fixed shrinkage baseline, not an independently optimized Bayesian method.

Fixed-checkpoint stress tests also failed to establish a reliability advantage. With five support slots, replacing the first known partner with a same-type unreported partner gives AP 0.58745 for reliable adaptation versus 0.59221 for nearest support. Repeating the first partner in all slots gives 0.58561 versus 0.58864. These are simulated foreign/redundant support tests, not verified annotation-error experiments. The eligible head cohort is too small for a broad robustness claim.

## 4. Split audit: useful result, with a positive pairing comparison

The original graph contains 9,835 sequence-covered RNAs and 9,276 prefix representative groups. It had no cross-boundary exact full-sequence duplicates in the checked relations, but additional biological relationships crossed its train/validation/test boundaries:

| Additional grouping relation | Crossing constraint links | Distinct nodes on crossing links |
|---|---:|---:|
| Shared accession-mapped mature arm / processing relationship | 9 | 17 |
| Shared mature six-base seed | 186 | 284 |
| Conservative high-similarity full-sequence alignment | 14 | 17 |

These are recorded constraint links, not counts of every related pair within a family. Sharing a seed is a dependence relevant to family generalization, not proof that a label is wrong or that every earlier evaluation was invalid.

The full-sequence scan considered 2,087 sketch candidates, scored 1,645 nonidentical alignments, skipped 14 over the configured length limit and excluded four overly frequent sketch k-mers. The candidate cap was not reached. Alignment score divided by maximum sequence length had to exceed 0.90; gap penalties make this a conservative similarity condition. Candidate discovery is approximate and cannot certify exhaustive homology disjointness.

Combining the explicit constraints with the old groups yields 8,556 components. None crosses the new grouped partition. The helper's saved `grouping: exact normalized encoder-input sequence` wording is inherited metadata and is inaccurate for this run: the actual grouping is the saved connected-component array in `relations.npz`, verified against the new split.

The grouped cohort has 2,630 positive training pairs, 1,770 positive validation pairs and 1,210 positive test pairs, each with one matched unreported candidate. There are 1,145 validation nodes and 1,471 test nodes. All declared neural models use the same small 32-component sequence representation and fixed one-hop aggregation where applicable; these are not reproductions of the larger historical GraphSAGE recipe.

| Model | Original-cohort test AP | New grouped-cohort test AP |
|---|---:|---:|
| Sequence | 0.61291 | 0.53626 |
| Sequence + pairing | 0.66393 | 0.63821 |
| Sequence + graph | 0.64193 | 0.55840 |
| Sequence + graph + pairing | 0.67773 | **0.64756** |

**Within the new grouped cohort, adding pairing to the graph model improves AP by 8.92 percentage points**, positive for all three initializations: +9.14, +8.27 and +9.34 points. The corresponding validation AP improves from 0.56306 to 0.61646. Pairing also improves the no-graph sequence model by 10.20 test points. These are useful controlled internal results supporting the existing project mechanism.

The original and grouped cohorts differ in train size, evaluation composition and held-out fractions, and only 129 test nodes overlap. Therefore their absolute AP difference is not a causal estimate of leakage inflation. The new comparison remains in the same NPInter corpus, with weak negative labels and approximate homology controls; it is not independent external validation or an IJCAI novelty result.

## 5. CasRx context differences: no meaningful improvement over simple controls

Matched quantitative primary ALBAROSSA rows, gene structure and Pool expression are available for 24,171 lncRNA families across six contexts. The study distinguishes parental and derivative CasRx-clone expression; the pilot uses only the two `Pool` columns per context and excludes the `CasRx`, nuclear/cytoplasmic and outcome-derived columns. Measured context expression is available at inference, so this is not prediction for a context with no molecular measurements.

For each of LN18, KP4 and MIAPACA2 as test context, A549 is the validation context and the other four contexts train. Gene identities are split 60/20/20 independently of outcomes; test contrasts involve the held-out context and unseen test genes. Gene/context overlap and similarity beyond exact gene identity are not certified absent.

| Method | Mean validation difference MAE | Mean test difference MAE |
|---|---:|---:|
| Predict zero difference | 0.27698 | 0.31850 |
| Context/expression linear | 0.27805 | **0.31814** |
| Bilinear gene-context | 0.27806 | 0.31814 |
| Absolute-outcome neural | **0.27348** | 0.31940 |
| Difference-trained neural | 0.27543 | 0.31881 |

The difference-trained model misses its 5% validation-improvement gate and does not outperform the simple linear model on mean test MAE. Its scalar outcome map gives antisymmetric, cycle-consistent predicted differences, but those constraints alone do not yield a useful advantage here. This limited architecture/features result does not refute all contextual dependency prediction.

Only 146/24,171 families (0.60%) have transcript identifiers matching the project's graph node identifiers. This is an identifier-overlap count, not verified one-to-one molecular resolution. A KG residual was not fitted because mapping is sparse and the prerequisite no-KG model was not competitive. No causal RNA-versus-locus conclusion is possible from this pilot.

## Evidence and execution locations

- Main remote run: `/home/tkadam/rna_remote/results/runs/rna_one_week_tests_20261110_v1/`.
- Successful leakage run: `/home/tkadam/rna_remote/results/runs/rna_one_week_tests_20261110_leakage_envfix/leakage/`.
- Code: [runner](../scripts/run_one_week_tests.py), [CasRx pilot](../scripts/run_one_week_casrx.py), [models/parsers](../src/models/one_week.py), [verification/stress](../scripts/verify_one_week_tests.py), [tests](../tests/test_one_week.py).
- Small local receipts: [completed_experiments/one_week_tests_20261110](completed_experiments/one_week_tests_20261110/). Large arrays, raw inputs and checkpoints remain on Seeklab and are excluded from Git. Nothing was committed or pushed.

For the deadline, present the KG construction, the positive controlled pairing comparison, the new family/processing grouping audit, and the four negative method pilots honestly. This produces a completed evaluated project without making an unsupported claim of a new IJCAI algorithm.
