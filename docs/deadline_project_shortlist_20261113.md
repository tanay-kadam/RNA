# Five deadline-sized project alternatives

**Update:** all five were implemented and tested November 13. See [completed results and recommendation](deadline_tests_results_20261113.md). The text below records the original proposals and estimates.

Prepared November 13, 2026; deadline November 14. These are proposals, not tested results or established literature-first contributions. Estimates refer to a small implementation and initial controlled evaluation, excluding final writing. Reuse available sequences or already reconstructed measurements. No new large neural training or raw-read reconstruction is required.

Recommendation: project 1 for an algorithms deliverable; project 5 if a learned decision method is required. Keep the existing mature-miRNA interaction work as the completed core deliverable. These projects change the task, rather than retesting the five November 12 prediction extensions.

## 1. Globally minimum edits for constrained miRNA motif removal

Given a target sequence, a selected seed family, allowed editable positions and protected positions, find the smallest substitution set that removes the selected canonical motifs without introducing other forbidden canonical motifs. Define forbidden creation by motif identity and position relative to the original sequence; existing permitted occurrences need not all be erased. Return the edited sequence, full before/after site inventory, objective value and an optimality check.

Method: shortest path through a position-indexed finite-state motif automaton. Each nucleotide transition has substitution cost and position-specific validity. The automaton retains sufficient suffix context to detect every declared motif, including overlaps and motifs crossing edit boundaries. Start with substitution-only editing and bounded windows; do not add folding or genomic isoform reconstruction.

Proposed contribution: an exact, auditable RNA design implementation with protected-position and no-new-site constraints. Minimum-cost pattern editing is established; this is not a new dynamic-programming principle. [ImiRP](https://pmc.ncbi.nlm.nih.gov/articles/PMC4848830/) already mutates target sites while avoiding newly created sites. Its [documented interface](https://imirp.org/documentation/guide) chooses consecutive substitution counts per site. The comparison must isolate global minimum-cost search against this restricted strategy and a strong unrestricted search control. [String editing under pattern constraints](https://www.sciencedirect.com/science/article/pii/S0304397524005061) is a particularly close general precedent.

Test: exhaustive enumeration on short sequences; greedy site breaking plus rescan; ImiRP-style adjacent edits; generic exact optimization on small cases. Report optimum agreement, edit count, feasibility, runtime and memory. An equal optimum with faster computation can be useful, but is not assumed. Seed removal is a sequence-level property, not a demonstrated loss of biological binding.

Estimate: 5–8 hours. Best deadline choice if an algorithmic application counts as the required contribution. Strong literature overlap limits claims of fundamental novelty.

## 2. Target rankings that account for unknown mature-arm mixture

Given separate 5p and 3p scores for each target of the same precursor, report which target orderings survive uncertainty in the arm mixture. For a declared affine mixture s(t,p)=p*s5(t)+(1-p)*s3(t), use the SAME p for all targets of that precursor. Find crossing points and exact top-k membership intervals on a declared p range. Report targets guaranteed to remain in the top k and targets whose membership depends on p.

Proposed contribution: a dependency-aware sensitivity report for precursor-level predictions. This differs from the failed arm-pooling model: it retains ambiguity instead of learning a pooled point score. Affine line arrangements, interval analysis and robust ranking are established tools. A mixture of classifier scores is not automatically a calibrated biological probability. Shared mixture proportions are a modeling assumption, not a known property of all NPInter experiments.

Prior boundary: [HiTmiSS](https://academic.oup.com/nar/article/54/2/gkaf1510/8425383) already predicts strand selection. Do not claim discovery of arm uncertainty or a new strand-selection predictor. This proposal studies consequences for rankings when arm proportions are unavailable.

Test: exact crossing-point enumeration against dense-grid checks and exhaustive small examples; compare independent score intervals, average-arm and max-arm rankings. Report certificate coverage, interval tightness and ordering reversals. Without measured arm proportions, validate mathematical correctness and sensitivity only, not improved biological ranking. Use a fixed existing scorer or explicit seed score; training a new arm predictor is outside the minimum scope.

Estimate: 3–5 hours. Fastest mathematical/reporting deliverable; scientific-priority claim unresolved.

## 3. Choose fewer splicing-reporter bins while preserving variant information

Use the already reconstructed Mikl splicing reporter histograms. Choose a small number of contiguous merged bins that preserve the original distributions, including difficult parent contexts. Learn within-merged-bin reconstruction templates using training parents only. At evaluation, reveal only each held-out variant's merged counts and reconstruct its original histogram.

Method: enumerate possible contiguous segments and their training reconstruction costs; select a fixed number with a path formulation. Compare a mean-cost dynamic program with a minimax integer program that bounds the loss for every training parent. Keep the original sorting/count correction explicit when aggregating observed counts.

Proposed contribution: a parent-balanced assay-resolution design objective and a reproducible retrospective evaluation. Histogram quantization, segmentation and minimax optimization are established. Do not claim a new general optimizer or that fewer physical sorting gates have already been experimentally validated.

Source: [Mikl et al. 2019](https://www.nature.com/articles/s41467-019-12642-3); reconstructed inputs are documented in `followup_pilots_results_20261111.md`. This changes the decision from predicting edited RNA behavior to choosing measurement resolution.

Test: equal-width merging, equal-training-mass merging, mean-optimal contiguous quantization, minimax selection; exact enumeration where the number of partitions permits it. Compare held-out-parent reconstruction error, worst-parent error and preservation of variant rankings at the same number of retained bins. Training templates and cutpoints must never use held-out histograms. Current parent splits have prior research exposure; label the new evaluation exploratory.

Estimate: 5–8 hours. A concrete method adaptation; literature priority remains unverified.

## 4. Exact incremental scanning of RNA sequence variants

Build one index for canonical seed motifs and update only windows affected by a substitution or a batch of nearby substitutions. Merge affected windows, subtract original matches, add edited matches, and update family/site summaries. Return exactly the same motif records as a full rescan.

Proposed contribution: an RNA-specific variant-analysis engine with exact nested-site accounting, family alias handling and tested incremental updates. Locality of fixed-length matching and multi-pattern automata are established; this is primarily an efficiency/software project. It is distinct from the earlier allocation-of-expensive-prediction and graph-path projects.

Prior boundary: [SeedVicious](https://pmc.ncbi.nlm.nih.gov/articles/PMC5903666/) already analyzes target gains/losses and near-targets. [Multiple-pattern matching](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.CPM.2019.13) provides established efficient scanning. Merely implementing an automaton is not new.

Test: optimized full multi-pattern scanning and an elementary changed-window scanner, not just a slow Python loop. Require exact agreement for every output record, including overlapping edits and boundary sites. Measure end-to-end runtime including preprocessing/index amortization, memory, and the workload size at which indexing pays off. Limit initial scope to substitutions; do not claim RNA-FM or structure predictions can be updated locally.

Estimate: 3–5 hours. Lowest implementation risk, weakest methodological novelty unless a measured advantage survives the simple local-window control.

## 5. Adaptive selection of RNA-decay measurement times

Using the already reconstructed 0/2/4/8/16-minute measurements, choose which early time to measure for each sequence under a fixed budget. Initial minimum scope: observe time 0, choose one of 2/4/8 using sequence and time-0 information only, then predict the reserved 16-minute abundance. Train a small policy on training-only out-of-fold reconstruction losses for each action. Never reveal the unchosen early measurements to the inference policy or predictor.

Proposed contribution: a sequence-conditioned measurement policy evaluated on parent/design-group-held-out trajectories, optionally penalizing worst-group loss. This is a new objective relative to our failed phase-type curve model. Adaptive experimental design and cost-sensitive policies are established methods; this is a domain-specific extension, not an invented principle.

Source: [Cetnar et al. 2024](https://www.nature.com/articles/s41467-024-54059-7); counts/splits are in `followup_pilots_results_20261111.md`. [Optimal experimental design for model discrimination](https://pmc.ncbi.nlm.nih.gov/articles/PMC2743521/) and [optimal mono-/biexponential sampling](https://doi.org/10.1002/(SICI)1099-1492(199810)11:6%3C297::AID-NBM531%3E3.0.CO;2-A) establish substantial prior art.

Test: every fixed early-time choice, random selection, a simple sequence-based policy, and an appropriate model-based design rule. Match measurement budgets; train downstream predictors with equivalent access and capacity. Select on validation design groups, report reserved groups once, and disclose their prior exposure in earlier studies. Report endpoint error, worst-group error, action distribution and an unattainable oracle only as a labeled upper bound. The dataset lacks biological replicate trajectories, so this is retrospective measurement selection, not proof of wet-lab savings or biochemical identifiability.

Estimate: 6–10 hours. Best option if the assignment requires an ML policy, but improvement over the strongest fixed schedule is uncertain.

## Deadline rule

Choose one project, cap its initial feasibility check at roughly two hours, and finish its implementation, controls, figures and report before adding another. Correctness and a complete honest comparison are deliverable outcomes even if the candidate does not beat its strongest control. None of these estimates is a promise of successful scientific novelty or publication-level performance.
