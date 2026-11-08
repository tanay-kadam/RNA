# ncRNA KG project — chat context and handoff

Updated: November 2, 2026 (America/Indianapolis).

> Latest consolidated state: [PROJECT_HANDOFF_2026-11-07.md](PROJECT_HANDOFF_2026-11-07.md), created for the laptop return. Read its current-status section before historical recommendations below. It preserves all research ideas and notes, the November 7 GPU diagnostics, unresolved control verification, and restoration paths.

This is a consolidated record of the available conversation context, project decisions, artifacts, results, and outstanding work. It is not a verbatim transcript. Earlier messages contain many status requests without their corresponding assistant replies; this document does not invent those replies. Historical execution details are distinguished from the current verified state.

## 1. Current direction — read this first

The user spoke with the professor and reported:

> “I can just show the ncrna kg with link predictions results, lets focus on this, make a plan and tell me if we have this or not in terms of deliverable.”

**The current project is an ncRNA interaction knowledge graph with evaluated RNA–RNA link prediction.** The graph is the central deliverable. Protein context is optional. Disease prediction, a new architecture, and a claim of strong global novelty are no longer prerequisites for the professor's requested deliverable.

**Core deliverables already exist:** an explorable graph with sequence-covered nodes, completed link-prediction experiments, saved reports, and an older PPT/PDF. **The remaining required work is consolidation and presentation:** refresh the slides and results panel, explain construction and evaluation clearly, and provide appropriately labeled examples.

The latest assistant response proposed a plan; it did not execute that final packaging work. The user's next request was to save the chat context in this Markdown file.

Suggested project title: **Construction of an ncRNA interaction knowledge graph with RNA–RNA link prediction.**

## 2. User preferences and constraints

- Keep the ncRNA KG central; do not turn the project into only a model benchmark.
- The user has already submitted the proposal. Do not recreate or modify it.
- Preserve the user's original presentation, `docs/ncRNA_KG_biweekly_update_v3.pptx`.
- Explain the project in plain language. The user has repeatedly said that they lack context and finds shifting claims about novelty confusing.
- Give direct, concise answers about completion, model performance, runtime, and what remains.
- Earlier, the user wanted all applicable OGB leaderboard variants tested. Variants requiring unavailable inputs should be marked **not applicable to RNA/PPI**, rather than tested on unrelated OGB datasets.
- Earlier, the user authorized SSH training, repairs, queued reruns, use of available GPUs, and automatic verification after training. They preferred each GPU to proceed independently from its own smoke test to training.
- The user asked for positive results and improvements. Report measured outcomes honestly; never hide negative controls, invent improvements, or change evaluation to obtain a desired result.
- The latest professor-approved scope supersedes the earlier push for disease modeling and architectural novelty. Preserve that exploratory work, but do not make it a dependency of the current deliverable.

## 3. Workspace and repository rules

- Local repository: `C:\Users\kadam\RNA`.
- Shell: PowerShell; Python 3.10+.
- Remote host: `seeklab`.
- Remote project: `/home/tkadam/rna_remote`.
- The user's IDE has frequently shown `scripts/audit_meeting_results.py`, `docs/ncRNA_kg_research_overview.html`, and `docs/protein_context_contribution.md`.
- Course requirement PDF previously referenced: `C:\Users\kadam\Downloads\NCSU ECE592 Course Project (1).pdf`. Its complete contents are not reproduced in this context; do not infer exact rubric wording from this handoff.

Repository instructions supplied by the user:

1. Never commit raw/processed data beyond `.gitkeep`, or large generated artifacts. Follow and extend `.gitignore` as necessary.
2. YAML configuration defines each run; avoid baking biological filters or thresholds into scripts.
3. Runs write to `results/runs/<run_name>/` with `summary.json`, `links_report.txt`, and logs.
4. Public Python functions require type hints. Use the repository logger and `src.utils.seed.set_seed(seed)` at entry points; do not use `np.random.seed` directly.
5. Test parsing and graph-construction routines. Run `pytest tests/ -q` for required repository validation.
6. Primary graph is NPInter RNA–RNA. Disease is optional and off by default.
7. NPInter sometimes serves ZIP files with a `.gz` suffix; detect archive type from magic bytes.
8. Rfam supplies family annotations, not interaction edges.
9. Before training, verify the relevant `feature_coverage.json` records `rna_fm_used: true`.
10. Preserve existing edits, frozen configurations, failed trials, and historical results. Do not silently overwrite completed studies.

## 4. How the project reached this point

1. The original meeting request was to explain training/splits, examine protein–protein interactions, and test link prediction for a combined network.
2. The user requested all models/variants from the OGB link-prediction leaderboard: <https://ogb.stanford.edu/docs/leader_linkprop/>.
3. The conversation expanded into implementation, smoke tests, multi-GPU queues, runtime estimates, repair/rerun cycles, and final result verification.
4. The user requested a cumulative PPT based on the existing biweekly deck, plus answers to the meeting questions.
5. The focus shifted from model benchmarking to demonstrating a tangible semester-project ncRNA KG, including graph counts, real versus missing embeddings, train/test splits, and biological examples.
6. Several controlled protein-context and RNA-sequence-pairing studies were added. Protein-specific improvements were not established; later RNA-specific pairing/training studies produced positive internal results.
7. The user repeatedly asked whether the graph, architecture, and project were novel. Global architectural novelty was not established. Task-specific integration and controlled evaluation are defensible project contributions.
8. A larger plan explored alternative RNA encoders, disease integration, publication-controlled evaluation, and a candidate disease predictor. Some data preparation and encoder extraction were implemented; the full study was not completed.
9. **Latest scope change:** the professor permits the ncRNA KG plus link-prediction results. Return to that deliverable and finish the presentation rather than expanding the research scope.

## 5. What the knowledge graph contains

### Original combined graph

- 15,427 RNA nodes.
- 10,746 protein nodes.
- 26,173 total nodes.
- 127,248 RNA–RNA associations.
- 163,835 RNA–protein associations.
- 86,519 protein–protein associations.
- 377,602 total unique undirected pairs.
- 312 connected components; approximately 97.28% of nodes in the largest component.

### Sequence-covered graph recommended for the main demo

Retain only nodes with verified sequence-embedding coverage; keep isolates.

- **RNA-only view: 9,835 RNA nodes and 82,160 RNA–RNA associations.**
- RNA-only view has 822 connected components and 253 isolated nodes.
- With optional protein context: **20,581 nodes and 299,277 associations**.
- Optional context consists of 10,746 proteins, 130,598 RNA–protein associations, and 86,519 protein–protein associations.
- Combined covered graph has 399 components and 140 isolated nodes.
- Largest combined component: 19,841 nodes and 298,854 associations.
- Removing uncovered nodes drops 5,592 RNA nodes and 78,325 associations from the original combined graph.
- Covered RNA types: 7,472 lncRNA, 1,255 miRNA, 800 ncRNA, 216 snRNA, and 92 snoRNA.

Count provenance: [sequence_covered_network_counts.json](completed_experiments/sequence_covered_network_counts.json). Counts refer to unique undirected pairs, not doubled message-passing edges.

**“One big network” means an integrated graph, not necessarily a single connected component.** Do not imply every node is connected to every other node.

### Embeddings and biological interpretation

- Existing RNA features use RNA-FM, 640 dimensions.
- 9,835 of 15,427 RNAs have verified sequence coverage, approximately 63.75%.
- Missing RNA sequence features in the original benchmark bundle are explicit zero rows with coverage flags. They must not be called genuine sequence embeddings.
- 5,518 covered RNA sequences were truncated to a 1,022-nucleotide prefix in the historical extraction.
- Existing protein embeddings use ESM2 t6, 320 dimensions, for all 10,746 proteins; 1,484 were truncated to 1,022 amino acids.
- More relations do not automatically create real sequence embeddings. Coverage requires valid sequences and extraction.
- NPInter supplies documented interaction/association evidence, not RNA three-dimensional structures. Evidence categories do not uniformly establish direct binding.
- STRING physical associations can include shared complexes; they are not uniformly direct binary interactions.
- Rfam is used for family classification, not as an interaction source.
- A sequence-covered graph exists, but metrics obtained on the original full graph cannot simply be reassigned to the filtered graph.

## 6. Existing interactive graph deliverable

- Offline explorer: [ncRNA_kg_explorer.html](ncRNA_kg_explorer.html).
- Guide: [ncRNA_KG_project_guide.md](ncRNA_KG_project_guide.md).
- Builder: `scripts/build_kg_explorer.py`.
- Template: `docs/templates/ncRNA_kg_explorer.html`.
- Configuration: `configs/kg_explorer.yaml`.
- Remote generated artifact: `results/runs/protein_residual_20261102_v1/explorer/index.html`.

Features include stable identifiers, search, RNA/protein and relation filters, neighborhood exploration, and case-study buttons. The displayed neighborhood is capped at 80 neighbors for readability; displayed graph totals describe the complete exported graph. The HTML is self-contained and can run offline. Generated HTML is intentionally Git-ignored.

There were 1,187 display-name corrections based on unambiguous same-organism registry matches. This did not merge nodes, alter edges, or change benchmark results.

Case studies:

- **MALAT1**, `NONHSAG008675`: 389 RNA and 790 protein neighbors.
- **NEAT1**, `NONHSAG008670`: 312 RNA and 1,517 protein neighbors.
- **HOTAIR**, `NONHSAG011264`: 34 RNA and 41 protein neighbors.

Literature provides biological context for these cases; it is not automatically the per-edge publication provenance of every displayed association. RNA–RNA evidence annotations exist in the export. Per-edge publication IDs are absent from the older integrated RNA–protein/PPI export.

The explorer's results tab preserves earlier protein-context studies. It still needs updating to highlight the latest RNA link-prediction results. Observed graph edges are not automatically augmented with model predictions.

## 7. Completed experimental studies

These are separate experiments with different datasets or protocols. Do not combine their scores into one leaderboard without explaining those differences. Values below come from saved reports and prior recorded audits; they were not all recomputed while writing this handoff.

### A. Broad historical leaderboard benchmark

- Recorded scope: 117 OGB method names across 183 entries; 114 applicable method names across 180 entries, with three not applicable.
- Recorded execution: 1,752 full runs, comprising 456 core, 12 shared, and 1,284 expansion runs; 1,776 task/seed result rows.
- These counts describe link-prediction runs/variants, not thousands of RNA embedding models. RNA-FM was the historical RNA encoder.
- Original full-graph RNA random-split SEAL: AUROC 0.8606, AP 0.8824.
- RNA cold-split A*Net: AUROC 0.7890, AP 0.7353, with a query-batch stability limitation.
- PPI random-split NCN: AUROC 0.9902, AP 0.9905.
- PPI cold-split validation-selected MLP + DiffPredictor: AUROC 0.8509, AP 0.8348.
- Supporting report: `docs/completed_experiments/results_and_meeting_answers.md`.

### B. Protein-context transfer

- Run: `protein_context_transfer_20261101_v1`.
- Recorded completion: 60 runs, 60 replays, 345 repository tests.
- Cold AP: MLP 0.54997; RNA distillation 0.55878; protein distillation 0.55755.
- Conclusion: no established protein-specific improvement.
- Documents: `docs/protein_context_contribution.md`, `docs/protein_context_results.md`.

### C. Pair-specific protein residual

- Run: `protein_residual_20261102_v1`.
- Recorded completion: 48 runs, 48 replays, 357 repository tests.
- Known-partner AP: null-penalty 0.54353; no penalty 0.54350; shuffled context 0.54473.
- Conclusion: negative evidence for the intended protein-specific gain.
- Documents: `docs/protein_residual_results.md`, `docs/protein_context_novelty_brief.md`.

### D. RNA sequence-pairing predictor

- Run: `rna_pairing_20261102_v1`.
- Architecture: two-layer mean GraphSAGE; RNA-FM features, 70 unary composition features and RNA types; symmetric pair decoder; availability-gated 48-dimensional pairing channel.
- Official miRBase precursor/mature mappings support 6/7/8-mer sequence matches with five dinucleotide-shuffled decoys.
- Eligible evidence cohort includes experimental-direct and literature-curated pairs and is dominated by miRNA-related evidence.
- Original positive-pair counts: training 1,243; validation 623; test 977, with one matched unlabeled negative per positive.
- Search: hidden widths 64/128, dropout 0.1/0.3, initialization seeds 11/23/37.
- AP: genuine pairing 0.751790 ± 0.013631; unary baseline 0.728345 ± 0.004014; shuffled pairing 0.709876 ± 0.014723.
- Paired gain over unary: +0.023445 AP, descriptive interval [0.005763, 0.041905].
- Experimental-direct subset of 310 pairs did not beat shuffled pairing: 0.65791 versus 0.66550. Literature-curated evidence drove much of the gain.
- Recorded completion: 60 development fits, 12 selected checkpoint replays, 370 tests.
- Report: `docs/rna_pairing_results.md`.

### E. RNA pairing ensemble

- Run: `rna_pairing_ensemble_20261102_v2`.
- Four existing configurations per seed, selected on validation; no new training.
- AP: genuine pairing 0.757049 ± 0.006954; unary 0.737109; shuffled 0.719479.
- Gain over the prior single pairing model: +0.005259 AP, interval [-0.000458, 0.010734], positive in two of three seeds. This extra improvement was not conclusive.
- Recorded audit: 378 tests, 48 validation and 48 test constituent checkpoint evaluations, 12 ensemble prediction vectors.
- Report: `docs/rna_pairing_ensemble_results.md`.

### F. Latest completed RNA training refinement — main presentation result

- Run: `rna_cold_training_20261102_v1`.
- Same architecture, with a controlled comparison of legacy versus expanded labels and intact versus masked query neighborhoods.
- Validation selected expanded labels, masked neighborhoods, hidden width 64 for each condition.
- Budget: up to 250 epochs, minimum 30, patience 30, learning rate 0.001, dropout 0.3.
- Initialization seeds: 11, 23, 37. Partition seeds: 20261117, 20261119, 20261120.
- Completed: **108 full fits and individual smoke tests, 54 independently recomputed final prediction sets, 381 repository tests** according to the completed audit.

Held-out AP, averaged across three initialization seeds:

- Partition 20261117: **genuine pairing 0.77535**, RNA baseline 0.74838, shuffled pairing 0.74818.
- Partition 20261119: **genuine pairing 0.80830**, RNA baseline 0.78939, shuffled pairing 0.78361.
- Partition 20261120: **genuine pairing 0.64049**, RNA baseline 0.62203, shuffled pairing 0.62366.

Original-partition improvement over the matched baseline: **+2.70 AP percentage points**, positive in all three initialization seeds; descriptive interval [1.31, 4.06] points. Improvement over the previous ensemble: +1.83 points, interval [0.49, 3.38].

Positive training / message-graph / validation / test pair counts:

- Partition 20261117: 4,216 / 37,942 / 623 / 977.
- Partition 20261119: 4,569 / 38,604 / 500 / 814.
- Partition 20261120: 3,371 / 38,792 / 432 / 1,991.

All methods share the relevant graph and sampling protocol. Supervised evidence pairs are removed from message topology; validation/test RNA nodes are excluded from the training graph. The masked recipe additionally removes edges incident to sampled warm training-query nodes.

Report: [rna_cold_training_results.md](rna_cold_training_results.md).

Artifacts: `docs/completed_experiments/rna_cold_training/`, including `audited_results.json`, `training_trials.csv`, `selection.json`, `evidence_manifest.json`, `factorial_effects.csv`, `study_result.png`, and `verified_evidence.zip`.

Recorded evidence archive SHA-256: `2d7e222525c04d1ada3a51b451c9f79bbce4fd5a6de5952d1bf2195cea4510a1`.

## 8. Required interpretation of the results

- AP is **average precision**, not accuracy, biological validation, or the fraction of all possible network links predicted correctly.
- Historical results use sampled/matched unlabeled negatives. Missing database edges are not guaranteed biological negatives.
- The latest positive study evaluates a specific evidence-filtered cohort, not all 82,160 RNA–RNA graph associations or every possible RNA pair.
- The original test partition had previously been inspected. Additional partitions reuse overlapping corpus/source evidence and are internal robustness checks, not independent external datasets.
- Sequence grouping used representative prefix clusters (historically CD-HIT at 90% identity and 80% coverage); this does not guarantee RNA-family or full homology separation.
- The harder partition has weaker seed/interval support against shuffled pairing. Do not claim uniformly conclusive gains or uniform generalization.
- The measured improvement is useful for the term project. It does not establish a globally novel architecture or causality.
- Preserve negative protein-context results in supporting material rather than presenting them as successes.
- GraphSAGE and neighborhood-dropout ideas have established prior work. The project combines data integration, RNA-specific features, and evaluated prediction.

## 9. Presentation and artifact status

Existing local deliverables verified during the latest review:

- `docs/ncRNA_kg_explorer.html`: approximately 7.65 MB, updated November 2.
- `docs/ncRNA_KG_project_guide.md`: updated November 2.
- `docs/rna_cold_training_results.md`: updated November 2.
- `docs/completed_experiments/sequence_covered_network_counts.json`.
- `docs/completed_experiments/ncRNA_KG_completed_results.pptx`: approximately 236 KB, dated October 29.
- `docs/completed_experiments/ncRNA_KG_completed_results.pdf`: approximately 519 KB, dated October 29.
- `docs/ncRNA_kg_research_overview.html`: existing project overview referenced throughout the conversation.

**The existing PPT/PDF predate the latest positive controlled experiments.** Their existence does not mean the final current-scope presentation is finished.

Historical browser checks of the explorer passed desktop/mobile checks without JavaScript errors; receipt: `docs/completed_experiments/protein_residual/browser_qa.json`. This is not a substitute for checking the explorer after its next edit.

A separate ranked export of new, unobserved predicted RNA–RNA links has not been confirmed in the latest review. Saved held-out predictions and metrics do exist. If adding a prediction demo, inspect the existing artifacts first; distinguish held-out recovery examples from new unvalidated hypotheses.

## 10. Final packaging plan for the professor-approved scope

1. **Freeze the displayed graph.** Use the 9,835-node RNA-only sequence-covered view as the primary object. Offer the 20,581-node combined graph as optional protein context. Show all components honestly.
2. **Explain construction.** Describe NPInter evidence, canonical identifiers, RNA types, deduplication, relation annotations, RNA-FM features, coverage exclusions, and truncation limits.
3. **Explain training/testing visually.** Separate message-passing edges, supervised training pairs, validation pairs, test pairs, and held-out RNA nodes. Show actual counts for the chosen experiment, not an invented generic split.
4. **Present a compact result comparison.** Use the latest matched RNA baseline, genuine-pairing predictor, and shuffled control. Show three partitions and initialization variation; keep the historical leaderboard in an appendix.
5. **Demonstrate the graph and predictions.** Show real RNA neighborhoods and a small number of clearly labeled prediction examples. Keep observed associations and predicted hypotheses in separate layers.
6. **Refresh and check deliverables.** Update the PPT/PDF, explorer results panel, and project guide so all numbers, graph definitions, model descriptions, and caveats agree. Render/review slides and recheck the demo.

Suggested slide flow: motivation → data sources → graph construction/counts → embeddings/coverage → KG demo → prediction task/splits → model → main results → examples → limitations/conclusion.

**Additional training is not required to demonstrate the currently completed project.** A new encoder comparison can remain optional future work. Do not delay the core deliverable waiting for disease-model experiments.

## 11. Earlier expanded research direction — preserved but not required now

Before the scope change, the user approved work on a larger integrated study:

- Audit real sequence coverage and explore recovery.
- Compare frozen RNA-FM, RiNALMo, and RNAErnie embeddings on a common cohort, including prefix versus full-sequence window pooling.
- Add experimental RNA–disease associations with publication provenance.
- Evaluate a candidate disease model using publication budgets over graph paths and exclusion of publications supporting the answer.
- Compare against matched baselines/ablations with validation-only selection and later verification.

This was a proposed research hypothesis, **not an established novel or successful model**. The current simpler scope does not require its completion.

### Implemented files

Configurations:

- `configs/integrated_ncrna_20261102.yaml` (initial version).
- `configs/integrated_ncrna_20261102_v2.yaml` (corrected audit configuration).
- `configs/integrated_encoder_environment.yaml`, `_v2.yaml`, `_v3.yaml`.
- `configs/integrated_study_protocol.yaml`.

Documentation: `docs/integrated_ncrna_implementation_20261102.md`. Its original contract describes the older expanded direction and must not override the latest user scope.

Scripts:

- `prepare_integrated_ncrna.py`, `setup_integrated_encoders.py`, `extract_integrated_embeddings.py`.
- `run_integrated_gpu_job.py`, `prepare_integrated_study.py`, `train_integrated_encoder_probe.py`.
- `train_integrated_disease.py`, `run_integrated_pipeline.py`, `verify_integrated_study.py`.

Modules include `src/datasets/evidence.py`, `src/utils/integrated_artifacts.py`, `src/models/rna_representations.py`, `src/graph/publication_paths.py`, `src/models/publication_disease.py`, and `src/graph/integrated_protocol.py`.

Tests added included `test_integrated_evidence.py`, `test_rna_representations.py`, `test_publication_paths.py`, and `test_integrated_protocol.py`. Nineteen targeted tests were previously reported passing. A later metrics/verification patch was interrupted; `scripts/verify_integrated_study.py` now exists locally, but its existence alone does not establish validation or deployment of all related code.

### Completed source audit, not model results

Remote run: `results/runs/integrated_ncrna_20261102_v2`.

- Initial audit had a parser/header problem; the corrected parser handles the official misspelled `specise` column. Preserve the failed initial audit.
- RNADisease experimental archive, Human Disease Ontology, and miRBase human mappings were downloaded with checksums.
- HMDD certificate failure and LncRNADisease URL failure prevented inclusion; do not claim those sources were integrated.
- Eligible human noncoding experimental rows: 283,841; mapped rows: 82,274; unmapped: 201,567.
- Mapped disease graph: 941 disease nodes and 39,515 unique RNA–disease pairs.
- Sequence-covered, PMID-supported primary cohort: 34,233 associations, 2,887 RNAs, 939 diseases.
- Publication-component split: 27,385 train, 3,424 validation, 3,424 test associations; 216 diseases represented in all three.
- 5,895 publication components; largest contains 22,777 associations, a substantial concentration to disclose.
- Experimental expanded graph: 27,114 nodes and 417,117 associations. These are **not** the current RNA-only demo counts.
- Recovered NPInter interaction pairs: 232,313, of which 130,826 have publication support.

Artifacts include `audit_complete.json`, `summary.json`, `feasibility.json`, `sources.json`, `publication_split.json`, assertion/ontology/alias files, `integrated_graph.json`, `sequences.json`, source record JSONL files, and logs.

The v2 audit reuses versioned download/embedding directories named `integrated_ncrna_20261102_v1`; directory naming alone is not evidence of the audit version.

### Optional encoder extraction — last known state

- Models obtained: existing RNA-FM weights, RiNALMo giga-v1, and RNAErnie author weights/tokenizer.
- Common target cohort: 9,835 RNAs.
- Planned extraction: first 1,022 nucleotides versus full-sequence windows of length 1,022, stride 768, end-anchored and overlap-corrected pooling.
- Last assigned GPUs: RNA-FM on 0–1, RiNALMo on 2–5, RNAErnie on 6–7, using independent bounded smoke-to-full wrappers.
- Repairs addressed the RNA-FM alphabet/loader, RNAErnie's custom tokenizer, and isolated Python header paths required for RiNALMo's attention dependencies.
- Last confirmed before connection loss: RNA-FM and RNAErnie had passed smoke tests and entered full extraction; RiNALMo was relaunched after its header-path repair.
- Output root: `data/embeddings/integrated_ncrna_20261102_v1/<encoder>/shardN/`, including arrays, row IDs, progress and completion files.
- Job summaries: `results/runs/integrated_ncrna_20261102_v2/gpu_jobs/extract_<hash>/summary.json`.
- **Current completion state is unknown. No encoder winner has been established.**

No encoder-probe training, disease training, or full coordinator launch was confirmed before the interruption. Do not describe these as completed or currently running without checking.

Known unfinished integration work included a missing report generator, an uncreated implementation manifest, incomplete final export/refit handling, untested full disease execution, and unverified path-cache/runtime limits. Do not launch the coordinator merely because its script exists.

## 12. Latest operational status and safe continuation

On November 2, SSH to `seeklab` timed out, including a retry outside the sandbox. Therefore the most recent deliverable assessment relied on saved local files. It did not verify current GPU availability or completion of optional extraction workers.

When SSH becomes available:

1. Read the existing run and job summaries before launching anything.
2. Check timestamps, logs, completion receipts, process command lines, and GPU ownership.
3. Do not duplicate extraction jobs or stop unrelated shared-server processes.
4. Do not use historical process IDs without verifying the current process identity.
5. Preserve completed optional extraction artifacts; keep disease experiments outside the current required scope.
6. If resuming experiments later, follow the experiment-design, experiment-execution, and results-audit skills and validate the actual pipeline rather than relying on old test totals.

The last resource observation mentioned eight L40S GPUs and limited shared disk space. This is historical, not a current availability statement. The expanded pipeline intended to reserve at least 20 GB free.

## 13. Completion checklist for the current request scope

Already available:

- [x] Constructed ncRNA interaction graph.
- [x] Sequence-covered RNA-only graph counts and optional protein context.
- [x] Offline searchable KG explorer with biological case studies.
- [x] Completed link-prediction experiments and saved evaluation artifacts.
- [x] Positive internal RNA-specific results with matched controls.
- [x] Existing report, guide, and older PPT/PDF.

Remaining packaging work:

- [ ] Refresh PPT/PDF for the professor-approved KG + link prediction scope.
- [ ] Update explorer results panel to the latest completed RNA study.
- [ ] Add a clear diagram of the actual training/validation/test protocol.
- [ ] Make graph-wide statistics and evaluation-cohort counts visibly distinct.
- [ ] Confirm or create a small labeled prediction-example export.
- [ ] Reconcile documentation, render/review slides, and check the final demo.

Optional, not required for this deliverable:

- [ ] Determine status of alternative-encoder extraction when SSH returns.
- [ ] Complete a fair encoder comparison if later useful.
- [ ] Resume the larger disease project only if the user chooses that direction again.

**Handoff conclusion:** the project is no longer waiting for a new research idea or more model training. The defensible next step is to package the existing ncRNA KG and completed link-prediction evidence into a coherent, current presentation and demo.

## November 3 continuation — encoder comparison completed

The user requested completion of the alternative-encoder comparison and asked
that SSH work run independently so the local PC could be shut down. RiNALMo's
padding-API compatibility failure was repaired without changing pretrained
weights. All three encoders now cover the same 9,835 RNAs.

`rna_encoder_comparison_20261103_v1` completed 54 full fits, 54 smoke tests and
54 CPU/GPU checkpoint replays across three encoders, two pooling treatments,
three saved partitions and three initialization seeds. The independent metric
and artifact audit passed, and all 410 repository tests passed. No fits remain
pending in this comparison. Results, checkpoints and evidence are saved on
`seeklab` and the reports are copied locally.

Neither RiNALMo nor RNAErnie consistently improved over the matched RNA-FM
control. Keep RNA-FM as the main encoder under this recipe. New RNA-FM rerun
scores differ from the historical study; do not silently replace or conflate
those results. See [the completed comparison](rna_encoder_comparison_results.md)
for scores, uncertainty, baseline reproduction and artifact paths. Disease
training was not part of this comparison.

## November 3 continuation — first candidate-discovery pilot

The user clarified that prediction should produce interpretable new information,
not only model comparisons, and asked whether this had been attempted. The
earlier completed status referred to training/evaluation and encoder comparison;
it did not establish a checked shortlist of previously unknown interactions.

`rna_candidate_pilot_20261103_v1` now exports a first shortlist from saved
unlabeled evaluation-candidate predictions. It scanned 3,782 records, excluded
one same-name alias pair, retained 3,595 unique RNA pairs absent by exact
accession from the observed graph and broader local NPInter assertion export,
and selected a diversity-limited reading list of 20. A secondary exact-name
alias check found no matching broader-source pairs among those 20. All 412
repository tests passed. Scores are raw logits, not calibrated probabilities.

This is explicitly a pilot from the sampled evaluation pool, not exhaustive
all-pairs inference. Initial literature checking found that OIP5-AS1/miR-126 is
already reported at gene/miRNA level (PMID 33161106), and CRNDE/miR-485 already
appeared as a computational candidate in Hu et al. 2019, Table 4. These are not
new biological discoveries. Other entries remain hypotheses with incomplete
alias, transcript/arm, database and literature checks. No new interaction is
confirmed; predicted edges have not been inserted into the observed KG.

See [candidate-pilot results](rna_candidate_pilot_results.md), the corresponding
YAML and exporter, and local `docs/completed_experiments/rna_candidate_pilot/`.
Full ranked records/manifests remain in the same-named run on seeklab and in
the Git-ignored local results directory. Broader candidate inference and a
complete evidence review remain outstanding discovery work before making
claims of new biological information in the presentation.

## November 3 continuation — novelty audit correction

This section supersedes the initial pilot's absence-based novelty suggestions.
The leading miR-106a/CTD-2651B20.6 pair is **already catalogued** in the original
NPInter downloads: record `ncRI-40001062`, PMID `25531890`, CLIP, human HeLa.
The initial literal-ID screen missed source accession `NONHSAG016771` versus
graph accession `NONHSAG016771.2`. The precursor/arm distinction still requires
care; the raw database annotation is not independent proof of a 3p-specific site.

The CASC21 candidate is **quarantined**. Its stored 2,938-nt feature sequence
matches RNAcentral `URS0002338A7B` / `NONHSAT216395.1`; the named CASC21 RefSeq
`NR_117099.1` is 585 nt and does not match it. Different isoforms remain possible,
so this is an unresolved transcript-to-gene mapping, not a proved wrong-gene claim.

`rna_candidate_source_audit_20261103_v1` scanned 2,734,562 raw rows and classified
the 3,595 unique pilot pairs: 94 flagged with prior raw-source evidence under
conservative aliases, 2 additional pairs quarantined for CASC21 identity, and
3,499 not matched in those sources. Unmatched does **not** mean novel; external
literature already rules out novelty for some. The revised 20-entry list is a
reading queue only. All 415 repository tests passed. Frozen graphs, checkpoints,
splits and historical metrics were preserved; no corrected evaluation has run.

Known-source associations in the unlabeled evaluation pool mean that its labels
cannot be treated as biologically verified negatives. An alias-aware, versioned
evaluation is needed before stronger biological claims; the performance effect
has not been measured. No new biological interaction has been established.

See [the corrected novelty report](rna_novelty_audit_results.md),
`configs/rna_candidate_source_audit.yaml`, `scripts/audit_rna_candidate_sources.py`,
and `docs/completed_experiments/rna_novelty_audit/`. Full source responses and
retrieval receipts remain in `rna_novelty_audit_20261103_v1` on seeklab and in the
Git-ignored local run directory. The presentation remains uncreated as requested:
explain and resolve the discovery claims before producing slides.

## November 3 continuation — genuine embedding verification

The user asked whether the study has real embeddings. The direct audit
`rna_embedding_audit_20261103_v1` passed. The original RNA-FM checkpoint and
feature-matrix checksums match their provenance records. The full matrix has
15,427 rows and 640 dimensions: 9,835 genuinely encoded rows and 5,592 zero
rows for unencoded RNAs. Those zero rows are excluded from the covered cohort.
The 9,835 covered vectors exactly equal the selected rows of the full matrix.
Their standardized 640 embedding columns exactly reconstruct the saved training
inputs for all three cold-study partitions (maximum difference zero).

Six uncached fresh RNA-FM forwards were compared with historical vectors,
including MI0000113, CTD-2651B20.6 and the quarantined CASC21-labelled node.
All matched to numerical precision; maximum absolute difference was
9.5367431640625e-7. This supports genuine encoder output, not correctness of
the biological label attached to a sequence: CASC21 remains quarantined.
The historical vectors use at most the first 1,022 nucleotides; the miR-106a
input is the 81-nt precursor, not a mature-arm-only sequence.

RNA-FM, RNAErnie and RiNALMo checkpoint hashes and all 16 prefix/window shard
matrices were also checked against the completed comparison manifests. All
rows were finite and nonzero, with complete, unique row alignment over the
same 9,835 RNAs. Fresh forwards in this audit sampled RNA-FM only; alternative
encoders were checked through saved provenance and artifact integrity.

Reproduce with `scripts/audit_rna_embeddings.py --config
configs/rna_embedding_audit.yaml` in the existing seeklab dependency environment.
See `docs/completed_experiments/rna_embedding_audit/summary.json` for exact
sample differences and hashes. This check did not modify embeddings or models.
All 415 repository tests passed again after adding the audit; the XML receipt
is saved alongside its local evidence.

## November 3 continuation — requested 20-minute presentation completed

The user explicitly requested the presentation after the novelty and embedding
checks. The new editable deliverable is
[ncRNA_KG_link_prediction_20min_final.pptx](completed_experiments/ncRNA_KG_link_prediction_20min_final.pptx).
It contains 20 main slides with suggested speaking times totaling 1,200 seconds,
approximately 2,310 words of embedded speaker notes, and six appendix slides.
Present through slide 20 for the main talk; slides 21–26 support questions.

The main deck covers source integration and KG schema, covered graph counts,
the offline explorer, real embeddings and prefix limitations, random-edge versus
cold-RNA evaluation, exact held-out RNA and candidate counts, message topology
versus supervision, sampled-unlabeled label limitations, historical model families
and results, the pairing predictor, controlled training, held-out AP and split
sensitivity, the completed encoder comparison, negative protein-context findings,
the raw-source novelty correction and the unresolved CASC21 transcript identity.
Historical full-graph scores are separated from the newer covered-cohort scores.
The presentation explicitly says corrected-label performance remains unmeasured
and no verified new biological interaction has been established.

All 26 slides were rendered and individually reviewed. The final PPTX was
reimported and all 26 final slides rendered again. Package, geometry, font,
native table and editable-chart/workbook checks passed. It was not opened in
native PowerPoint for this review. Source builder, outline, notes, preview images
and validation receipts are under `results/presentation_20min_20261103/`.
The original presentation and prior model/data artifacts were preserved.

Final SHA-256:
`8a978d9a2f902296f9f5a90026afaec0b11687e37a87202485ddc5a36df6b2a4`.

## November 3 continuation — professor meeting revision

The user clarified that this is a regular one-on-one progress meeting with a
professor who already knows the project. Future presentation edits should
emphasize completed work, clear numerical comparisons, tables, figures and
open issues, rather than introducing the KG or teaching link-prediction basics.

The current meeting deliverable is
[ncRNA_KG_professor_meeting_20261103_final.pptx](completed_experiments/ncRNA_KG_professor_meeting_20261103_final.pptx).
It has **15 main slides plus 5 backup slides**, approximately 1,932 words of
discussion notes, and suggested meeting time totaling 20 minutes. There are
18 editable tables and 6 native quantitative charts, including graph relation
counts, embedding coverage, AP gains, training-factor effects, encoder deltas
and the CASC21 sequence-length comparison. AP/AUROC values are explicitly shown
on a 0–100 scale, with AP differences in points. Mean and sample SD remain visible.

All three partitions now have both actual node allocations and retained label /
message-edge counts. RNA-FM's fresh encoder-comparison control is explicitly
separated from the historical controlled-training result. The CASC21 slide
compares reference identifiers and lengths, preserves the isoform caveat, and
states that genuine embeddings do not resolve the gene label. The next-work
slide distinguishes completed source screening from the pending corrected
evaluation and transcript reconciliation.

All 20 slides were rendered, reviewed, then rendered again from the final
reimported PPTX. Package, layout, font, native table arithmetic and editable
chart/workbook checks passed. No native PowerPoint opening is claimed.
Source, evidence hashes, notes, previews and receipts are in
`results/professor_meeting_20261103/`.

The prior generic presentation was backed up as
`results/presentation_20min_20261103/prior_generic_final.pptx`. Updating
`ncRNA_KG_link_prediction_20min_final.pptx` in place failed because another
process holds the file open. It remains the earlier generic version. Use the
new meeting filename above. The original biweekly presentation is unchanged.

Current meeting deck SHA-256:
`cf4dca8d5feaf60423e88f5b952356156017222beb5ec1686dfa26ce836ad7cb`.

## November 3 continuation — remove identity example and explain split construction

The user requested removal of CASC21 material from the presentation and a more
concrete explanation of every split mentioned. The current deliverable is
[ncRNA_KG_professor_meeting_splits_20261103.pptx](completed_experiments/ncRNA_KG_professor_meeting_splits_20261103.pptx).
It has 16 main slides and 5 backups, with discussion timings totaling 20 minutes.
The previous meeting file is locked by another process and could not be updated
in place. Use the new filename. Its prior version is backed up under
`results/professor_meeting_splits_20261103/prior_meeting_version.pptx`.

All CASC21 material, identifiers, comparison figures, candidate rows and speaker
note references were removed from the new PPTX. Its XML parts were scanned to
confirm removal. This is a presentation edit only: the research audits, identity
quarantine and original results remain unchanged.

The split explanation now includes:

- Normalized sequence prefixes of at most 1,022 nt, clustered by CD-HIT-EST into
  9,276 representative groups at 90% identity and 80% coverage.
- Fixed-seed shuffling of group IDs, assigning 463 groups to validation, 927 to
  test and 7,886 to training. Every RNA in a group stays in that subset.
- A pair-assignment matrix: warm–warm training pool, validation–warm and
  validation–validation validation pool, test–warm and test–test test pool,
  and validation–test pairs dropped before later evidence/candidate filtering.
- Actual RNA counts across A/B/C, plus explicit positive and matched-unlabeled
  pair counts. Message topology stays distinct from supervised labels.
- Partition seeds versus initialization seeds, held-out sequence availability,
  and a separate explanation of historical random-edge and cold-ID protocols.

The candidate-audit slide now reports the raw-source-only distinction:
94 prior-source flags and 3,501 without a raw-source match, totaling 3,595.
The 3,501 count is before the separate follow-up quality exclusions; it is not
the 3,499 eligible reading pool and is not a biological novelty count.

Package, geometry, font, native table/chart/workbook and import checks passed.
All 21 final slides were reimported, rendered and individually reviewed; all
have cited notes. No native PowerPoint opening is claimed. Source and receipts:
`results/professor_meeting_splits_20261103/`.

SHA-256:
`84bb21449624c4e931051157e2c230d77f2fd6621e2285d392c10eccb1342def`.

## November 3 continuation — three research-idea pilots completed

The user requested implementation and evaluation of the latest three proposed
ideas: (1) choosing prediction specificity under uncertain identity,
(2) provenance/observation-aware prediction, and (3) choosing paid identity versus
interaction verification actions. These differ from the earlier shortlist in
`docs/novelty_audit_research_directions_20261103.md`.

Current result: **all three minimal prototypes completed; no stronger proposed
paper contribution is supported by the completed controls.** This does not rule
out improved methods for the broader research questions. Natural identity truth
and biological interaction/noninteraction outcomes were unavailable; pilots used
real RNA-FM features and publication-separated evidence with explicitly simulated
identities, observation channels and verification oracles.

Primary configuration: `configs/rna_reliable_discovery.yaml`, run
`rna_reliable_discovery_20261103_v3`. Preparation-only v1/v2 were preserved. The
executed study completed 150 full fits, 150 smokes, 150 checkpoint replays and
15 identity/verification simulations on SSH GPUs 0/1/4. The corrected preparation
scanned 2,734,562 source rows, retained 4,776 primary positive pairs with PMIDs,
and excluded 105,122 source-known/ambiguous pairs from unlabeled sampling.

Identity specificity: robust hierarchy utility 0.001994 versus mean hierarchy
0.002137, gain in 0/15 runs; 7 claims emitted, 3 errors; mean coverage ~0.10%.
Do not use the mean run error (zero for abstaining runs) as pooled error.

Provenance PU: primary AP 0.66599 versus standard nnPU 0.67209 and deduplicated
BCE 0.66396. No supported predictive gain. Copies preserve deduplicated gradients,
but simple deduplication has that property too.

Verification initially passed its simulator gate (+1.032 percentage points in
normalized curve area over score-first). A separate post-pilot study,
`configs/rna_reliable_verification_controls.yaml`, run
`rna_reliable_verification_controls_20261103_v1`, added 270 stronger-control
histories. Joint lookahead gained 0.861 points over cost-aware myopic, but only
0.083 points over grouping alone with every RNA score set to 0.5; descriptive
interval [-0.164, 0.319] points. The stronger claim therefore fails. At budget100,
grouping-only recovered45.73 benchmark positives versus joint44.27 and
score-first37.11, averaged across runs/costs. These are simulated recoveries.

All **442 repository tests passed** (zero failures/errors/skips); 945 verification
histories total. Audits checked code/input hashes, source/pair separation,
checkpoint selection, shared capture draws and budget accounting. Two tiny
validation AP reload changes (max5.35e-7) were retained in the verification
receipt; saved metrics match saved vectors. Same-author audit, not an independent
external review. No historical graph/checkpoint or presentation was overwritten.

Primary deliverable: `docs/rna_reliable_discovery_results.md`.
Evidence: `docs/completed_experiments/reliable_discovery/`; use
`final_assessment.json` and `final_results.png` for the final conclusion. The
original `claims.json` preserves the initial positive simulator gate and must be
read alongside `verification_controls/summary.json`.

Local final archive: `results/rna_reliable_discovery_20261103_final_evidence.zip`,
SHA-256 `af038ed4dd3b885ff36209fea510cdd51ca2c7f2891ae4de6bd76dd09b9c4fed`.
Archive integrity and local/remote hash match verified. Raw tables, feature
matrices and checkpoints remain on seeklab in the two run directories. Both
studies are complete; no remaining training is queued for these pilots.

## November 4 continuation — retire five pitches and seek another direction

The five additional ideas were screened in
`docs/rna_five_ideas_results_20261104.md`. Their broader claims remain
unverified. Source-robust structural scoring and the expensive full-window
branch failed their tested gates; partial-identification optimization benefited
only under constructed assumptions; mutation rescue and assay/context transfer
lacked the required checked outcome cohorts. Retire these from the active
IJCAI shortlist while preserving their evidence. Do not report them as five
successful methods or five universally disproven ideas.

The user requested a different direction, and clarified that the existing KG
should be included if useful but need not be central; dropping it from a new
research direction is acceptable if no suitable project can include it.

Current recommendation: a bounded pilot of **compositional generalization in
RNA recognition**, predicting measured binding preferences of engineered
miRNAs from natural sequence components. See
`docs/rna_compositional_direction_20261104.md` for the novelty objections,
baseline requirements, proposed experiment and stop conditions. This is not
yet a novel or supported IJCAI contribution. Published mechanistic factor
models already explain modularity and are the first baseline to beat.

The source audit successfully downloaded GEO GSE174715 metadata, eight
relative-affinity tables and two native-guide coefficient tables. Eight
affinity tables contain 258,675 rows before filtering but only seven guide
sequences, with related architectures and a repeat purification. Raw data
are ignored under `data/raw/rna_composition_source_audit_20261104_v1/`.
Configuration: `configs/rna_composition_source_audit.yaml`; acquisition helper:
`tmp/audit_composition_sources.py`; checksummed receipts:
`results/runs/rna_composition_source_audit_20261104_v1/summary.json`.
No baseline or new predictor was trained. Sequence reconstruction, label
eligibility, frozen executable pilot config and performance checks are pending.

Keep the existing KG as evidence/candidate navigation for compatible natural
RNAs. A predictive KG extension requires separate controls; do not fabricate
KG membership for synthetic guides or treat in-vitro affinity as cellular
interaction validation. The existing course deliverable is preserved.

## November 4 continuation — conditional novelty audit completed

The user requested a novelty audit of the composition proposal, with a search
for five new ideas only if it fails. Decision: **FAIL AS SPECIFIED** for
promotion to an IJCAI methods proposal. The originating study already examines
chimeras/shifts and factorization; mechanistic maps/couplings and compositional
evaluation have close precedents. No distinct algorithm is specified. This does
not prove the exact zero-shot protocol was previously run or that it would fail
empirically. No composition predictor was trained.

Only after making that decision, five replacement hypotheses were screened:
(1) RNA-molecule versus locus intervention effects; (2) higher-order RNA contacts
beyond pairwise structure; (3) direct oligonucleotide off-target versus downstream
responses; (4) post-binding target versus miRNA degradation outcomes; (5)
transcription-history-dependent folding prediction. All remain conditional and
unverified, not five novelty-qualified methods. The next recommended check is
matched-intervention data feasibility for (1), with (2) as the graph-learning
alternative. Do not launch all five full model studies from this recommendation.

Authoritative report:
`docs/novelty_gate_and_five_alternatives_20261104.md`.
The composition brief is marked superseded; data and historical work are retained.
