# RNA/protein experiments: completed results

Prepared 29 October 2026 from the final verified artifacts on seeklab.

## Main findings

The graph can support one shared heterogeneous network: 26,173 nodes and 377,602 unique pairs, with 97.28% of nodes in the largest component. It still contains 312 components. A single checkpoint can predict RNA–RNA, RNA–protein, and protein–protein relations, but controlled bridge ablations do not show consistent predictive improvement.

Models below were selected by mean validation AUROC among training-structure-only configurations, then evaluated on untouched test candidates. Values are mean ± sample SD across seeds 0, 1, and 2. Different configurations use documented, model-specific project budgets.

- RRI / random: **SEAL**, test AUROC **0.8606 ± 0.0017**, AP 0.8824 ± 0.0016, MRR 0.5105 ± 0.0175.
- RRI / cold_node: **A*Net**, test AUROC **0.7890 ± 0.0241**, AP 0.7353 ± 0.0228, MRR 0.1432 ± 0.1174.
- PPI / random: **NCN**, test AUROC **0.9902 ± 0.0013**, AP 0.9905 ± 0.0014, MRR 0.8593 ± 0.0152.
- PPI / cold_node: **MLP+DiffPredictor**, test AUROC **0.8509 ± 0.0058**, AP 0.8348 ± 0.0060, MRR 0.2476 ± 0.0213.

SEAL improves random-edge RNA prediction over the core NCN result of 0.7726 ± 0.0076 AUROC. A*Net's cold-RNA result needs care: its per-seed MRR values are 0.1441, 0.0253, and 0.2601, despite stronger classification AUROC. Its inference also depends on native query-batch context. The original batch context reproduces saved predictions; evaluation under different query batching needs a dedicated stability study before broad biological claims.

For cold PPI, MLP+DiffPredictor wins validation selection. The plain ESM-feature MLP has slightly higher held-out test AUROC, 0.8565 ± 0.0089, versus 0.8509 ± 0.0058. We do not switch the selected winner using test results. Sequence MLP remains an inexpensive reference baseline.

GraphGPT's 2B architecture uses 20 supervised epochs, 2,000 pairs per epoch, batch size 1, and 1,000 native SMTP steps. It reaches 0.8079 ± 0.0290 AUROC on random PPI and 0.5022 ± 0.0050 on cold RNA. Full run times average 16.9–24.1 hours depending on protocol. It does not beat the leading specialized models under this project budget. Original large-scale OGB pretraining is not reproduced.

## Training and split design

Random-edge splits use 85% training, 5% validation, and 10% test positive pairs. Cold-node splits hold out 5% validation and 10% test node IDs. Training labels, training negatives, and auxiliary message-passing structure exclude validation/test cold nodes. Validation–test cross-cold edges are dropped and counted. Cold evaluation includes cold–warm and same-group cold–cold pairs. Reference sequence features remain available.

Each seed reuses immutable candidate files across methods. Classification matches one filtered nonedge per retained positive using endpoint subtype and tie-preserving training-degree bins (200 bins). Candidate shortages remove affected positive queries and remain recorded. Ranking uses up to 1,000 queries with 100 unique filtered matched negative tails each and 20 degree bins. Unknown nonedges are candidate negatives, not experimentally verified noninteractions.

Fixed validation AUROC selects checkpoints and validation labels choose F1 thresholds. Three-seed uncertainty uses sample SD, not standard error. The sweep is not an equal-compute hyperparameter search. Validation-as-input variants add validation positives only after checkpoint selection and appear with an asterisk in the numerical appendix; they are excluded from headline selection.

## Protein–protein data in detail

Human STRING v12 physical associations at combined score ≥700 yield 10,746 proteins and 86,519 undirected pairs. PPI has 344 components, a 9,830-node largest component (91.48%), median degree 6, mean degree 16.10, and maximum degree 434. Highest-degree proteins include RPS27A (434), UBA52 (347), H4C6 (287), UBC (279), and H3C13 (265). Physical association can represent shared complexes; it does not establish direct binary binding for every pair. The predictors do not use confidence weights.

ESM-2 t6/8M supplies genuine 320-dimensional protein features for all 10,746 proteins. Of these, 1,484 sequences are prefix-truncated to 1,022 residues. RNA-FM supplies 640-dimensional features for 9,835/15,427 RNAs (63.75%); 5,518 encoded RNA sequences are truncated at 1,022 bases. Missing RNA features remain explicit zero rows with type/coverage flags. The encoders occupy separate feature channels.

Random PPI has a strong local structural signal: around 92% of test positives have a common neighbor, compared with around 15% of matched negatives. That helps explain high random-edge reconstruction scores. Cold IDs do not test unseen homology families, complexes, evidence sources, or future discoveries.

## Can we make one big network?

Mapped NPInter RNA–protein associations add 163,835 bridges to the 127,248 RNA–RNA and 86,519 PPI pairs. Of 516,032 human RNA–protein source rows, 170,496 map to existing node identities and collapse to the unique bridge set. Ambiguous aliases are dropped. Restriction to the existing RNA and protein populations creates mapping selection bias.

The disconnected union has 1,002 components and 52.78% of nodes in its largest component. Bridges reduce it to 312 components and place 97.28% of nodes in the largest component. This supports graph integration.

The matched, paired three-seed comparison gives mixed prediction changes. Random RNA loses AUROC with GCN, GraphSAGE, and R-GCN. Cold RNA R-GCN improves by 0.0138 ± 0.0117. Random PPI HGT improves by only 0.0024 ± 0.0006. These observations do not establish universal gains or statistical significance.

Four shared encoders each use one checkpoint for all three relations. Shared GraphSAGE reaches RNA–RNA AUROC 0.6813 ± 0.0049, RNA–protein 0.7598 ± 0.0050, and PPI 0.9531 ± 0.0015. Auxiliary-edge visibility differs from the target-only experiment, so these values demonstrate feasibility rather than superiority.

## Coverage and verification

The two suites contain 1,752 completed full protocol runs: 456 core controlled comparisons, 12 shared-checkpoint runs, and 1,284 additional configuration/protocol runs. The shared runs produce three task records each, so the combined per-seed CSV contains 1,776 metric rows rather than 1,752.

The saved OGB snapshot has 117 named methods across 183 entries. All 114 applicable method names are covered: 100 by new audited results and 14 through prior audited project adaptations. Entry-specific aliases produce 107 expansion result configurations. Of 183 entries, 180 are covered and three are not applicable. The excluded names are StarGraph + TripleRE + Text (missing entity descriptions), GAV, and DRESS (missing physical 3D coordinates). These are project adaptations, not official OGB score reproductions.

Final expansion verification passed coverage, metric/artifact audit, 190 representative checkpoint replays, and repository tests. The earlier core audit passed 60 scorer/checkpoint replays, including shared models on all three relations. All 15 initially failed expansion replays passed after isolating author-code processes and reproducing the original inference batches, without modifying weights, saved predictions, or numeric tolerances. Replay checks declared representative seed-0 protocols rather than every pair from every checkpoint. This is an implementing-agent artifact audit, not independent external review.

## Limits and next steps

The historical template's 0.54/0.99 scores belong to an earlier protocol/feature bundle and are not directly comparable. This sweep did not include a new homology-family, temporal, leave-study-out, tissue-specific, or prospective validation. NPInter/STRING evidence and pretrained sequence overlap remain relevant limitations. Small paired gains need more seeds and stronger tuning controls.

Next priorities are A*Net query-batch and ranking stability, cold-family evaluation for PPI, evidence-aware holdouts, and testing a shared method that improves unseen-node retrieval under the same candidate and feature controls.

## Files and evidence trail

- The PowerPoint contains 26 main slides plus 15 appendix slides, following the source deck's Calibri typography, white background, thin rules, and footer layout.
- `all_aggregate_results.csv`: every core context/task and expansion configuration, with mean and sample SD for validation AUROC, test AUROC/AP/F1, uniform-negative AUROC, MRR, Hits@10, and elapsed time.
- `all_per_seed_results.csv`: all 1,776 task-level metric records, including the 1,284 expansion records and 492 core task records.
- Slide speaker notes cite source artifacts. The private source snapshot retains 4,662 downloaded artifacts plus a SHA-256 manifest.
- SSH root: `/home/tkadam/rna_remote/results/runs/meeting_linkpred_20261022` and `/home/tkadam/rna_remote/results/runs/leaderboard_variants_20261024`.
