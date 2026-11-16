# November 11 follow-up pilot results

Started November 11; final verification and evidence collection completed November 12, 2026 (client date).

Three method prototypes were fitted; all missed their frozen validation gates. Two additional directions remain blocked at the bounded data-reconstruction stage. No new IJCAI contribution is supported by this round.

The experiment follows [the five proposals](five_new_directions_20261111.md) and [the pre-fit plan](followup_pilots_plan_20261111.md). Runs reside on Seeklab at `/home/tkadam/rna_remote/results/runs/rna_followup_pilots_20261111_v1/`. The initial implementation is intentionally small: a negative result rejects this prototype and protocol, not every future method for the scientific question.

## Results

Numbers below average metrics across three fitting seeds (11, 23, 37); each metric first weights parent contexts/design groups/events equally. The control is selected by validation performance, never by its test result. Lower errors are better. The frozen required improvement is 10%.

| Pilot | Candidate validation error | Validation-selected control | Relative validation change | Decision |
|---|---:|---:|---:|---|
| Splicing: retained intron | 0.244241 | Ridge: 0.230080 | 6.2% worse | Gate failed |
| Splicing: tandem donor | 0.190272 | Ridge: 0.179368 | 6.1% worse | Gate failed |
| RNA decay: 8-minute error | 0.713340 | Two-component mixture: 0.751437 | 5.1% better | Below 10% gate |
| Frameshift: variant/reference contrast | 0.654366 | Direct neural control: 0.599990 | 9.1% worse | Gate failed |

The decay result is the closest to a positive signal, but its average improvement at the reserved 16-minute endpoint is only 1.6% (1.231021 versus 1.251280). Individual initialization seeds do not show consistent test improvement. Early-time accuracy is also not uniformly preserved. This does not justify scaling the current model.

The retained-intron transport model's test distribution error is 0.261702 versus 0.249985 for the validation-selected ridge control. Tandem-donor test error is 0.146540 versus 0.151676; that small test improvement does not reverse the validation failure. The direct distribution predictor is also competitive. Frameshift test contrast error is 0.680130 versus 0.688683 for the validation-selected direct neural control, but the validation gate failed and a feature-based tree control reaches lower test error. Test results do not select a replacement winner.

## What was actually tested

**Splicing.** Source [Mikl et al. 2019](https://www.nature.com/articles/s41467-019-12642-3), with [published count tables and processing code](https://github.com/martinmikl/splicing_mpra). The cohorts contain 4,784 observed unique parent/sequence records across 32 retained-intron contexts and 4,931 across 72 tandem-donor contexts. These counts follow missing-annotation, reference-availability, coverage and duplicate filters; they differ from the paper's full library totals. Both exceed the required 30 contexts.

Mapped counts are aggregated over the author's retained technical primers (1/2 for introns, 1/2/3 for tandem donors), corrected by observed sorted-cell fractions and whole-assay sequencing fractions per bin. Distributions remain unsmoothed; the manuscript's peak/filtering pipeline is not silently reproduced. These are measured reporter distributions, not directly observed single-cell splice-isoform fractions. Technical primer groups are not independent biological replicates.

Parent groups are disjoint across train/validation/test. The fitting sets contain 2,708 and 2,580 records; validation contains 810 and 669; parent-held-out test contains 1,070 and 1,054. Separate composition test cohorts contain 171 and 628 records. The composition holdout is an entire compound-edit subset on training parents. Exact duplicate sequences are excluded across splits. Exhaustive homologous-family clustering was not performed.

The candidate predicts a reference distribution from sequence and applies a restricted shift/scale bin transport operator conditioned on reference, variant, and difference features. It never receives a measured reference histogram at inference. Controls use direct multinomial prediction, a location/scale distribution, and centered-log-probability ridge regression. The neural count likelihood explicitly reverses bin sampling correction to match observed read probabilities. The candidate missed elementary controls, so MAVE-NN, CellOT, and Conditional Monge Gap were not implemented as further expensive comparisons. This model lacks the complete composition-consistency estimator envisioned in the broader proposal; the result is a negative initial transport prototype.

**Decay.** Source [Cetnar et al. 2024](https://www.nature.com/articles/s41467-024-54059-7) and [author tables/code](https://github.com/hsalis/SalisLabCode/tree/master/mRNA_Stability_Calculator). Combining the original released training/test tables yields 45,283 characterized records. Sequence aggregation and coverage/group-size requirements yield 45,172 sequences in 21 design groups. The source's original random train/test assignment is discarded. New cohorts contain 24,275 training, 5,430 validation, and 15,467 test sequences, with complete design groups held out.

Only sequence-derived composition/position features enter the models. Published fitted decay constants, predicted late abundance, and half-lives are excluded. Targets use the paper's spike-in normalization and declared pseudocount, so changes in sequencing-library composition are not mistaken for absolute RNA survival. The 0/2/4-minute values supply fitting losses. Validation groups at 8 minutes select checkpoints and regularization. The reserved 16-minute outcomes are reported after selection.

The candidate is a two-transient-state process with an absorbing degraded state. Its off-diagonal transition rate and clearance rates are nonnegative. Controls are a single exponential, a two-component exponential mixture, and an unconstrained quadratic log-abundance curve. This is a compact phase-type model, not a new dynamics algorithm or a Neural Laplace reproduction. The phase model did not reach the gate against the mixture control, so the author feature model and Neural Laplace were not subsequently fitted.

The source lacks biological replicate trajectories for establishing that nonlinear departures are reproducible above biological noise. Count noise alone cannot certify that prerequisite. The fitted dynamics are predictive curves; no recovered biochemical transition rates or mechanism identification is claimed. This limitation independently prevents promoting the small positive validation difference.

**Frameshift.** Source [Mikl et al. 2020](https://www.nature.com/articles/s41467-020-16961-8) and [author data](https://github.com/martinmikl/PRF_mpra). Coverage, peak, splicing-contamination and reference filters yield 3,354 unique measured variant/reference pairs from 14 parent events. Training/validation/test contain 1,918/842/594 records, respectively, with 8/3/3 parent events. Outcomes are `log1p` of the measured minus-one-frame GFP reporter, not a newly measured absolute frameshift probability.

The candidate is a restricted module model with a bilinear local interaction; controls are a direct neural regressor, an additive module model and histogram gradient boosting. Absolute and reference-relative outcomes enter the neural fitting loss. All controls have the same sequence access. This is an initial interaction prototype, not the complete mechanistic register/force model from the proposal, a reproduction of the source's XGBoost/tRNA features, or FScanpy. It fails the initial gate before those stronger comparisons. Family-level phylogenetic exclusions and a separate crossed-module test remain necessary for any future positive claim.

## The two data-stage directions

**Desired-only ADAR editing:** no joint-outcome model was fitted. The public MIRROR metadata and source workbooks were inventoried, including per-site example counts and guide-resolved example references. Raw sequencing exists for multiple target genes, but this round did not reconstruct six-target, guide-assigned, within-molecule outcomes across the declared experimental series. The example references cover GAPDH; the CLUSTER deep-amplicon experiment concerns Mecp2. Per-site editing rates cannot be multiplied to invent desired-only labels. This is a bounded data-readiness block, not proof that reconstruction from raw reads is impossible and not a negative editing-model result.

The CLUSTER article's accessible HTML links to **PRJNA1100948**. A text-indexed PDF search had omitted one zero, producing an empty preliminary PRJNA100948 inventory; the corrected accession was queried and preserved. Empty results from the malformed accession are not used as evidence of missing data.

**Nearby nanopore modifications:** no decoder was fitted. The audit covers RMaP, ModiDeC and the 2026 clustered-chemistry study. ModiDeC's double-modified constructs intentionally separate modified oligos. The [clustered-chemistry study](https://pmc.ncbi.nlm.nih.gov/articles/PMC13136890/) has three chemical variants sharing one base sequence; it does not establish ten independent contexts with matched unmodified/left-only/right-only/double states. The frozen crossed-data requirement was not met in the examined sources. Combining reads from different singly modified molecules would not simulate a doubly modified molecule. Some publisher/PMC downloads returned access-challenge pages; paper claims were cross-checked through the accessible primary article, rather than treating a successful HTTP response as usable full text.

## Verification and interpretation

The run completed **78 neural fits** (two regularization choices per mode and three seeds) and **9 classical fits**. All **39 selected neural checkpoints replayed successfully**, with maximum prediction difference `6.67572021484375e-06`. All **48 saved prediction files** had metrics recomputed. Training source hashes matched, parent groups and exact sequence exclusions were checked, and measured-label joins/normalization were reconstructed. All **58 successful download receipts** matched the preserved files. Verification is by the implementing author, not independent replication.

The complete repository suite passed **525 tests**, with no failures, errors or skips. The first verification attempt compared a float64 scaler mean to a float32 re-summation and rejected a rounding difference; using the scaler's actual float64 accumulation reproduced the means. This correction changed no fit or prediction.

The [verified aggregate](completed_experiments/followup_pilots_20261111/summary.json), [verification receipt](completed_experiments/followup_pilots_20261111/verification.json), [full test log](completed_experiments/followup_pilots_20261111/pytest_full.log), and [evidence manifest](completed_experiments/followup_pilots_20261111/evidence_manifest.json) are available locally. The evidence archive contains 128 files including its manifest. Its SHA256 is `7151c7a61a2d440b4aad4e0b9f2558be9ae4de13bb2ccac2f9ffb003d4fdd3d0`; the transport hash and all 127 manifested file hashes were verified after download. Full inputs, predictions and model weights remain on Seeklab, with hashes recorded in the remote artifact manifest.

These are retrospective computational pilots and bounded data audits. No new wet-lab experiments were performed, and no unseen biological design is claimed to work. Stronger published controls were not required to reject prototypes already missing their declared initial gates. The three prototype failures and two unresolved data reconstructions must not be summarized as five scientifically disproven ideas.

The current decision is to stop scaling these versions. The existing mature-miRNA pairing result remains the supported project deliverable; this round adds no verified IJCAI-level method.
