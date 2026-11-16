# Adaptive protein-score correction: frozen feasibility protocol

This is a new standalone frozen protein-language-model experiment. The earlier
RNA training extension failed its gate; it is not evidence for this proposal.
No report, slides or submission archive will be replaced on the basis of an idea.

Protocol v1 and its YAML are hashed before inference. Two ProteinGym proteins
train a small approximation head, one selects checkpoints and allocation
settings, and three provide an exploratory held-out screen. This is not a
benchmark-wide result. DMS labels do not train the head or choose the allocation.
Canonical, equal-length substitution variants with 1–4 verified edits are
selected by SHA256 ordering, capped at 96 per assay. Exclusions are recorded.

For a variant v and WT w of length L the exact target is
`D(v) = mean_i[log P(v_i | v_-i) - log P(w_i | w_-i)]`, normalized over the
20 standard amino acids. A small OFS-inspired head maps the unmasked ESM-2 8M
embeddings to masked residue distributions. It is not the published OFS model,
which uses a much larger encoder and training corpus. ESM checkpoints are
hashed. RNA-FM coverage checks do not apply to this frozen protein experiment.

The proposed extension corrects paired variant-minus-WT proxy residuals using
two-stage stratified sampling. Mutation sites are always exact. For a single
substitution its mutated-site masked input is identical to a WT masked input;
all methods reuse that distribution without charging another neural query.
Remaining positions are partitioned by distance to the nearest edit (<=4,
<=12, farther). Two uniform pilot observations per stratum estimate residual
variance. All remaining sample counts are fixed before any follow-up outcomes
are read. Unexhausted strata receive at least one fresh sample. The estimator
uses the observed pilot total plus the remaining population size times the
fresh-sample mean. Thus outcome-dependent pilot allocation does not cause the
usual naive adaptive-mean bias. Allocation uncertainty is heuristic; there is
no confidence-interval or anytime guarantee.

Controls: proxy only; uniform exact differences; uniform paired residual
correction; equal per-variant stratified residual correction; generic global
Neyman allocation without ranking weights; rank-weighted allocation with no
distance strata. Proposed allocation uses both rank relevance and distance
strata. Ranking weights depend on pilot estimates' distance to the provisional
top-20% cutoff. All methods share the same WT cache, proxy, pilot seeds where
applicable, batching and total unique masked-input budget. Fractions are
25%, 50%, 75% and 100%; primary is 25%. Mandatory queries and WT setup are
charged. Training/calibration queries are reported separately, never hidden.

Select rank strength from {0,1,4} and strongest control on validation only
(mean top-k recall, then smaller RMSE). Freeze these choices before test metric
computation. Success in this initial screen requires >=5 percentage points
top-k recall gain over that control and RMSE no more than 5% worse, averaged
equally across three test proteins and 20 sampling seeds. RMSE, score-rank
agreement, measured-fitness Spearman, per-protein results and uncertainty are
reported even if the gate fails. Seeds are not independent protein replicates.
No claim of better biology follows from matching the full model score.

First evaluate with offline oracle-query replay: full masked scores are cached
once, but the sampler receives only values it requests. Report query reduction
as such, not as measured neural speedup. A positive replay requires a subsequent
live batched inference comparison before any wall-clock speedup claim.

## Novelty boundary

- Kantroo et al., [One Fell Swoop](https://doi.org/10.1103/zhx7-hcmm): learned
  approximation of full masked distributions is established.
- Kossen et al., [Active Testing](https://proceedings.mlr.press/v139/kossen21a.html):
  adaptive evaluation sampling and bias correction are established.
- Angelopoulos et al., [Prediction-powered inference](https://doi.org/10.1126/science.adi6000):
  prediction-plus-residual correction is established.

Only the particular coupled variant/residue allocation for paired protein
mutation rankings is a candidate course contribution. A literature search is
not proof of priority. Matching simple stratification or Neyman allocation
does not establish an advantage of the proposed combination. Failed outcomes
will not be relabeled as methodological success.
