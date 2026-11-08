# New direction: compositional generalization of RNA recognition

**Superseded by the subsequent novelty gate on November 4, 2026:** this proposal
fails promotion as currently specified. The ingredients overlap prior methods
and a distinct algorithm remains undefined. See
[the decision and five replacement hypotheses](novelty_gate_and_five_alternatives_20261104.md).
The original brief below is preserved as research history; no model was trained.

Decision date: November 4, 2026. Status: **recommended for a bounded feasibility pilot, not an established novel method or supported IJCAI claim**. No predictor was trained during this search.

## Recommendation

Investigate whether a model trained on natural miRNAs can predict the binding preferences of engineered miRNAs assembled from familiar sequence regions. The central question is whether learned interaction rules transfer when their components are recombined or repositioned.

This changes the scientific endpoint from database-edge recovery to quantitative recognition in controlled biochemical experiments. It avoids making another improvement claim on our repeatedly inspected NPInter partitions. It also gives us a meaningful low-cost baseline: reconstruct the published mechanistic prediction from training molecules before building a larger model.

The user prefers to retain the existing knowledge graph when useful, but permits a broader RNA direction. Retain the KG as the evidence and candidate-navigation layer. Its predictive contribution is a separate optional hypothesis; do not force it into the core method or rename a molecular structure graph as reuse of our existing KG.

## Why this candidate survived the search

The public study contains three natural guides and four engineered variants, including reciprocal seed/3-prime-region chimeras and positional shifts. Its authors already demonstrate modular effects and fit pairing/offset/mismatch models. Thus discovering modularity, using these variants, or fitting that same model would be replication, not our novelty. The opportunity to investigate is **predictive transfer to withheld combinations without fitting their responses**, with a method that improves on direct recombination of the established factors. [McGeary et al., eLife 2022](https://elifesciences.org/articles/69803).

The availability check is concrete. Downloaded eight affinity-estimate tables and two native-guide coefficient tables from [GEO GSE174715](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE174715). Metadata lists 56 sequencing samples and 94 supplementary files. Each downloaded table has an identifier, MLE, LowerCI and UpperCI. The eight affinity tables contain 258,675 data rows before filtering, including overlapping sites and a second let-7a purification. They represent seven guide sequences, not 258,675 independent biological experiments. Affinities are inferred from experimental counts, not individually measured dissociation constants for every row.

The inspected labels are relative affinity estimates, not organism-level interaction truth, expression effects or mutation-rescue outcomes. Site counts remain downloadable but were not downloaded in this inventory. No label-quality, site-reconstruction or split-coverage gate has yet passed.

## What could become the methods contribution

Working question: **Can reusable sequence-interaction factors predict recognition after their sequence context changes, while retaining the coupling terms needed when simple recombination fails?**

A candidate model would share functions of paired nucleotide identity, pairing position, mismatch and offset across guides; marginalize over permitted alignments; and learn only the additional couplings justified by training data. For example, a structured model can score alternative binding configurations and combine their contributions rather than compressing the entire RNA into one pooled vector. These are design ingredients, not newly invented techniques.

The potential technical contribution would have to be a specific transferable representation or learning constraint that succeeds on withheld compositions where the published factor model, comparable generic sequence models, and existing mechanistic-learning methods fail. A standard factor model plus a residual network is not sufficient by itself. Do not call fitted factors identifiable molecular energies without a separate argument.

This is related to the broad biological motivation of the retired mutation idea, but does **not** revive its claim: there is no KG-to-mutation transfer hypothesis, no four-outcome rescue endpoint, and no synthetic oracle substituting for experimental outcomes. The new object is generalization across measured sequence compositions.

## Novelty audit and hard objections

**Biochemical factorization is already known.** The originating paper is the strongest objection and first baseline. Target-specific coefficient files would leak held-out measurements; reconstruct transfer from native training guides only. Published figures are background knowledge, so this is a retrospective benchmark, not a prospective biological discovery.

**Sequence-based affinity and repression prediction already exist.** The McGeary 2019 CNN is a required quantitative comparator where its input and target definitions apply. scanMiR packages this biochemical prediction framework; a different encoder alone is not a contribution. [scanMiR, 2022](https://academic.oup.com/bioinformatics/article/38/9/2466/6533438).

**Modern miRNA predictors are strong competing explanations.** miRBind2 includes binding-site and repression predictors with released code/models; MiRformer predicts interactions and sites. Both must be considered on compatible inputs. Their classification or repression scores cannot be reported as calibrated affinity estimates without training-only calibration. Record model versions and training-data overlap before any zero-shot claim. [miRBind2 author repository](https://github.com/BioGeMT/miRBind_2.0), [MiRformer primary article](https://pubmed.ncbi.nlm.nih.gov/42412822/).

**Compositional evaluation in RNA is not new.** mRNABench already studies it for mRNA representations. Merely replacing a random split with a compositional split is not a sufficient general AI contribution. Our proposed distinction is measured two-molecule recognition with explicit engineered recombinations, not the concept of compositional testing. [mRNABench author repository](https://github.com/morrislab/mRNABench), [primary preprint](https://www.biorxiv.org/content/10.1101/2025.07.05.662870v1).

**Mechanistic networks and higher-order couplings are established.** MAVE-NN handles sequence-to-phenotype maps and measurement nonlinearities; MoCHI fits mechanistic and epistatic models, including RNA examples. Compare compatible additive and pairwise forms; sparse couplings, interpretability or a thermodynamic layer cannot be claimed as new alone. [MAVE-NN](https://link.springer.com/article/10.1186/s13059-022-02661-7), [MoCHI](https://link.springer.com/article/10.1186/s13059-024-03444-y).

**Verdict:** data availability is supported; experimental usefulness and methodological novelty remain unverified. This search found a testable question, not a clear priority claim. A full code/theorem comparison is still required if the pilot produces a signal. Seven guides from one study cannot establish broad molecular generalization.

## Other directions screened out

- **Popularity-free partner assignment.** Comparing two pairings of the same endpoints cancels additive endpoint scores, but conditioning away degree heterogeneity has a classical precedent in tetrad logit. Modern entity-balanced evaluation and training also directly address shortcut reliance. Useful control, weak standalone novelty. [Graham, Econometrica 2017](https://bryangraham.github.io/econometrics/downloads/publications/Econometrica_v85n4_2017/BSG_Econometrica_v85n4_2017.pdf), [UnbiasNet study, 2026](https://doi.org/10.1093/bib/bbag376).
- **A new RNA shortcut benchmark.** miRBench already targets miRNA frequency class bias, and negative-set construction has dedicated benchmarking. An additional balanced dataset alone is insufficient. [miRBench, 2025](https://academic.oup.com/bioinformatics/article/41/Supplement_1/i542/8199406), [negative-generation benchmark, 2024](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1012385).
- **Pair-conditioned long-RNA windows.** RIME already predicts duplex contact windows. We also lack a consistent advantage for our existing expensive window branch. A new pooling/attention block is a weak next investment. [RIME, 2026](https://www.nature.com/articles/s41467-026-68356-w), [local five-idea results](rna_five_ideas_results_20261104.md).
- **Generic RNA affinity prediction with language models.** There are already sequence/structure affinity methods, such as CoPRA and ZeroFold for protein-RNA binding. Changing the molecular pair type or attaching our KG does not itself establish novelty. [CoPRA author repository](https://github.com/hanrthu/CoPRA), [ZeroFold preprint](https://arxiv.org/abs/2603.23583).

These rejections concern the broad pitches, not every possible future contribution in those areas. The audit used primary papers, proceedings, author repositories and GEO. Some pages were inaccessible through browser retrieval; the GEO text endpoint was read directly. Search-result publication labels were not used as authoritative dates. This was a targeted audit, not a systematic-review claim.

## Bounded pilot plan

This is a design brief. Freeze the executable YAML, parser rules and split manifests after the data-eligibility inspection, before fitting or comparing any model. Do not silently relax these gates after results arrive.

1. **Hypothesis and variable.** Sharing a structured recognition rule across sequence components improves affinity ordering on withheld guide recombinations relative to the strongest training-selected baseline. The independent variable is the interaction representation/constraint, with identical labels and split membership.
2. **Data gate.** Reconstruct the exact guide and target-site architecture for each usable record from the author definitions. Verify orientation, mismatch encoding, relative-Kd normalization, confidence limits, duplicate aggregates, detection limits and replicate dependence. Require at least 100 usable architecture groups in each reciprocal chimera with their constituent categories covered in training. This threshold is a practical pilot gate, not a power calculation. If reconstruction or adequate support fails, stop before training.
3. **Splits.** Train on the three native guides. Select models using grouped held-out architecture combinations within those guides. Both reciprocal chimeras and the two shifted guides remain entirely excluded from fitting and selection. Keep overlapping target architectures, duplicate count aggregates and purification replicates together. Reserve the second let-7a purification for a measurement-consistency diagnostic, not another independent test domain.
4. **Leakage controls.** Never use engineered-guide fitted coefficients, target-derived alignment preferences, target-label normalization fits or their graph edges as training features. Deduplicate by reconstructed sequence/architecture rather than table identifier alone. Audit foundation-model exposure and supervised overlap. This is intended transfer of known components, so a blanket removal of all component overlap would change the question; report component exposure explicitly.
5. **Baselines.** Training-only recombination of the original factor model; additive and pairwise models; a small one-hot pair CNN with matched search budget; thermodynamic pairing where compatible; and applicable frozen/published sequence predictors with train-only calibration. Include MAVE-NN/MoCHI formulations when their input requirements are met. Reproduce expected training/native-guide behavior before trusting a comparison.
6. **Primary metric.** Spearman correlation between predicted and experimental log relative Kd, computed separately for each reciprocal chimera and macro-averaged. Preserve direction: lower Kd means stronger binding. Shifted guides are a separate prespecified stress test. Quantitative log-Kd error is secondary only if reference scales are demonstrably comparable; do not fit an intercept on test labels to improve it.
7. **Pilot continuation gate.** At least +0.10 macro Spearman over the strongest validation-selected comparator, positive improvement on both reciprocal chimeras, and no more than 0.05 mean-correlation loss on the two shifts. These are deliberately chosen screening thresholds, not predicted outcomes. A gain against a weak CNN but not the factor baseline fails.
8. **Ablations.** Remove learned coupling terms; remove alignment marginalization; compare equally sized unstructured pair models; shuffle donor-to-component correspondence while preserving length/composition; and inspect support-matched performance. A gain explained entirely by capacity or donor identity does not support the mechanism.
9. **Seeds and compute.** Five initializations (11, 23, 37, 53, 71) for stochastic models; fixed architecture folds and equal validation trial counts. Fit linear/factor baselines on CPU first. Neural work begins only after schemas, baseline transfer and nontrivial headroom are verified. No RNA-FM training or new GPU job was launched in this search.
10. **Uncertainty and failure.** Report each guide, initialization and architecture-group result. Bootstrap architecture groups only as conditional within-study uncertainty; two chimeras cannot support a population-level generalization interval. Check consistency against the repeat purification and inspect uncertain/censored labels separately. If the existing model already transfers well, or new gains disappear under support matching, retire this methods pitch.
11. **Artifacts.** Save config, source/code hashes, mapping decisions, eligibility exclusions, training-only statistics, grouped splits, checkpoint selection, predictions, metrics and exact commands under a fresh results/runs directory, with summary.json, links_report.txt and logs. Preserve all negative runs.
12. **Paper gate.** Even a successful pilot requires a distinct algorithmic contribution plus a separately acquired experiment or substantially different molecular system. Another split of these seven guides is not external validation. Do not promise IJCAI readiness from this dataset alone.

## How the existing KG is retained

Use the existing graph to connect eligible natural miRNAs and their supported candidate partners to sequence, identity and publication evidence. If the binding model passes its biochemical gate, candidate pages may show its site-level score as an explicitly experimental hypothesis alongside the existing evidence. Mapping synthetic guides onto natural KG nodes is inappropriate. AGO-mediated affinity measured in vitro is not automatically a calibrated score for every ncRNA pair or evidence of repression.

A later predictive KG extension would compare the same sequence model with and without training-only KG context, plus degree-only and degree-preserving randomized-graph controls, on compatible natural-RNA endpoints. Remove target evidence and overlapping publication records before embedding. Keep this optional until suitable evaluation data exist. If there is no benefit, the KG remains a useful project artifact without being claimed as the source of predictive improvement.

## Saved source check

- Config: [rna_composition_source_audit.yaml](../configs/rna_composition_source_audit.yaml).
- Acquisition helper: [audit_composition_sources.py](../tmp/audit_composition_sources.py).
- Receipt: [summary.json](../results/runs/rna_composition_source_audit_20261104_v1/summary.json); hashes, filenames, byte counts and table shapes are recorded.
- Raw downloads: ignored data/raw/rna_composition_source_audit_20261104_v1. No raw data were committed.
- Completed: source acquisition and shape inspection, literature audit, proposed falsification plan. Pending: eligibility parsing, baseline reconstruction, all model experiments and external validation.

The initial SuperSeries supplementary-directory request returned 404 because the files live under its SubSeries. A metadata-display attempt also failed on Windows console encoding, then succeeded with UTF-8 output. The final saved source audit downloaded all 11 requested items successfully. No prediction-performance result is implied by that status.
