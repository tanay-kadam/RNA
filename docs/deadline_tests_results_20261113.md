# Completed evaluation of five deadline-sized projects

Completed November 13, 2026. Primary run: `results/runs/rna_deadline_tests_20261113_v1/` on Seeklab. All five ideas were implemented and evaluated. The final checkout passed **629 tests, zero failures, errors or skips**. Evidence was downloaded and verified locally.

## Recommendation

**Finish the minimum-edit RNA design project (#1).** It has an implemented exact algorithm, independently checked optimal solutions, additional feasible designs beyond two-step greedy search, and a measured runtime advantage over generic exact enumeration on the matched cases. The arm-ambiguity ranking tool (#2) is a second usable computational result, with stronger certificates than both independent and pairwise interval controls.

These are defensible algorithmic application projects. **Literature-first methodological novelty has not been established.** Exact constrained string editing and robust ranking are established areas; the claim should describe the implemented RNA-specific task, its constraints and the measured comparison. None of these five establishes a new biological prediction-accuracy improvement.

| Idea | Completed result | Assessment |
|---|---|---|
| 1. Minimum-edit motif removal | Valid optimal designs on 118/120 fragments; two-step greedy solves 113. Generic search independently matches 117 optima; DP is about 4.67x faster on those matched cases in the isolated check. | Best complete algorithms project. No lower edit count than successful unrestricted greedy controls. |
| 2. Ranking under mature-arm ambiguity | 72 strict top-5 query–target memberships certified, versus 48 using coupled pairwise bounds and 24 using independent intervals, over the declared mixture range. | Useful sensitivity-analysis project; certificates concern a stated scoring model. |
| 3. Reduced splicing measurement bins | No consistent held-out advantage over mean-optimal segmentation. At four bins, intron retention ties; tandem-donor worst-parent test KL is 22.25% worse. | Do not pursue the minimax extension for this deadline. |
| 4. Incremental mutation scanning | Exact agreement for all 4,000 variants. After indexing: 22.09x faster than full scanning, 1.23x faster than elementary local rescanning. Including target-index setup: slower than local rescanning at this workload. | Working engineering component; weak standalone contribution. |
| 5. Adaptive decay-time selection | Candidate MAE is 2.61% worse on validation and 0.30% worse on test than validation-selected controls. | No predictive advantage; stop this version. |

## 1. Minimum-edit motif removal

The solver uses a position-by-motif-automaton shortest path with integer substitution costs. It removes every occurrence of a selected six-base seed motif within a declared RNA fragment. It allows changes only at specified footprint positions, protects every fifth position as a deterministic constraint, and forbids any newly created canonical dictionary match at a previously absent `(start, motif)` location. Overlapping and nested motifs are checked together. The dictionary has **5,503 distinct motif strings and 7,495 automaton states**.

The benchmark comprises **120 existing RNA fragments of 96 bases**, selected without interaction labels. These are computational design problems derived from real sequences. Protected positions are constructed constraints, not measured functional annotations. The guarantee covers the fragment and the declared motif dictionary; it does not establish whole-transcript folding preservation, genomic edit feasibility or loss of biological binding.

| Solver/control | Feasible fragments | Comparison |
|---|---:|---|
| Exact automaton DP | 118/120 | Two fragments are infeasible under the declared full constraints. |
| One-step greedy, coverage rule | 87/120 | Same optimal edit counts as DP on these 87 cases. |
| One-step greedy, preservation tie-break | 87/120 | Same optimal edit counts as DP on common successes. |
| Adjacent-pair restricted strategy | 93/120 | On these same 93 cases, mean edit count is 2.086 versus DP's 1.312. This is an ImiRP-style restriction, not author-code reproduction. |
| Two-position greedy lookahead | 113/120 | Same mean edit count as DP on common successes, 1.283. It still misses five DP-feasible cases. |
| Generic increasing-cost enumeration | 117 checked optima | Search stops at cost four. Three cases reach that cost cap; they are inconclusive for this control, not declared infeasible. All 117 found optima match DP. |

The frozen primary screen asked for a 10% edit-count improvement over the strongest successful one-step greedy control on common feasible cases. **That screen fails: the common-case edit counts tie.** Better feasibility and runtime are additional, disclosed properties rather than a rewritten primary success criterion.

The stronger controls were specified after the initial summaries were inspected. In the isolated follow-up, DP takes **0.1201 seconds** on the 117 generic-search successes, versus **0.5614 seconds** for generic enumeration: about **4.67x**. Across all 120 cases, DP takes 0.1234 seconds, two-step greedy 1.0715 seconds and bounded generic search 1.6744 seconds. These query timings exclude common sequence/dictionary setup; initial setup in the primary evaluation takes about 0.58 seconds. Tiny per-case timings on one machine are descriptive, not a general performance theorem.

The primary evaluation also checked 24 bounded small cases using independent full enumeration; these overlap the larger 117-case follow-up and should not be added as distinct examples. Independent dictionary-window scanning checks every emitted feasible solution and its Hamming cost.

**Prior-art boundary:** [ImiRP](https://pmc.ncbi.nlm.nih.gov/articles/PMC4848830/) already mutates miRNA sites while avoiding new sites, and [string editing under pattern constraints](https://www.sciencedirect.com/science/article/pii/S0304397524005061) is an established general problem. A suitable project title is **“Exact Minimum-Edit RNA Motif Design under Protected-Position Constraints.”** Claim a complete RNA-specific implementation and evaluation; do not claim invention of shortest paths, automata or constrained editing.

## 2. Ranking under unknown mature-arm usage

The saved sequence bank contains unordered mapped mature-arm alternatives. The study selects **128 two-distinct-arm precursors and a common pool of 128 target RNAs** by deterministic hashes. Targets have no mapped mature arms and meet the declared length minimum. Scoring uses the first at most 1,022 bases, counting the strongest canonical class at each seed anchor with fixed weights. This is a transparent seed score, not a newly trained target predictor. The targets are RNA sequences, not a newly validated set of transcript-specific 3′ UTRs.

For each target `t`, assume `score(t,p) = p*score_arm_A(t) + (1-p)*score_arm_B(t)`, using the **same** mixture proportion for all targets of that precursor. Enumerating every score crossing and intervening interval gives each target's maximum possible rank. Boundary ties are pessimistic: the tool certifies a target only when it remains within the top five even when all tied competitors count against it.

For the primary sensitivity range **p in [0.1, 0.9]**:

- Exact crossing enumeration certifies **72 query–target memberships** across 59/128 queries (46.1%).
- Independent lower/upper score intervals certify 24 memberships.
- The stronger coupled pairwise bound certifies 48 memberships. It preserves shared-mixture score differences but conservatively counts every potentially outranking competitor at once.
- Exact enumeration adds certificates beyond the pairwise bound for **21 queries**.
- Endpoint-only top-k intersection produces four false certificates, and a 401-point grid produces one, relative to full crossing/tie enumeration. These can arise at isolated crossing ties; they are errors in a strict mathematical claim, not measured biological failures.

The range assumption matters. Across the full **p in [0,1]**, only **16 memberships across 16 queries** remain certified. There is no expression evidence establishing that the true proportion lies in the narrower primary range. Moreover, a shared affine score mixture is an explicit model assumption, not a calibrated probability of repression or a measured property of the original interaction experiments.

All **32,768 arm–target scores** were reconstructed from saved sequences. **32,768 rank bounds** across the two mixture ranges were checked by independent per-target crossing enumeration on Seeklab and again from the downloaded scores locally. The primary dense-grid check covers 6,569,984 individual ranks. Floating-point crossing ties were explicitly checked.

This is a working uncertainty-analysis method and a possible complete course project. Robust linear ranking itself is established; the new implementation does not establish research priority. [HiTmiSS](https://academic.oup.com/nar/article/54/2/gkaf1510/8425383) is relevant strand-selection work, but this study does not fit or validate strand selection.

## 3. Fewer splicing measurement bins

The two already reconstructed reporter datasets contain **4,784 intron-retention records** and **4,931 tandem-donor records**. Existing parent-disjoint train/validation/test splits are retained, with their prior research exposure disclosed. Templates are fitted on training parents only. At evaluation, reconstruction sees only contiguous merged raw-count masses; it never receives the hidden original within-segment counts.

The method minimizes maximum training-parent raw-histogram KL using a path MILP. Controls are mean-optimal segmentation, equal-width merging and equal-training-mass merging. All use the same template and number of retained bins. The primary budget is four; six and eight are secondary. All optimization jobs reach optimality. Complete enumeration independently checks the four-bin optimum for both datasets.

| Assay, budget | Validation-selected control | Candidate/control validation worst-parent KL | Candidate/control test worst-parent KL |
|---|---|---:|---:|
| Intron retention, 4 | Mean-optimal | 0.417630 / 0.417630 | 0.330419 / 0.330419 |
| Tandem donor, 4 | Mean-optimal | 0.353708 / 0.380585 | 0.334716 / 0.273807 |

At four bins the tandem-donor candidate's test mean-parent KL is also worse: **0.233885 versus 0.206284**. At six bins the intron-retention worst-parent improvement is 7.63% validation and 3.51% test, below the frozen 10% screen; at eight bins it ties. The tandem-donor candidate loses at six and eight bins as well. There is no consistent minimax advantage to scale.

Secondary corrected-distribution scores reuse the original historical per-bin correction factors. This does not simulate newly measured cell fractions or prove that fewer physical sorting gates would remain calibrated. Source: [Mikl et al. 2019](https://www.nature.com/articles/s41467-019-12642-3).

## 4. Incremental mutation scans

The index stores original canonical motif occurrences by covered coordinates. For each substitution batch it removes affected original occurrences and scans only intersecting new windows. The strong local baseline rescans both original and edited affected windows without the persistent coverage index. The full baseline uses a complete multi-pattern automaton, rather than a deliberately slow motif-by-motif Python implementation.

The benchmark uses **40 real RNA sequences**, prefixes of at most 4,096 bases, and **4,000 synthetic substitution batches** with one, three or eight substitutions. Every delta and reconstructed match set agrees with an independent full dictionary-window scan. The primary three timing repetitions were followed by one warm-up and seven isolated repetitions with rotating method order. All 24 follow-up output hashes agree.

| Isolated timing, same 4,000 variants | Median seconds |
|---|---:|
| Full automaton rescan | 5.1975 |
| Elementary local rescan | 0.2904 |
| Indexed incremental update, after setup | 0.2353 |
| Incremental target-index setup | 0.3001 |
| Indexed setup plus observed workload | **0.5354** |

The marginal update gain is **22.09x versus full scans** and **1.23x versus local scans**. But setup plus updates is slower than local scans for the observed workload. Extrapolating the measured marginal saving gives break-even at roughly **21,800 variants across this same 40-target mixture**, excluding common dictionary construction. This extrapolation is workload-dependent and is not an observed benchmark at that larger size.

The primary index representation has approximately 37.3 MB of shallow Python container storage. This omits some referenced-object overhead; it is not a full peak-memory measurement. [SeedVicious](https://pmc.ncbi.nlm.nih.gov/articles/PMC5903666/) already analyzes target-site changes, and local multi-pattern matching is established. Keep this as an optional implementation component rather than the sole novelty claim.

## 5. Adaptive decay measurement times

The study uses **45,172 characterized sequences** with saved design-group splits: 24,275 training, 5,430 validation and 15,467 test records. The policy receives sequence-composition features and time-zero abundance. It selects exactly one early measurement at two, four or eight minutes. Only the chosen early value is then supplied to the endpoint predictor. The outcome is 16-minute log abundance.

Action-specific ridge and small gradient-boosted endpoint models are selected using three group-disjoint training folds. Policy learning uses out-of-fold absolute endpoint errors. Candidate gradient-boosted action-loss models compete against every fixed schedule, random selection, shallow loss trees and a linear loss policy. The setting/control choices for all three seeds are written before new test scoring. There are **144 actual fits**, including inner-fold fits, refits and policy heads.

| Metric, averaged over seeds | Candidate | Validation-selected control |
|---|---:|---:|
| Validation equal-group MAE | 0.414212 | 0.403687 |
| Test equal-group MAE | 0.557297 | 0.555611 |

The mean per-seed relative error increases are **2.61% validation** and **0.30% test**. Every seed loses on validation and test. Controls are a depth-two tree for seeds 11/23 and the fixed eight-minute measurement for seed 37. The test-best fixed four-minute schedule is disclosed but is not substituted after test access.

Conditional design-group bootstrap intervals for control-minus-candidate MAE are **[-0.02114, -0.00258] validation** and **[-0.00287, -0.00036] test**. These are descriptive intervals on reused splits with few held-out groups. The original data do not supply biological replicate trajectories for establishing prospective measurement savings. Source: [Cetnar et al. 2024](https://www.nature.com/articles/s41467-024-54059-7).

## Verification and reproduction

The primary workflow finishes with five zero exit codes and a successful independent-check implementation. It checks 409 feasible edit outputs, 24 initial exact references, 32,768 sequence scores, 32,768 rank bounds, 72 reconstructed bin-prediction arrays with 1,440 metric values, 4,000 full variant scans, and 72 decay model-component replay checks with 60 action/prediction pairs and 360 metric values. The stronger controls subsequently check 117 generic edit optima and all isolated timing hashes.

The first complete suite passes **625 tests**. After adding the four stronger-control tests, the exact final checkout passes **629 tests**, with no skips, failures or errors. Its **79 test files** match the local checkout after normalizing line endings.

The downloaded archive has **58 files including its manifest**, **12,507,253 bytes**, SHA256:

```text
0d4e40a3f45b49d1cf389a0c6b3031e032434616f03a5417568dbae5f3878c65
```

All **57 manifested payload hashes** and nine frozen local source/config/plan hashes match. Local checks additionally reconstruct all 32,768 mixture rank bounds, check all 60 decay action/prediction pairs and normalize all 72 bin prediction arrays. Input-based metric recomputation and fitted-model replay are performed on Seeklab; this is implementing-author verification, not independent third-party replication.

Local evidence: [verified aggregate](completed_experiments/deadline_tests_20261113/summary.json), [stronger controls](completed_experiments/deadline_tests_20261113/controls/summary.json), [remote verification](completed_experiments/deadline_tests_20261113/verification.json), and [local verification](completed_experiments/deadline_tests_20261113/local_verification.json). Raw source sequences/count matrices and fitted model weights remain on Seeklab; large downloaded score arrays are ignored by Git.

Frozen protocols: [primary plan](deadline_tests_plan_20261113.md) and [post-primary control plan](deadline_controls_plan_20261113.md). Primary config: `configs/rna_deadline_tests_20261113.yaml`; follow-up config: `configs/rna_deadline_controls_20261113.yaml`. The implementations are `src/models/deadline_projects.py`, `scripts/run_deadline_tests.py`, `scripts/verify_deadline_tests.py`, and `scripts/check_deadline_controls.py`. Use a new configured run name to reproduce; the launchers preserve completed runs.

Nothing was committed or pushed. No jobs from this study remain running.
