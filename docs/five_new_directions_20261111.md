# Five new RNA research candidates after the path-control rejection

**November 12 update:** the requested first-stage tests are complete. Three fitted prototypes missed validation gates; two directions did not reach model fitting because their joint-observation data were not reconstructed in the bounded audit. See [results and verified evidence](followup_pilots_results_20261111.md). The proposal below is preserved as the original research plan.

Date: 2026-11-11. Status: literature-screened hypotheses, not tested methods or certified IJCAI contributions. No new training or dataset extraction was performed for this shortlist. Dataset sizes below are source-paper totals, not audited eligible cohorts. These directions extend beyond the current NPInter RNA-RNA prediction task.

The previous path-search method should remain stopped: stronger controls reached the query lower bound on both fresh assays. See [the completed check](path_controls_results_20261111.md). This list also avoids restarting the failed scanning, terminator, allosteric-switch, chemical-edit-transfer, and interaction-ranking prototypes.

## Priority and interpretation

| Candidate | Proposed contribution | Deadline assessment |
|---|---|---|
| 1. Distribution changes under splicing edits | Transfer an edit's effect on an entire measured population distribution | First feasibility check; public binned counts are documented |
| 2. RNA decay beyond observed times | Learn a small sequence-conditioned clearance process that transfers across sequence modules and time | Second feasibility check; processed trajectories are documented |
| 3. Desired-only ADAR editing | Predict joint edit patterns while accounting for changes in duplex structure | Interesting objective; linked-read and target-diversity audit required |
| 4. Transferable frameshift responses | Predict effects of module substitutions across unseen frameshift backgrounds | Moderate feasibility; substantial mechanistic and ML prior art |
| 5. Nearby modification decoding | Infer modification combinations when their nanopore signals overlap | Sharp problem boundary; highest data and implementation risk |

The proposed mechanisms and gaps below are our hypotheses, inferred from the cited literature. A targeted search cannot establish global novelty. Each needs both a method distinct from its closest general AI baseline and a positive controlled experiment. A new RNA application alone is insufficient. Numerical gates are proposed triage thresholds, not publication standards; freeze the executable protocol before outcomes are inspected.

## 1. Predict how a sequence edit changes the distribution of splicing outcomes

**Question.** Can the same sequence edit preserve average output but substantially change the fraction of cells with very low reporter output? Can its distributional effect transfer to a new sequence context?

**Proposed method.** Encode an unedited context and a specified edit separately. Learn a constrained, context-dependent transport operator over ordered fluorescence bins. Apply that operator to a predicted reference distribution, with a count observation model for sorting and sequencing. For experimentally observed combinations, train composition consistency using their actual final distributions. Do not assume interacting edits commute or impose a false universal composition law.

**Novelty target.** A transferable operator for *distributional intervention effects*, including changes in spread and tails at matched means. The contribution would need to be the operator's constraints, estimation, and compositional generalization—not simply using a distributional loss. Reporter-bin distributions are observable outcomes; do not equate them with directly measured single-cell splice-isoform fractions or claim to identify intrinsic biological noise without suitable controls.

**Available starting evidence.** [Mikl et al. 2019](https://www.nature.com/articles/s41467-019-12642-3) report a designed splicing library and population variability measurements. The [author repository](https://github.com/martinmikl/splicing_mpra) explicitly identifies `rawdata/five_protein/CoverageFIVE.tab` and `rawdata/ir_protein/CoverageIR.tab` as mapped counts across bins. Establish sequence/barcode joins, sorting weights, replicates, and usable paired edits before fitting.

**Closest work and controls.** The source already studies splicing variability. [MAVE-NN](https://pmc.ncbi.nlm.nih.gov/articles/PMC9011994/) already models binned measurements and a learned measurement process. Compare its appropriate count model, a direct multinomial CNN, a flexible mixture-density model, and a matched reference-plus-edit model without transport constraints. Include mean-conditioned empirical distributions. Giving only our method a measured reference histogram would be unfair; either predict it for everyone or supply it to every control.

The general AI comparison must also include [CellOT](https://www.nature.com/articles/s41592-023-01969-x) and [Conditional Monge Gap](https://doi.org/10.1038/s42256-026-01242-8). They already learn distributional perturbation responses, including conditional generalization. Consequently, transport and unseen-intervention prediction alone are not a novelty claim. A defensible contribution would need to address the additional count-coarsening and edit-composition problem with a demonstrably different estimator; otherwise retain this only as an application project.

**First decisive check.** Require at least 30 usable parent contexts per evaluated library, with reference/edit pairs and reliable bin counts; reserve whole parent contexts and edit combinations. Seek at least 10% lower held-out distribution distance than the strongest control, plus improved prediction of a training-defined low-output tail, in both eligible library types. Check within similar mean-output ranges. Bootstrap contexts rather than reads. Stop if a mean-conditioned baseline explains the tail differences or if the operator does not outperform direct distribution prediction.

## 2. Predict RNA clearance at times and sequence combinations not seen in training

**Question.** Can a model predict late RNA abundance from sequence when training has only early timepoints, including for new combinations of stability-related sequence modules?

**Proposed method.** A small sequence-conditioned transient-state process represents delayed exposure and clearance. Its generator has nonnegative off-diagonal rates and an absorbing degraded state; the predicted surviving fraction is obtained by marginalizing transient states. Share local sequence-module effects across constructs and restrict interactions. Fit the actual observation model with abundance normalization, rather than treating normalized sequencing counts as noiseless survival measurements.

**Novelty target.** Transfer of modular perturbations in a constrained dynamical model across *both* sequence compositions and observation times. Positive state-space models, phase-type survival, neural ODEs, and time consistency are established. A two-state exponential mixture or an ordinary neural ODE applied to RNA is not enough. Observable trajectory prediction is the claim; sparse timepoints do not establish uniquely recovered biochemical transition rates.

**Available starting evidence.** [Cetnar et al. 2024](https://www.nature.com/articles/s41467-024-54059-7) publish a large designed bacterial mRNA library with measurements at 0, 2, 4, 8, and 16 minutes. Supplementary Data 1 contains sequences and measurements; Supplementary Data 2 includes features and model outputs. The [author code](https://github.com/hsalis/SalisLabCode) provides the mRNA Stability Calculator implementation. Audit normalization, missingness, and design groups first.

**Closest work and controls.** The source already predicts stability using biophysical features and LightGBM. Compare sequence-conditioned single-exponential and two-component models, time-conditioned regression, matched unconstrained dynamics, and an appropriate [Neural Laplace](https://proceedings.mlr.press/v162/holt22a.html) baseline. Published fitted half-lives or features computed using late measurements must not leak into an early-time experiment.

**First decisive check.** Freeze disjoint design groups; train on 0/2/4-minute observations, select with validation groups at 8 minutes, and reserve 16-minute outcomes for the final evaluation. Require at least 10% lower normalized log-abundance error than the best extrapolation-capable control on held-out sequence groups, without degrading early-time accuracy. All controls receive identical measurements. First test whether departures from a single exponential are reproducible above noise; stop if they are not. Do not silently interpret relative-count fluctuations as increases in absolute molecule survival.

## 3. Predict the probability of obtaining only the intended RNA edit

**Question.** What fraction of molecules receive the desired ADAR edit with no unwanted nearby edits? Separate site percentages cannot determine that joint probability.

**Proposed method.** Represent possible edited subsets as states. Each additional edit can alter guide-target pairing features and hence subsequent transition scores. Marginalize possible edit orders to predict final linked outcomes. Start with short windows where exact inference is feasible; compare to a static duplex model and generic joint predictors. Endpoint reads alone do not identify the true chronological edit order, so treat it as latent computation, not an established biochemical mechanism.

**Novelty target.** A structure-updating joint-outcome model that transfers to held-out RNA targets and guide layouts. On-target prediction, bystander prediction, and joint editing outcomes are not new individually. [DeepADAR](https://openreview.net/pdf?id=D8wVEAKFRA) already predicts on/off-target RNA editing; [BE-Hive](https://pubmed.ncbi.nlm.nih.gov/32533916/) and [BE-DICT](https://pmc.ncbi.nlm.nih.gov/articles/PMC8387386/) establish joint-outcome prediction for DNA editors. The feedback mechanism must outperform adaptations of those approaches, not just independent site classifiers.

**Data lead, not eligibility claim.** [MIRROR](https://www.nature.com/articles/s41587-025-02628-6) provides source data and BioProject PRJNA1163502; [CLUSTER](https://www.nature.com/articles/s41587-024-02313-0) examines bystander suppression. Audit whether accessible reads preserve guide identity and linkage across the entire outcome window. Sanger traces, per-site rates, and pooled unassignable reads are insufficient.

**First decisive check.** Require multiple guide layouts across at least six target genes and two experimental series with recoverable linked outcomes before model development. Split by target and keep related guides together. Compare independent-site products, pairwise graphical models, an autoregressive outcome model, and static-structure ablations. Seek at least 10% lower desired-only fraction error and better joint held-out likelihood, with calibrated intervals. If coverage truncates the window, score only the declared observed window; do not claim transcriptome-wide precision. Missing linked outcomes is a data block, not evidence the method fails.

## 4. Learn frameshift responses that transfer across sequence backgrounds

**Question.** Does a model learn how changing a slippery site, spacer, or downstream structure affects frameshifting in a new background?

**Proposed method.** Learn shared local potentials for competing reading registers and a restricted interaction between spacer geometry and structural resistance. Fit reference-to-variant contrasts jointly with absolute reporter output. Use experimentally measured module substitutions to test whether effects transfer across backgrounds. Predicted folding and codon-adaptation features are hypotheses about mechanism, not measured forces or ribosome dwell times.

**Novelty target.** Quantitative transfer of *intervention responses* to new module combinations and parent events. This differs from the earlier 5-prime scanning pilot, but physical frameshift models and modular sequence models already exist. An extra physics feature or a renamed scanning recurrence would not be a contribution.

**Available starting evidence.** [Mikl et al. 2020](https://www.nature.com/articles/s41467-020-16961-8) report more than 12,000 designed sequences based on 15 viral/human events. [PRF_mpra](https://github.com/martinmikl/PRF_mpra) provides source analysis code. The total does not establish the number of crossed module swaps or independent usable events. This is retrospective prediction of published reporter measurements, not creation or testing of viral constructs.

**Closest work and controls.** The original feature-based XGBoost predictor is mandatory. [FScanpy](https://www.zoores.ac.cn/article/doi/10.24272/j.issn.2095-8137.2025.648?viewType=HTML) is relevant recent cross-species work, although site classification is not directly comparable to quantitative reporter effects. Include additive module regression, low-rank interactions, matched CNNs, and a thermodynamic register model. Broadly claiming the first cross-species frameshift predictor would be false.

**First decisive check.** Require at least six usable parent events and repeated, measured substitutions spanning multiple backgrounds. Hold out whole events plus designated module combinations. Seek at least 10% lower variant-minus-reference error than the strongest control and improved effect-direction accuracy, without losing absolute-output accuracy. Verify homologous source sequences do not span splits. Stop if a simple module interaction model explains the gain or assay normalization prevents valid cross-event comparisons.

## 5. Decode nearby RNA modifications whose nanopore signals overlap

**Question.** Can we distinguish one modified nucleotide from two nearby modifications when both influence the same measured signal window?

**Proposed method.** Learn a local sequence-to-current model with modification-specific contributions and restricted interaction terms. Perform joint inference over short modification configurations, marginalizing alignment and dwell-time uncertainty. Return ambiguity when multiple configurations explain the observed signal. Test transfer to held-out modification combinations and sequence contexts rather than new reads of the same oligo.

**Novelty target.** Compositional decoding of *overlapping* modification footprints, with an explicit analysis of which configurations are distinguishable. Generic multi-modification classification and signal-crosstalk correction already exist. [SWARM](https://www.biorxiv.org/content/10.64898/2025.12.18.695332v4.full) addresses interference; [ORCA](https://doi.org/10.1038/s41467-026-68419-y) already studies co-modification but excludes pairs within four nucleotides in that analysis. This exclusion motivates a narrower question; it does not prove that no other method solves it.

**Data constraint discovered in the search.** [ModiDeC](https://doi.org/10.1093/nar/gkaf673) has known synthetic single/double modifications, but its doubly modified constructs deliberately separate modified oligos. They do not automatically validate overlapping-footprint inference. [RMaP](https://www.nature.com/articles/s42004-025-01507-0.pdf), ENA PRJEB84053, supplies synthetic benchmark signals; [a 2026 synthetic modification study](https://academic.oup.com/nar/article/54/8/gkag411/8666731) includes clustered chemistries. Neither paper alone establishes a sufficiently crossed, matched local-combination library for this proposed test.

**First decisive check.** Find measured, independently labeled unmodified/single/double configurations within overlapping windows across enough held-out sequence contexts to test transfer. Require at least ten independent local contexts with an eligible joint-state comparison; count contexts and constructs, not millions of reads, as the main replication units. If absent, stop immediately. Mixing reads from separately modified molecules cannot manufacture a doubly modified molecule's signal. If eligible, compare chemistry-matched Dorado/Remora, ModiDeC, SWARM, and a generic joint local classifier. Target at least 20% lower joint-state error at matched coverage and preserved single-site performance. No biological discovery claim from synthetic validation alone.

## One-week decision

Begin with schema and strongest-baseline checks for **1 and 2**. Audit **3** before implementation. Keep **4** as a separate moderate-cost alternative. Treat **5** as a short data feasibility search, not a commitment to build a full nanopore pipeline this week.

Use configuration-driven pilots, matched preprocessing and tuning budgets, group-level splits, three fitting seeds where relevant, and preserved failed runs. Separate data eligibility, method performance, and novelty status in every report. The current literature review establishes five distinct questions, not five positive results or five proven-new algorithms. The supported mature-miRNA project remains the deadline fallback.
