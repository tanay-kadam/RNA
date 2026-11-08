# First candidate-discovery pilot — November 3, 2026

Purpose: turn existing saved predictions into an auditable first shortlist of
RNA–RNA association hypotheses absent from the current observed graph and a
broader local NPInter assertion export. This is hypothesis generation, not a
new predictive-performance experiment or proof of biological novelty.

Use all sampled unlabeled test candidate pairs from the three frozen
`rna_cold_training_20261102_v1` partitions. No model retraining, checkpoint
selection, test-metric tuning or new negative sampling. Average genuine-pairing
scores across seeds 11/23/37 within each partition; preserve baseline/shuffled
scores and seed variation. Scores are not calibrated interaction probabilities.

Exclude observed RNA graph edges, any RNA–RNA pair in the broader local
assertions, self-pairs and exact same-name aliases after the existing registry
display-name corrections. This does not resolve every gene/transcript alias.
Record original IDs and stable accessions for every output row.

Rank by within-partition score percentile, followed by mean score, and retain
one representative row per unordered stable-ID pair. A top-20 reading shortlist
has a maximum of three pairs per RNA, applied as a transparent diversity rule;
export all eligible ranked pairs too. Repeated pairs across partitions have
separate raw records; scores from different graph contexts are not averaged.

Provide existing RNA-neighbor and shared-protein context as explanatory paths.
This context is read from the observed full graph after scoring, is not an
additional predictor input, and does not establish direct binding. Preserve
source hashes, candidate provenance, checkpoint/prediction hashes, exclusion
counts, logs, summary.json and links_report.txt under the versioned run.

Check top candidates against accessible literature and databases, including
identifier and miRNA-arm ambiguity. Classify positive published evidence as
already reported; negative searches mean only that evidence was not located
within those searches. Never label absence from this graph as global novelty.

Limit: this is a first pilot from an evaluation-sampled candidate pool. It is
not an exhaustive or prospective screen of all approximately 48 million RNA
pairs. Candidate quality and biological discovery remain unvalidated; follow-up
should define a broader candidate universe and independent evidence checks.
