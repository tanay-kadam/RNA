# Query-shared mature-arm training: completed outcome

The requested extension is implemented and tested. **It does not pass the
declared performance gate and does not demonstrate an advantage over a
17-point training grid.** It adds a problem-specific training objective and
controlled evaluation; global methodological originality remains unestablished.

The method minimizes ordinary observed/unreported BCE plus a worst-mixture
ranking penalty. One common arm-feature mixture applies to every target of a
precursor. The exact search enumerates the learned head's ReLU boundaries,
then differentiates through the selected boundary formula. The hinge sum is
convex within each affine region, so its maximum occurs at a boundary.
This uses established robust optimization and piecewise-linear neural analysis.

## Fixed experiment

- Thirty CPU fits, three seeds (11, 23, 37), two penalty weights (.03, .1)
  for four augmented modes, plus ordinary and no-pairing controls.
- Full genuine RNA-FM features and shared unary covariates, trainable two-layer
  mean-GraphSAGE, width 32, zero dropout. This is a different recipe from the
  historical larger cold model and the earlier PCA/fixed-aggregation comparison.
- Existing relation-grouped partition: 300 training / 171 validation / 100 test
  eligible queries, with 1,878 / 978 / 662 stress candidate records after caps.
  Validation caps remove 1,198 candidates; 85 training queries lack one class.
  All stress targets are warm and have no mapped mature arms. The 100 test
  queries belong to 40 declared relation components.
- Ordinary BCE uses all 5,260 / 3,540 / 2,420 supervised train/validation/test
  candidate pairs. All supervised pairs are excluded from message edges;
  held-out queries and relation groups remain outside training topology.
- Checkpoints and settings selected using validation only. This corpus has
  informed earlier work, so the test is not untouched confirmatory evidence.

## Results

Metrics are means across initializations, not ensemble metrics. AP uses the
original feature-max policy and the full candidate set. Stress loss uses the
query-mean exact shared-mixture hinge objective over the retained arm cohort.

| Method | Selected weight | Validation AP | Validation loss | Test AP | Test loss |
|---|---:|---:|---:|---:|---:|
| Ordinary | 0 | 0.61980 | 0.64779 | 0.65962 | 0.80635 |
| Random mixture | 0.1 | 0.61600 | 0.64005 | 0.65806 | 0.79405 |
| Independent mixtures | 0.03 | 0.61687 | 0.63734 | 0.65426 | 0.75001 |
| Shared 17-point grid | 0.1 | 0.61657 | 0.61174 | 0.65372 | 0.72684 |
| Shared activation boundaries | 0.1 | 0.61561 | 0.61011 | 0.65397 | 0.72901 |
| No pairing | 0 | 0.59495 | 0.52777 | 0.60259 | 0.57171 |

The strongest AP-eligible validation control is the grid. Boundary search
reduces its validation loss by **0.265%**, below the required 10%, and has
**0.299% higher test loss**. The conditional paired query-component bootstrap
95% interval for boundary-minus-grid test loss is **[-0.00922, 0.01625]**.

Against ordinary training, boundary search reduces test stress loss **9.59%**
while losing **0.565 AP percentage points**, exceeding the allowed 0.5-point
decline. No-pairing has lower loss but much worse AP and is validation
ineligible. Stress reduction alone is therefore insufficient.

## Verification and provenance

- **646 repository tests passed**, zero failures/errors/skips; nine new focused
  cases cover interior maxima, moving-root gradients, actual GNN agreement,
  shared/independent ordering, arm invariance, cohorts and validation locking.
- All 18 selected checkpoint validations replayed; 1,800 mixture witnesses
  matched the actual neural head, and 216 dense-grid comparisons passed.
  Maximum analytic/direct double score error: **2.887e-15**.
- Independent local audit checks 144 metrics, five bootstrap intervals,
  all 147 model/test source hashes and 18 exported demo witnesses.
- Fit-process runtimes total **511.7 CPU seconds** with concurrency. This sum
  is not wall-clock time.
- The first selection receipt failed to serialize a NumPy boolean after all
  fits and before test scoring. Two explicit Python `bool` casts corrected
  serialization. The original fitted source and initial failed orchestration
  remain preserved. AST checks confirm training, loss, cohort preparation and
  evaluation functions were unchanged. No model was refitted or tuned on test.

Evidence: `docs/completed_experiments/arm_training_20261114/`. Frozen protocol:
`docs/arm_training_plan.md`; run configuration: `configs/rna_arm_training.yaml`.
The updated report, slides, offline demo and source archive state the failed
gate explicitly. The previous submission is backed up at
`output/final_project_backup_before_arm_training/`.

Prior methods that must be credited include [ExactLine](https://arxiv.org/abs/1908.06214),
[differentiable abstract interpretation](https://proceedings.mlr.press/v80/mirman18b.html),
and [adversarial ranking](https://arxiv.org/abs/2002.11293). The course contribution
is the RNA-specific formulation, implementation and evaluation. Course
acceptance and a publishable research-novelty claim are not guaranteed.
