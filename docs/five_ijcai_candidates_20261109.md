# Five new research candidates for an IJCAI submission

Prepared November 9, 2026. This is the original literature-grounded proposal shortlist, not a novelty certification. At the time it was written, none of the five methods below had been implemented or tested in this repository. **Update: bounded pilots have now been completed; read the [results and limitations](five_ijcai_pilots_results_20261109.md) before using the original priority recommendations. No new IJCAI-level contribution was established.** Primary papers, proceedings, author preprints and official data pages were searched. Search and abstract/method-level inspection are insufficient to establish worldwide priority; a full nearest-method comparison remains necessary before a submission claim.

The current course deliverable and the dispositions in `PROJECT_HANDOFF_2026-11-07.md` remain the baseline. The proposals below change the learning or inference problem. They do not reopen the failed protein-context, observation-aware PU, identity-verification, multi-RNA contact or transcription-history claims.

IJCAI's published main-track criteria include originality, correctness, significance and impact; its scope also welcomes novel problems and applications. A new architecture or theorem is not universally mandatory. Here, the intended contribution is specified as a new algorithmic or statistical capability because another modest internal AP improvement would not resolve our project's contribution gap. [Official 2026 call](https://2026.ijcai.org/ijcai-ecai-2026-call-for-papers-main-track/).

## Priority and decision table

| Priority | Candidate | Proposed contribution | Main uncertainty | Existing KG role |
|---|---|---|---|---|
| 1 | Repair learned graphs after entity splits and merges | Efficient model correction that accounts for the whole derived training problem | Whether correction-aware updating materially exceeds existing unlearning and incremental maintenance | Central |
| 2 | Search full-length RNA interactions with certified score bounds | A learned interaction scorer and search algorithm that preserve model-optimal predictions while pruning work | Whether sound bounds are tight enough without damaging prediction quality | Candidate selection and provenance |
| 3 | Compact uncertainty sets over feasible RNA folds | Efficient representation and queries over whole-structure prediction sets with controlled computational approximation | Whether the method improves on existing structured conformal inference | Peripheral |
| 4 | Select RNA libraries with controlled cross-reactivity | Statistical control for a jointly selected interacting set rather than separately selected molecules | Enough independent measured cross-interaction panels; nonvacuous selection guarantees | Optional interaction representation |
| 5 | Transfer chemical-edit effects to new RNA scaffolds | Shared representations of chemical edits and their interactions learned from matched molecular changes | Strong overlap with existing chemistry/epistasis methods; availability of matched comparisons | Peripheral |

The ordering is a research judgment based on project fit, specificity of the possible methods contribution, and feasibility. It is not an estimate of acceptance probability. Candidates 4 and 5 have larger immediate data/contribution risks. Located dataset descriptions have not been converted into a downloaded, eligibility-audited cohort in this work.

## 1. Model repair after molecular identities are corrected

**Question.** When a database corrects one entity into two distinct molecules, or merges duplicate identifiers, can a trained graph predictor be updated cheaply to behave like a model rebuilt on the corrected records?

**Example.** An incorrectly merged RNA node combines two transcripts' partners. Splitting it changes node features, topology, pair deduplication and which sampled pairs count as nonedges. Updating only its embedding leaves other artifacts of the mistake behind.

**Proposed technical contribution.** Treat entity correction as a transformation of the entire learning problem. Let `T(D, pi)` be graph construction, feature alignment and candidate sampling from raw evidence `D` under identifier partition `pi`. The target is an update operator whose output approximates training anew on `T(D, pi_corrected)`. Develop a dependency index that identifies affected derived examples, a sampling scheme whose repairs do not needlessly regenerate unaffected examples, and a model update accounting for both removed and newly introduced losses. Analyze exact updates or error bounds first for a restricted model class, such as a regularized convex decoder over fixed features; evaluate neural updates separately as approximations. Do not claim a generic nonconvex GNN certificate from a convex-head proof.

**Closest precedents.** GNNDelete already handles graph deletions; schema-aware KG unlearning already handles sets of instances; feature/label unlearning already addresses corrections. A recent preprint also examines the return of forgotten facts during later training. These rule out claiming that graph correction or forgetting itself is new. The candidate gap is efficient correction under a changed entity partition and its induced changes to the supervised/candidate universe. [GNNDelete, ICLR 2023](https://arxiv.org/abs/2302.13406), [KG unlearning with schema, COLING 2025](https://aclanthology.org/2025.coling-main.238/), [feature and label unlearning](https://arxiv.org/abs/2108.11577), [relearning-aware KG unlearning, October 2026 preprint](https://arxiv.org/abs/2610.31075).

**Data and experiment.** Use the existing source ledger and graph builder to create reproducible controlled merge/split errors, and obtain independently recorded real identifier revisions if available. Controlled corruption provides algorithmic ground truth; it is not evidence of the real-world frequency of mapping errors. Compare full reconstruction/retraining, ordinary fine-tuning, deletion-plus-insertion, influence updates, and suitable graph/KG unlearning methods. Match evaluation to the corrected entity space and measure prediction discrepancy from retraining, utility, time, memory and repeated-update drift. Use a second non-RNA graph for the general claim.

**Continuation gate.** Continue only if accounting for derived topology/sampling changes matters and the new updater improves the cost-versus-retraining-fidelity tradeoff. If existing deletion-plus-insertion methods already solve it at comparable cost, the remaining engineering work is not the proposed methods contribution.

**Difference from previous work here.** Earlier work tried to learn or verify uncertain identities. Here a correction is supplied as known input, and the challenge is efficiently repairing its learned consequences.

## 2. Certified search for interactions across full-length RNAs

**Question.** Can an expressive learned model search every eligible interaction region in long RNA pairs while provably skipping regions that cannot beat its current best prediction?

**Proposed technical contribution.** Jointly design a structured duplex score and computable upper bounds for blocks of candidate alignments. Maintain an incumbent score and refine only blocks whose upper bound could improve it. At interruption, return the best candidate and a sound remaining score-gap bound. Train for predictive accuracy and bound tightness, with soundness enforced by the architecture/relaxation rather than merely observed on training examples. A learned bounded residual over a decomposable alignment score is a possible starting construction, not a completed algorithm.

The certificate concerns optimality under the declared learned score and allowed duplex structures. It does not prove a true biological interaction. Worst-case subquadratic search is not promised; practical gains must come from tight bounds on actual inputs, and the cost of feature extraction and bound evaluation must be counted.

**Closest precedents.** RIsearch2 already offers fast suffix-array seed-and-extend interaction search. Learning approximately admissible heuristics also predates this proposal, and recent work studies admissibility-aware neural heuristic learning. Thus neither fast RNA search nor learned search is new. The candidate contribution is a useful trainable structured interaction scorer with sound, tight region bounds and an experimentally demonstrated accuracy/runtime advantage. [RIsearch2](https://academic.oup.com/nar/article/45/8/e60/2929519), [approximately admissible heuristics](https://royf.org/pub/pdf/Agostinelli2021Admissible.pdf), [admissibility-aware learning, 2025 preprint](https://arxiv.org/abs/2509.22626).

**Data and experiment.** RISE's official download schema includes interaction-region coordinates, assay and publication fields, providing a lead for region-level evaluation. Its aggregate also imports other databases, including NPInter; it must not be treated as automatically independent of our training graph. First filter coordinate-bearing, appropriately matched direct-duplex evidence and audit duplicates, transcript mapping and assay resolution. [RISE downloads and schema](https://rise.zhanglab.net/downloads.html).

Compare exhaustive evaluation of the same scorer, fixed-window and seed-pruned evaluation, RIsearch2, RIblast, IntaRNA and competitive learned interaction predictors identified in the full audit. Separate agreement with exhaustive model search from biological localization accuracy. Hold out sequence families and source studies where feasible. Stress repetitive and low-complexity sequences, bulges and weak-seed interactions. Report worst-case fallback behavior and approximation-gap validity.

**Continuation gate.** Stop if bounds are too loose, the scorer must be weakened enough to lose biological accuracy, or ordinary indexing has the same quality/cost tradeoff. The opportunity is an inference algorithm with reusable relevance to learned sequence alignment, not simply scanning more windows than the previous pairing model.

## 3. Compact, feasible uncertainty sets for RNA secondary structure

**Question.** Can a predictor represent all statistically plausible valid folds compactly, and answer which stems or accessible regions are supported across those alternatives?

**Example.** Base-pair confidence scores considered independently can include incompatible partners for one nucleotide. A useful uncertainty representation should preserve whole-structure constraints and distinguish mutually exclusive folds.

**Proposed technical contribution.** Compile a calibrated structured score level set into a packed folding representation, with algorithms for membership, possible/necessary base pairs and bounds on a specified structural query. Develop conservative approximations that retain all members of the calibrated set while avoiding explicit enumeration. The intended advance is a better representation/query complexity tradeoff, with a proof of what approximation preserves. Begin with a declared pseudoknot-free grammar; arbitrary pseudoknots cannot be silently covered by that grammar.

**Closest precedents.** Structured conformal prediction already provides implicit structured output sets, including an integer-programming approach. Restricted volume optimality with dynamic programming also exists. RNA structure uncertainty itself is established. Therefore, simply applying conformal prediction to RNA, or outputting several folds, is insufficient. The possible contribution must be a new efficient compiler/query algorithm for combinatorial structures and a demonstrated improvement over direct use of those methods. [Conformal Structured Prediction, ICLR 2025](https://openreview.net/forum?id=f8onX1abP2), [Volume Optimality, ICML 2025](https://proceedings.mlr.press/v267/gao25k.html), [RNA parameter uncertainty](https://pmc.ncbi.nlm.nih.gov/articles/PMC6191722/).

**Data and experiment.** Use structure-annotated datasets and family annotations; bpRNA-new was constructed specifically to assess unseen-family performance. Its existence and family-split purpose are documented by the MXfold2 paper. Labels include reference structures rather than exhaustive measurements of physical conformational ensembles; coverage of a reference label is not recovery of an ensemble. [MXfold2 and dataset construction](https://www.nature.com/articles/s41467-021-21194-4).

Compare base-pair thresholds, stochastic-fold ensembles, generic structured conformal prediction, and explicit exact sets on short sequences. Measure whole-reference-structure coverage, ambiguity, downstream query usefulness, runtime and memory. Use family-level calibration units only under explicit exchangeability assumptions. An unseen-family stress test does not acquire a distribution-free guarantee against arbitrary family shift. Include another grammar-constrained task if claiming a general inference method.

**Continuation gate.** Stop if generic structured conformal inference already supplies the proposed representation efficiently, or sets are so broad that they offer no useful structural conclusions.

## 4. Joint RNA-library selection with controlled cross-reactivity

**Question.** How can a model select many individually functional RNA switches whose unintended interactions remain controlled as a complete library?

**Proposed technical contribution.** Select a subset from a finite candidate panel under an explicitly defined library-level risk, such as the probability that any off-diagonal switch/trigger response exceeds a fixed threshold. A candidate's desirability now depends on which other candidates are selected. Develop a calibration and combinatorial selection rule accounting for shared-endpoint errors and adaptive subset choice, with a nonvacuous guarantee under stated panel-sampling or array-invariance assumptions. The main goal is a larger useful library at the same verified joint risk than conservative per-pair correction permits.

**Closest precedents.** Orthogonal RNA libraries and multistate NUPACK design are established. Conformal methods already handle feedback design shift, and a 2026 preprint handles dyadic prediction with missingness and selective validity. The candidate gap is joint risk for an optimized interacting subset. It cannot be claimed on the basis of ordinary pairwise confidence intervals. [Orthogonal toehold switches](https://pmc.ncbi.nlm.nih.gov/articles/PMC4265554/), [multistate nucleic-acid design](https://pubs.acs.org/doi/10.1021/jacs.6b12693), [feedback-shift conformal design](https://pubmed.ncbi.nlm.nih.gov/36256807/), [dyadic conformal inference, 2026 preprint](https://arxiv.org/abs/2606.11136).

**Data and experiment.** The toehold paper reports measurement of all 676 pairs among 26 switches/triggers. That is a real matrix for a small retrospective pilot, but not 676 independent library observations or a sufficient large-study cohort. Inventory additional measured cross-interaction panels and independent assay batches before claiming feasibility at scale. Many single-switch fitness measurements cannot substitute for unmeasured cross-reactivity.

Compare NUPACK screening, greedy selection, maximum-clique/independent-set selection from point estimates, Bonferroni or other valid simultaneous bounds, and direct adaptations of the cited conformal methods. Evaluate library size, intended activity and whole-library violations on fully hidden measured panels. Separate finite-panel selection from de novo generation; the latter requires additional distribution-shift assumptions or new measurements.

**Continuation gate.** Stop if an existing simultaneous-confidence construction matches the proposed method, or if independent panels are insufficient to evaluate joint risk. This is not the earlier simulated choice between identity and interaction verification: its object is an interacting designed set.

## 5. Transferable effects of chemical RNA edits

**Question.** Can a learner predict the change caused by a chemical modification on a new RNA scaffold, including combinations of edits not observed together during training?

**Proposed technical contribution.** Learn chemically specified edit representations from matched, same-assay molecular comparisons. Separate the scaffold's baseline activity from transferable edit effects and context-dependent interactions. Explore representations that make chemically equivalent edit sequences agree while retaining nonadditive phenotype changes. The unresolved methodological work is to establish when and how the shared edit representation enables transfer beyond a direct molecular predictor. Commutativity of disjoint graph edits or telescoping scalar differences is not itself a new learning result.

**Closest precedents.** ENsiRNA already uses geometric multimodal models for modified siRNA efficacy. FRAMEs already combines modification-sensitive structural energies with tabular learning. MoCHI already models interpretable energetic couplings and higher-order epistasis. Generic molecular graph edits also predate this proposal. These make this the highest-overlap candidate: chemical tokens, delta regression, sparse epistasis or a composition split alone would fail the methods gate. [ENsiRNA](https://pubmed.ncbi.nlm.nih.gov/40194620/), [FRAMEs](https://pubmed.ncbi.nlm.nih.gov/42621929/), [MoCHI](https://link.springer.com/article/10.1186/s13059-024-03444-y), [Graph2Edits](https://www.nature.com/articles/s41467-023-38851-5).

**Data and experiment.** CMsiRNAdb reports 43,153 entries, 15,760 sequences, 90 patents, 36 modification types and only 13 target genes. This is a promising source inventory, not evidence that adequate matched comparisons exist. First count same-base-sequence comparisons with compatible chemistry, dose, assay, cell and measurement time. Hold out patent families and sequence scaffolds, then test unseen combinations of otherwise observed edits. Entirely unseen chemistries are a separate, harder claim. [CMsiRNAdb primary paper](https://link.springer.com/article/10.1186/s12859-025-06359-y).

Compare direct chemistry-aware GNNs, matched-pair regression, additive and pairwise edit models, MoCHI-like models, ENsiRNA and FRAMEs where their inputs are available. Measure within-assay effect prediction and held-out combination/scaffold transfer. Do not interpret cross-patent differences as causal modification effects. The existing natural-RNA association graph should be omitted unless a separately controlled benefit is demonstrated.

**Continuation gate.** Stop if matched contrasts are too sparse, sequence/study leakage explains performance, or the approach reduces to applying an existing edit/epistasis model. This is a new proposal relative to this repo, but its novelty margin is less secure than Candidates 1 and 2.

## Recommended next decision

Prioritize Candidate 1 for continuity with the KG, or Candidate 2 for continuity with the positive pairing result and an inference-algorithm contribution. Candidate 3 is the strongest alternative if the project can move toward structured prediction and away from KG completion. Candidates 4 and 5 require an eligibility inventory before substantial modeling.

For the chosen candidate, the next deliverable should be a precise problem definition, full-text comparison with its closest methods, verified eligible data, and the simplest strong baseline. Freeze the decisive evaluation before fitting proposed variants. A candidate earns promotion only if a concrete methodological gap survives that comparison; a lack of an exact keyword match in this search is not sufficient.
