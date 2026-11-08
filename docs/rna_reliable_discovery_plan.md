# Reliable discovery pilots: locked design

Written November 3, 2026 before new experiment outcomes. Configuration:
`configs/rna_reliable_discovery.yaml`. These implement the latest three proposals:
claim specificity under identity ambiguity; provenance/observation-aware learning;
and joint identity/edge verification. They are feasibility pilots, not complete
IJCAI evidence or experimentally confirmed biology.

## Data and scope

Rescan existing NPInter source tables against sequence-covered RNA nodes. Exact
accessions and conservative version normalization precede name fallback; ambiguous
or conflicting matches and quarantined nodes are excluded. Retain all mapped pairs
as forbidden unlabeled samples, including predicted-only pairs. Primary positives
require a configured evidence tier and a PMID. Retain source witnesses, distinguish
copies of the same interaction/publication from independent publications, and keep
all PMIDs of a positive pair in a single publication-connected split component.
Assign whole components independently to train/validation/test with configured
categorical probabilities and seeds; report realized sizes rather than forcing
large components into the same phase to achieve nominal ratios.
Report actual imbalance, largest components, and minimum-count failures. A failed
real-data feasibility gate remains a failure; do not silently substitute random
edge splits. Publication-grouped splits can share RNA entities and sequence
families; they do not establish cold-family generalization.

Training positives are divided into message topology and supervised labels. All
supervised targets are absent from topology. No held-out publication supplies
topology. Match one type/degree-stratum unlabeled pair per positive where feasible,
with all source-known pairs forbidden and candidate sets disjoint across phases.
Absence from NPInter is not a negative biological truth. Evaluation concerns this
observed-versus-unlabeled benchmark, whose nominal positive prevalence is 0.5.

## Shared training and selection

Use verified RNA-FM features with one fixed two-layer GraphSAGE pair predictor.
The representation receives no publication IDs, witness counts, synthetic truth,
or evaluation labels. Normalize input features on training nodes only. Model
architecture, optimization budget and candidate sets are matched across evidence
conditions. Five seeds and three source partitions measure optimization and
partition sensitivity, not fifteen independent biological datasets. No tuning of
the architecture against these test results. Select checkpoints by validation AP.
Smoke each training condition before its full fit, require CUDA explicitly, save
state/optimizer/config/history/predictions, and replay the selected checkpoints.

## 1. Hierarchical claims under identity uncertainty

Hypothesis: a robust hierarchical policy yields greater mean claim specificity
at a fixed empirical error target than a hierarchical mean-score policy. Generate
same-type alternative identities using sequence-feature nearest neighbors, without
using interaction labels. Randomize their order and conceal the true original
identity. This is a controlled identity-corruption stress test; these alternatives
are not asserted to be real isoforms or naturally ambiguous accessions. The true
mapping is fixed per target node and shared across all its records. Candidate
alternatives receive shared node-level Dirichlet identity priors. The concealed
original identity is placed at an index sampled from that prior. This is an
explicitly calibrated synthetic prior, not a probability learned from biology;
the distractor generation uses the original sequence to create difficult cases.

Broad claims identify a record-level association; fine claims additionally name
the correct molecular identity. Compare canonical, mean/max abstention, mean
hierarchical and robust hierarchical policies with the same action options where
applicable. Calibration uses validation only, risk target 0.1, utility 1 for broad
and 2 for fine claims, minimum validation sample count reported. Score positive
correctness against frozen benchmark labels and identity correctness against the
concealed mapping. Report errors, coverage, utility and fine-claim fraction, plus
candidate-size/identity-confidence strata. No finite-sample biological risk
guarantee is claimed from an empirical validation threshold.

Reject the improvement claim if paired utility gain over hierarchical mean is
below 0.01, positive in fewer than 80% of runs, its descriptive paired interval
includes zero, or empirical test error exceeds target +0.02. A positive simulation
result supports only this corruption mechanism. Natural identity adjudication is
a separate unmet gate for a paper claim.

## 2. Dependent and incompletely observed evidence

Hypothesis: publication-deduplicated, capture-propensity-adjusted PU learning
improves held-out benchmark AP over both deduplicated BCE and ordinary nnPU,
while remaining invariant to additional copies of the same witness.

Use the real publication ledger for counts and overlap diagnostics. Because
unobserved biological truth and observation probabilities are not identified by
this ledger, run an explicit controlled capture experiment: two simulated
conditionally independent observation channels capture annotated positive
training records with covariate-dependent probabilities. Original sampled
nonedges are benchmark negatives only. Mask uncaptured positives into the
unlabeled pool. A fixed composition-derived covariate controls capture without
using test labels. Repeated record copies have one underlying event identity.

Include a fully observed benchmark-label reference for the identity and
verification studies, separate from the observation-process comparison.
Compare naive record-weighted BCE, publication-deduplicated BCE, standard nnPU,
stratified capture-recapture propensity-adjusted nnPU, and an oracle-propensity
reference. Propensity estimates use training capture overlaps only, never the
hidden true class of unlabeled examples. The benchmark class prior is supplied
and prior sensitivity is evaluated at 0.3/0.5/0.7; no claim that this is the
unknown biological prevalence. Cap propensity weights using the configured
floor. Sparse-overlap strata use a documented pooled training estimate.

Run duplicate multipliers 1/5/20 on saved-event pooling and verify exact
invariance of deduplicated objectives/gradients, alongside naive sensitivity.
This property is shared by a simple dedup baseline and is not an improvement
claim by itself. Primary AP is evaluated on untouched source-held-out data.
Controls share each capture realization, random initialization, architecture,
training budget and validation cohort. Report effective positive/unlabeled counts,
estimated/true propensities (truth diagnostic only), AP, top-K recovery and losses.

Reject predictive-gain claim if it fails either named baseline by 0.01 AP, 80%
positive runs, and an interval excluding zero. A positive result is conditional
on the simulated capture assumptions; unknown real source dependence and noisy
positive labels remain unresolved. No probability of biological truth is certified.

## 3. Joint identity/edge verification

Hypothesis: a mixed-action lookahead policy recovers more correctly identified
benchmark-positive records per budget than the best fixed alternative policy.
Use the same hidden identity mappings and frozen predictor as Idea 1. A simulated
edge query reveals the benchmark association label of one record; an identity
query resolves the target-node mapping shared by several records. A verified
specific positive requires both the positive label and resolved identity. Oracle
labels/identities are accessible only after selecting and paying for an action.

Compare score-first (verify then resolve positives), uncertainty, random,
resolve-first and two-step expected-yield lookahead, under identical available
actions, costs, records and budgets. Identity cost varies 0.5/2/5, edge cost 1,
budgets 20/50/100. Score acquisition depends only on visible beliefs and prior
query results, never unrevealed truth. Select no policy using test results.
Save all actions/outcomes, cumulative cost and verified-positive discovery curves.
Resolving identity updates unqueried records with the corresponding candidate
score. Each budget is replayed separately because the action policy depends on
remaining budget. Normalized curve area divides by total budget and by the
number of benchmark-positive records in the evaluation pool; this denominator
is used for evaluation only and is invisible to acquisition.
The oracle is a retrospective simulator, not a wet-lab experiment or an annotation
cost measurement. Frozen benchmark-negative labels do not establish nonbinding.

Reject the budget-efficiency claim if average normalized discovery-curve area
fails the strongest alternative by 0.01 with 80% positive runs and a paired
interval excluding zero, or gains reverse across most cost settings. Report every
budget and cost; no favorable cost-setting selection after test access.

## Uncertainty, reproducibility and claim gates

Save per-seed/per-partition results and paired contrasts. Use publication-component
bootstrap sensitivity for predictive metrics where enough groups exist; report
descriptive run-level intervals without pretending overlapping runs are independent
experiments. Sparse source groups or unbalanced splits restrict external claims.
Alternative explanations: synthetic-prior correctness, candidate-set difficulty,
large publication dominance, observation mechanism misspecification, class-prior
choice, test reuse, and action costs. Report them and all failed/null controls.

Every run writes `results/runs/<run_name>/summary.json`, `links_report.txt`, logs,
input/config/code hashes, split manifests, feature checks, source ledger, predictions,
checkpoints, replay receipts, metrics and claim classifications. Main-paper claims
require natural identity truth, independently sampled biological evidence, strong
published comparator implementations and broader datasets; these pilots cannot
clear those gates. Preserve all frozen historical graphs/checkpoints. No training
begins until the plan/config hashes and preflight result are recorded.
