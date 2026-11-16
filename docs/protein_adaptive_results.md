# Adaptive protein-score correction: completed feasibility result

**Decision: do not make this implementation the project's novelty claim or
spend the deadline on a full run. It failed the frozen performance gate.**
This is evidence against this particular allocation scheme on this small
screen, not proof that all adaptive protein scoring methods must fail.

## What was actually run

A genuine frozen ESM-2 8M masked protein language model scored ProteinGym
variants. There is no knowledge graph and no agent component. An OFS-inspired
small neural head learned masked distributions from unmasked embeddings on
two proteins, using a third protein to select its checkpoint. The published
OFS model was not reproduced. No measured-fitness labels trained this head.

The test comprised **288 variants across three held-out proteins**, 96 each,
with 20 sampling seeds, four correction budgets, six correction methods,
plus cheap-only and full-score references. There was one proxy-training seed.
The protocol/config/source hashes were saved before new inference; allocation
settings and the control were selected on validation before test metrics.
The head selected epoch 90; proposed rank strength was 4; the selected control
used rank-focused allocation without distance strata, strength 1.

The target was approximation of the full model's variant-minus-WT
pseudo-log-likelihood, not an experimentally validated fitness oracle.
The top set contained the model's best 20 of 96 candidates in each protein.
Twenty sampling seeds do not constitute twenty independent protein datasets.

## Primary result: 25% mutant correction-query budget

| Method | Exact-model top-20 recall ↑ | Score RMSE ↓ | Fitness Spearman ↑ |
|---|---:|---:|---:|
| Cheap proxy, no corrections | 78.33% | 0.05698 | 0.2531 |
| Uniform exact-position sampling | 69.50% | 0.05439 | 0.3709 |
| Uniform paired residual correction | 76.92% | **0.04291** | 0.3888 |
| Equal-budget distance-stratified correction | 70.33% | 0.05664 | 0.3651 |
| Variance allocation without rank focus | 68.08% | 0.05859 | 0.3496 |
| Validation-selected control: rank focus, no distance strata | 77.67% | 0.04399 | 0.3904 |
| **Proposed: coupled rank/distance allocation** | **67.50%** | **0.05964** | **0.3504** |
| Full exact reference, 100% budget | 100% | 0 | 0.4474 |

The proposal loses **10.17 percentage points** recall and has **35.56% higher
RMSE** than the frozen selected control. The gate required a gain of at least
5 points with RMSE no more than 5% worse. Both conditions fail. Even the
uncorrected proxy has better top-set recall than the proposal at this budget.
Uniform correction improves score error and biological association relative
to the proxy, but that established technique is not a new methodology.

Per-protein proposed/control recall: PIN1 69.00%/80.50%; RD23A 74.50%/80.75%;
PHOT 59.00%/71.75%. The proposal loses on all three. A descriptive bootstrap
over the three protein means gives a recall-difference interval of
[-12.75, -6.25] percentage points. This tiny cohort does not support a broad
population guarantee.

| Correction budget | Proposed recall | Selected-control recall |
|---|---:|---:|
| 25% | 67.50% | 77.67% |
| 50% | 81.67% | 88.08% |
| 75% | 91.25% | 93.58% |
| 100% | 100% | 100% |

Higher sampled budgets do not rescue the proposal's ranking advantage.
The equality at 100% is a correctness check, not a methodological gain.

## Costs and verification

All methods share exact WT profiles and reuse identical masked inputs for
single substitutions. At the primary budget, test mutant query counts are
916, 1,036 and 2,824, plus 39, 44 and 118 shared WT queries. This totals
4,977 masked inputs versus 19,311 for full test scoring, excluding unmasked
proxy inputs and the separate 15,470 training/calibration masked inputs.
These are **offline replay query counts**, not measured inference speedups.
No live speedup experiment was warranted after the negative accuracy result.

- 26 new estimator/parser/accounting tests passed.
- Full Seeklab suite: **672 passed, zero failures, zero skips**.
- 24 independently recomputed neural profiles matched within 8.59e-6 log
  probability; 333 single-site WT aliases matched exactly.
- Independently recomputed all **5,784 saved test metric values**, reproduced
  validation selection, and checked every test budget. Full-budget score
  discrepancy was at most 1.46e-7, consistent with float32 summation.
- A local full-suite attempt encountered two missing-DGL dependency failures
  and optional dependency skips; the complete dependency environment on
  Seeklab passed the entire suite without changing tests.

The small pilot-based variance estimates and the sampling overhead of many
distance strata are plausible explanations for the loss. The ablations
support investigating that explanation; they do not prove its cause. No
post-test retuning was used to manufacture a passing result.

## Novelty assessment

Learned approximation is already established by [One Fell Swoop](https://doi.org/10.1103/zhx7-hcmm).
Adaptive evaluation sampling and bias correction are established by
[Active Testing](https://proceedings.mlr.press/v139/kossen21a.html), and
prediction-plus-residual correction by
[prediction-powered inference](https://doi.org/10.1126/science.adi6000).
WT-profile reuse also has direct protein-scoring precedent; see the
[2026 MLM protein-engineering paper, Appendix A.1.1](https://arxiv.org/html/2603.10302v1).

The search did not establish priority for the exact combined allocation, and
the experiment did not demonstrate its advantage. Therefore **research
novelty is unconfirmed and a successful methodological contribution is not
supported**. The tested small model and short proteins do not establish
performance for larger language models or full-length proteins.

## Reproduction and evidence

Configuration: [protein_adaptive_correction.yaml](../configs/protein_adaptive_correction.yaml).
Frozen protocol: [protein_adaptive_protocol.md](protein_adaptive_protocol.md).
Results and receipts: [summary.json](completed_experiments/protein_adaptive_20261114/summary.json),
[independent verification](completed_experiments/protein_adaptive_20261114/independent_verification.json).

On Seeklab, with the existing ESM checkpoint and dependency paths:

```bash
export PYTHONPATH=.oneweek_deps:.leaderboard_envs/graphgpt_deps:.meeting_deps:.integrated_deps:.pivot_deps
python3 scripts/run_protein_adaptive.py --config configs/protein_adaptive_correction.yaml
python3 -m pytest tests/ -q
```

Cached replay can use `--stage replay`. The independent receipt can be
recomputed locally with `.method_env/Scripts/python.exe scripts/verify_protein_adaptive.py`.
Existing report, slides, demo and submission backups were preserved.
