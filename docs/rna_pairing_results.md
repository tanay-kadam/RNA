# Positive internal result: sequence pairing for cold ncRNA link prediction

The validation-selected genuine-pairing model improved held-out AP over both the tuned RNA baseline and shuffled-sequence control. All 60 development fits completed; the 12 selected checkpoints were replayed and all saved prediction metrics recomputed. This is a positive internal follow-up, with a bounded project contribution.

## Main result

- **RNA baseline:** AP 0.72835 +/- 0.00401; AUROC 0.71953 +/- 0.00247.
- **Genuine pairing (selected):** AP 0.75179 +/- 0.01363; AUROC 0.74414 +/- 0.00834.
- **Shuffled pairing control:** AP 0.70988 +/- 0.01472; AUROC 0.70110 +/- 0.01391.
- **Decoy-referenced pairing:** AP 0.75413 +/- 0.00215; AUROC 0.74139 +/- 0.00591.

- Versus rna baseline: **+2.34 AP percentage points**, positive on all three initializations; descriptive 95% interval **[0.58, 4.19] pp**.
- Versus shuffled pairing control: **+4.19 AP percentage points**, positive on all three initializations; descriptive 95% interval **[2.59, 5.91] pp**.

AP is average precision, not classification accuracy. These numbers use a balanced candidate set and do not estimate precision across all possible KG pairs. Error values above are sample SD across training initializations on one shared test split.

![Presentation-ready result figure](completed_experiments/rna_pairing/positive_result.png)

## What was added

An accession-linked mature-miRNA pairing branch augments genuine RNA-FM sequence features and an RNA-only GraphSAGE encoder. Official miRBase FASTA/GFF links precursors to mature arms; no arm is guessed from a legacy display name. The branch counts canonical seed matches across full resolved target sequences, including sites beyond the 1,022-base encoder prefix. Both directions and all mapped arms are considered. Every condition also receives identical full-sequence length/composition and mature-availability information.

The small project contribution is this RNA-specific integration and its controlled cold-node evaluation. Seed complementarity, GraphSAGE, gating and gradient boosting are established methods. The result supports useful genuine pairing information in this formulation; it does not establish global methodological novelty. A prefix-only pairing ablation was not run, so the separate causal benefit of scanning beyond the prefix is not isolated.

## Selection, split and controls

The sequence-covered RNA graph has 9,835 nodes. A fixed new partition uses the existing 9,276 CD-HIT representative clusters of encoder prefixes (90% identity, 80% coverage). Warm/validation/test node counts are 8,364/488/983. These are approximate sequence clusters, not guaranteed family- or homology-disjoint groups. The inherited exact-sequence wording in frozen protocol.json is corrected here without rewriting the historical file.

Training structure contains 41,098 RNA-RNA edges; the primary supervised cohort contains 1,243 observed training pairs, 623 validation pairs and 977 test pairs, each with one saved matched unlabeled nonedge. Positives retain source experimental_direct/literature_curated annotations; prediction-only edges are excluded from primary labels. All known graph positives, including prediction-only edges, are forbidden negatives. Every held-out RNA ID is absent from training structure and training candidates. The encoder uses no RNA-protein or protein-protein edges in this study.

Four conditions receive an equal search: four neural width/dropout settings times three seeds, plus a fixed HistGradientBoosting reference times three seeds, totaling 60 fits. For each condition, the strongest family/configuration is selected by mean validation AP. The linear/tree diagnostic and family extension were adaptive development choices documented before final test access. The validation-selected models were all neural: baseline and shuffled control use width128/dropout0.3; genuine and decoy-referenced pairing use width64/dropout0.3. Adam lr0.001, at most250 epochs, patience30, two GraphSAGE layers; seeds11/23/37. See the complete development CSV for all choices.

**Raw genuine pairing was selected before test access.** Decoy-referenced pairing has slightly higher mean test AP (0.75413 versus0.75179), but remains a disclosed secondary result. We do not switch the primary winner after observing test. This experiment does not establish an additional benefit from decoy normalization.

The genuine candidate beat both controls by the >0.01 validation gate. Its selected checkpoint hashes and decision-file hashes were saved before test features were constructed. A paired 1,000-replicate bootstrap resampled 403 query-head clusters with positive/negative blocks kept together. These descriptive intervals condition on this split and do not capture every shared-tail/source correlation.

## Where the gain appears

- **Mapped mature arm (655 observed pairs + their saved negatives):** baseline AP 0.756, genuine pairing 0.783, shuffled control 0.726.
- **No mapped mature arm (322 observed pairs + their saved negatives):** baseline AP 0.663, genuine pairing 0.663, shuffled control 0.666.
- **Literature-curated source annotation (667 observed pairs + their saved negatives):** baseline AP 0.757, genuine pairing 0.784, shuffled control 0.726.
- **Experimental-direct source annotation (310 observed pairs + their saved negatives):** baseline AP 0.655, genuine pairing 0.658, shuffled control 0.666.

These are fixed descriptive breakdowns, not additional model selection or independent confirmations. The gain concentrates in pairs with mapped mature arms and literature-curated annotations. The experimental-direct subset does not beat the shuffled control, and the unmapped-arm subset shows essentially no baseline gain. Present the positive overall cohort result with this biological scope; do not claim a general benefit for every RNA pair or direct-binding assay.

## Presentation wording

> We built an evidence-annotated ncRNA knowledge graph and added mature-miRNA sequence-pairing evidence to an RNA-FM/GraphSAGE predictor. On an internal sequence-cluster-held-out cohort, the validation-selected model improved average precision from 0.728 to 0.752, with gains on all three initialization seeds and against a shuffled-sequence control.

The graph demo remains a separate construction deliverable: 9,835 RNA nodes + 10,746 proteins and 299,277 source-supported pairs. Predicted scores are research candidates and are not automatically inserted as confirmed biological edges. The earlier protein-context/distillation and protein-residual studies remain negative and are retained as ablations/background; their results have not been rewritten.

## Evidence and limitations

- [Audited metrics and provenance](completed_experiments/rna_pairing/audited_results.json), [per-seed metrics](completed_experiments/rna_pairing/per_seed.csv), [all 60 development fits](completed_experiments/rna_pairing/development_trials.csv), and [fixed secondary breakdowns](completed_experiments/rna_pairing/secondary_groups.csv).
- [Frozen selection](completed_experiments/rna_pairing/family_selection.json), [evidence manifest](completed_experiments/rna_pairing/evidence_manifest.json), and [prediction/source evidence archive](completed_experiments/rna_pairing/verified_evidence.zip). Checkpoints and large inputs remain on seeklab under results/runs/rna_pairing_20261102_v1 and its trial directories.
- This reused corpus and new internal split are not independent external confirmation. Source annotations are not independently certified wet-lab evidence; exact per-edge publication provenance is unavailable. Some unmapped arms/isoforms, encoder exposure and unlabeled false negatives remain unresolved. There is no claim of universal binding prediction, SOTA or professor acceptance.
- Related primary sources: [TargetScan seed biology](https://elifesciences.org/articles/05005), [IntaRNA implementation](https://github.com/BackofenLab/IntaRNA), and [official miRBase downloads](https://www.mirbase.org/download/).

Preflight: **370 repository tests passed**; 60 development checkpoints/48 neural smokes checked; 12 selected checkpoints replayed and 12 score sets independently recomputed. The proposal remains outside scope.
