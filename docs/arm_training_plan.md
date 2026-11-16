# Frozen shared-arm training experiment

This protocol implements the user-approved two-day extension. It is a
problem-specific training contribution. Global algorithmic originality and
course acceptance are not established. This NPInter corpus and its test
outcomes have informed earlier research; this is not an untouched confirmatory
dataset.

## Model and loss

Train the existing PairingPredictor from scratch with all genuine RNA-FM
features and unary composition, two mean-GraphSAGE layers, width 32, zero
dropout. Standardize node features on warm training nodes only. Standardize
pairing channels on training feature-max records only. Keep all ordinary
observed/unreported supervised pairs and binary cross entropy on the historical
feature-max policy. The stress branch applies only to exactly two mapped arm
sequences, with zero-arm warm targets. Use the same arm-channel normalization
and the same model parameters for both policies.

For each eligible query q, average hinge(1 + s_negative(p)-s_positive(p)) over
all retained recorded/unreported combinations. Minimize ordinary BCE plus
lambda times the query-mean stress loss. The candidate maximizes each query's
joint loss over a single p in [0,1]. Each region between evidence-head ReLU
activation roots has affine scores and a convex hinge sum, whose maximum is
attained at a region boundary. Search all boundaries, then differentiate
through the selected boundary formula, including motion of an interior root.
Float64 search with PyTorch training is a numerical implementation, not formal
interval-arithmetic certification. p is a feature stress parameter, not measured
expression. Unknown pairs are not experimentally established negatives.

Controls: ordinary BCE; one uniform random p per query per epoch; independent
worst p for each pairwise comparison; shared 17-point uniform grid; no pairing
channels. Exact/grid/random/independent use weights .03 and .1, ordinary and
no-pairing use zero. All use seeds 11,23,37 with identical initialization per
seed, the same AdamW schedule, at most 140 epochs, minimum 30 and patience 20.
No dropout is permitted in boundary search.

## Cohort and isolation

Use the saved combined relation-grouped partition. Training queries and all
targets are warm. Validation/test queries must belong to their respective
held-out node sets. Query relation components are disjoint across phases;
target RNAs may be shared. Require 20/10/10 eligible queries with both labels.
Use every eligible query, retaining at most 32 targets per class, selected by
SHA256(seed:phase:query:class:target). Sort the two distinct arm sequences
lexically, and preserve the query/target orientation. Reject conflicting labels,
overlapping node/group partitions, held-out nodes in message edges, supervised
pairs in message edges, or missing genuine-RNA-FM receipts. Save coverage and
every exclusion/cap count. Do not change the cohort after scoring.

## Validation selection and test gate

First fit ordinary models and select each seed's checkpoint by greatest full
validation AP. For augmented modes, eligible checkpoints have validation AP
within .005 of that seed's ordinary reference; choose least exact shared
validation stress loss, then greater AP, then earlier epoch. If none qualifies,
save greatest-AP fallback and mark it ineligible. No-pairing selects greatest AP.
Stopping patience follows the corresponding selection objective. Select one
weight per mode by least mean stress loss among settings with all three eligible
seeds and mean AP within .005 of ordinary; otherwise select greatest-AP fallback.
Freeze all choices in selection.json before opening test prediction arrays.
The strongest eligible noncandidate control is the one with least mean exact
validation loss. Exact must reduce that loss by at least 10% and preserve AP;
report per-control comparisons, particularly grid and no-pairing. A tie with
grid or a loss reduction explained by ignoring pairing is not a successful
method advantage. Report the locked test comparison even if validation fails,
without retuning.

Save training histories, checkpoints (outside source packages), validation/test
scores, query losses and mixture witnesses, actual timing, hashes, selections,
and logs. Query-group bootstrap intervals resample relation components with the
same sampled blocks across seeds; these are conditional on the reused dataset.
Report AP, AUROC, original-policy AP, midpoint-policy AP, exact query stress
loss, and stress improvement over all controls.

## Required checks and prior art

Test interior maxima, dense-grid dominance, independent >= shared >= grid,
finite-difference gradients including moving roots, shared-p consistency, arm
swapping, identical arms, actual neural-head correspondence, split and label
handling. Replay selected checkpoints and scores independently, check dense
search against exact witnesses on deterministic queries, run pytest tests/ -q,
and record source fingerprints. Preserve the existing submission as a backup.

Credit ExactLine (Sotoudeh and Thakur, NeurIPS 2019), differentiable abstract
interpretation (Mirman et al., ICML 2018), adversarial ranking (Zhou et al.,
ECCV 2020), uncertain top-k (Mouratidis and Tang, PVLDB 2018), and prior RNA-FM
interaction models. Do not claim invention of robust optimization, activation
partitioning, canonical seed features or a first RNA-FM/GNN model.
