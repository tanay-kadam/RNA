# Five-idea feasibility and claim tests

Frozen before new experimental results on November 4, 2026. Config: `configs/rna_five_ideas.yaml`. This is a staged pilot, not five finished novel methods or a confirmatory paper study. Existing inspected partitions are development data. The earlier generic recommendation cannot be certified by software tests alone.

Execution amendment: the first full attempt was preserved as failed because the 3,000-example resource guard excluded the third archived partition, which has 3,982 examples. `configs/rna_five_ideas_v2.yaml` raises only that guard to 5,000 and uses a new run directory, retaining all original examples. Hypotheses, metrics, seeds, policies and success thresholds are unchanged. The corrected runner checks all partition sizes before starting.

The SSH preflight timed out. Local CPU work is explicitly planned; it is not an undisclosed fallback from GPU training. A complete empirical claim requires inputs and labels appropriate to that claim. Missing data produce UNVERIFIED, not a failure or a successful experiment.

## A — Source-group robustness

Hypothesis: source-aware scoring preserves held-out-positive retrieval under loss of a publication witness better than clean common-neighbor ranking at fixed K. Retrieve official NPInter source tables, retain configured organism/types/evidence, and group connected publication IDs before train/validation/test assignment. Use training positives as the graph; validation and test pairs are excluded from it. Unlabeled pairs exclude every known source pair. Exact identifiers and names with no ID are distinguished; no identity reconciliation claim is made.

Implement a deliberately small structural prototype: lower-bound the common-neighbor count after deletion of one publication witness; retain an edge while another witness survives. Compare clean common-neighbor, degree-product, and source-robust lower-count rankings on exactly the same pairs. The lower count alone is an absolute score bound, not a certificate of biological truth. Check pairwise-margin and top-K claims only when mathematically implied by lower/upper scores. Separately enumerate all one/two-group failures on small random graphs and verify the bounds. Synthetic checks establish implementation correctness only.

The practical gate is a mean 0.01 improvement in worst-evaluated-scenario observed-positive recovery fraction, positive in at least two of three publication splits. The stress set contains the six largest training publication groups and six seeded random other groups; the minimum over this finite set is not a global worst-case retrieval guarantee. Recompute each scoring rule on each disturbed graph. Include a trivial graph-independent constant predictor/tie control. Report clean quality, source concentration, coverage, and equal-edge-count perturbation where feasible. No learned GNN/certificate superiority is established by this structural prototype; that broader claim remains unverified even if a mechanism gate passes. With insufficient source data, run only the exact reference and mark the RNA claim unverified.

## B — Observation-bias ranking

Hypothesis: a jointly constrained uncertainty set improves worst-case expected shortlist yield over marginal lower-bound sorting. Run exact finite-world optimization against recorded-positive ranking, mean-world ranking, and marginal lower-bound ranking. Use the same known observation probabilities, worlds, source groups and shortlist budget for all policies. Test rectangular uncertainty, where lower-bound sorting is optimal, separately from a constructed coupled uncertainty set. Never conceal that the latter assumption creates the optimization opportunity. Evaluate all worlds, not a chosen favorable world. Record a two-world observational-equivalence counterexample where the true ranking reverses.

Five seeds times twenty independently generated toy problems provide a mechanism screen; they are not biological replicates. Minimum gain is 0.01 worst-case expected positives per selected item over the marginal baseline. Report model dependence and solver optimality. Recompute archived nnPU class-prior sensitivity as an exploratory diagnostic only, using all 15 saved partition/seed combinations. This does not test the new method or population calibration. Lack of identified biological labels/propensities prevents a broad RNA-discovery claim.

## C — Shared computation

Hypothesis: more expensive full-window prediction offers a useful quality improvement, and a batch policy can recover it under a shared-node budget. Recompute AP for matched prefix/window predictions from the existing RNA-FM archive, checking alignment to saved protocol labels and comparing all nine partition/seed pairs. Primary first gate: mean full-minus-prefix AP >=0.01 and positive means in at least two of three partitions. This gate was chosen despite prior knowledge that mean pooling had not consistently helped; these are development analyses.

Replay shared-node acquisitions with a proxy cost of one unit per node. Expensive pair scores are revealed only after both endpoint nodes are acquired. Compare uncertainty-based pair acquisition, degree/group-size scheduling, random scheduling, a fixed cheap-score cascade, prefix-only and all-full predictions, with identical caching. Select no policy using test labels. Report AP by budget, full predictions revealed and proxy costs. Archived full-model scores and uniform node costs cannot establish real GPU savings, partial-window inference, or a new acquisition algorithm. A failed full-quality gate rejects this particular pooling implementation as the expensive branch; it does not rule out richer pair-conditioned computation.

## D — Mutation disruption/rescue

Retrieve the primary CopomuS article XML and inventory parent pairs, RNA families, mutation designs, sequences and measured outcomes. Existing successful mutation designs are not four measured response values. The claim requires measured original/original, single-mutant/original, original/single-mutant, and double-mutant outcomes, including unsuccessful rescues. A minimum of 30 parent pairs and five families is a feasibility screen, not a power calculation. Test the parser on controlled fixtures. If outcome labels are absent, record the exact missing fields and do not substitute thermodynamic predictions for experimental truth. The proposed graph-to-intervention transfer remains unverified unless appropriate labels and an eligible graph are available.

## E — Assay versus biological context

Inventory method/context fields in retrieved NPInter records and public RIME metadata. Count observed assay/context cells, connected components of their bipartite incidence graph, design-matrix rank, same-pair repeated cells, and crossed rectangles. Use raw method annotations as annotation groups, not automatically independent assays. Test rank and crossed-design detection on confounded and crossed fixtures. A necessary design condition is at least two assays per relevant context and two contexts per assay, with at least 30 same-pair crossed measurements. Non-detection/absence of a record is not a negative assay result. Even a crossed design does not identify a latent biological endpoint without a measurement model and outcome data. Missing measurements leave transport performance unverified.

## Shared controls and artifacts

- Hold candidate universe, graph, failure sets, budgets and input arrays fixed across methods within a comparison. Record source and archive hashes, code/config hashes, commands, seeds, software and CPU device.
- No target edges, reverse edges or same-publication evidence enter the training graph. Source grouping and label sampling occur before prediction. Biological negatives remain unavailable unless explicitly measured.
- Prespecify all thresholds above. Preserve nulls and failures. Do not tune methods/thresholds after testing to turn a gate positive.
- Report paired per-seed/per-partition values. For archived analyses, average initialization seeds within partitions before summarizing; overlapping partitions are not independent datasets. Bootstrap intervals are descriptive and not publication-level evidence.
- Smoke each stage before the full run. Validate mathematical routines against enumeration and independently recompute reported metrics. Run the repository test suite; record any environment failure separately.
- Save logs, raw metrics, run status, `summary.json`, `links_report.txt`, source receipts and the exact resolved configuration under the new run. Raw downloads remain under `data/raw/`; large artifacts remain ignored. No old run or presentation is overwritten.
- Final claim labels follow the results-audit skill: SUPPORTED, SUPPORTED WITH CAVEAT, OVERSTATED, UNSUPPORTED or UNVERIFIED. Passing a software/mechanism test cannot promote the broader research claim by itself.
