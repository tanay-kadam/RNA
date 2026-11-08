## 1. ncRNA knowledge graph
and link prediction

30 seconds

This project builds an inspectable non-coding RNA interaction graph and evaluates models that rank missing RNA–RNA associations. I will first explain what the graph contains and where the evidence comes from, then show how sequences become features, how we withhold data for evaluation, and what the completed experiments support. The focus is a working graph and a defensible prediction study. Protein context is optional, and disease modeling is outside this presentation.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 2. Project question and deliverable

50 seconds

The practical question is whether an RNA interaction catalog can become both an explorable knowledge graph and a useful foundation for predicting missing associations. The deliverable has two connected parts. The first is a graph with stable identifiers, RNA types, sequence coverage, and source evidence. The second is a link scorer evaluated against withheld associations. A prediction is a candidate for investigation. It does not become an observed biological interaction just because the score is high. This keeps the biological interpretation separate from machine-learning evaluation.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 3. What this knowledge graph represents

65 seconds

An RNA node denotes an accession-linked RNA entity, not a measured three-dimensional RNA structure. Node attributes describe its type, aliases, and available sequence-derived representation. An edge records a database association with the available evidence category. The graph supports asking which RNAs connect to a chosen RNA and how that neighborhood changes when optional proteins are included. We store pairs as undirected for these experiments. That computational choice does not imply that every biological mechanism is symmetric. The graph is evidence-annotated and its source limitations remain visible.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; https://doi.org/10.1093/nar/gkac1002

## 4. Data construction pipeline

65 seconds

NPInter provides the interaction records. We filter to the project organism and RNA types, retain stable identifiers, and canonicalize undirected pairs so duplicates do not inflate edge counts. Reference sequences and RNA type annotations attach to these entities. Rfam contributes family annotations only, never interaction edges. RNA-FM transforms resolved RNA sequences into features. Finally, a coverage mask determines which nodes belong to the fully sequence-covered presentation graph. The original graph and its historical results remain preserved, so graph filtering does not silently rewrite old experiments.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; https://doi.org/10.1093/nar/gkac1002; configs/kg_explorer.yaml; AGENTS.md

## 5. The RNA graph and its covered subset

65 seconds

There are two graph populations, and I keep them separate. The original RNA graph contains 15,427 RNA entities and 127,248 unique pairs. Genuine sequence embeddings exist for 9,835 of those RNAs. Keeping only those nodes and edges between them yields 82,160 RNA–RNA associations. This is an induced subgraph: removing a node removes its incident edges. Some covered nodes become isolated, and they remain in the counts. The main demo uses this covered subset. Scores obtained from the original graph cannot automatically be claimed as results on this subset.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md

## 6. RNA types in the covered graph

45 seconds

The covered graph is dominated by long non-coding RNAs, followed by microRNAs. The ncRNA label is a source category that is less specific than the other labels. These are graph-wide node counts, not a claim that the evaluation cohort is balanced across RNA types. This distinction matters because the pairing features are particularly relevant when a microRNA has an accession-linked mature arm. Later results must be interpreted in light of the types and evidence represented in the held-out pairs.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/completed_experiments/protein_residual/explorer_summary.json

## 7. RNA-FM features and sequence coverage

70 seconds

RNA-FM is a pretrained RNA language model. Here it acts as a frozen feature extractor: each resolved RNA obtains a 640-dimensional vector, and the downstream link predictor learns from those features. We did not train a new RNA foundation model. The original graph has genuine RNA-FM coverage for 63.75 percent of RNAs. Missing nodes had explicit zero rows and coverage flags in the old benchmark. The main covered graph excludes those nodes. A remaining limitation is length: the saved RNA-FM inputs use a maximum 1,022-nucleotide prefix, so 5,518 covered sequences are truncated. Extra edges cannot fix missing sequence coverage.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; https://github.com/ml4bio/RNA-FM; https://arxiv.org/abs/2204.00300

## 8. Evidence categories and biological interpretation

65 seconds

The graph aggregates association evidence with different levels of support. The controlled prediction study uses experimental_direct or literature_curated source tags as primary positive labels. Prediction-only associations are excluded from primary supervision. Eligible warm prediction edges can remain graph context, and all known positives are blocked from negative sampling. A source tag is not an independent laboratory verification performed by this project. These choices reduce one obvious form of circularity, but source-study dependence and uncertainty in negative labels remain. The demo therefore exposes evidence categories instead of treating every connection as equally certain.

Sources: src/models/rna_pairing.py; docs/rna_pairing_development_plan.md; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 9. A working ncRNA graph explorer

90 seconds

Use the screenshot as a fallback if the live demo is unavailable. In the offline explorer, search MALAT1 or its stable identifier NONHSAG008675. Show its RNA–RNA neighborhood first, then switch protein context on to explain the difference between the primary RNA graph and the expanded network. Select one neighbor and inspect its identity and relation evidence. MALAT1 has 389 RNA–RNA neighbors and 790 RNA–protein neighbors in the covered export. The display caps the visible neighborhood for readability, so the screen is not a drawing of every edge at once. The explorer results tab still preserves older protein-context experiments. Use the current results slides for the latest RNA predictor.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; results/runs/protein_residual_20261102_v1/explorer/explorer-desktop.png

## 10. The link-prediction task

60 seconds

Given two RNA entities, the model produces a score intended to rank observed associations above plausible unobserved pairs. For evaluation, some observed associations are withheld. The model sees only the permitted training graph and features. We then ask whether withheld positives receive higher scores than matched unlabeled candidates. The evaluation does not need to add predicted edges to the original graph. For future exploration, candidate predictions can be overlaid separately. A model score is not calibrated as a probability of binding, and success on sampled candidates is narrower than predicting among every possible pair of RNAs.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 11. Training and testing: two different questions

90 seconds

Random-edge evaluation holds out edges while usually retaining their endpoints in the training graph. It measures completion around familiar entities. Cold-RNA evaluation holds out RNA groups and removes their incident training edges, so the model must score RNAs with no observed training neighborhood. The latest controlled study uses the second question. We group prefix sequences with CD-HIT before assigning approximately 85, 5, and 10 percent of groups to train, validation, and test. These are node-group proportions, not exact edge proportions. The representative clusters reduce some similar-sequence overlap but do not guarantee family-level or homology-disjoint evaluation.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/completed_experiments/protein_residual/cluster_summary.json; docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 12. Actual data flow in the main evaluation

80 seconds

This slide shows exact counts for the original controlled partition, 20261117. The message-passing graph contains 37,942 permitted warm RNA edges. Supervised training uses 4,216 observed positive pairs plus one matched unlabeled pair for each. Those supervised positive edges are excluded from the message graph. Validation contains 623 positives and 623 paired unlabeled candidates. Test contains 977 of each. Held-out RNA groups do not enter training structure or training candidates. Validation selects configurations and checkpoints. The original test had been inspected during earlier studies, which is why the additional frozen partitions are useful internal checks but not a substitute for external validation.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 13. Negative sampling and average precision

75 seconds

The database does not provide a complete catalog of experimentally disproven interactions. Therefore, negative examples are unobserved candidate pairs, filtered against known positives and matched to the positive-query design. We preserve these candidates across comparisons. Average precision summarizes how well positive examples are ranked through the precision-recall curve. It is useful for comparing models on exactly the same candidates. Here the candidate set has one positive for one unlabeled example. An AP of 0.775 is not 77.5 percent classification accuracy, and it is not precision among all possible graph edges. Broader screening would need a larger realistic candidate pool and additional calibration.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; src/models/rna_pairing.py; docs/rna_pairing_development_plan.md

## 14. The RNA link predictor

90 seconds

The backbone combines frozen RNA-FM features with full-sequence unary features such as nucleotide composition, length, and type information. A projection and two GraphSAGE layers produce RNA representations using the training graph. For a pair, the decoder uses elementwise products and absolute differences, which makes the score symmetric to endpoint order. A second branch receives pairing features derived from mature-miRNA sequences. An availability mask and learned gate control that branch. In the baseline, these pairing channels are zeroed while the shared architecture and unary information remain. This is a task-specific integration of established components, not a claim to invent GraphSAGE or a new foundation model.

Sources: src/models/rna_pairing.py; docs/rna_pairing_development_plan.md; https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html

## 15. Why add mature-miRNA pairing evidence?

75 seconds

A pooled prefix embedding may miss a matching site later in a long RNA. The pairing branch looks for established short seed patterns across resolved target sequences. Mature arms are linked through official miRBase accessions and precursor relationships, rather than guessed from names. The features include canonical 6-, 7-, and 8-mer site evidence and sequence-normalized summaries. Pair ordering stays symmetric by considering both endpoint orientations. This does not estimate folding accessibility or binding free energy. The shuffled control preserves dinucleotide composition while disrupting the original seed sequence, helping test whether the genuine pairing signal adds more than basic composition or feature availability.

Sources: src/models/rna_pairing.py; docs/rna_pairing_development_plan.md; https://elifesciences.org/articles/05005

## 16. Training recipe and validation selection

70 seconds

The final study changes two aspects of training: how many eligible positive labels are used, and whether the training query loses its neighborhood. Each epoch samples warm RNA heads, with masking probability 0.25. In the masked recipe, incident message edges for those heads are removed. This resembles evaluation on a cold RNA. All compared conditions share the same parameter shapes, candidate sets, and hyperparameter budget. Development tests widths 64 and 128 with both label and masking settings across three initialization seeds. Mean validation AP selects each condition. The selected recipe uses expanded labels, masked neighborhoods, and width 64. Adam uses learning rate 0.001, dropout is 0.3, and early stopping operates within a 250-epoch maximum.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 17. Matched controls isolate the pairing signal

60 seconds

The main comparison is deliberately narrower than a leaderboard ranking. The RNA baseline uses the shared backbone with sequence, type, and mature-arm availability features but zero pairing channels. The genuine condition activates the real pairing evidence. The shuffled condition uses composition-preserving decoy pairing evidence. Parameter shapes, graph, candidates, initialization seeds, and search budget are matched. This helps distinguish a useful sequence-pair signal from simply adding capacity, composition information, or an availability indicator. It does not remove all possible confounding, especially study overlap or imperfect transcript identity. The validation-selected genuine condition remains primary even if another test ablation is numerically higher.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; src/models/rna_pairing.py; docs/rna_pairing_development_plan.md

## 18. Genuine pairing improves the main held-out result

90 seconds

The final predictor reaches mean AP 0.77535 over three initialization seeds on the original held-out cohort. The RNA baseline reaches 0.74838, and shuffled pairing reaches 0.74818. The gain over the baseline is 2.70 AP percentage points. Its descriptive paired query-group bootstrap interval is approximately 1.31 to 4.06 points. All three initialization seeds improve on this partition. These are internal results on the matched evidence-labeled candidate set. The seed standard deviation describes training variation; the bootstrap interval describes a different, limited form of resampling uncertainty. Neither establishes external biological validation.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 19. The mean gain repeats across internal partitions

70 seconds

After development on partition 20261117, the study freezes the selected configurations and repeats them on two additional partitions. Genuine pairing exceeds the RNA baseline in mean AP on all three: approximately 0.775 versus 0.748, 0.808 versus 0.789, and 0.640 versus 0.622. The absolute scores vary considerably, so the result is not uniformly high performance on every split. On the hardest partition, only two of three seeds improve, and the interval against shuffled pairing crosses zero. The partitions overlap in corpus and source evidence. They support internal robustness, not three independent external replications.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 20. What the training ablation explains

65 seconds

The two-by-two factorial study separates expanded versus legacy labels from masked versus intact training neighborhoods. The compared cells share message topology and head sampling. With expanded labels, adding query-neighborhood masking improves AP by 2.71, 2.82, and 2.51 points across the three partitions, with positive changes for all three initialization seeds within each partition. Masking with only the legacy labels does not improve every partition. The supported interpretation is that the combined training recipe helps in this setting. Comparisons to earlier studies also change topology or sampling, so their entire historical improvement cannot be assigned to masking alone.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/completed_experiments/rna_cold_training/factorial_effects.csv

## 21. Protein context makes a mostly connected network

55 seconds

The graph can include 10,746 proteins with genuine protein embeddings, connected by 130,598 RNA–protein bridges and 86,519 protein–protein associations. Together with the 82,160 RNA–RNA pairs, the covered combined network has 20,581 nodes and 299,277 unique pairs. Its largest component contains 19,841 nodes, roughly 96.4 percent, so it is mostly connected rather than one single component. However, the controlled protein-context studies did not establish a reliable protein-specific improvement on cold-RNA prediction. I therefore keep proteins as optional explanatory context and use the RNA predictor for the main result.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/protein_context_results.md; docs/protein_residual_results.md

## 22. Limitations that define the result

55 seconds

The graph and the predictor are useful artifacts, but the scientific claim has a clear scope. First, the catalog reflects what sources measured or reported, with uneven evidence and RNA-type coverage. Second, the RNA-FM representation truncates many long sequences. Third, nonedges are unlabeled and the balanced evaluation pool differs from screening all possible pairs. Fourth, representative prefix clusters and repeated partitions do not eliminate family or source-study overlap. Finally, a predicted association needs independent evidence before being described as a biological discovery. These limitations motivate future validation without preventing a valid semester project demonstration.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md

## 23. Completed project deliverables

50 seconds

The project deliverables are concrete. The covered graph and offline explorer let another person inspect real RNA entities and their association neighborhoods. The model study provides fixed split definitions, saved candidates, training configurations, checkpoints, and per-seed outcomes. The saved audit reports 108 completed full fits and individual smoke checks, 54 independently recomputed final prediction sets, and 381 repository tests for this frozen study. Those counts apply to that completed study, not every later exploratory script. This presentation consolidates the evidence into a coherent term-project story. New disease modeling or foundation-model training is not required to demonstrate these outputs.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 24. Project conclusion and discussion

30 seconds

The completed project constructs an evidence-annotated ncRNA graph with a genuine-sequence-covered view, makes it inspectable in an offline explorer, and evaluates a link predictor under an explicit cold-RNA protocol. The selected pairing-aware predictor improves the main cohort AP from 0.748 to 0.775 and retains positive mean gains on two additional internal partitions. The contribution is the working data-to-graph-to-prediction system with controlled evaluation. We do not need a claim of a globally new architecture for this presentation. The next useful discussion is whether the professor prefers emphasis on graph construction, the evaluation design, or biological case studies.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 25. Appendix: exact results across partitions

Appendix

AP values are mean plus or minus sample standard deviation across initialization seeds 11, 23, and 37. Rows use different held-out candidates, so absolute AP across partitions is not a controlled model comparison. Within each row, the conditions share candidates and the selection protocol.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 26. Appendix: split counts and clustering

Appendix

The actual edge counts depend on filtering, group assignments, and strict matched-negative availability. The 85/5/10 proportions refer to RNA groups. There are 9,276 CD-HIT representative clusters among 9,835 RNA sequences. Clustering used 90 percent identity and 80 percent coverage of both sequences on the encoder prefix inputs, with the recorded representative-based algorithm. This does not make every train–test sequence pair less than 90 percent identical and does not establish family-disjoint evaluation.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/completed_experiments/protein_residual/cluster_summary.json

## 27. Appendix: historical leaderboard experiments

Appendix

This broad earlier sweep is supporting work, not the primary evidence for the latest controlled predictor. It uses the original full graph, with missing RNA feature rows explicitly represented by zeros and flags. The saved sweep reports 1,752 full protocol runs: 456 core context comparisons, 12 shared-encoder runs, and 1,284 additional result configurations. These are project-scale adaptations and do not reproduce official OGB leaderboard scores. The RNA random-edge winner is SEAL. The cold-ID A*Net result has a native batch-dependence concern, so it should not be used as a broad generalization claim. These scores cannot be ranked directly against the newer evidence-labeled covered-cohort AP.

Sources: docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 28. Appendix: protein data and embedding coverage

Appendix

The optional protein layer uses human STRING v12 physical associations at combined score at least 700, with duplicates and self-links removed. Its 10,746 proteins have ESM-2 t6 320-dimensional sequence features. Protein inputs are capped at 1,022 amino acids, with 1,484 truncated sequences. STRING physical associations can reflect shared complexes, so each edge is not necessarily a direct binary interaction. RNA–protein bridges come from mapped NPInter associations. The original full network and the covered induced network have different RNA counts and bridge counts, so this slide uses the covered presentation network.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 29. Appendix: biological case-study navigation

Appendix

These are neighborhood counts from the covered graph export. They are not counts of newly predicted links. Search the stable identifier to avoid ambiguity in names. MALAT1 offers a large neighborhood, NEAT1 offers a prominent protein-context example, and HOTAIR gives a smaller neighborhood that is easier to inspect. Biological papers provide context for their functions but are not the asserted per-edge citation for every association in this export. A graph path through a protein suggests shared context, not proof that two RNAs directly bind each other.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/completed_experiments/protein_residual/case_studies.json

## 30. Appendix: questions and direct answers

Appendix

Use these answers to avoid overclaiming. The project does not establish a globally new architecture. Its demonstrated value is an assembled, inspectable graph plus controlled link prediction. RNA-FM was used as a frozen encoder, so the project has not shown that RNA-FM outperforms every alternative RNA embedding model. Every node in the displayed covered graph has genuine sequence features, although long RNA encodings may be truncated. Extra graph relations add context, not missing RNA sequences. Prediction scores indicate ranking under the evaluated protocol, and novel links require independent validation.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; src/models/rna_pairing.py; docs/rna_pairing_development_plan.md; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 31. Appendix: methods and data references

Appendix

These references describe the external data and established methods. NPInter is the association source. RNA-FM supplies pretrained RNA representations. GraphSAGE is the graph encoder framework. The TargetScan paper describes established seed-based targeting concepts used to motivate the additional sequence evidence. The local project records on the next slide contain the actual project statistics and experiments. External method papers do not certify this project’s scores.

Sources: https://doi.org/10.1093/nar/gkac1002; https://github.com/ml4bio/RNA-FM; https://arxiv.org/abs/2204.00300; https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html; https://elifesciences.org/articles/05005

## 32. Appendix: project evidence and reproducibility

Appendix

The local evidence files provide an entry point for reproducing and auditing the presentation. The graph-count JSON records source hashes and the precise induced-subgraph definition. The project guide documents the explorer and its biological examples. The cold-training report links to the fixed plan, selection record, per-seed metrics, factorial effects, prediction replay, and evidence archive. The source repository contains the graph construction and prediction code. Results live under results/runs with configurations and logs. This deck uses the completed frozen study and makes no claim that later exploratory encoder jobs have finished.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json