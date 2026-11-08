# RNA encoder comparison — completed November 3, 2026

All runs completed on `seeklab`, independently of the local PC:

- RNA-FM, RiNALMo giga-v1 and RNAErnie.
- The same 9,835 RNAs, three saved partitions and three initialization seeds.
- Two treatments: 1,022-nucleotide prefix and full-sequence window pooling.
- 54 full fits, 54 smoke tests and 54 CPU/GPU checkpoint replays.
- Independent AP recalculation and artifact audit passed; all 410 repository tests passed.

**Neither alternative consistently improved on RNA-FM under the fixed downstream
recipe. Keep RNA-FM as the project's main encoder.** This is an internal,
exploratory comparison, not a claim that RNA-FM is universally the best encoder.

For the primary prefix comparison, mean held-out average precision across three
initialization seeds was:

- Partition 20261117: RNA-FM **0.77733**, RiNALMo **0.76539**, RNAErnie **0.74934**.
- Partition 20261119: RNA-FM **0.80643**, RiNALMo **0.81007**, RNAErnie **0.78542**.
- Partition 20261120: RNA-FM **0.64026**, RiNALMo **0.64089**, RNAErnie **0.63753**.

RiNALMo's small positive estimates on the latter two partitions have descriptive
bootstrap intervals crossing zero. Full-sequence windows did not produce a
consistent advantage either.

The RNA-FM control was retrained from the new extracted inputs. Its results are
not identical to the historical baseline: the largest individual-seed AP change
was 0.01459, despite small normalized-feature differences. These changes are
recorded in the evidence and are not claimed as a new improvement. Encoder
comparisons above use the new matched RNA-FM control throughout.

![Held-out AP by encoder, partition and pooling treatment](completed_experiments/rna_encoder_comparison/encoder_comparison.png)

[Full report with variation and paired intervals](completed_experiments/rna_encoder_comparison/report.md),
[verified results](completed_experiments/rna_encoder_comparison/verified_results.json),
[audit receipt](completed_experiments/rna_encoder_comparison/audit.json),
and [per-seed results](completed_experiments/rna_encoder_comparison/per_seed.csv).

Remote run: `/home/tkadam/rna_remote/results/runs/rna_encoder_comparison_20261103_v1/`.
Checkpoints, prepared features, logs, predictions, configuration and manifests
remain there. A local evidence archive is saved under
`docs/completed_experiments/rna_encoder_comparison/verified_evidence.zip` and is Git-ignored.
Its SHA-256 is `e222a48dd92951911d5e66c55ce8fd665e1e115f94698094287495a269973891`.
