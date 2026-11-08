# Additional research ideas and novelty audit

Audit date: November 4, 2026. Target: an IJCAI-style methods contribution, with the ncRNA interaction KG as the application. This research exploration does not replace the professor-approved course deliverable.

## Recommendation

Investigate **A: prediction robust to failure of entire evidence sources** first. Keep **B: ranking under explicitly bounded observation bias** as the theory-heavy alternative and **C: allocating reusable computation across interaction predictions** as the computational alternative. **D: mutation-and-rescue generalization** is a biological alternative requiring substantially different labels. **E: separating assay response from biological context** is a refinement of the earlier transfer idea, not an entirely new direction.

These are conditional research proposals. No method below has been implemented or shown to work in this audit, and no global priority claim is established. The ranking reflects project fit, a plausible technical gap, and feasibility—not acceptance probabilities. A and B develop different questions from the earlier provenance proposal; C changes the action from purchasing verification to purchasing computation. Those connections are explicit rather than treating a renamed old idea as new.

## What changed after reading the current project evidence

The November 2 handoff is superseded on experimental status by the November 3 reports:

- [Reliable-discovery results](rna_reliable_discovery_results.md) and [final assessment](completed_experiments/reliable_discovery/final_assessment.json): the three earlier minimal prototypes were completed; none supports the stronger paper claim after controls. The identity policy mostly abstained. Provenance-adjusted PU did not outperform ordinary nnPU. The verification policy did not demonstrate added value over a grouping-only control.
- [Encoder comparison](rna_encoder_comparison_results.md): neither the alternative encoders nor full-sequence pooling consistently improved the fixed downstream recipe. This undermines a proposal whose entire contribution is a larger encoder or more sequence.
- [Prior novelty audit](novelty_audit_research_directions_20261103.md): source reconciliation and independent evidence remain essential infrastructure, but do not themselves establish a new learning method.

These are readings of saved reports and structured receipts, not a fresh recomputation of historical predictions or a verification of the remote machine. Existing test partitions have been inspected and should be development material for new method selection.

## How the literature audit was conducted

The search covered RNA interaction methods; entity resolution and hierarchical prediction; dependent-source fusion; robust graph learning and explanation; positive–unlabeled learning and conformal selection; active acquisition and metareasoning; and RNA perturbation/assay modeling. It included foundational work and indexed work available by the audit date, including 2026 publications. Search-result dates were not substituted for the publication dates in papers.

For each direction, the audit asked: does prior work already solve the same problem; are the proposed mechanisms standard; is the distinction merely RNA as a new application; and what observation would defeat the claimed contribution? Primary proceedings, publisher/PMC texts, author papers, and author repositories support the conclusions. Secondary summaries were used only to locate primary material.

Depth varies: the closest methodological objections were checked in accessible text or methods; some comparators were inspected through abstracts and author repositories. Publisher access occasionally failed, including Oxford DOI redirects, an OpenReview browser challenge, and a later direct fetch of the Du et al. publisher page. Accessible primary alternatives were used where available. This is a broad, targeted novelty audit, not an exhaustive systematic review, a full theorem/code replication, or proof that an exact method does not exist. Unpublished submissions and unindexed work remain outside its reach.

## Reassessment of the earlier shortlist

**Choosing the specificity of a prediction: substantial direct overlap.** Goren et al.'s [Hierarchical Selective Classification, NeurIPS 2024](https://proceedings.nips.cc/paper_files/paper/2024/file/c8b100b376a7b338c84801b699935098-Paper-Conference.pdf) already reduces specificity under uncertainty and formalizes the associated risk–coverage tradeoff. [Mortier et al., 2025 preprint, revised 2026](https://arxiv.org/abs/2501.19038) constructs hierarchical conformal prediction sets. [Knowledge Graph Identification, ISWC 2013](https://linqs.org/assets/resources/pujara-iswc13.pdf) already combines entity resolution, classification, and link prediction. An RNA implementation of those ideas is insufficient. A remaining question would need to address uncertain entity mappings that alter shared graph structure and claim semantics, with natural identity truth. The local negative pilot makes this a lower-priority restart.

**Distinguishing copied evidence from independent evidence: old ingredients, unsupported local gain.** Source dependence is a classical truth-discovery problem: [Dong, Berti-Equille and Srivastava, 2009](https://doi.org/10.14778/1687627.1687690). Biased positive labeling is addressed by [Bekker and Davis, 2018](https://proceedings.mlr.press/v94/bekker18a.html) and [Kato et al., ICLR 2019](https://openreview.net/pdf?id=rJzLciCqKm). Merely combining deduplication and a weighted PU objective does not establish novelty. Our local duplication invariance is also obtained by ordinary deduplication. A and B below change the research objective rather than promising the same weighting mechanism will work with more seeds.

**Choosing whether to clean identities or verify edges: more prior overlap than the original pitch recognized.** [ActiveEA, EMNLP 2021](https://aclanthology.org/2021.emnlp-main.270.pdf) accounts for graph dependencies when choosing alignment labels. [ActiveClean, VLDB 2016](https://activeclean.github.io/files/activeclean-vldb16.pdf) prioritizes cleaning for model benefit. [NYLON, WWW 2024](https://github.com/UM-Data-Intelligence-Lab/NYLON_code) already combines robust hyper-relational prediction with active checking of fact elements. Mixed actions alone are not a sufficient contribution. The local grouping control also explains much of the prototype's apparent benefit.

## RNA methods that constrain every proposal

- [RNA-KG v2.0](https://rna-kg.biodata.di.unimi.it/) already supplies an RNA-centered graph with contextual properties and sequence attributes. Adding context, provenance, or sequences is not an adequate primary novelty claim.
- [DeepLMI's author repository](https://github.com/Hhhzj-7/DeepLMI) documents RNA-FM representations, graph modeling, blind lncRNA/miRNA/both tests, and independent testing. RNA-FM plus a GNN and cold-start evaluation is already a close precedent.
- [MiRInter-Trans, 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC13268801/) predicts miRNA interactions using sequence representations. It is a relevant sequence comparator on compatible pair types.
- [RIME, Nature Communications 2026](https://www.nature.com/articles/s41467-026-68356-w) uses contextual nucleotide embeddings and contact windows for duplex prediction, with evaluation across experimental sources. Its main cohort excludes small RNAs, including miRNAs and snoRNAs. It is not automatically a direct comparator for every NPInter pair.
- [CheRRI, 2024](https://academic.oup.com/gigascience/article-pdf/doi/10.1093/gigascience/giae022/60705088/giae022.pdf) already assesses putative interaction sites using experimental interactome data. A site-classification head is not a new problem by itself.

Comparisons must use a common eligible endpoint and candidate universe. Published scores from unlike cohorts cannot establish our improvement.

## A. Predictions that survive the loss of an entire experiment

**Working title:** *Source-group robustness for scientific knowledge-graph prediction.*

**Plain-language question.** If one experiment is unreliable or unavailable, which predicted interactions still have useful support? Removing one experiment can change many edges together, including copies imported by several databases.

**Proposed technical object.** Construct a graph from evidence witnesses, each linked to an underlying experiment where known. An edge supported by two independent experiments remains available when one is removed. Copies of one experiment are the same witness. Define an admissible family of failures: at most a specified number or cost of source groups, with a separate case for incomplete lineage. Learn a predictor against these coupled changes and bound its ranking margin under every admissible failure.

A first formulation is a fixed-parameter margin bound:

`lower_margin(q, r) = min over admissible source failures F of [score(q, G without F) - score(r, G without F)]`.

This certifies an ordering only if the bound is positive. It does not certify biological truth. A practical algorithm must exploit the overlap between source groups and the graph's dependency structure to avoid enumerating every failure combination. The interesting contribution would be substantially tighter or faster bounds than generic edge-budget certificates, alongside training that preserves useful prediction quality. This formulation is a design target, not a proved result.

**Nearest prior work and novelty boundary.** [Provenance Semirings, PODS 2007](https://www.cs.ucdavis.edu/~green/papers/pods07.pdf) already formalizes evidence lineage. [RGIB, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/435986a8cc3e0667648df5d1c2d55c83-Abstract.html) handles noise affecting both graph inputs and link labels. [Group DRO](https://arxiv.org/abs/1911.08731) optimizes worst-group losses. [Collective graph certification, ICML 2024](https://proceedings.mlr.press/v235/lai24a.html) already exploits shared perturbations. [HDiff, Findings of EMNLP 2025](https://aclanthology.org/2025.findings-emnlp.391/) addresses structured noise in hyper-relational graphs. [RKGE, ESWC 2026](https://borg.kaust.edu.sa/publications/robust-knowledge-graph-embedding-denoising) includes embedding-space robustness certification. [Kelpie](https://www.andrearossi.io/introducing-kelpie/) explains predictions through influential facts.

Therefore, neither robustness, structured noise, certificates, nor evidence deletion is new in isolation. The candidate gap is **ranking under overlapping, lineage-defined source failures with alternative surviving witnesses**. It needs a technical result beyond putting papers into groups and running existing DRO or deletion explanations. This audit did not establish that an existing method already covers that exact formulation, but it remains an open priority question.

**Why it differs from our failed pilot.** The old method tried to infer capture probabilities and improve average AP. This method asks how much a decision depends on a small set of evidence sources, without estimating a latent capture propensity.

**Decisive experiment.** First freeze a predictor and evaluate source removal at inference, then separately evaluate robust training. Use held-out publication/experiment targets. Compare deduplicated ERM, source dropout, edge dropout matched for removed-edge count, regularized group DRO, RGIB, and applicable certificate/explanation methods. Include a sequence-only model: it is automatically invariant to graph deletion and exposes trivial robustness. On small graphs, enumerate failures to check bound soundness; on larger graphs, measure tightness and runtime. Report useful correctly recovered positives with certified ordering, clean retrieval, worst-case retrieval, and certificate coverage jointly.

**Critical scope rule.** A frozen-model certificate does not erase information learned from a deleted training source. Claims about training-source removal require retraining or a separately justified unlearning analysis. Do not label inference perturbation as protection against contaminated training labels.

**Feasibility and stop rule.** The existing evidence ledger is useful, but a PMID is not automatically an independent experiment. Audit underlying accessions and evidence overlap first. Stop if lineage is too incomplete, certificates are nearly always vacuous, or source dropout/group DRO matches the proposed method at the same clean quality and cost. If the sequence-only control wins, the graph-dependent method has not justified its complexity.

**Assessment:** first choice for project fit; moderate unresolved novelty risk; substantial algorithmic work required.

## B. Ranking interactions without pretending observation bias is known

**Working title:** *Partially identified discovery ranking in positive–unlabeled scientific graphs.*

**Plain-language question.** Which recommendations remain reasonable when we do not know how strongly research attention favors some RNAs over others?

**Proposed technical object.** Separate a true endpoint `Y` from its recorded-positive indicator `O`. Under clean positive labels, let `eta(x) = P(Y=1|x)` and `e(x) = P(O=1|Y=1,x)`. Then `P(O=1|x) = eta(x)e(x)`. The product alone generally does not identify its factors. Instead of fitting a single allegedly correct `e`, define externally justified bounds or a sensitivity family for it. Return stable pairwise orderings, or a budget-K shortlist that maximizes its worst-case expected true-positive count across the resulting joint uncertainty set.

The hard part must be **coupled uncertainty**: one source-selection mechanism changes many related pairs together. Independent intervals followed by sorting lower bounds are an essential baseline, not enough for a new paper. A defensible contribution could characterize when source overlap identifies rankings even though probabilities remain unidentified, and give an efficient algorithm for the cases that remain ambiguous. Whether useful assumptions permit such a result is unresolved.

**Nearest prior work and novelty boundary.** Kato et al. already study partial identification and posterior ordering under selection bias ([paper](https://openreview.net/pdf?id=rJzLciCqKm), [author explanation](https://masakat0.github.io/papers/pu-learning-selection-bias.html)). Bekker and Davis already relax constant labeling propensity. [Robust conformal sensitivity analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC9963599/) already considers uncertainty over selection assumptions in another setting. [Marandon, TEST 2024](https://link.springer.com/article/10.1007/s11749-024-00934-w) already addresses link discovery with FDR control. [Du et al., 2026](https://arxiv.org/html/2507.07025v2) covers unstructured missingness under an explicit assumption that the missingness pattern is independent of the network. Its guarantee does not cover arbitrary outcome-dependent observation simply because missing rates are unknown.

Thus neither PU learning, partial identification, nor conformal link selection is new. The surviving opportunity concerns graph-coupled selection uncertainty and useful robust decisions under weaker, stated assumptions. If existing partial-identification methods directly solve it, this is an application paper rather than the intended general methods paper.

**Why it differs from our failed pilot.** The old pilot supplied a class prior and simulated independent capture channels. This proposal exposes the uncertainty in those assumptions and asks which decisions survive it. It does not promise a more accurate estimated propensity.

**Decisive experiment.** Use synthetic networks with known biological labels and controlled source dependence for mathematical validity and regret, then evaluate rankings against genuinely independent assay outcomes where available. Hold the predictor fixed first. Compare nnPU, selection-biased PU, propensity weighting, ordinary lower-bound sorting, and standard robust ranking. Sweep prespecified observation-bias families and prevalence ranges. Report utility versus assumption strength, ranking reversals, and empty or uninformative outputs. Add a second domain with documented observation processes before claiming generality.

**Critical scope rules.** A balanced positive/unlabeled case-control sample does not identify the population recorded-positive probability without sampling correction. The lower-bound identity is not a calibration theorem. Unrestricted observation bias yields weak or vacuous conclusions; assumptions must come from independent information, not test-set tuning. Assay non-detection is not necessarily biological noninteraction. FDR guarantees would be a separate result requiring appropriate labels and assumptions; they are not automatically obtained from robust rankings.

**Feasibility and stop rule.** Start with a small identifiability example and a proof/counterexample before training a new model. Stop if useful bounds require implausibly precise propensities, if all recommendations become indeterminate, or if simple interval sorting performs equivalently. Without independently informative outcomes, limit the empirical claim to simulation and observed-positive recovery.

**Assessment:** strongest theory-oriented alternative; highest risk of uninformative guarantees and insufficient validation data.

## C. Spend computation where it improves a whole batch of predictions

**Working title:** *Adaptive computation with shared costs for relational prediction.*

**Plain-language question.** With a fixed GPU budget, should the system encode another region of one long RNA, evaluate a particular RNA pair more deeply, or stop? Computing one RNA representation may help many pairs at once.

**Proposed technical object.** Model available computations as a dependency graph. An RNA-window embedding is reusable across incident candidate pairs; a pairwise contact computation may require two such embeddings. Costs depend on what is already cached. Optimize the quality of the final batch ranking, with decisions based on the evidence already computed. The technical target is a policy that handles both shared reuse and complementary prerequisites, where a single expensive feature may be useless until a second one is acquired.

This could justify a new optimization or approximation result for a defined problem class, or a learned value-of-computation method with a demonstrable advantage over strong policies. Writing an RL controller or applying uncertainty sampling to windows is insufficient. Diminishing-return assumptions must be proved or tested; complementary prerequisites can violate them.

**Nearest prior work and novelty boundary.** [Thahir et al., 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3504800/) already applies active feature acquisition to PPI prediction. [Ramanan et al., 2023](https://ml-research.github.io/papers/ramanan2023codscomad.pdf) considers acquiring relational features. [Classification with costly features in hierarchical deep sets, 2024](https://link.springer.com/article/10.1007/s10994-024-06565-4) handles structured costly observations. [Learning to select computations, UAI 2018](https://www.auai.org/uai2018/proceedings/papers/269.pdf) already learns computational allocation. RIME already uses sequence/contact windows.

The possible gap is consequently narrow: **batch ranking with shared, cached, prerequisite-dependent computations**, rather than generic active acquisition or windowed RNA encoding. An explicit reduction to an existing acquisition problem is a serious novelty threat and should be sought first.

**Why it differs from our old active-verification idea.** Actions reveal computational features, not hidden biological labels or correct identities. Costs can be measured on hardware. But the same simple-grouping failure mode remains relevant, so the prior negative control must directly influence this design.

**Decisive experiment.** Establish that a more expensive predictor has a worthwhile accuracy advantage on a relevant cohort before learning any policy. Compare prefix-only prediction, uniform windows, all windows, cheap candidate screening plus a fixed expensive reranker, per-pair adaptive computation with ordinary caching, degree/group-size scheduling, and a reusable-computation greedy policy. Every baseline receives the same cache implementation and raw inputs. Measure AP or held-out-positive retrieval versus measured wall-clock/GPU time, including policy overhead, data movement, and feature computation. Report one-off inference and repeated-query amortization separately.

Use a small exhaustively solvable instance for policy regret and a realistic large candidate batch for scaling. Ablate reuse, prerequisites, and partner-dependent utility one at a time. Include a second relational task if targeting a broad AI contribution.

**Feasibility and stop rule.** The project already has sequence data and encoder work, but full-window mean pooling did not consistently help. A richer pair-conditioned computation may help, but that has not been measured. Stop if expensive inference adds no useful quality, if a cached two-stage cascade matches the frontier, or if the gain vanishes after controller overhead. Do not inflate savings by denying caching to baselines.

**Assessment:** most accessible alternative for a compute-focused project; high prior-art overlap and a mandatory value-of-extra-computation gate.

## D. Predict disruption and rescue, rather than only an existing edge

**Working title:** *From observational RNA graphs to generalization across interaction perturbations.*

**Question.** Can a model predict the responses of four related sequence pairs: original/original, mutant/original, original/mutant, and mutant/mutant? A useful model should distinguish mutations that disrupt a measured interaction from compensatory changes that restore it, under a specified assay and context.

**Prior-art collision.** [CopomuS, 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7311995/) already ranks compensatory mutations with IntaRNA and evaluates experimental examples. [SilentMutations](https://pmc.ncbi.nlm.nih.gov/articles/PMC7172452/) already proposes disruptive and compensatory changes. [RNA mutational-effect learning, 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9421044/) predicts higher-order mutation outcomes in an RNA enzyme. Therefore, mutation scoring or rescue design alone is not new.

**Candidate contribution.** Learn transfer from an observational interaction graph to a scarce intervention-response task, with a representation/objective that separates wild-type network popularity from sequence-pair response. Test whether graph supervision improves transfer to unseen interaction families over sequence and thermodynamic predictors. A simple auxiliary loss or synthetic complementarity regularizer is unlikely to clear the novelty bar.

**Decisive test.** Collect measured four-condition outcomes, including failed rescue designs, not only published successful examples. Hold whole parent pairs, homologous families, and experimental sources together. Compare IntaRNA/CopomuS, a sequence predictor, that predictor with graph supervision, and matched shuffled graph supervision. Evaluate assay-normalized response prediction and four-condition ordering; do not mix heterogeneous response scales without an explicit model.

**Stop rule.** Stop if there are insufficient independent measured outcomes, if the apparent gain disappears under family-held-out evaluation, or if training labels and evaluation truth both come from the same thermodynamic simulator. Synthetic rescue data can test software behavior; it cannot establish biological understanding. Rescue failure alone also need not disprove physical pairing because mutations can affect accessibility or other mechanisms.

**Assessment:** meaningful biological alternative, but lower near-term feasibility and a weaker direct fit to the current NPInter labels. More promising with an experimental collaborator; no such collaboration is assumed.

## E. Separate experimental detection from biological context

**Working title:** *Identifiable transport across assays in scientific relationship prediction.*

This refines the earlier association-to-duplex proposal. It is not a fifth wholly independent invention.

**Question.** Can a predictor separate a change in the assay from a change in the cell state, so that transfer targets a well-defined biological or assay endpoint?

**Prior-art collision.** [Lu and Leslie, 2016](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005026) already combine duplex prediction with shared/context-specific AGO preferences. RIME already tests across experimental sources. [The 2023 protein–RNA benchmark](https://pmc.ncbi.nlm.nih.gov/articles/PMC10516373/) demonstrates protocol and cell-context effects. Multitask heads, context embeddings, and a new assay split are therefore insufficient.

**Candidate contribution.** Specify a measurement model with crossed assay-by-context observations or justified anchors, characterize which latent endpoint is identifiable, and predict the held-out assay/context combinations. Assay and cell line cannot be disentangled from data where each assay appears in only one cell line without additional restrictions. This is a feasibility condition, not something an adversarial loss fixes.

**Decisive test and stop rule.** Inventory paired measurements and metadata first. Compare pooled training, assay-specific models, multitask learning, and transfer baselines with equal data. Evaluate a prespecified outcome in held-out crossed cells. Stop if the required overlap is absent or if ordinary multitask learning suffices. Distinguishing direct from protein-mediated association requires evidence that supports that distinction; observational patterns alone cannot establish mediation.

**Assessment:** reserve option with a serious identifiability and data burden.

## What I would reject as primary IJCAI pitches

1. Another RNA-FM/GNN/attention combination without a new capability and a strong common-cohort comparison.
2. A provenance-weighted PU loss whose justification is duplication invariance alone.
3. Hierarchical abstention relabeled as molecular specificity without resolving the direct HSC overlap.
4. Active verification compared only with random, score-first, or resolve-all-first policies.
5. A method advertised as calibrated biological discovery using random unlabeled pairs as verified negatives.
6. Full-length pooling, a newer encoder, or a temporal split as the entire contribution.
7. A claimed causal mechanism inferred solely from graph explanations or mutation scores.

## Shared experimental contract for any surviving direction

These are pre-experiment requirements, not experiments already performed:

1. Write one falsifiable primary hypothesis and one minimum meaningful effect before test access. A: better useful robustness than source dropout/DRO; B: better valid decisions under bounded bias than ordinary partial-identification baselines; C: a better end-to-end quality/cost frontier than cached cascades; D/E: transfer beyond matched sequence/multitask controls.
2. Hold data, candidate universe, predictor capacity where relevant, tuning effort, compute accounting, and evaluation code constant. First isolate the decision rule on frozen scores where possible; separate predictor changes from policy changes.
3. Audit usable cohort sizes, missing metadata, independent sources, and required labels before setting a run matrix. The existing ledger's 4,776 eligible provenance-backed positive pairs are not 4,776 independent experiments.
4. Freeze new development/validation/test allocations by evidence group. Keep all copies, aliases, both orientations, and shared experiment accessions together. Add a distinct family/entity-held-out evaluation when the claim requires it. Prevent target labels from entering topology or source-derived features.
5. Choose split ratios from source-group counts before scores and record actual counts. A connected evidence component may make balanced fractions impossible. Existing inspected partitions are development evidence, not a fresh confirmation set.
6. Prespecify the endpoint, candidate eligibility, negative/unlabeled protocol, and primary metric. AP against observed/unlabeled labels is not population precision. Later publication recovery is an observation endpoint, not proof of biological truth.
7. Use at least three initialization seeds for feasibility and five for a fuller comparison if justified by pilot variability. More seeds do not replace independent biological sources. Determine confirmatory sample size and practical thresholds using development data.
8. Report paired uncertainty at the independent experiment/source level and sensitivity to shared RNA families. Overlapping split seeds do not create independent datasets; few large groups limit inferential claims.
9. Include the simple baseline most likely to explain the mechanism: source dropout for A, interval sorting for B, cached grouping for C, thermodynamic predictions for D, and multitask learning for E. Report null outcomes and computational costs.
10. Save YAML configs, input hashes, evidence mappings, source dates, split manifests, predictions, logs, checkpoints, exact commands, environment, summary.json, and links_report.txt under a new results/runs/<run_name> directory. Preserve prior studies. Follow RNA-FM coverage, seed, logging, testing, and raw-data rules when implementation begins.

## First decision, before another large run

For A, inventory source lineage and implement an exact small-graph reference calculation. Determine whether a conventional source-dropout model and a sequence-only predictor already explain the available performance. Only proceed to scalable bounds and a larger training study if the source-level problem is both real and computationally nontrivial.

For B, write the observation model and construct two observationally indistinguishable worlds with different rankings. Identify what additional assumption/data eliminates the ambiguity. If no defensible assumption does, reject the promise of reliable ranking.

For C, compare cheap and expensive inference on development data with equal caching. If no meaningful quality/cost tradeoff exists, do not build an acquisition policy.

My current choice remains **A**, with **B** if the desired contribution is statistical theory and **C** if measured computational efficiency is preferred. D and E should remain conditional on a data inventory. None warrants a fresh large GPU matrix on the strength of an appealing title alone.

## Representative search trail and remaining audit work

Queries included: RNA-RNA interaction prediction 2025/2026; hierarchical selective classification conformal prediction; knowledge graph identification; positive unlabeled partial identification; selection-biased PU learning; conformal link prediction FDR; conformal sensitivity analysis; provenance source dependence; robust link prediction bilateral edge noise; collective certified graph robustness; source deletion knowledge graph; noisy hyper-relational link prediction; active feature acquisition shared/relational costs; adaptive computation link prediction; rational metareasoning; RNA compensatory mutation prediction; RNA assay transportability; and exact-title follow-ups for the closest papers.

Before asserting methodological novelty in a submission: compare the final algorithm and assumptions line by line with the closest cited methods; inspect their supplements and code; extend backward/forward citation searches around that exact formulation; verify a second appropriate dataset; and repeat the recent-literature search at manuscript freeze. The current audit supports choosing a research question, not writing “the first method” in an abstract.
