# Novelty decision and five replacement research hypotheses

> November 7 correction: the Liang et al. Cas13 paper cited below (PMC11682925) is retracted; exclude it from eligible evidence. Retraction notice: https://pubmed.ncbi.nlm.nih.gov/41344327/. The separate Montero CasRx study remains an eligible source, but its supplementary CasRx and CRISPRi tables have no common cell lines. The latest execution status and all limitations are preserved in `PROJECT_HANDOFF_2026-11-07.md`; the earlier recommendation to prioritize matched intervention prediction is therefore superseded for this particular source combination.

Literature search recorded November 4, 2026; report finalized November 5, 2026. User instruction: audit the compositional RNA-binding proposal; search for five alternatives only if it fails. **Decision: FAIL AS SPECIFIED. The replacement search was undertaken only after that decision.**

This is a literature and contribution-design audit, not a new experiment. No replacement idea below has passed empirical testing or established global novelty. The existing KG and course deliverable remain valid independent of these research bets.

## 1. Decision on the compositional proposal

The reviewed proposal is [the saved composition brief](rna_compositional_direction_20261104.md), specifically: transfer shared sequence-interaction factors to engineered miRNAs, model alignment alternatives and residual couplings, and evaluate withheld chimeras/shifts.

**Passing criterion.** A proposal needs a concrete technical distinction from the closest methods, an evaluation that can isolate that distinction, and no located precedent that already subsumes the distinction. A promising dataset or an untested improvement objective is insufficient. Passing would still be provisional, not proof of worldwide priority.

**Finding A: the biological intervention and modularity argument are already central to the originating study.** McGeary et al. construct reciprocal seed/3-prime chimeras and shifted guides, examine component-specific preferences, and fit pairing/offset/mismatch models. Their methods compare additive, multiplicative and multiplicative-plus-constant forms. This directly overlaps the proposed biological motivation and factorization. [eLife 2022, Results around Figure 6 and model-fitting Methods](https://elifesciences.org/articles/69803).

**Finding B: learning quantitative recognition from sequence is established.** The 2019 biochemical-targeting study already combines measured affinities, a CNN and a biochemical repression model. scanMiR makes this framework usable for target prediction. A new backbone, quantitative head, or RNA application is not the missing contribution. [McGeary et al., 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC7051167/), [scanMiR](https://academic.oup.com/bioinformatics/article/38/9/2466/6533438).

**Finding C: the suggested model ingredients do not establish a new method.** MAVE-NN learns genotype-to-phenotype maps with experimental nonlinearities and supports thermodynamic maps. MoCHI extends mechanistic fitting to multiple phenotypes and pairwise/higher-order couplings. Summing alternative RNA-binding states also has longstanding thermodynamic precedents. [MAVE-NN](https://link.springer.com/article/10.1186/s13059-022-02661-7), [MoCHI](https://link.springer.com/article/10.1186/s13059-024-03444-y), [RNA-RNA binding thermodynamics](https://academic.oup.com/bioinformatics/article/22/10/1177/236620).

**Finding D: a compositional split alone does not rescue the methods claim.** mRNABench already investigates compositional generalization in RNA representations. It does not establish that our exact two-molecule chimera split has been run, but it rules out presenting compositional evaluation itself as new. [mRNABench primary preprint](https://www.biorxiv.org/content/10.1101/2025.07.05.662870v1).

**Precise verdict.** The proposed ingredients are covered, and the brief leaves the crucial new representation/learning constraint unspecified. Therefore it fails promotion to an active IJCAI methods proposal. We did **not** establish that an earlier paper ran the exact proposed zero-shot protocol. We did **not** test predictive failure. A sharply specified new algorithm could reopen the question, but we will not continue investing based on the current pitch. The downloaded tables remain reusable assets.

Claim classifications: public data availability **SUPPORTED WITH CAVEAT** by local download/hash receipts; a novel method **UNVERIFIED**; treating this as already novelty-qualified **UNSUPPORTED**; superior transfer performance **UNVERIFIED**. The decision to stop is a research-prioritization judgment, not a theorem of impossibility.

## 2. Five alternatives

These change the scientific target rather than renaming the retired source robustness, PU ranking, computation allocation, identity verification, mutation rescue or assay/context proposals. Each has existing close precedents; the narrow gap and rejection condition are explicit. New-source availability below means an official paper/repository was located, not that raw files were downloaded and audited in this turn.

### Idea 1 — Predict the consequence of removing the RNA versus silencing its locus

**Question.** Can we predict when a phenotype attributed to a lncRNA persists under RNA-targeting perturbation, and when it instead reflects transcriptional or neighboring-locus disruption?

**Proposed technical object.** An intervention-aware graph response model with distinct nodes for genomic loci, transcripts and nearby genes. CRISPRi and Cas13/CasRx act on different parts of that graph. Share the transcript-mediated component across interventions while explicitly modeling local genomic interference and reagent efficacy. The target is an intervention-dependent outcome difference, not merely whether a lncRNA is essential. Identification assumptions and uncertainty must be stated; modality disagreement alone does not identify mechanism.

**Data lead.** The 2024 CasRx pan-cancer study provides RNA-targeting screens, supplementary tables and ENA project PRJEB60776. Separate transcriptome-scale Cas13 screens examine lncRNAs and neighboring coding genes. Older CRISPRi screens provide a candidate comparison resource. Exact matching of loci, cell lines, endpoints, exposure and knockdown remains unverified. [CasRx primary study](https://www.nature.com/articles/s41592-024-02190-0), [Cas13 study](https://pmc.ncbi.nlm.nih.gov/articles/PMC11682925/), [CRISPRi study](https://pmc.ncbi.nlm.nih.gov/articles/PMC5394926/).

**Closest objection.** Distinguishing locus effects from RNA effects is known biology, and the Cas13 study already investigates neighboring-gene confounding. A 2026 preprint directly compares CRISPRi/CasRx performance, reversibility and isoform resolution. Neither the comparison nor its biological motivation is new. The potential methods gap is generalization to an unmeasured intervention at a held-out locus through explicit intervention semantics, beyond ordinary multitask learning and genomic-distance controls. [Comparative preprint, May 2026](https://www.biorxiv.org/content/10.64898/2026.05.13.724469v1).

**First falsification test.** Before fitting, inventory genuinely matched locus/cell/phenotype pairs with efficacy controls. If adequate matches exist, hold out whole loci and a study; compare expression/TSS-distance/neighbor-essentiality regression, a modality-conditioned predictor, and the structured model. Measure error in intervention contrasts and direction agreement, not agreement of raw screen scales. Stop if matching is too sparse, efficacy differences explain the contrasts, or a simple neighborhood model suffices. A reasonable initial screening minimum is 50 matched loci in two cell contexts, subject to a precision assessment before freezing the protocol.

**KG role.** Strong but requires augmentation: preserve existing interaction evidence and add genomic/transcript relationships from authoritative annotations. Existing unsigned RNA edges are not causal regulatory paths. Include no-KG, degree-only and randomized-graph controls.

**Assessment.** First feasibility priority because of project fit and an intervention endpoint. High data-matching and identification risk; novelty remains conditional on the precise model and existing causal/multitask methods audit.

### Idea 2 — Learn RNA group contacts that cannot be explained by pairwise contacts

**Question.** Can a model predict reproducible co-occurrence of three or more RNAs after accounting for every constituent pair, abundance and cluster size?

**Proposed technical object.** A conditional model of observed molecular sets with a fitted pairwise reference distribution and a regularized higher-order residual. Train and assess the residual on held-out experimental replicates, with nuisance marginals learned from training data. The intended contribution would be efficient inference and transfer of this residual under variable set sizes and incomplete molecular detection, with calibrated reference tests. Merely fitting a hypergraph neural network is not the contribution.

**Data lead.** RD-SPRITE records multi-molecule spatial clusters and includes higher-order RNA analyses; the originating work also uses conditional randomization. Those clusters are spatial co-occurrences, not proof of direct binding or stable molecular complexes. Species and assay matching must precede use of our human KG. [RD-SPRITE primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9115877/).

**Closest objection.** MATCHA/Hyper-SAGNN already predict multi-way chromatin contacts. Bayesian hypergraph reconstruction from pairwise networks also exists; maximum-entropy and higher-order reducibility analyses are established. Thus neither group prediction nor contrasting higher-order and pairwise structure is new. The candidate distinction must be a demonstrably improved inference procedure for residual multi-RNA contacts with explicit detection/marginal controls, not RNA relabeling of MATCHA. [MATCHA](https://pmc.ncbi.nlm.nih.gov/articles/PMC7299183/), [hypergraph reconstruction](https://www.nature.com/articles/s42005-021-00637-w), [higher-order reducibility](https://www.nature.com/articles/s41467-025-68273-4).

**First falsification test.** Reproduce the paper's conditional null and fit a pairwise maximum-entropy baseline before any neural model. Split entire libraries/replicates; keep all projections of a barcode cluster together. Test held-out log likelihood and reproducibility of preselected group enrichments. Compare MATCHA, generic set models and the new residual model with matched features. Stop if pairwise/abundance controls explain the signal or independent libraries cannot confirm it. Sampling one large cluster into many triples does not create independent observations.

**KG role.** Natural relational extension. Use compatible KG edges as an optional prior, keeping direct interaction evidence and spatial proximity as different relation types. The graph alone cannot identify unobserved hyperedges without assumptions.

**Assessment.** Second feasibility priority and the clearest graph-learning angle. High overlap risk; first demonstrate a reproducible residual that existing controls miss.

### Idea 3 — Separate direct oligonucleotide off-target effects from downstream responses

**Question.** When an antisense oligonucleotide changes many transcripts, which changes are due to unintended direct targeting and which are downstream effects of its intended perturbation?

**Proposed technical object.** Jointly fit a sequence-constrained sparse direct-effect component and a shared network response component across oligonucleotides aimed at the same target. Model dose through observed on-target suppression, with a separate reagent-specific component. Predict held-out reagent response curves and, where independent cleavage evidence exists, direct-effect attribution. The central difficulty is identifying two mechanisms that can generate similar expression patterns.

**Data lead.** CR-DGE profiles transcriptome responses across increasing gapmer concentrations and has GEO accession GSE293987 linked by its primary PubMed record. This supplies a prospective source for dose-response matrices. Matched reagents, time courses and direct-cleavage labels must be checked; a transcript decreasing with dose is not automatically a direct off-target. [Damle et al., 2025](https://pubmed.ncbi.nlm.nih.gov/41021289/).

**Closest objection.** DEMETER2 already separates intended gene and seed-associated off-target effects in RNAi screens. ASO specificity workflows already distinguish direct and secondary effects experimentally. Applying a residual model or a KG does not by itself exceed those precedents. The candidate distinction is transcript-resolved, concentration-dependent response decomposition with sequence/site constraints and an explicit identifiability result or validation under changed reagents. [DEMETER2 primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6214982/), [ASO specificity study](https://doi.org/10.1093/nar/gkx056).

**First falsification test.** Check whether enough independently designed reagents share intended targets and comparable dose ranges. Hold out entire reagents/targets rather than dose rows. Compare sequence complementarity, independent dose-response fits, a shared on-target factor model and a DEMETER-style adaptation. Evaluate prediction of whole held-out response curves. Evaluate mechanistic attribution only on separately verified direct effects; otherwise label it unresolved. Stop if the direct/indirect decomposition is nonidentifiable with available interventions, or generic factors explain the gain.

**KG role.** Potentially central as a constrained propagation prior, but the existing RNA interaction KG is neither signed nor complete enough to be a ready-made causal network. Any regulatory augmentation must have source-held-out controls and a no-KG comparison.

**Assessment.** A distinct inverse problem with a useful graph role, but more demanding labels and causal assumptions than ordinary efficacy prediction. No safety or clinical-performance claim is proposed.

### Idea 4 — Predict which molecule is degraded after an RNA interaction

**Question.** Conditional on binding, when does the interaction repress/degrade the target RNA, versus promote degradation of the miRNA itself, and can the model predict an outcome change under translation perturbation?

**Proposed technical object.** A joint outcome model for the two molecules, conditioned on interaction geometry and cellular intervention. Predict a quantitative response vector rather than forcing mutually exclusive classes: target repression and miRNA turnover need not be exclusive. Learn transition behavior under perturbations with mechanistic consistency constraints, and require these constraints to improve held-out interventions over an ordinary multi-output model.

**Data lead.** TDMDfinder has experimentally evaluated trigger predictions. A 2025 primary study tests how translation alters target-mediated miRNA decay and uses sequencing assays. These are leads for paired outcome/perturbation data, not a verified large training cohort. [TDMDfinder primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC8887481/), [translation/TDMD study](https://www.nature.com/articles/s41467-025-60374-4).

**Closest objection.** TDMD prediction already exists. The translation effect is already experimentally established. MIRNAPEX also links target-site availability/alternative polyadenylation to miRNA expression changes. A new classifier of known trigger geometry or adding expression is too close to existing work. The potential distinction is prediction of jointly measured outcome changes under unseen interventions, with a new transferable mechanism model rather than static trigger ranking. [MIRNAPEX, 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC13270998/).

**First falsification test.** Inventory paired target/miRNA abundance responses in matched perturbation conditions and separate binding evidence from outcome labels. Hold out whole guide families, trigger transcripts and studies. Compare TDMDfinder-like features, binding-strength plus expression models, and ordinary multi-output regression. Measure errors in both outcomes and perturbation contrasts. Stop if labels comprise only positive trigger anecdotes, matched outcomes are absent, or a simple geometry model explains performance.

**KG role.** Useful for typed, directed outcome relations and evidence tracking on compatible natural RNAs. Existing association edges cannot supply missing degradation labels. Add outcome edges only from experimental evidence.

**Assessment.** Biologically distinct from edge prediction and attractive if a paired-outcome cohort exists. Highest immediate label-scarcity risk; do not launch a large model from a small list of successful triggers.

### Idea 5 — Predict how transcription history changes RNA folding

**Question.** Can a learned dynamical model predict folding trajectories under a new transcription pause/elongation schedule, rather than only predict the final equilibrium structure?

**Proposed technical object.** Infer a compact latent folding-state model from partially observed nascent-RNA probing, with constrained transition rates and a measurement model. The candidate technical challenge is transferring a learned state representation and rate corrections across sequence families and schedules while preserving probabilities and physical constraints. A generic neural ODE, recurrent network or differentiable energy layer is insufficient novelty.

**Data lead.** Cotranscriptional SHAPE-Seq and later systematic probing measure reactivity as nascent transcript length changes. Data-guided reconstructions and public implementations exist. Length-indexed measurements are not single-molecule trajectories or a time series; schedule-transfer claims additionally require controlled pause/speed or time-resolved data. [Cotranscriptional SHAPE-Seq](https://pmc.ncbi.nlm.nih.gov/articles/PMC5497173/), [systematic probing, 2023](https://www.nature.com/articles/s41467-023-43395-9).

**Closest objection.** R2D2 reconstructs folding from experimental data. DrTransformer models cotranscriptional kinetic ensembles; StraD handles additional landscape exploration and trapped intermediates. The question of folding history itself is established. The possible gap is a learned, data-efficient and transferable dynamics inference method with validated schedule extrapolation, beyond these simulators and generic state-space learning. [R2D2](https://pubmed.ncbi.nlm.nih.gov/33453165/), [DrTransformer](https://pmc.ncbi.nlm.nih.gov/articles/PMC9889959/), [StraD](https://pmc.ncbi.nlm.nih.gov/articles/PMC12634414/).

**First falsification test.** Establish that the measurement protocol identifies the intended dynamical parameters; use simulator counterexamples with indistinguishable reactivity profiles as an identifiability check, not as empirical success. If adequate real data exist, hold out whole families and schedules. Compare equilibrium-prefix folding, DrTransformer, R2D2 in the appropriate reconstruction setting, and an unconstrained state-space model. Score held-out reactivities and experimentally supported transitions. Stop if only simulation transfers, if a fixed kinetic simulator matches it, or if the schedule endpoint is unmeasured.

**KG role.** Peripheral: the current interaction KG is not a folding-state transition graph. It can remain a separate evidence interface; do not manufacture a graph-learning claim to retain it.

**Assessment.** Broadest AI methods opportunity but the largest departure from our assets and highest modeling burden. Lower priority unless suitable schedule-resolved data are found.

## 3. What to prioritize, and what not to claim

Start with **Idea 1's matched-intervention inventory**. Idea 2 is the next candidate if the first has insufficient matched coverage. No agents or experiments were launched. Ideas 3 and 4 require stronger mechanistic labels; Idea 5 requires a different modeling stack and suitable dynamic data.

The recommended next action is a bounded data-and-baseline feasibility check, not implementing all five architectures. Freeze eligibility, a primary endpoint, baseline search budget, five stochastic initialization seeds, split manifests, uncertainty units and practical continuation thresholds before accessing comparison results. Replicate/site/reagent rows must not be mistaken for independent biological units. Keep new results in fresh config-driven run directories and retain null results.

Four ideas have plausible uses for the existing KG; the fifth has only a peripheral use. **None of the five is certified novel or empirically supported by this audit.** They are new, narrower questions with located precedents and rejection tests. If a candidate reduces to a straightforward application of those precedents, reject it as an IJCAI methods pitch even if its application is useful.

## 4. Audit scope and limits

The search followed biological synonyms, mechanism names and general methods precedents through November 4, 2026. It covered the composition proposal first, then intervention-specific lncRNA function, direct versus indirect oligonucleotide effects, higher-order contacts, post-binding outcomes and cotranscriptional dynamics. Primary papers, official repositories and accession references support the source facts. Reviews were used to find primary sources, not as evidence of an unoccupied gap. Preprints are identified as such; they can still negate a priority claim.

Depth is uneven: composition was checked at the methods/contribution level; replacements received an initial nearest-neighbor audit. Some publisher/PMC pages failed with redirects or challenges, so accessible primary extracts, author-hosted versions and PubMed records were used. New raw datasets and full implementations were not independently verified. No finite search proves absence of prior work. Most importantly, the replacement list is not five new passes through the same strict gate that the composition pitch failed.
