# Selected research direction: publication-budgeted ncRNA disease prediction

Decision date: 2026-11-02. Status: researched candidate method; not implemented, trained, or established as globally novel. This is a project direction record, not a replacement for the submitted proposal.

## Decision and scope

Keep the sequence-covered ncRNA/protein KG as the main project resource and add a provenance-preserving disease-association layer. Predict missing RNA-disease associations using RNA sequence information and documented RNA/protein paths. Preserve RNA-RNA prediction as the completed foundational task and comparison material.

The existing experimental KG has 9,835 RNAs, 10,746 proteins, and 299,277 unique pairs. Keep the full original KG as the source archive. The experimental graph contains lncRNA, miRNA, snRNA, snoRNA, and unspecified ncRNA labels; retaining these categories does not imply equal disease-label coverage. Do not manufacture disease labels for underrepresented categories. Disease features come from ontology identifiers/definitions, not RNA sequence encoders.

The candidate method contribution is a learned path aggregator with a shared contribution budget for paths citing the same publication, coupled with query-specific removal of answer-reporting publications during training. The question is whether this combination improves prediction from other publications and reduces reliance on repeatedly reused evidence. It is not a claim that a graph path proves a biological mechanism, or that distinct PMIDs constitute statistically independent experiments.

## What the literature already covers

- RNA-KG v2.0 already integrates RNA-centered biomedical knowledge and experimental context: https://rna-kg.biodata.di.unimi.it/ . Adding disease nodes or context is not sufficient novelty.
- Supervised contrastive knowledge graph learning for ncRNA-disease association prediction (2025) already jointly models multiple ncRNA classes and diseases: https://doi.org/10.1016/j.eswa.2024.126257 . Publisher search abstract inspected; full publisher page returned 403.
- SSLGRDA (2026) already applies graph self-supervision to ncRNA-disease association prediction: https://doi.org/10.1038/s41598-026-36030-2 . Primary abstract inspected; subsequent PubMed open encountered a browser challenge.
- Multiple-metapath hierarchical attention for lncRNA-disease prediction (2024) establishes that learning from biological paths is not new: https://doi.org/10.1186/s12859-024-05672-2 . Primary abstract inspected.
- HyHG (2026) already models publication hyperedges and temporal biomedical hypothesis generation: https://doi.org/10.1007/s10115-026-02785-3 . Full primary article inspected. Representing papers or predicting future associations alone is not new.
- Biomedical KG leakage benchmarking (2026) already studies redundant relations, split design, and independent evaluation: https://doi.org/10.1093/bioinformatics/btag608 . Primary abstract inspected. A leakage audit is necessary, not automatically a novel method.
- ProVe already verifies KG statements against their documented textual provenance: https://doi.org/10.3233/SW-233467 . Provenance itself is not a new concept.

This bounded search did not identify the exact shared-publication path-budget plus answer-publication-exclusion training procedure described below. That is a candidate distinction, not evidence of absence from the literature. Source-dependent evidence aggregation and constrained optimization have established antecedents. A full comparison of their closest algorithms is required before claiming methodological priority. Do not describe the candidate as proven strong novelty or rename it if an equivalent method is found.

## Data feasibility and a concrete local gap

The repo already has optional HMDD/LncRNADisease integration, disabled in the primary configuration. `RnaDiseaseAssociation` includes a PMID, but `build_processed_dataset` writes only deduplicated pairs and drops publication provenance. NPInter's parser retains PubMed IDs, experimental methods, and tissue/cell fields; the benchmark edge table does not retain those fields. Recover evidence from source rows and deterministic identifier mappings rather than assigning citations retrospectively by RNA names.

RNADisease's official download description lists experimental and predicted tables separately, RNA type, organism, disease ontology IDs, and PMIDs: https://rnadisease.org/download . Use experimental-table records as source assertions, with their actual evidence strength retained. Predicted associations must not become ground-truth labels. HMDD/LncRNADisease may corroborate records; the same PMID imported through two databases remains one publication source. Official landing-page fetches timed out during this review, so bulk-download availability and mapped overlap are not yet verified.

Before model work: acquire and hash source tables, validate their schemas, map RNA identifiers to the frozen covered graph, ground disease synonyms, preserve all citation sets, and report mapped pairs/publications/types and source overlaps. Resolve accession/gene/transcript/precursor ambiguity explicitly. Preserve unknown provenance as unknown. Check whether enough label and path evidence survives publication exclusion before committing to a training matrix.

## Candidate mechanism

1. Build canonical assertion records: relation, endpoints, source records, PMIDs, and available assay/context metadata. Deduplicate database copies of the same assertion/publication. Publication IDs are grouping metadata, not learned identity features or text containing the answer.
2. For an RNA-disease query, gather simple typed paths such as RNA-RNA-disease and RNA-protein-RNA-disease, excluding the direct query association and its aliases. Each path carries explicit source witnesses for its constituent assertions. Primary source-controlled paths require recoverable provenance on every edge. Unprovenanced PPI remains in the displayed KG but is excluded from this strict path channel; its use requires a separately labeled sensitivity experiment.
3. A shared neural scorer uses verified sequence representations, relation types, and disease ontology features to assign nonnegative path scores. Compare against an identical scorer with ordinary path pooling.
4. Aggregate scores through a linear optimization: maximize sum(alpha_path * score_path), with 0 <= alpha_path <= 1 and sum(alpha_path for paths using publication p) <= 1 for each p. A publication used by many paths therefore has a shared contribution budget. Exact duplicate witness paths are canonicalized before aggregation. This is a proposed evidence aggregation rule, not a calibrated probability or proof of evidence independence.
5. During supervised training, remove all witness records from publications reporting the positive query before extracting its context. Assertions supported by another permitted publication may remain with that witness. Apply the SAME removal set to its matched unlabeled comparison queries, preventing label-dependent graph-density artifacts. Train the sequence/ontology baseline and path contribution jointly on the observed-pair ranking/classification task.
6. Export the contributing paths, their publication witnesses, and the score change when the dominant publication is removed. Label paths as supporting model evidence, not causal mechanisms.

## Decisive experiments and falsification

- Hypothesis: the combination improves held-out RNA-disease ranking over an equally tuned ordinary path model and both single-component ablations when publications reporting test answers are excluded from graph context.
- Use a two-by-two factorial: ordinary versus publication-budgeted pooling, crossed with ordinary versus answer-publication-exclusion training. Add sequence/ontology-only, standard relational GNN, and matched random-edge-removal controls. All methods receive identical allowed information at evaluation. Hold candidate extraction, feature coverage, path limits, optimizer/search budgets, and initialization seeds constant.
- Split publication groups before graph construction. Canonicalize aliases and remove any evaluation association already known through a training source. Strip held-out source witnesses across all relation types, not just target edges. Never compute similarities from the complete RNA-disease label matrix. Label this a publication-controlled evaluation, not full historical forecasting.
- Retain a random-edge evaluation as a secondary contrast. A true temporal experiment requires dated/versioned context for every permitted relation, ontology, and feature source; current STRING and pretrained features prevent an unqualified historical-discovery claim.
- Use five initialization seeds, validation-only selection, per-disease AP and filtered ranking, and paired uncertainty grouped by publication/association dependence. Unknown pairs are unlabeled; report candidate sampling and never equate AP with deployment precision. Predeclare exact splits, grids, candidate budgets, and primary contrasts after the data feasibility audit and before training.
- Report every RNA category's label coverage and performance where supported. An all-type architecture does not justify claiming improvement for categories with few or no labels.
- Stress tests: exact duplicate ingestion must leave scores unchanged; repeated source-sharing paths must respect the shared budget; shuffled provenance tests whether authentic source grouping matters; random removal matched to the exclusion size tests whether gains are ordinary regularization; no-path queries must reduce to the sequence/ontology baseline.
- Falsification: no positive held-out improvement against ordinary pooling and both component ablations means the claimed predictive benefit is unsupported. Gains only on random-edge splits, dependence on leaked citations, or failure of source-budget checks also reject the intended claim. A positive performance result does not itself establish scientific priority.

## Work order and artifacts

First complete the provenance/mapping feasibility audit and closest-algorithm review. Then freeze a new versioned experiment design and implement the minimal source-aware path model. Run individual GPU smoke-to-full jobs, followed by checkpoint replay, independent metric recomputation, and repository tests. Do not start another broad leaderboard sweep or foundation-model pretraining campaign as a prerequisite.

Every suite must follow results/runs/<run_name>/ conventions with summary.json, links_report.txt, source/config/split hashes, logs, checkpoints, raw predictions, ablations, and failures. Preserve old studies. The final user-facing product is the ncRNA/protein/disease KG explorer plus ranked RNA-disease candidates with traceable evidence and explicit limits. No disease model or new result has been created by this decision document.
