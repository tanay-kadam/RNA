# First link-prediction candidate pilot — November 3, 2026

**Correction after the raw-source novelty audit:** the leading
miR-106a–CTD-2651B20.6 pair is already in NPInter as `ncRI-40001062`, PMID
25531890. Its unversioned `NONHSAG016771` accession was missed by the initial
literal-ID screen against `NONHSAG016771.2`. The CASC21 candidate is quarantined
for unresolved sequence identity. The source audit flagged 94 of 3,595 pairs
for prior raw evidence and two more for the CASC21 identity issue.
[The corrected novelty audit](rna_novelty_audit_results.md) supersedes the initial
absence-based interpretation below; the pilot export remains historical evidence.

The previous studies evaluated recovery of known held-out associations and
compared predictors. They did not complete a literature-checked discovery
shortlist. This pilot begins that missing step using saved, verified predictions.

Scanned 3,782 sampled unlabeled candidate records from three partitions. One
same-display-name pair was excluded; 3,781 records remained, representing
**3,595 unique RNA pairs**. A **20-pair reading shortlist** limits any one RNA to
three entries. Every exported pair is absent by exact accession from both the
covered RNA graph and the broader local NPInter RNA–RNA assertion set. A
secondary exact-name alias check found no matching broader-source pair among
the shortlisted entries. Complete alias, transcript and mature-arm resolution
remains unfinished.

All prediction vectors and checkpoints were checksummed; every contributing
checkpoint had passed CPU/GPU replay. The exporter passed its tests, and the
full repository suite passed **412 tests**.

## Initial findings

- **miR-106a–CTD-2651B20.6**, `MI0000113`–`NONHSAG016771.2`, is the first ranked
  entry in this limited pool. Its mean genuine-pairing logit is **4.195**, with
  seed sample SD **0.137**; the baseline mean is **0.043** and shuffled-control
  mean is **−0.439**. Exact-name searches did not locate direct pair-specific
  evidence. **Superseded: raw NPInter evidence subsequently established that this
  association was already catalogued. Do not present it as a novel hypothesis.**
- **CASC21–miR-106a**, `NONHSAG051250`–`MI0000113`, is another shortlisted
  hypothesis without direct evidence located in the initial exact-name search.
  Its genuine-pairing mean logit is **3.553**; baseline and shuffled models score
  it higher (**3.902**, **3.920**). It is not evidence of a pairing-specific gain.
  **Subsequent sequence-reference review quarantined this node's CASC21 identity.**
- **OIP5-AS1–miR-126**, `NONHSAG016639`–`MI0000471`, illustrates a missing local
  association that is **already reported at the gene/miRNA level**. A primary
  study reports the OIP5-AS1/miR-126/PLK2 axis in human SH-SY5Y cells. This is a
  recovery candidate, not a biological novelty claim. Exact accession and arm
  correspondence still requires checking. [Song and Xie, PMID 33161106](https://pubmed.ncbi.nlm.nih.gov/33161106/).
- **CRNDE–miR-485** has already appeared as a computational candidate at the
  gene level in Table 4 of Hu et al. (2019). That is prior prediction, not proof
  of a biological interaction. It should not be presented as a new hypothesis
  without resolving the accession/arm details. [Primary paper PDF, Table 4](https://pdfs.semanticscholar.org/516f/033641976da0b9e4a46ffe1c1cdc788ae24a.pdf).
- **MALAT1–miR-6867** remains unresolved. Both names appear in a published
  computational network figure, but that alone does not establish that its
  exact pair was reported. The figure edges and mature-arm correspondence need
  inspection before any novelty label. [Primary network paper, Figure 7](https://pubs.aip.org/aip/apb/article-pdf/doi/10.1063/5.0252297/20689769/036117_1_5.0252297.pdf).

These comparisons describe outputs of separately trained conditions. They are
not causal explanations for individual pairs. **Scores are logits, not
calibrated probabilities or binding measurements.** Seed-motif matches can
arise by chance; precursor-level labels do not identify a unique mature arm.

## Scope and remaining discovery work

This is a pilot from an **evaluation-sampled candidate pool**, not an exhaustive
screen of all possible RNA pairs or a prospective validation. Ranking uses
within-partition percentiles, retains one representative per unordered pair,
and preserves the raw per-partition records on SSH. Selection of candidate
hypotheses after seeing scores does not create a new held-out performance test.

The shortlist still needs broader alias-aware database and literature review,
biological context and sequence-site inspection. A broader inference screen
should define its candidate universe explicitly. No new biological interaction
has been confirmed. No predicted edge has been inserted into the observed KG.

## Artifacts

- [20-pair shortlist](completed_experiments/rna_candidate_pilot/shortlist.csv)
- [Shortlist with score variation and graph context](completed_experiments/rna_candidate_pilot/shortlist.json)
- [Initial literature-check record](completed_experiments/rna_candidate_pilot/literature_review.json)
- [Exact-name alias check](completed_experiments/rna_candidate_pilot/exact_name_alias_check.json)
- [Export counts and scope](completed_experiments/rna_candidate_pilot/summary.json)
- [Fixed pilot plan](rna_candidate_pilot_plan.md)

Full ranked data and source/checkpoint manifests remain under
`/home/tkadam/rna_remote/results/runs/rna_candidate_pilot_20261103_v1/` on seeklab
and the Git-ignored local `results/runs/rna_candidate_pilot_20261103_v1/`.
