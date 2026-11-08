# Novelty audit: three research directions for the ncRNA KG

Audit date: November 3, 2026. Scope: a targeted literature and project-artifact review, not an exhaustive systematic review or a guarantee of priority. No new training or corrected-label evaluation was performed for this audit. These are proposed contributions, not established novel findings.

## Decision

Start with **Idea 1, an identity- and source-controlled discovery benchmark**. It is the most achievable course deliverable and supplies the evaluation needed for either methods extension. **Idea 2, prediction under unresolved molecular identity**, offers the most distinctive methods question but needs a real ambiguity dataset. **Idea 3, transferring association evidence to duplex prediction**, is the strongest biological question and carries the greatest data-curation burden. Do not attempt three full studies simultaneously.

The earlier suggestion that RNA-FM + a GNN + cold-start prediction would itself establish novelty was too broad. DeepLMI already covers that combination. RNA-KG v2.0 also demonstrates time-stratified prediction; adding a time split alone is insufficient.

## What already exists

- **RNA-KG (2024)** integrates coding/noncoding RNAs and biomolecular relationships from more than 60 databases. A unified ncRNA graph is established prior work. [Paper](https://www.nature.com/articles/s41597-024-03673-7).
- **RNA knowledge-graph analysis through homogeneous embedding methods (2025)** uses LINE/node2vec with classifiers for RNA-KG node and edge prediction. Generic KG link prediction is established. [Paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12150776/).
- **RNA-KG v2.0 (2026)** adds contextual properties, sequence attributes, multimodal prediction and a time-stratified example on its miRNA/disease-related view. Context, sequences, provenance and temporal testing individually are not new contributions. [Paper](https://doi.org/10.1093/nargab/lqaf194).
- **miRInter-Trans (2026)** uses RNA-FM sequence representations for miRNA–lncRNA, miRNA–miRNA and miRNA–snoRNA prediction. Its described input limit is 1,022 nt; its reported split procedure groups original interaction pairs. RNA-FM interaction prediction is already published. [Paper](https://doi.org/10.1093/bioadv/vbag073), [author-hosted PDF](https://air.unimi.it/retrieve/handle/2434/1231557/3293675/mirInterTrans_vbag073.pdf).
- **DeepLMI (2026)** combines RNA-FM/structure information for miRNAs, lncRNA representations and graph learning. It reports cold-start and independent testing; its repository includes lncRNA-, miRNA- and both-cold splits. It is a particularly close comparator for our miRNA–lncRNA subset. [Paper](https://doi.org/10.1093/bioinformatics/btag145), [code](https://github.com/Hhhzj-7/DeepLMI).
- **RIME (2026)** predicts RNA duplex interactions from sequence embeddings and contact windows, trains on psoralen-derived data, and tests other experimental datasets. Merely predicting sites, adding sequence windows or evaluating another assay would overlap substantially. [Paper](https://doi.org/10.1038/s41467-026-68356-w).
- **MBSTAR (2015)** already uses multiple-instance learning for miRNA target sites; **DeepLPI (2021)** uses it for lncRNA–protein isoforms. Neither multiple-instance learning nor isoform-aware modeling is new by itself. [MBSTAR](https://pmc.ncbi.nlm.nih.gov/articles/PMC4648438/), [DeepLPI](https://pmc.ncbi.nlm.nih.gov/articles/PMC7814738/).
- **AGO CLIP/CLASH multitask prediction (2016)** learns shared and context-specific sequence preferences. Assay/context multitask learning itself is established. [Primary paper](https://doi.org/10.1371/journal.pcbi.1005026).
- **RNA–RNA benchmarks (2017; 2025)** already compare interaction tools, including base-pair predictions against structural data. Our benchmark would need a different measured failure mode and useful reusable resource. [2017](https://doi.org/10.1093/bioinformatics/btw728), [2025](https://doi.org/10.1093/bioinformatics/btaf289).

These overlaps do not prove that any of those papers contains our exact proposed experiment. Conversely, not finding an exact match is not proof of novelty. No published scores were compared numerically with ours because cohorts, labels and splits differ.

## Current-project claim audit

- **SUPPORTED WITH CAVEAT — Internal pairing gain.** Saved means in `completed_experiments/rna_cold_training/audited_results.json` give genuine-minus-unary AP gains of 2.696, 1.891 and 1.846 percentage points. These are three overlapping internal partitions; the original test had been inspected. They are not external confirmation and await corrected-label evaluation.
- **SUPPORTED WITH CAVEAT — Known-source flags among candidates.** `completed_experiments/rna_novelty_audit/source_audit_summary.json` records 94 raw-source flags among 3,595 unique pilot pairs, two further identity-quarantined pairs, and 3,499 unmatched pairs. The 94/3,595 fraction is approximately 2.61%, but it is a flag rate in a selected candidate pool, not a dataset-wide error rate. Ambiguous alias matches require adjudication.
- **UNSUPPORTED — A verified new biological interaction.** None has been established. CTD-2651B20.6–miR-106a has prior source evidence; unmatched pairs remain hypotheses.
- **OVERSTATED — Novel architecture from RNA-FM + GraphSAGE + seed features.** Components and closely related combinations exist. A specific new capability and controlled comparison are required.
- **UNVERIFIED — Source corrections change model rankings.** No corrected-label rerun has measured this. Performance could increase, decrease or remain stable.
- **UNVERIFIED — Any of the three ideas is globally novel.** They are defensible candidate gaps from this search, with explicit nearest precedents and rejection criteria below.

Project evidence: [novelty audit](rna_novelty_audit_results.md), [pairing report](rna_pairing_results.md), [cold training](rna_cold_training_results.md), [encoder comparison](rna_encoder_comparison_results.md). This review checked those reports and the two structured summaries above; it did not re-run checkpoints or independently recompute every historical metric.

## Idea 1 — Does the model discover interactions, or recover database mapping failures?

**Working title:** *Identity and evidence provenance reshape evaluation of ncRNA interaction discovery.*

**Question and hypothesis.** If accession aliases, duplicated source evidence and sequence-related RNAs are controlled, apparent discovery counts and/or method rankings will change relative to literal-ID evaluation. Measure this rather than assume scores must fall.

**Proposed new contribution.** A reusable ncRNA discovery benchmark that quantifies separately: identifier-induced known-positive contamination; replication of the same paper across databases; sequence/miRNA-family exposure; and genuine recovery of later or independent evidence. The distinctive result would be how these interact and affect conclusions across methods/resources. Fixing our own parser alone is not a research paper.

**Nearest prior work and boundary.** RNA-KG already includes provenance and temporal prediction; DeepLMI includes cold tests; RNA interaction benchmarks exist. The proposed gap is an experimentally measured, joint identity/source contamination audit for ncRNA discovery. This search did not establish that the exact package has already been evaluated, but full methods/supplement checks remain necessary.

**Minimum experiment.** Freeze a miRNA–lncRNA cohort and raw evidence ledger. Compare literal-ID handling versus conservatively reconciled IDs on the same candidate pairs and frozen scores first. Adjudicate matches; distinguish source evidence from confirmed eligible positives. Then retrain three methods: our fixed sequence/graph baseline, its pairing variant, and a reproducible close published comparator. Extend the paper version to both DeepLMI and miRInter-Trans plus an eligible RNA-KG embedding baseline. Preserve author split reproductions as separate tasks.

Use separate interventions for identity correction, paper deduplication and sequence grouping. Follow with a joint strict protocol, rather than attributing the joint effect to one cause. A different database is not independent if it repeats the same publication or interaction.

**Evaluation.** Report adjudicated contamination fractions, AP against fixed observed/unlabeled labels, paired AP changes, ranking agreement, and recovery of withheld positives at K=20 and 100 over a declared candidate universe. Later-confirmation yield is not biological precision: an unconfirmed pair may still be real. Record earliest evidence dates across aliases, not database ingestion dates.

**Falsification / stop condition.** If independent resources show negligible contamination and model rankings/discovery yields remain stable within uncertainty, the proposed distortion hypothesis fails. Publishable scope would then depend on an unusually useful benchmark, not a claim of widespread inflation. Do not generalize our local 94 flags to other databases or papers.

**Course deliverable.** An evidence ledger, corrected benchmark, a before/after comparison figure and an explorer that shows why a candidate is already known, uncertain, or eligible for follow-up. A repaired end-to-end evaluation is useful even with a null result.

**Paper expansion.** Demonstrate the phenomenon across at least two independently processed resources and several representative models; release stable identifiers, split manifests, admissible redistributable evidence and reproducible evaluation.

**Effort estimate.** Approximately 1–2 weeks for a bounded course pilot; 4–8 weeks for a broader paper study, assuming accessible source metadata and comparator code. These are planning estimates, not measured runtime or guaranteed acceptance.

## Idea 2 — Predict interactions while admitting uncertainty about which RNA is represented

**Working title:** *Molecular-identity uncertainty in ncRNA knowledge-graph link prediction.*

**Question and hypothesis.** If a model propagates uncertainty over defensible precursor/mature-arm and gene/transcript mappings, it will reduce wrong molecular-specific claims at matched prediction coverage compared with choosing one mapping, without sacrificing useful retrieval on resolved pairs.

**Proposed new contribution.** Represent the ambiguity explicitly and output both an interaction score and its stability across plausible identities. Permit a gene- or precursor-level claim while abstaining from an unsupported arm/transcript claim. Our `MI0000113` example motivates the problem: a precursor accession cannot by itself specify the 3p mature arm.

**Nearest prior work and boundary.** MBSTAR already marginalizes unknown sites and DeepLPI handles protein isoforms; entity resolution is established. The proposed contribution is propagation and evaluation of *identifier-to-sequence uncertainty* through ncRNA KG prediction, with selective molecular-level claims. It is not simply an isoform model or a new name for multiple-instance learning.

**Minimum experiment.** Build an independently curated set of resolvable and genuinely ambiguous records using versioned registries, exact sequence checks and original evidence. Keep verified biological isoforms distinct from competing annotation hypotheses. Hide the correct mapping for a controlled stress test, but evaluate natural ambiguous records separately; synthetic corruption alone is insufficient for the paper claim.

Freeze one predictor and compare: canonical/first mapping; best-scoring mapping; mean across mappings; discard ambiguous records; ensemble-uncertainty abstention; and an identity-aware set-valued score with abstention. Only after this isolates mapping effects, test end-to-end training. Without justified mapping probabilities, report score ranges over candidates instead of calling an arbitrary weighted mean a calibrated probability.

**Evaluation.** Use wrong-identity claim rate versus retained coverage; arm/transcript retrieval where independent truth exists; AP on resolved pairs; and sensitivity to mapping choice. Evaluate scores against known labels separately from biological probability calibration. Match candidate-set size, RNA degree, sequence length and mapping availability; otherwise the model may merely identify easy records. A model must not achieve apparent safety by refusing every prediction.

**Split.** Keep all aliases, arms and transcript alternatives of an entity in one split; group related miRNA seeds and sequence-similar targets. Obtain mapping truth independently of predicted interaction scores. Never assign an identity because it produces the desired prediction.

**Falsification / stop condition.** If simple ambiguity filtering or ensemble uncertainty achieves the same risk/coverage tradeoff, or if naturally ambiguous records lack independent adjudication, the specialized-model claim is unsupported. A few striking case studies are insufficient.

**Course deliverable.** A small curated ambiguity benchmark and a KG panel showing the possible identities, their scores, and the specificity of the claim the evidence permits.

**Paper expansion.** A sufficiently broad natural ambiguity set, method improvements beyond strong filtering/aggregation baselines, and external validation of resolved identities. This is the most distinctive methods direction here, but its data feasibility is unverified.

**Effort estimate.** 2–3 weeks for a course prototype; 6–10 weeks for a serious methods study, conditional on obtaining adjudicated examples.

## Idea 3 — Can broad association evidence improve prediction of independently observed duplexes?

**Working title:** *Evidence-aware transfer from ncRNA associations to RNA duplex prediction.*

**Question and hypothesis.** If broad association records are treated as weaker auxiliary supervision rather than pooled with duplex evidence, a predictor will recover more independently measured RNA duplexes at a fixed retrieval budget than both a pooled-label model and a duplex-only model.

**Proposed new contribution.** Learn when the broader KG helps a narrower biological endpoint. Separate duplex-supporting evidence, co-complex/proximity evidence, curated association claims and predictions. Use missing evidence as unknown, not as a negative label for another relation. A pair can have several evidence types. The target is recovery of assay-supported duplexes, not proof that an unobserved pair binds directly or only indirectly.

**Nearest prior work and boundary.** RIME already performs duplex prediction and cross-assay testing; AGO CLIP/CLASH multitask models already exist. The proposed difference is controlled transfer from a heterogeneous ncRNA association KG into a held-out duplex endpoint, measuring whether graph evidence adds value beyond a sequence/site predictor. A metadata field or two output heads alone would not suffice.

**Minimum experiment.** First recover pair-level assay/publication provenance and count usable ncRNA-containing duplex records. Consider released RIME/psoralen datasets and original experiments, auditing overlap with training sources and pretrained model supervision. This search confirmed published datasets exist, not that enough qualifying ncRNA pairs survive our filters.

Compare duplex-only training, naive pooled training, simple evidence weighting, and masked multi-output training with an auxiliary association task. Hold architecture and training budget constant. Compare with a suitable site predictor such as RIME and a thermodynamic reference such as IntaRNA on inputs each supports. Adaptation or retraining must be explicit; a pretrained comparator whose supervision includes the test data cannot be treated as an independent test.

**Evaluation.** Hold out entire publications/experiments, with a separate unseen-RNA analysis. Evaluate retrieval of independent duplex positives, AP under an explicitly matched unlabeled protocol, and site overlap only when coordinates are available. Audit expression, abundance, assay, species and cell-context confounding. Assay identity and target-edge evidence cannot be supplied as features that reveal the answer. Unmeasured pairs remain unlabeled; non-detection is not a verified noninteraction.

**Ablations.** Remove association supervision; shuffle auxiliary labels within matched strata; remove graph information; preserve relation counts while perturbing topology. Protein context is optional and would require its own matched/shuffled control, since our previous protein-context experiments were negative.

**Falsification / stop condition.** If duplex-only or simple weighted training performs equally well, the KG transfer claim fails. If there are too few independent experiments or assay and biological class cannot be separated, narrow the study to a descriptive evidence audit and do not claim transferable direct-binding prediction.

**Course deliverable.** An evidence-layered KG and a small controlled transfer experiment answering whether extra association data helps the duplex endpoint. The earlier pairing study's weak experimental-direct subset is motivation, not proof of a mechanism.

**Paper expansion.** Consistent improvement on independently held-out assays/publications, a clear definition of the biological endpoint, and preferably experimental follow-up of one identity-resolved prediction.

**Effort estimate.** 3–5 weeks for a pilot; 8–12+ weeks for a paper study. The main risk is evidence mapping and eligible sample size, not GPU availability.

## Shared experimental contract

1. Register a versioned YAML and a written hypothesis before new test access. Treat all previously inspected partitions as development evidence.
2. Keep data, eligible candidate pairs, preprocessing, model capacity (where comparable), optimization budget, selection metric and hardware/software conditions matched. Record justified differences for published architectures.
3. Use fixed seeds 11/23/37 for the course pilot and five initialization seeds for paper comparisons if affordable. Initializations measure optimization variability; they do not create independent biological datasets.
4. Construct a source-grouped train/validation/test allocation, targeting 70/15/15 by eligible evidence count, with deterministic seed 20261103 and reported actual counts. Assign a multiply sourced pair to one partition or quarantine it; remove duplicate evidence and supervised targets from all training topology. Also construct a separate entity/family-grouped challenge. Report overlap rather than calling different splitting objectives equivalent.
5. For a temporal extension, choose cutoffs using date/size metadata before scores. Freeze topology and all label-derived features at the cutoff. Distinguish current identity harmonization from historical information availability; encoder pretraining exposure is a separate limitation.
6. Never fit scalers, select hyperparameters, calibrate thresholds or select mappings on test labels. Use validation only. Check aliases, duplicate sequences, both edge orientations, source PMIDs and shared assay accession IDs for leakage.
7. Distinguish both-new and one-new RNA pairs, especially for graph-only methods with no inductive capability. Do not silently give held-out nodes their test neighborhoods.
8. Prespecify the primary comparison for each idea and report all named controls. Report AP prevalence and the unlabeled sampling scheme; a sampled balanced test cannot establish whole-network precision.
9. Report per-source/per-entity performance and paired differences. Use resampling at the relevant independent publication/experiment unit and a separate RNA-family sensitivity analysis; do not treat correlated edges or overlapping split seeds as independent replicates. With too few groups, report descriptive uncertainty rather than strong significance claims.
10. Define a practical effect threshold on development data and check required sample size before locking the test. The pilot is a feasibility test, not automatically a powered confirmation. Do not choose the success threshold after observing results.
11. Save input hashes, source/licensing manifests, mapping decisions, configs, split IDs, predictions, checkpoints, environment, logs, `summary.json` and `links_report.txt` in a new run directory. Preserve historical results unchanged; do not commit raw data or large artifacts.
12. Before training, verify real feature coverage, including `rna_fm_used: true` for the RNA-FM branch. Follow repository seeding/logging conventions and run required tests for implementation changes.

## First decision checkpoint

Allocate the first 2–3 working days to Idea 1's data feasibility: adjudicate raw-source flags; inventory pair-level PMIDs/assays; reconstruct identity mappings; quantify surviving source- and entity-separated cohorts; and check published comparator inputs. Produce a go/no-go memo before committing to a large run matrix.

Then finish one course-sized study. If identity ambiguity is common and independently resolvable, extend to Idea 2. If sufficient independent duplex evidence exists, Idea 3 is an alternative paper direction. Neither extension is required to present the existing KG successfully in class.

Suggested professor wording: “The graph and baseline prediction tasks have close prior work. I propose studying a specific reliability gap: whether identifier ambiguity and duplicated evidence make apparent ncRNA discoveries unreliable, and whether explicitly modeling that uncertainty improves which predictions we can trust.”

## Search record and limitations

Search families included RNA/ncRNA KG and temporal link prediction; RNA-FM graph/cold-start models; RRI leakage, aliases and provenance; mature-arm/transcript ambiguity and multiple-instance learning; assay-specific/multitask and positive-unlabeled interaction prediction. Exact representative queries: `RNA RNA interaction prediction benchmark data leakage sequence similarity publication split miRNA lncRNA`; `miRNA lncRNA interaction prediction ambiguous isoform mature precursor uncertainty multiple instance learning`; `RNA RNA interaction prediction direct indirect assay aware multi task learning`; `RNA RNA interaction prediction positive unlabeled learning lncRNA miRNA`; `RNA interaction knowledge graph entity resolution uncertainty prediction`.

The search used public web indexing of publisher pages, PubMed/PMC, author repositories and primary preprints. Several publisher/PMC direct opens were blocked; indexed article sections and the author repository were used for bounded claims. Full supplementary materials and comparator implementations were not exhaustively audited. No absence claim is based on search silence. A search result dated 2027 (PMID 42955688) was excluded from the as-of-November-3-2026 prior-art conclusions because pre-cutoff availability was not established.

Before a submission, update the search, inspect the complete methods/supplements of the closest competitors, and explicitly test whether the proposed distinction survives. The current recommendation is based on feasibility and identifiable questions, not a promise of publication or three certified original inventions.
