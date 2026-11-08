# Three reliable-discovery ideas: implementation and results

Completed November 3, 2026 on `seeklab`. **All three minimal prototypes were
implemented and tested. None currently supports the stronger proposed paper
contribution under the completed controls.** This conclusion concerns these
implementations and datasets; it does not establish that the broader questions
are unproductive or that a more substantive method could not work.

The final assessment incorporates the extra controls. The original report's
positive verification gate is retained as historical evidence and is superseded
by the stronger-baseline assessment for claims about incremental value.

## Execution and verification

- 150 full GPU fits, 150 smoke tests and 150 selected-checkpoint replays.
- Three publication-separated partitions, five initialization seeds and ten
  objective/class-prior combinations per partition/seed.
- 15 identity simulation runs; 75 identity-policy evaluations.
- 945 verification histories: 675 initial evaluations plus 270 stronger controls.
- **442 repository tests passed; zero failures, errors or skips.**
- Metrics were recomputed from saved predictions; split overlap, checkpoint
  hashes, validation selection, shared observation draws and oracle budgets were
  checked. This was an author audit, not an independent external review.

Training and initial reporting completed detached from SSH on GPUs 0, 1 and 4.
Both studies finished; no remaining training is queued for these pilots.

## 1. Choosing the specificity of a prediction — unsupported

Implemented canonical identity selection, mean/max-score abstention, a mean-score
hierarchical policy and a conservative hierarchical policy. Fine claims require
the correct concealed identity; broad claims require only the record-level
benchmark association. Thresholds were selected on validation against an empirical
10% error target. Alternatives were same-type sequence-feature neighbors with
explicitly generated identity priors, not naturally adjudicated isoforms.

The conservative method's mean specificity utility was **0.001994**, versus
**0.002137** for hierarchical mean. It improved utility in **0/15 runs**. It made
only **7 claims across all runs, of which 3 were incorrect**. Its mean retained
coverage was about **0.10%**; the highest run-level claim error was 50%.

The pooled 3/7 error rate is different from the original plot's unweighted mean
run error of 6%, which assigns zero error to runs making no claims. Neither
quantity establishes reliable high-coverage prediction. The method mostly
abstained and did not meet the improvement criterion.

## 2. Learning from dependent/incompletely observed evidence — unsupported

Implemented copied-record BCE, deduplicated BCE, standard nonnegative PU risk,
capture-propensity-adjusted PU risk and an oracle-propensity reference. A fully
observed benchmark-label reference supplies the other studies' fixed predictor.
All learned models share the same architecture, data and training budget.

For the fixed primary supplied class prior of 0.5, mean held-out AP was:

- Fully observed reference: **0.68013**.
- Copied-record BCE: **0.65919**.
- Deduplicated BCE: **0.66396**.
- Standard nnPU: **0.67209**.
- Provenance-adjusted PU: **0.66599**.
- Oracle-propensity PU: **0.66302**.

Provenance PU improved on deduplicated BCE by only **0.20 AP percentage points**,
with a descriptive interval spanning zero, and was **0.61 points below standard
nnPU**. Only 4/15 and 3/15 runs, respectively, had positive differences against
these baselines. Publication-component bootstrap intervals also span zero in
every partition. The claimed predictive improvement is unsupported.

Deduplicated objective gradients were exactly invariant to 1/5/20 copies of the
same witness in the deterministic stress test. Ordinary deduplication shares
this property; it is an implementation check, not a novel predictive result.

Capture channels and record duplication were simulated over real RNA features.
Conditional capture independence and the supplied class prior are assumptions,
not identified biological quantities from NPInter. Sensitivity fits used class
priors 0.3/0.5/0.7; the primary result was not switched after testing.

## 3. Choosing identity versus interaction verification — initial positive did not survive stronger controls

Implemented score-first, random, uncertainty-based, resolve-first and joint
lookahead acquisition. An identity query resolves all candidate records sharing
that target; an interaction query reveals one benchmark label. A verified
specific positive requires both paid outcomes. Identity resolution costs were
0.5/2/5, interaction verification cost 1, and budgets 20/50/100.

The initial comparison favored joint lookahead over score-first: **+1.032
percentage points** in positive-count-normalized discovery-curve area, with
positive differences in all 15 runs. This passed the initial simulator gate.

A separate post-pilot study added two stronger controls without retraining or
tuning the proposed policy:

- **Cost-aware myopic:** joint lookahead gained **0.861 points**, descriptive
  interval **[0.647, 1.100]**, positive in 15/15 runs. This was below the fixed
  one-point practical improvement threshold.
- **Grouping only, all model scores set to 0.5:** joint gained only **0.083
  points**, interval **[−0.164, 0.319]**, positive in 8/15 runs. The difference
  does not establish added value from RNA prediction scores.

At budget 100, averaged over every partition, seed and identity cost, the mean
number of verified benchmark-positive records was **44.27** for joint lookahead,
**45.73** for grouping only, **37.76** for cost-aware myopic and **37.11** for
score-first. These final-budget counts are a different metric from curve area.

The gain appears largely attributable to sharing identity-resolution costs
across grouped records in this simulator. The stronger contribution of an
RNA-informed discovery policy remains unsupported. The literal resolve-all-first
baseline spent its budget resolving identities and recovered no verified records;
it is a weak baseline, not evidence for methodological superiority.

## What data was actually evaluated

The preparation scanned **2,734,562 NPInter rows**, retained 76,236 uniquely
mapped nonquarantined pairs in the evidence ledger, and selected **4,776 eligible
positive pairs with publication provenance**. Including inherited graph pairs
and conservative ambiguous alias exclusions, 105,122 pairs were forbidden as
unlabeled candidates. Quarantined records were excluded from positive labels.

All PMIDs connected by a primary interaction remain in one publication component.
There were 1,408 components; the largest contained 1,698 assertions. This creates
substantial imbalance, which was reported rather than repaired using test scores.

- Partition 20261130: 1,749 supervised training positives, 1,043 validation and
  234 test; 1,750 separate message edges.
- Partition 20261201: 2,188 / 199 / 200 positives; 2,189 message edges.
- Partition 20261202: 931 / 2,000 / 214 positives; 932 message edges. Validation
  positives were capped from 2,699 by the prespecified maximum.

Each phase uses one type/degree-matched unlabeled pair per positive. Source-known
pairs, ambiguous alias matches and previous-phase candidates were excluded.
Degree matching used the available whole-source degree distribution as a
candidate-sampling control, not as a predictor input. This is a source-held-out
benchmark, not a historically frozen temporal deployment simulation. RNA entities
and sequence families may overlap between phases. The three partitions themselves
overlap; fifteen runs are not fifteen independent biological datasets.

The GraphSAGE predictor uses genuine 640-dimensional RNA-FM features, sequence
composition and RNA types. It has two 64-wide layers and the fixed training recipe
in the configuration. The previously completed pairing-model gains use different
cohorts and protocols and must not be compared as a common leaderboard here.

## What the experiments permit us to say

“We implemented three reliability-oriented ncRNA discovery prototypes and tested
their mechanisms under controlled identity, observation and verification
simulations. The identity and provenance predictors did not meet their improvement
criteria. A promising verification-policy result was explained by a simple
grouping control, so we do not claim an established new AI method or biological
discovery.”

These are completed feasibility studies. The paper-level proposals additionally
need natural identity adjudication, independently sampled experimental outcomes,
strong published baselines, a substantive technical advance and broader datasets.
More initialization seeds alone would not resolve those gaps. For the course,
the corrected KG, reproducible evaluation and the strong-control lesson are
concrete deliverables.

## Artifacts and commands

- [Final combined assessment](completed_experiments/reliable_discovery/final_assessment.json).
- [Final figure including stronger controls](completed_experiments/reliable_discovery/final_results.png).
- [Original audited results](completed_experiments/reliable_discovery/audited_results.json).
- [Original verification receipt](completed_experiments/reliable_discovery/verification.json).
- [Stronger controls](completed_experiments/reliable_discovery/verification_controls/summary.json).
- [All 442 tests](completed_experiments/reliable_discovery/verification_controls/tests.xml).
- [Frozen pilot design](rna_reliable_discovery_plan.md) and [post-pilot control design](rna_verification_controls_plan.md).

Main configuration: `configs/rna_reliable_discovery.yaml`. Control configuration:
`configs/rna_reliable_verification_controls.yaml`. Original data-preparation
attempts v1/v2 were retained; the executed study is **v3**. Historical experiments
were not overwritten.

Remote directories:

`/home/tkadam/rna_remote/results/runs/rna_reliable_discovery_20261103_v3/`

`/home/tkadam/rna_remote/results/runs/rna_reliable_verification_controls_20261103_v1/`

The local final evidence archive is
`results/rna_reliable_discovery_20261103_final_evidence.zip`. It contains code
snapshots, predictions, histories, tests and claim receipts. Raw source tables,
large feature matrices and checkpoints remain on SSH. The original evidence
archive is also retained. Full archive SHA-256 is recorded in
`completed_experiments/reliable_discovery/verification_controls/final_package_receipt.json`.

Use a new run name for replication; completed outputs intentionally refuse
overwrite. The two tiny training-history versus reloaded-validation AP changes
(maximum 5.35e−7) are documented in the verification receipt. All saved metrics
match their saved prediction vectors.
