# Results for the five new directions

**Subsequent check:** the mutation-path gain did not survive stronger search controls on two fresh assays. See [the stronger-control results](path_controls_results_20261111.md). The original numbers below remain the record of the earlier, more limited comparison.

Completed November 11, 2026. Run identifier retains its November 10 start date: `rna_new_directions_20261110_v1`.

**Decision: none of the four implemented method candidates passed its predefined validation gate. The fifth candidate, adaptive structural probing, did not meet the data requirement and was not trained or replayed. These pilots do not establish a new IJCAI method.** The mutation-path prototype did find viable measured paths and achieved a small acquisition improvement, which is narrower than the proposed contribution.

The [proposal](five_new_directions_20261110.md), [frozen plan and documented pre-fit clarifications](new_directions_tests_plan_20261110.md), and [configuration](../configs/rna_new_directions_20261110.yaml) describe the intended comparisons. [Verified aggregate results](completed_experiments/new_directions_20261111/summary.json) and [verification receipts](completed_experiments/new_directions_20261111/verification.json) contain the numbers below.

| Candidate | What was actually tested | Outcome |
|---|---|---|
| Learned ribosome scanning | 80,086 measured variable-length UTRs; three seeds; unseen layouts and lengths | Both required validation shifts were not improved by 5% |
| Adaptive structural probing | Bounded audit of real single-mutant profiles with structural references | Five qualifying systems; six required; acquisition method untested |
| Activity-preserving mutation paths | Five measured ribozyme-family landscapes; 900 policy trajectories | 4.36% fewer validation queries than the best control; 20% required |
| Terminator context repair | 1,694 joined constructs; held-out combinations and sequence contexts | Boundary model worse than controls on both validation cohorts |
| Allosteric linker coupling | 7,228 paired switch constructs; four-state ensemble calculations | Coupling model worse than direct prediction on validation and test |

## Execution and verification

- **84 fitted models:** 39 translation fits, 18 terminator fits and 27 switch fits. This comprises 66 neural fits, 15 ridge fits and three boosted-tree fits. Neural comparisons used seeds 11, 23 and 37 and two weight-decay settings. Early stopping and hyperparameter selection used validation outcomes.
- **900 path-policy trajectories:** five policies, five assays, 12 endpoint pairs per assay, three random seeds. Endpoint pairs overlap and are not independent biological replicates.
- **492 repository tests passed**, zero failures/errors/skips, in the final full run. Eighteen tests cover the new routines. [Final test log](completed_experiments/new_directions_20261111/pytest_final.log).
- Metrics were recomputed from **30 saved prediction files**. Additional per-seed prediction arrays were checked against their reported averages.
- All 900 path trajectories were checked for unique purchases and correct observed activities. Every successful path contained only purchased nodes, every edge was a single substitution, and every intermediate met the declared activity floor.
- Four checkpoints were replayed on 64 rows each: scanning, frame pooling, terminator boundary and switch coupling. Maximum absolute discrepancies were respectively `1.09e-6`, `8.55e-7`, `1.19e-7`, and `7.63e-6`.
- Executable sources were matched to current files or preserved snapshots. Earlier configuration and design text were reconstructed and checked against their original hashes; no metadata source hashes remained unmatched. This is same-author artifact verification, not independent scientific replication.
- The historical RNA-FM receipt was verified. New assay sequences use explicitly described composition, sequence and thermodynamic features; no new RNA-FM coverage is claimed for them.

Seeklab retained raw assays, graphs, prediction arrays and checkpoints under `/home/tkadam/rna_remote/results/runs/rna_new_directions_20261110_v1/`. The local [evidence manifest](completed_experiments/new_directions_20261111/evidence_manifest.json) covers 118 downloaded evidence files. The final transport archive SHA256 was `02df4f38e89454b0c1c56b7ba836666ff2fd894ebe21444de03f1fe80903c9e2`; its hash and every listed file hash were checked after download. Task-status files were reconciled with completed summaries, and superseded failures remain explicitly labeled.

## 1. Ribosome scanning: no supported validation advantage

The [Sample author dataset](https://github.com/pjsample/human_5utr_modeling) supplied the variable-length, unmodified-RNA random library. Require at least 20 reads, aggregate exact duplicate sequences, and keep only finite measured mean ribosome load. The final cohort contains 80,086 sequences.

There are 37,104 training rows, 467 unseen-layout validation rows, 3,533 unseen-layout test rows, 16,394 validation rows of length 61–75, and 22,588 test rows of length 76–100. Training lengths are at most 60. Layout groups are disjoint for the compositional comparison. Exact sequence duplicates are excluded across phases; exhaustive homology filtering was not performed. The no-uAUG baseline layout stays in training, as documented before fitting.

The scanning prototype learns initiation and reinitiation probabilities and propagates probability mass through a forward uAUG/stop graph. Controls include k-mer/frame-feature ridge, a feature MLP, a small CNN, a small **FramePool-style implementation**, and the same scanning model without reinitiation. These are restricted local implementations, not a reproduction of every published translation baseline.

Mean MAE across the three initialization seeds:

| Model | Validation: new layouts | Validation: longer RNAs | Test: new layouts | Test: longer RNAs |
|---|---:|---:|---:|---:|
| Feature ridge | 0.73880 | 0.69067 | 0.36356 | 0.83962 |
| Feature MLP | 0.59565 | 0.62195 | 0.53038 | 0.76684 |
| CNN | 0.47823 | 0.71918 | 1.72985 | 0.86073 |
| FramePool-style | **0.45826** | 0.53889 | 0.67147 | 0.69490 |
| No reinitiation | 0.53394 | 0.54794 | 0.58174 | **0.68006** |
| Learned scanning | 0.47133 | **0.53678** | 0.50840 | 0.68668 |

Scanning improves mean length-validation MAE by only about 0.39% over frame pooling and worsens layout-validation MAE by about 2.85%. No seed passes both 5% gates. Its layout-test improvement over the frame-pooling implementation cannot rescue failed validation; ridge performs better on that particular test cohort anyway. These different layout cohorts also expose instability in which control generalizes best.

## 2. Adaptive probing: data requirement unmet

The downloader inspected 679 bounded source/metadata files in the initial fetch. The RMDB asset policy limits individual profiles to 4 MB and covers the RNA-structures, riboswitches and general releases; it is not an exhaustive search of all possible external experiments.

The audit found 72 candidate assays with enough explicitly annotated single-mutant profiles. Five systems met the conservative combination of a WT profile, at least 20 usable actual single-mutant profiles, a valid structural annotation, explicit PDB provenance, and no indication of pooled mutate-and-map sequencing:

- Adenine riboswitch, add
- Cyclic-di-GMP riboswitch, V. cholerae
- Glycine riboswitch, F. nucleatum
- P4–P6 domain, Tetrahymena ribozyme
- Yeast phenylalanine tRNA

Six systems were required. Two malformed archive entries were logged and skipped. No acquisition model or structure-recovery replay was run. This is a bounded data block, not evidence that adaptive probing is ineffective, and not proof that a suitable sixth system does not exist. See the [audit summary](completed_experiments/new_directions_20261111/probing_audit/summary.json).

This checks header-level PDB provenance and structural syntax; the references were not independently re-aligned to PDB structures. That additional verification would be required before structure-recovery replay.

## 3. Mutation paths: operational success, insufficient contribution gain

The original Dryad activity download required authentication or returned HTTP 403. The explicitly documented alternative is five [RNAGym author-hosted](https://huggingface.co/datasets/Marks-lab/RNAgym) Janzen 2022 ribozyme-family assays, not Pressman 2019 measurements.

Each assay has 1,953 measured sequences in one connected single-substitution graph. Choose 12 endpoint pairs per assay using sequence alone, with endpoint Hamming distance at least four. Purchase the two endpoint activities first. The viability floor is half the weaker endpoint's activity. All other activity labels remain hidden until a query buys them. An unrestricted fully measured graph is used only as a retrospective oracle.

All five policies share the same sequence-derived correlated linear posterior: random, global uncertainty, optimistic-path uncertainty, correlated Thompson paths and the proposed bidirectional frontier prototype. The first two assay families are validation; the other three are test. There are 72 cases per policy on validation and 108 on test, counting three seeds. Failed searches cost 81 in the restricted mean; the maximum measurement budget is 80.

| Policy | Validation success | Validation query cost | Test success | Test query cost |
|---|---:|---:|---:|---:|
| Optimistic-path control | 100% | 14.3333 | 97.22% | 13.3889 |
| Frontier prototype | 100% | 13.7083 | 100% | 12.1389 |

The frontier saves **4.36%** on validation and **9.34%** on test. The required validation saving was 20% at matched success. Random/global uncertainty fail to connect endpoints within budget, but beating those weaker policies does not establish the proposed advance over path-aware methods.

The procedure genuinely finds certified paths through measured active intermediates. The new frontier heuristic's advantage is modest, its endpoint pairs are dependent, the families are related, and the algorithm is close to established path exploration. This does not establish the originally proposed novel acquisition method. [Full summary](completed_experiments/new_directions_20261111/paths/summary.json).

## 4. Terminators: simpler prediction controls win

The [publisher's valve study](https://www.nature.com/articles/s41467-022-28074-5) supplies 5,223 replicate measurements. Correct one-based GFF coordinates, normalize the C/I-to-S/M naming aliases, and aggregate construct replicates. All 119 module IDs then have consistent sequences, with zero ambiguous module IDs. The model cohort has 1,694 unique constructs across seven nonempty contexts; 301 core/modifier pairs recur across contexts. Empty upstream constructs are excluded from sequence-feature fitting.

Counts: 589 training, 80 combination-validation, 70 combination-test, 464 context-validation and 491 context-test. Full context groups are held out. Controls receive the same sequence and folding/duplex features as the boundary model. The prototype adds a learned bilinear upstream/core interaction.

Neural rows below average predictions from the three independently selected seeds before calculating MAE; they are not averages of the individual seed errors. The switch comparison uses the same prediction-averaging convention.

| Model | Validation combinations | Validation contexts | Test combinations | Test contexts |
|---|---:|---:|---:|---:|
| Ridge | 0.08571 | 0.06506 | **0.07196** | 0.08007 |
| Boosted trees | 0.08290 | **0.05566** | 0.07382 | **0.06473** |
| Direct MLP, seed average | **0.08210** | 0.05748 | 0.07419 | 0.08927 |
| Boundary interaction, seed average | 0.13667 | 0.07209 | 0.10437 | 0.09806 |

Both prediction gates fail. Measured-repair selection shows a mixed validation tradeoff: boundary target error is 0.31548 versus boosting's 0.29396 on combinations, and 0.27452 versus 0.29516 on contexts. That does not rescue the failed prediction gates. No shuffled-boundary ablation or new wet-lab design was pursued after these failures. [Repair selection evidence](completed_experiments/new_directions_20261111/terminator/repair_selection.json).

## 5. Allosteric coupling: direct regression wins

The [EternaBench author data](https://github.com/eternagame/EternaBench) provides 7,228 paired ligand-present/absent constructs. ViennaRNA 2.7.2 computed four constrained ensemble states for all 7,228 with no failed rows, using the source flanks, reference hairpin, temperature and ligand bonuses.

Train on the three RiboLogic datasets (2,508 constructs), validate on experimental rounds 1–4 (1,325), and test on the later designated rounds (3,395). Round groups are disjoint and exact sequence overlap is excluded. Scaffold-family exclusion and a full pretraining-exposure audit remain follow-up limitations.

Mean log switching-ratio MAE, weighting source datasets equally:

| Model | Validation | Test |
|---|---:|---:|
| Ridge | 0.51422 | 0.68832 |
| Direct joint predictor | **0.49927** | **0.67414** |
| Generic residual predictor | 0.55306 | 0.73929 |
| Shared-energy correction without coupling | 1.24187 | 1.47576 |
| Learned coupling correction | 0.96984 | 1.07577 |
| Newly computed Vienna baseline | 1.24187 | 1.47576 |
| Archived author Vienna baseline | 1.24193 | 1.47576 |
| Archived author EternaFold baseline | 1.07934 | 1.17832 |

The coupling model improves the uncorrected physics baseline but is about 94% worse than the direct predictor on validation ratio error. Its two constituent endpoint errors also fail the no-worse requirement. Thus neither comparison supports the proposed shared-energy contribution. This tests a small correction operator; it does not rule out richer RNA allostery models.

## Failures preserved and practical decision

SSH DNS temporarily failed and later recovered. One translation seed hit an OOM because another process occupied GPU 0; the same configured seed was rerun on GPU 3. Failed publisher-CDN downloads were replaced with official publisher-hosted supplements. The misleading JSON archive suffix, empty-module sentinels and GFF coordinate error were corrected before final fits; all failed attempts and their source versions remain recorded. Those infrastructure/loader errors are not counted as scientific failures.

No candidate from this round warrants an IJCAI novelty claim. For the one-week project, the existing mature-miRNA pairing result and stricter graph evaluation remain the supported deliverable. The mutation-path demonstration is an optional measured-data extension with an explicit modest result, rather than an established new algorithm.

No files were committed or pushed. Raw data and large artifacts were not added to Git.
