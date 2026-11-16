# Frozen comparisons for five deadline-sized projects

Frozen before new outcomes are inspected, November 13, 2026. Config: `configs/rna_deadline_tests_20261113.yaml`. Proposals: `docs/deadline_project_shortlist_20261113.md`. Every task writes its own summary and evidence beneath the configured run. No new literature-priority claim follows from passing an empirical screen.

## Shared protocol

Use saved genuine RNA sequences and the already reconstructed reporter/decay arrays. Record source/config/input hashes. Check the saved real RNA-FM coverage receipt before any fitting, although these new assay policies themselves use sequence composition and measured allowed observations, not RNA-FM embeddings. Reuse existing group-disjoint partitions with exact-sequence exclusions; report their prior research exposure. These are exploratory internal tests, not new independent biological validation.

Synthetic mutations and arm mixtures are computational interventions, not measured biological outcomes. Correct output, useful project functionality, advantage over controls and scientific novelty are separate conclusions. Stop neither at unit tests nor at synthetic fixtures: evaluate all five on available real-sequence or measured-assay inputs. Preserve failures and limitations.

## 1. Minimum-cost motif editing

Canonical motif dictionary: deduplicated 6mer, 7mer-m8, 7mer-A1 and 8mer sequences from saved mature arms. Select deterministic real RNA fragments centered on existing 6mer matches. Remove every occurrence of the chosen 6mer within that fragment; allow substitutions only in its existing match footprints, with a deterministic protected-position subset. Never introduce a dictionary motif at a previously absent `(start, motif)` location. Changes outside declared positions are invalid.

Solve a position/state shortest path using a complete motif automaton, minimizing Hamming edits. Compare two greedy search rules with full constraint checks, a restricted adjacent-edit strategy in the style of ImiRP, and exact cost-ordered search on a bounded small subset. The adjacent strategy is an implementation of the restriction, not an author-code reproduction. Verify outputs with an independent dictionary-window scanner; check optimal costs against enumeration on the small subset, including infeasible cases. Include dictionary/index construction and per-query runtime. Advantage screen: at least 10% lower mean edit cost than the strongest successful greedy rule on common feasible cases, with no correctness failure. Report feasibility separately so different success sets cannot inflate the gain. A tie is a functional algorithm with no demonstrated edit advantage.

Fragments are explicitly limited subsequences: no claim of avoiding new sites elsewhere in a transcript, genomic edit validity, folding preservation or biological loss of binding. General constrained pattern editing and ImiRP are close prior work.

## 2. Shared-arm mixture ranking

Saved arms are an unordered alternative pair, not guaranteed annotated 5p/3p labels. Select up to 128 two-distinct-arm precursor records and 128 unambiguously sequenced, no-mapped-arm target RNAs of minimum declared length by deterministic hash. Score a common fixed target pool from canonical strongest-per-anchor seed counts in a declared prefix; use fixed weights, no label fitting.

For each query, define the explicitly assumed affine score mixture over the same arm proportion for all targets. Enumerate all line crossings and open-interval representatives, including boundaries; rank ties by target ID. Compute maximum rank and guaranteed top-k members. Compare sufficient independent-interval certificates. Report strict certificates only when no cross-boundary top-k tie exists at any mixture; tie-only stability must be separate. Validate against dense-grid ranks and pairwise arithmetic; full `[0,1]` range is secondary. Project usefulness screen: valid strict certificates for at least 10% of nonconstant query score matrices, and a stronger result than independent intervals for at least one query. This establishes sensitivity functionality, not biological ranking accuracy, calibrated arm proportions or improved target discovery.

## 3. Budgeted splicing bins

Use 16 ordered existing reporter bins. Fit a parent-balanced raw-count probability template on training parents only, with declared smoothing. For each possible contiguous merged segment compute the per-parent raw-probability reconstruction KL cost. Choose exactly K segments with a path MILP minimizing maximum training-parent KL; compare the mean-optimal dynamic program, equal-width and equal-training-mass partitions. Require exact solver optimality or report an incomplete optimization. Independently enumerate all partitions at the primary K to verify the optimum.

At validation/test reveal only merged raw counts, reconstruct original raw probabilities with the training template, then apply the original saved per-bin correction for a secondary corrected-distribution error. Raw KL is the additive optimization/evaluation endpoint; corrected Wasserstein distance is secondary. Existing correction factors are historical assay factors: this retrospective analysis does not simulate newly measured cell fractions or prove fewer physical gates retain calibration.

Primary K=4; K=6/8 secondary with no replacement selection. Choose the control by lowest validation worst-parent KL at the same K, save that selection before test scoring. Candidate screen: validation and test worst-parent KL at least 10% lower than that control, with at most 5% loss in mean parent KL. Report both assays, all partitions, reconstruction arrays and parent-balanced/worst-parent metrics. No claim about a general segmentation invention.

## 4. Incremental motif updates

Use the same complete canonical dictionary. Select 40 real targets, prefix at most 4096 bases, generate 100 declared substitution batches per target with 1/3/8 edits. Synthetic mutations are not experimentally validated variants. Compare: full automaton rescan, elementary changed-window old/new scanning, and indexed original-match removal plus changed-window new scanning. All methods return identical added/removed `(position,motif)` sets; reconstruct full match sets and compare to an independent complete dictionary scan. Include exact duplicate/overlap handling and output hashing.

Measure median repeated timings for a common workload. Include initial indexing, memory estimates and amortized break-even queries. Functionality requires zero mismatches. Efficiency screen requires at least 1.2x speedup over the elementary local baseline, not just full rescanning. A strong full-scan gain but a local-baseline tie is only a useful implementation.

## 5. Adaptive decay measurement

Use saved 0/2/4/8/16-minute log abundances and sequence features, with existing design-group splits. Observe time 0 and choose ONE early measurement at 2, 4 or 8; predict 16. The policy sees only sequence features and time-0 abundance. Action-specific downstream regressors see those same inputs plus the selected early-minus-initial value. Predict endpoint-minus-initial and add initial back. Equal access/budgets for every action and comparator.

Within training only, make 3 design-group-disjoint folds for each seed. Generate out-of-fold predictions for ridge and small histogram gradient boosting settings per action. Select each downstream setting by group-balanced OOF MAE; refit on all training data. Train action-loss policies using OOF absolute errors, never in-sample downstream errors. Candidate policies: three small gradient-boosted error regressors, select minimum predicted error. Controls: every fixed action, seeded random action, shallow loss trees and a linear loss policy. All predict from sequence/time-0 only. Select candidate setting and strongest control on validation mean group MAE, then lock before any new test evaluation.

Repeat for seeds 11/23/37. Screen requires at least 5% lower validation MAE and positive gain in each seed, then disclose test gain and each seed. Report group-balanced MAE, worst-group error, action frequencies, regret versus a labeled unattainable oracle, group-bootstrap uncertainty, fit counts and checkpoint replays. The oracle sees all early measurements and test outcomes and is never a deployable comparator. Biological replicate variability is unavailable; do not infer wet-lab savings, causal utility or biochemical mechanism identification.

Final recommendation should favor a complete useful project while disclosing failures against strong controls. Do not substitute a different winner after inspecting test results.
