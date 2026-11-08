# Frozen RNA encoder comparison — November 3, 2026

Hypothesis: replacing frozen RNA-FM features with RiNALMo or RNAErnie features
improves RNA–RNA cold-node link prediction, measured by paired held-out average
precision (AP), under the same downstream training and candidate protocol.

The hypothesis fails for an alternative if its mean paired AP change is zero or
negative. A positive point estimate alone is inconclusive when its descriptive
query-cluster bootstrap interval includes zero or partition results disagree.

## Fixed comparison

- Encoders: RNA-FM, RiNALMo giga-v1, and the already downloaded RNAErnie checkpoint.
- Cohort: the same 9,835 sequence-covered RNAs, explicitly aligned by original
  node IDs; require finite, complete, checksummed embeddings for every encoder.
- Primary treatment: first 1,022 nucleotides. Secondary treatment: existing
  overlap-corrected full-sequence windows (length 1,022, stride 768). Compare
  encoders within each treatment; compare treatments within each encoder.
- Use the exact saved protocols, matched unlabeled candidates, message edges,
  unary composition, RNA types, pairing channels, and mature-RNA flags from
  `rna_cold_training_20261102_v1`. No disease labels or protein edges are added.
- Use its validation-selected expanded-label, masked-neighborhood recipe,
  genuine pairing channel, two-layer mean GraphSAGE, hidden width 64, dropout
  0.3, Adam learning rate 0.001, at most 250 epochs, minimum 30, patience 30.
  Architecture and tuning budget are fixed across encoders. Input projection
  parameter counts necessarily vary with encoder dimension; record them.
- Initialization seeds: 11, 23, 37. Saved partitions: 20261117, 20261119,
  20261120. This produces 54 full fits and 54 individual smoke tests.
- Fit normalization using warm training nodes only. Preserve all other input
  columns exactly. Checkpoint selection uses validation AP only; freeze all
  completed checkpoints in a selection manifest before any new test scoring.
- Recompute validation predictions, replay each selected checkpoint on GPU and
  CPU with different scoring batch sizes, and calculate test AP and AUROC from
  saved predictions. Compare the RNA-FM prefix baseline with historical scores.
- Report each seed, mean and sample SD within each partition, paired changes
  against RNA-FM, and 95% descriptive query-head-cluster bootstrap intervals
  (1,000 replicates). Do not treat seeds/partitions as independent datasets.

## Integrity and limitations

Exact train/validation/test pairs are reused rather than resampled. Existing
protocol auditing must pass; supervised evidence pairs are excluded from message
topology and validation/test query nodes are excluded from training topology.
Original sequence clusters are representative prefix clusters, not proof of
family or full-sequence homology separation. Full-window features may expose
homology beyond those prefixes; disclose this limitation.

The original test results have already been inspected. All three partitions
reuse the same corpus and overlapping sources. This is an exploratory internal
comparison, not an external confirmation or biological validation. Missing
database links are unlabeled candidates, not confirmed biological negatives.
Frozen encoders have different pretraining corpora, sizes, and possible corpus
overlap; this study compares representations, not equal pretraining compute.

Keep all null/negative outcomes. Inspect row alignment, checksums, normalization,
checkpoint replay, seed variation, and partition sensitivity before accepting
an improvement. Do not retune after inspecting test results.

Save versioned YAML, this plan, source/input/embedding hashes, resolved job
settings, GPU identity, commands, smoke/full logs, histories, checkpoints,
predictions, frozen selection, metrics, and replay receipts beneath
`results/runs/rna_encoder_comparison_20261103_v1/`. Preserve historical runs and
failed extraction attempts. Observe the existing 20 GB shared-disk reserve.

RiNALMo compatibility repair: its official attention implementation expects four
`unpad_input` outputs, while the installed FlashAttention release adds a fifth
used-sequence-length output. A process-local adapter retains the first four
outputs, preserving the official attention kernels and pretrained weights.
Source references: https://github.com/lbcb-sci/RiNALMo/blob/main/rinalmo/model/attention.py
and https://github.com/Dao-AILab/flash-attention/blob/v2.7.4.post1/flash_attn/bert_padding.py.
The adapter hash is recorded in every new RiNALMo extraction receipt.
