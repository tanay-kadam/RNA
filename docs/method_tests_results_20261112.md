# Completed tests of five small methodology extensions

Real-data experiments ran on Seeklab in `results/runs/rna_method_tests_20261112_v4/`; final evidence was retrieved and reviewed November 13, 2026 (client date). All five methods were fitted. None is data-blocked in this round.

**Decision:** no candidate passed the predeclared accuracy screen. Family-budget aggregation has a small positive internal comparison and a working mass constraint, but its uncertainty and stress results do not establish an advantage. Paired-edit regularization produces a negligible prediction change. The other three candidates lose to their validation-selected controls. These findings concern the tested prototypes, not every possible method in the five research directions.

## Primary comparisons

AP is average precision, not classification accuracy. Numbers average metrics across seeds 11/23/37; they are not metrics of a prediction ensemble. Each mode selects one of two settings by mean validation AP. Each task's control is selected by validation, before any new test scoring.

| Method | Validation candidate / control AP | Test candidate / control AP | Test AP difference, percentage points | Accuracy screen |
|---|---:|---:|---:|---|
| Paired/sham edit regularizer | 0.614680 / 0.614537 | 0.629265 / 0.629010 | +0.025 | Not passed |
| Arm-coherent matched-null pooling | 0.605414 / 0.613379 | 0.637981 / 0.641656 | -0.368 | Not passed |
| Seed-family graph budgets | 0.623977 / 0.622797 | 0.655567 / 0.652867 | +0.270 | Not passed |
| Joint candidate assignment | 0.565384 / 0.584441 | 0.598153 / 0.627169 | -2.902 | Not passed |
| Exclusion-aware site pooling | 0.599876 / 0.603969 | 0.638792 / 0.637666 | +0.113 | Not passed |

Controls, respectively: the same local encoder without regularization; original featurewise maximum; inverse-family-frequency attention; independent candidate sampling; existing seed-count covariates. The frozen accuracy screen required at least 0.005 validation AP (0.5 percentage points) over the strongest control and positive differences in all three seeds. This is a project decision rule, not a publication or statistical-significance requirement.

Descriptive head-group bootstrap test intervals for candidate-minus-control AP, in percentage points: edit **[-0.066, +0.107]**; arm **[-0.946, +0.200]**; family **[-0.368, +0.984]**; sampling **[-5.586, -0.110]**; sites **[-0.365, +0.589]**. These condition on one reused corpus/split, resample head groups, and do not capture every shared-tail/source dependence.

## Secondary properties and interpretation

### 1. Paired-edit regularization: working loss, negligible predictive gain

The local branch sees mature-guide and target-window one-hot sequences. Synthetic edits form an original/guide-only/target-only/double-edit quartet, plus a quartet with a composition-matched outside-site sham. The penalty favors the paired quartet's interaction contrast over the sham contrast. The original graph/RNA-FM covariates stay fixed for these artificial local views. This does not assert biological rescue or provide new binding labels.

There are **1,820/2,000/1,100** train/validation/test quartets from **837/881/508** candidate pairs. The validation set hits the predeclared 2,000-quartet cap. All 4,920 full-target motif and matched-sham composition checks passed. Multiple quartets share RNAs and are not independent experiments.

Mean test paired-minus-sham logit contrast increases from **0.00113** for the unregularized local encoder to **0.02800** for the candidate. However, the declared 0.5 contrast margin is missed by **100%** of the test quartets for both conditions. Validation AP rises by only **0.000143**, and test AP by **0.000255**. Moving the imposed diagnostic in the intended direction is insufficient to establish useful RNA prediction or biological correctness. The seed-only model has higher test AP, 0.637666; it was not selected after test access as a replacement primary control.

### 2. Arm coherence: representational correspondence did not improve ranking

Complete `(orientation, mature sequence)` records retain eight matched shuffled references. The candidate shares weights across each record and cross-fits reference halves for gating versus value. Comparators include featurewise maxima, prior-style null covariates, score-max, mean, attention, and ordinary per-arm null-feature attention.

Training/validation/test have **398/380/251** candidates where the featurewise maximum differs from every individual complete record. This is a representational property, not proof that those scores or labels are wrong. In the affected test subgroup, candidate AP is **0.698329**, versus **0.701531** for the feature-max control. The multiple-record subgroup also loses: **0.666731 versus 0.670688**. The coherent matched-null prototype has no supported predictive benefit here.

### 3. Family budgets: correct constraint, small uncertain accuracy change

The operator starts from neighbor attention with an explicit self channel. Each neighbor's weight is contracted by the tightest scale required by any of its known seed-family memberships; removed mass moves to self. Every overlapping family stays below the configured **0.35** mass budget. This is a feasible one-pass contraction, not the optional KL-optimal projection described as another possible design in the proposal.

For original neighbor weights `w_j`, self weight `w_0`, family membership sets `F_s`, and budget `b`, define `m_s = sum(j in F_s) w_j`, `r_s = min(1, b/m_s)` (one for zero mass), and `c_j = min(s with j in F_s) r_s` (one for unknown membership). Set `w'_j = c_j w_j` and `w'_0 = w_0 + sum_j(w_j - w'_j)`. All weights remain nonnegative and sum to one. For any family, `sum(j in F_s) w'_j <= r_s m_s <= b`. Already feasible weights are unchanged. This elementary bound establishes the implemented attention constraint; it is not a new general theorem or a bound on the nonlinear predictor's total biological influence.

Across selected seeds, the largest observed cap violation is approximately **5.96e-8**, consistent with float32 rounding. The sampled graph has 3,585 nodes with neighbors and 1,834 with repeated known seed memberships; a neighbor can carry multiple seeds, so this count differs from the initial audit's equality-of-whole-seed-set definition.

Validation AP gains over inverse-frequency attention are **+0.123, +0.157, +0.074 percentage points** across the three seeds. Test differences are **-0.623, +0.456, +0.977 points**: only two of three are positive. Mean test gain is **+0.270 points**, but its descriptive interval includes zero. Ordinary attention's test AP, **0.655626**, is essentially equal to the capped model's **0.655567**. Family-mean aggregation reaches 0.656750. These are disclosed fixed comparisons, not test-based replacement selection.

The synthetic repeated-neighbor diagnostic does not rescue a robustness claim. Mean absolute test probability change is **0.01055** for capped aggregation, **0.000784** for inverse weighting, and **0.000230** for family averaging. Exact deduplication prevents the constructed repetition and gives zero change. Thus the hard family-mass property works, but the tested candidate is substantially less stable than simpler controls on this perturbation.

This is the nearest candidate to a finished project-scale method extension: a specified operator, a checked constraint and near-baseline accuracy. Presenting it as an exploratory constrained layer is defensible. Claiming a demonstrated accuracy/robustness improvement or cleared literature priority is not supported.

### 4. Joint sampling: balances the samples, reduces held-out AP

The training cohort contains **1,282 recorded pairs**, 509 oriented mapped-miRNA guides and 326 target RNAs. Every sampler produces 1,282 distinct unreported pairs, with all known graph positives excluded. The joint solver finishes optimally with zero reported MIP gap over 130,304 admissible candidate edges. It is an established assignment solver, not a newly invented optimizer.

The joint sample exactly preserves target marginals, while reducing per-guide target-stratum L1 imbalance to **28**, versus **1,318** for independent sampling and **902** for degree-plus-nuisance assignment. Mechanical balancing therefore works. However, it loses **1.91 validation AP points** and **2.90 test points** to independent sampling. The secondary nuisance-matched pool also loses: test AP **0.606134 versus 0.676015**. Replacement targets retain the original target's warm/cold partition.

The primary evaluation has 2,949/1,547 validation/test candidates; the secondary pool has 2,952/1,546. Loss of observed-link AP is not proof that biochemical specificity worsens: labels are incomplete, and unreported pairs may include real interactions. It does mean this round does not support the requested prediction-method advantage.

### 5. Site exclusion: exact pooling implementation, weak affected-data support

Nested seed descriptions are canonicalized at their shared anchor. A small learned site scorer feeds an exact log-space partition sum over nonoverlapping declared seed intervals, with two matched shuffled-arm references. Brute-force subset enumeration and gradient checks validate the calculation. These are seed footprints, not measured Ago occupancy or a full thermodynamic model.

Training has 14,222 observed candidate sites, of which 14,140 are retained; validation has 12,332/11,888 and test 9,602/9,108. The shared 32-site bound truncates 14/7/20 observed arm records. Only **70/51/42** train/validation/test candidate pairs contain overlapping retained seed intervals.

The candidate misses the validation screen in all three seeds. In the 42-candidate test overlap subgroup its AP is **0.797361**, versus **0.806544** for counts. Shuffled-coordinate interval pooling has overall test AP **0.639392**, slightly above the genuine-coordinate candidate's 0.638792. A position/exclusion-specific benefit is not established.

## Execution and verification

- Frozen plan: [method_tests_plan_20261112.md](method_tests_plan_20261112.md); configuration: [rna_method_tests_20261112.yaml](../configs/rna_method_tests_20261112.yaml).
- **186 real-data fits**, 31 modes, two settings, three seeds. All five processes finish with exit code zero.
- **93 selected checkpoints** replayed on CPU against saved device scores. Maximum difference **1.90735e-5**.
- **216 primary/alternate prediction arrays** have their reported AP/AUROC recomputed remotely and again locally.
- **4,920 quartet correspondence/composition checks** pass; RNA-FM receipt, source/input hashes, split-group boundaries and exclusion of supervised queries from message topology are verified.
- **39 focused tests pass.** The final exact-checkout repository suite has **582 passing tests, zero failures/errors/skips**; its [XML receipt](completed_experiments/method_tests_20261112/full_current_checkout.xml), log and normalized 77-file test inventory are retained. The initial remote suite's separate 564-test pass is preserved. Two missing legacy tests and their required helper/study modules were synchronized before the final run; the earlier import-failure receipt also remains on Seeklab. None of these additions changes a fitted method or prediction.
- Evidence archive SHA-256: `58a3c798a09df31c563db8d673a44c804468cbf2c1de9bbf4f200988649b5a9e`. All **59 manifested payload hashes** match after retrieval. The archive contains summaries and prediction scores, without raw sequences, prepared features, embeddings or weights.
- Small evidence: [completed_experiments/method_tests_20261112/](completed_experiments/method_tests_20261112/). Original data, checkpoints and complete fitting histories remain on Seeklab.

V1 and v2 stopped before fitting on source-format/alignment mistakes. V3 was stopped during preparation to enforce the intended cold/warm status in the secondary evaluation. Their artifacts/source archives remain preserved. None of the five candidate methods was selected or changed using newly inspected validation/test outcomes; v4 is the completed comparison reported here.

## Limits and deadline recommendation

This is a reused internal NPInter observed/unreported link-prediction task. The grouped split controls the saved sequence, processing and seed relationships; it is not a guarantee of exhaustive biological-family independence. No external assay, wet-lab rescue, physiological arm usage, calibrated binding probability or first-in-literature claim is established. The architectures are small prototypes rather than complete reproductions of all published predictors.

The existing mature-miRNA pairing result remains the stronger supported project outcome. Avoid spending the deadline on a larger run of these five prototypes. If an implemented methodological extension is required, the family-budget layer can accompany the established predictor as an exploratory contribution, with its uncertain gains and negative stress comparison stated explicitly.
