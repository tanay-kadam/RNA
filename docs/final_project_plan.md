# Final project scope locked on November 14, 2026

The submission combines the completed mature-miRNA pairing GNN study, its
grouped evaluation, and a bounded post-training sensitivity analysis. Existing
test results have already been inspected. The new analysis is exploratory and
does not create a fresh independent accuracy test or establish literature-first
novelty. No new predictor hyperparameters will be selected using these results.

## Frozen sensitivity question

For a cold query with exactly two distinct accession-linked mature sequences,
hold RNA embeddings, graph context, availability gate and checkpoint fixed.
Scan each mature arm separately against the same warm targets without mature
arms. Interpolate the 12 observed channels **before** the learned pairing head:
`c(p) = p*c_arm_A + (1-p)*c_arm_B`. Retain the historical training normalization.
The resulting score curve is piecewise affine because the evidence branch has
one hidden ReLU layer. It is a new counterfactual scoring policy: the original
predictor pools arm features by coordinate-wise maximum. Its original AP does
not transfer automatically to the interpolation policy.

All intervals, limits and seeds are in `configs/rna_final_project.yaml`. Select
queries and targets by SHA256 of seed and node index, with no score or outcome
access. Use up to 32 test-node queries and a common set of 64 warm targets, all
eligible queries if fewer exist. Report the actual count. Three previously
validation-selected checkpoints use initialization seeds 11, 23 and 37.

## Method and controls

Enumerate all hidden activation boundaries. Within each region, find every
candidate-versus-competitor score crossing. Evaluate region boundaries, score
crossings and intervening open cells. A top-k certificate requires pessimistic
maximum rank <= k, counting equal scores against the candidate.

Compare independent target-score intervals, a stronger pairwise difference
bound, endpoint intersection and a 401-point grid. The first two are
conservative controls. Endpoint and grid checks are diagnostic approximations
and can miss interior changes or isolated ties. Report counts even when the
new method adds no certificates. Compare true ReLU curves to endpoint-score
interpolation and quantify any disagreement.

## Verification and decision rule

Require saved checkpoint hashes to match prior locked selection, RNA-FM receipt
true, no query in message edges, consistent warm target membership, direct
PyTorch versus analytical scores at endpoints and deterministic random points,
rank-bound nesting, and witness ranks replayed by direct PyTorch evaluation.
Save curve coefficients, selected node IDs, all per-target bounds, witnesses,
source/config/input hashes, logs and actual runtimes. Full repository tests
must pass. Algebraic completeness assumes exact real arithmetic; float64
enumeration with conservative tie margins is not a formal interval-arithmetic
machine certificate.

The analysis is usable if verified and computationally tractable, even if it
finds no useful robust top-k targets. It supports sensitivity statements under
the stated model, not biological interaction validation, measured arm usage,
calibrated confidence, or a new general ranking principle. Stable rankings can
also reflect an insensitive or inaccurate model. Prior uncertain top-k work
and ReLU verification must be credited.

## Submission deliverables

NeurIPS 2024 style final report and source, editable presentation with notes,
offline evidence demo, concise reproduction and code-ownership guide, compact
evidence tables, and a ZIP containing source and small receipts. Raw data,
generated graphs, embeddings, environment directories, SSH material and
checkpoints stay outside the ZIP. Preserve all historical experiments.
