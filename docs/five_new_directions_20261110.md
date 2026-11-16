# Five new research directions after the November 10 pilots

**November 11 update:** the requested tests are complete. Four implemented method candidates missed their validation gates; adaptive probing did not meet its data requirement. See [the results and evidence](new_directions_tests_results_20261111.md). The original proposal below is preserved as the pre-experiment record.

Date: 2026-11-10. Status: literature-screened proposals; none implemented or tested in this round. These are new directions for this project, not established globally novel methods. The search found substantial relevant prior work. An IJCAI claim would require a distinct algorithmic contribution and convincing experiments; a new RNA application or a pilot threshold alone is insufficient.

The [previous results](one_week_tests_results_20261110.md) show four method candidates failing their validation gates and one useful split audit. That does not invalidate the existing mature-miRNA pairing result. These proposals broaden the scientific scope beyond NPInter interaction prediction; the existing RNA-RNA graph deliverable remains available separately.

## 1. Learn a ribosome-scanning program that generalizes to new RNA layouts

**Question:** Can a learned state-transition model predict translation when upstream start/stop codons are arranged in combinations absent from training?

**Proposed mechanism:** Small sequence-conditioned modules parameterize initiation, bypass, termination and reinitiation probabilities. A differentiable forward recursion propagates probability mass through scanning and reading-frame states. Shared local rules are reused at every position. Begin with mean ribosome load; do not assume that separate initiation rates are identifiable from that single outcome.

**Specific novelty target:** Learn transferable transition rules from aggregate assay labels and establish systematic generalization to held-out upstream-ORF layouts and lengths. Simply encoding scanning biology, using three reading frames, or making a recurrent model is not new. An improvement only on random splits would not support this target.

**Data:** [Sample et al. 2019](https://www.nature.com/articles/s41587-019-0164-5) and the [author repository](https://github.com/pjsample/human_5utr_modeling) provide measured 5-prime-UTR translation datasets, including fixed- and variable-length libraries. Published sample counts do not establish how many examples meet our eventual layout exclusions; audit that first.

**Closest work and controls:** Optimus 5-Prime; [FramePool](https://pmc.ncbi.nlm.nih.gov/articles/PMC8136849/); [classical scanning/reinitiation models](https://cdn.aaai.org/ISMB/1998/ISMB98-001.pdf); and the feature baselines highlighted by [the 2024 translation-prediction limitations study](https://doi.org/10.1186/s13059-024-03369-6). Compare length/GC/uAUG/frame/structure-feature regression, a matched CNN, FramePool, and a fixed-rule scanning model. Include a parameter-matched unconstrained transition model.

**First test:** Freeze two validation shifts: unseen length ranges and unseen uORF arrangements. Remove close sequence relatives across splits. Require at least 5% lower normalized prediction error than the strongest tuned control on both validation shifts, with no material loss on the ordinary validation cohort. Reserve separate test layouts. Report aggregate prediction success without claiming recovered biochemical rates.

**One-week assessment:** Best implementation bet. Data volume is promising and the model can remain small. Biological state identifiability and overlap with existing mechanistic models are the main risks.

## 2. Choose mutations that make RNA structure experiments more informative

**Question:** Which mutant should a scientist chemically probe next to distinguish competing RNA structures?

**Proposed mechanism:** Maintain candidate structures and uncertainty about mutation-induced local chemical effects. Score each possible mutant by expected reduction in disagreement about base-pair decisions, marginalizing nuisance effects. Select a batch with complementary information. One action reveals an entire measured mutant profile, matching the experimental unit.

**Specific novelty target:** A decision-directed acquisition rule for perturbations that change the system being inferred. It must distinguish structural information from chemistry changes and improve over generic information gain. Active learning, chemical probing, mutate-and-map, and contact inference already exist.

**Data:** The [original mutate-and-map study](https://www.nature.com/articles/nchem.1176) includes six structurally characterized RNAs; [RMDB](https://rmdb.stanford.edu/) archives mutation/probing profiles. Begin with separately measured mutant assays. Rows reconstructed from the same pooled M2-seq reads are not automatically independent purchasable experiments.

**Closest work and controls:** Existing mutate-and-map inference, random and diversity sampling, posterior entropy, expected information gain, and profile matrix completion. RibonanzaNet supplies a strong possible predictive baseline, not an automatic new contribution. Mutation/rescue inference was considered earlier in this project; this proposal instead optimizes sequential experiment selection and must be assessed as that task.

**First test:** Verify at least six independent RNA systems with usable mutant profiles and structural references. Use leave-one-RNA-out evaluation; never train the selector on a held-out profile before it is acquired. Compare structure accuracy versus number of complete profiles purchased. Target at least 25% fewer profiles to reach a fixed 90% helix-F1 threshold than the best control, counting failures to reach the threshold. Report all individual RNAs and family-level uncertainty. Six systems support a pilot, not a strong universal claim.

**One-week assessment:** Strong AI question, medium feasibility. Data extraction and too few independent RNAs could block it quickly.

## 3. Discover viable RNA mutation paths with a limited assay budget

**Question:** How can we identify a sequence of single-base edits connecting two RNAs while keeping every intermediate active, without measuring the entire landscape?

**Proposed mechanism:** Build a sequence-adjacency graph without using hidden activity labels. Maintain correlated predictions of node activity. Acquire measurements near competing path bottlenecks or separating cuts, reducing uncertainty about whether a viable path exists. Optimize final path quality and discovery cost, not just the activity of the next individual mutant.

**Specific novelty target:** A fixed-budget path-identification algorithm with correlated node uncertainty and isolated experimental queries. Ordinary widest-path search, Thompson sampling and safe exploration are established. Merely applying them to RNA would be insufficient.

**Data:** [Pressman et al.'s measured ribozyme landscape](https://datadryad.org/dataset/doi:10.5061/dryad.nm1189t) includes activity data and path-search code. [RNAGym](https://github.com/MarksLab-DasLab/RNAGym) is a possible expansion source, but its assays must be filtered for RNA activity and connected measured mutation neighborhoods. Do not assume dense connectivity or fabricate activities for missing intermediates.

**Closest work and controls:** The source dataset's `peak_pather_v01.py`, [online learning of network bottlenecks](https://doi.org/10.1007/s10994-022-06270-0), contextual variants, generic Bayesian optimization, uncertainty sampling and safe exploration. GraphFLA already analyzes fitness-landscape topology, so topology analysis itself is not the contribution.

**First test:** Before fitting, establish several nontrivial connected measured components and endpoint pairs selected using sequence rules rather than hidden activity. Reveal real stored outcomes only when queried. Require at least 20% fewer queries at matched path-success rate than the strongest path-aware baseline; hold out complete components or landscapes for final evaluation. All path intermediates must have measured outcomes. Compare against the fully observed oracle only as an upper bound.

**One-week assessment:** Medium feasibility, high prior-art risk. Reject if connectivity is poor or the method reduces to existing bottleneck bandits. This is distinct from the previous model-repair and certified ranking pilots.

## 4. Predict and repair transcription terminators that fail in new sequence contexts

**Question:** Which upstream sequence modification preserves a desired termination rate when a terminator is moved into a different RNA context?

**Proposed mechanism:** Decompose the prediction into core-terminator behavior and competition from cross-boundary RNA pairing. Learn a small interaction operator over the upstream sequence and terminator. Rank available insulating modifications by predicted error relative to the requested termination rate across contexts.

**Specific novelty target:** Transfer of the learned boundary-interaction mechanism to held-out core/modifier combinations, demonstrated through successful selection of measured repairs. Terminator classification, context dependence and physical insulation are already known; a generic concatenated-sequence regressor is a baseline.

**Data:** [Tarnowski and Gorochowski 2022](https://www.nature.com/articles/s41467-022-28074-5) characterize 1,780 T7 transcriptional valves across libraries. Supplementary Data 1 contains sequences and annotations; Supplementary Data 2 contains termination efficiencies. The published total is not the size of a complete crossed core-by-context matrix. Verify actual repeated combinations and replicate structure before promising a transfer experiment.

**Closest work and controls:** The source paper already demonstrates insulation; [quantitative terminator modeling](https://doi.org/10.1093/nar/gkt163) already uses sequence/structure features. Compare additive module effects, low-rank interactions, structure-feature regression, a matched sequence model, and simple short-hairpin insulation rules. TerminatorNet's detection task is different and cannot substitute for quantitative controls.

**First test:** Hold out complete core/modifier combinations and a separate context group. Require at least 5% lower termination-efficiency MAE than the strongest control and a corresponding improvement in choosing measured modifications that hit the requested range. Scrambling cross-boundary pairing features must remove the gain. Evaluate only measured candidate combinations; novel generated designs would need wet-lab confirmation.

**One-week assessment:** Compact, plausible pilot. Limited combinations and the original paper's already successful design rules create substantial risk. This concerns terminator/context transfer, not the earlier three-system transcription-history forecast.

## 5. Learn how RNA linker sequences transmit an allosteric switch

**Question:** Can a model predict how strongly a linker couples ligand binding to activation when the linker scaffold changes?

**Proposed mechanism:** Keep known aptamer constraints and ligand concentrations explicit. Learn a restricted correction for competing linker-mediated structures, using a shared partition-function model for ligand-present and ligand-absent readouts. Predict both binding readouts and switching ratios from the same energies, rather than fitting unrelated outputs.

**Specific novelty target:** A transferable representation of nonlocal linker coupling that improves prediction on held-out scaffold groups beyond learned thermodynamic baselines. Thermodynamic cycles, partition functions, riboswitch design and joint thermodynamic training are already established. The proposed correction needs an identifiable algorithmic difference from EternaFold; otherwise discard it.

**Data:** [EternaBench's author repository](https://github.com/eternagame/EternaBench) provides processed datasets and regeneration scripts. The [primary paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC9839360/) reports 7,228 filtered switch constructs and models ligand-dependent MS2 affinity. Inspect actual per-construct paired endpoints and raw concentration curves; do not infer complete dose-response availability from the existence of a fitted affinity.

**Closest work and controls:** EternaFold's multitask thermodynamic learning, Vienna/CONTRAfold predictions, the [Riboswitch Calculator](https://pmc.ncbi.nlm.nih.gov/articles/PMC10140043/), and [riboswitch optimality bounds](https://pmc.ncbi.nlm.nih.gov/articles/PMC7644385/). Compare a scalar energy correction, direct sequence regression and a generic joint-output model. Match training data access and disclose pretrained benchmark exposure.

**First test:** Group by scaffold and experimental round. Require at least 5% lower error on held-out log switching ratios than the strongest tuned control, while preserving accuracy of both constituent affinity endpoints. Ablate nonlocal coupling and shared energies independently. No claim about unseen ligand chemistry is justified by a few ligand classes.

**One-week assessment:** Data source is promising, but this has the highest risk of becoming an incremental EternaFold extension. Keep fifth in priority.

## Execution priorities and interpretation

Recommended feasibility order: **1, 4, 2, 3, 5**. The most ambitious general AI questions are **2 and 3**. These rankings are judgments, not experimental results.

Spend the first day checking table schemas, measured outcomes, usable independent groups, and closest algorithms. A failed download, inadequate crossing, or insufficient connected landscape is a data block, not a negative scientific result. Freeze any revised numerical gates before observing model comparisons; the proposed thresholds above are practical triage choices, not publication criteria.

For eligible pilots, use configuration-driven runs, train/validation/test separation, matched tuning budgets and at least three initialization seeds where relevant. Fit preprocessing only on training data. Use group-level confidence intervals and disclose small numbers of independent groups. Select using validation, then evaluate frozen candidates once on reserved tests. Preserve failed runs and receipts. Do not pool unrelated assays merely to inflate sample counts.

Do not spend the entire week training all five deeply. Screen all five, then allocate most compute to the best eligible candidate. A positive pilot warrants stronger validation and a renewed nearest-prior-art check; it does not by itself establish IJCAI-level novelty. No training, new dataset download, or new result is claimed in this document.
