## 1. KG and link prediction: current status

35 seconds

The current state is summarized here. The covered integrated KG and offline explorer are available. The controlled RNA training study and the encoder comparison have finished, with saved predictions, checkpoints and replay evidence. The latest RNA predictor reaches 77.53 on the AP-times-100 scale on the main partition, 2.70 points above its matched baseline. The discovery audit changed the interpretation of the initial shortlist: the leading pair already existed in raw NPInter, and the CASC21-labelled input has an unresolved transcript identity. I want to focus this meeting on the numerical results and on how those data-quality findings affect the next evaluation.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/verified_results.json; docs/completed_experiments/rna_encoder_comparison/per_seed.csv; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 2. KG counts: full catalog versus covered graph

80 seconds

This table reconciles the two graph populations that appeared in earlier reports. The full catalog has 26,173 entities and 377,602 unique undirected pairs. Restricting RNA nodes to verified sequence-feature coverage gives 20,581 entities and 299,277 pairs. Protein coverage is complete in this bundle, so the protein population and PPI count do not change. The RNA filter removes 5,592 RNA nodes, 45,088 RNA–RNA pairs and 33,237 RNA–protein pairs. The total association reduction is 78,325. The RNA-only covered view is 9,835 nodes and 82,160 pairs. These are graph-wide counts, whereas the supervised cohorts later in the deck are smaller evidence-filtered sets. The full-graph historical benchmark and the covered-cohort studies must retain their own population labels.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md

## 3. Network integration and connectivity

60 seconds

The relation-count figure shows the impact of the coverage restriction. RNA–protein bridges remain the largest relation group, while PPI is unchanged. Within the covered export, the RNA-only graph has 822 connected components. Adding the protein layer yields an integrated graph with 399 components and a largest component of 19,841 nodes, or about 96.4 percent of the covered entity population. There are still 140 isolated nodes in the integrated view. We can therefore demonstrate one shared network with a dominant connected component, while avoiding the claim that the whole graph is connected. Earlier shared-checkpoint experiments also predicted all three relation types. That establishes integration feasibility, but the controlled protein-context results do not show a consistent RNA prediction benefit.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 4. Embedding coverage and direct verification

65 seconds

The feature audit is complete. Genuine RNA-FM vectors cover 9,835 of the 15,427 catalogued RNAs, or 63.75 percent. The remaining rows are explicit zeros and are excluded from the current covered cohort. We checked the checkpoint and matrix hashes, reconstructed the embedding columns in all three training partitions, and repeated six uncached forward passes, including miR-106a, CTD-2651B20.6 and the CASC21-labelled sequence. The maximum sampled discrepancy was below one millionth. This addresses the concern that the study might be using placeholder or random vectors. It does not address whether the supplied transcript has the correct gene label. The historical RNA-FM extraction uses at most 1,022 bases, with 5,518 covered sequences truncated. Full-sequence pooling was separately tested in the encoder comparison.

Sources: docs/completed_experiments/rna_embedding_audit/summary.json; configs/rna_embedding_audit.yaml; scripts/audit_rna_embeddings.py; docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md

## 5. Completed experiment coverage

55 seconds

This distinguishes the completed studies rather than rolling everything into one score. The historical sweep contains 1,752 full protocol runs under project-specific model adaptations. The two controlled protein studies contain 60 and 48 fits, respectively. The first pairing study has 60 development fits. The latest controlled training refinement adds 108 fits, and the frozen encoder comparison adds 54. The ensemble stage reused existing models rather than adding training. I am treating these as separate studies because graphs, supervision and selection rules differ. The completed studies have saved configurations, checkpoints and prediction evidence. Reproducibility checks passed, and the latest repository suite contains 415 passing tests. Those tests support implementation consistency rather than biological validity.

Sources: docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json; docs/protein_context_results.md; docs/protein_residual_results.md; docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/verified_results.json; docs/completed_experiments/rna_encoder_comparison/per_seed.csv; docs/rna_pairing_results.md; docs/rna_pairing_ensemble_results.md

## 6. Saved RNA partitions and node counts

80 seconds

Here are the actual node allocations used by the current RNA study. A, B and C are shorthand for partition seeds 20261117, 20261119 and 20261120. Each contains all 9,835 covered RNAs, with slightly different warm, validation and test populations. The grouping is based on 9,276 representative CD-HIT prefix clusters at 90 percent identity and 80 percent coverage. Held-out RNA nodes stay out of training labels, negatives and message structure. Their sequence features remain available. The original partition was inspected in prior project work. B and C repeat frozen choices but overlap the same corpus and evidence sources. These are internal robustness checks, and the clustering does not establish family- or full-homology-disjoint evaluation. This table gives node allocations, not the percentages of supervised edges.

Sources: docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; docs/completed_experiments/protein_residual/cluster_summary.json

## 7. Training topology, labels and selected recipe

85 seconds

This is the exact supervised cohort after evidence filtering and candidate matching. For partition A, the warm message graph has 37,942 edges. The expanded label set has 4,216 positive pairs, with 623 validation and 977 test positives. Each positive has one saved matched unlabeled candidate. B and C use the counts shown. Every eligible supervised evidence edge is excluded from message topology. Expanded labels recover additional eligible supervision compared with the older label subset, without changing the common graph between label regimes. The masked recipe removes incident message edges for sampled warm query heads, with head fraction 0.25. The search crossed label regime, masking recipe and widths 64 and 128 under equal effort across signal conditions. Validation selected expanded labels, masked queries and width 64. All methods use the same candidates. The alias-aware correction has not yet been propagated into a fresh evaluation.

Sources: docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; src/graph/cold_training.py; scripts/run_rna_cold_training.py; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 8. Historical model sweep: selected results

80 seconds

These are the selected historical results for the full graph. SEAL is the random-edge RNA winner, A*Net the cold-ID RNA winner, NCN the random-edge PPI winner, and MLP plus DiffPredictor the cold-ID PPI winner. AUROC and AP are multiplied by 100 here to keep changes readable. Means and sample standard deviations use seeds zero, one and two. Selection used mean validation AUROC under the historical study. The larger sweep also includes graph encoders, heterogeneous models and GraphGPT adaptations under model-specific budgets. GraphGPT did not beat the specialized leaders. The cold-RNA A*Net result has a query-batch dependence caveat and weak ranking stability. These scores are retained as completed work, but are not a leaderboard against the newer covered, evidence-filtered RNA pairing cohort.

Sources: docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 9. Latest RNA predictor: held-out AP and gains

100 seconds

This is the main controlled result, with all conditions shown on the same saved candidates. Genuine pairing improves mean AP in A, B and C. On A, the RNA baseline is 74.84, shuffled pairing is 74.82 and genuine pairing is 77.53. The paired gain over baseline is 2.70 points, with a descriptive interval of 1.31 to 4.06. Mean gains in B and C are 1.89 and 1.85 points. The harder C partition is less stable: only two of three seeds improve, and the interval versus shuffled pairing includes zero. The large variation in absolute AP across partitions matters as much as the positive mean gains. The comparison uses the same architecture, zeroed or genuine or shuffled pairing channels, and equally selected training recipes. These are reproducible results on the saved labels. Known-source associations missed in the unlabeled pool mean we still need a corrected-label evaluation before stronger biological claims.

Sources: docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 10. Training ablation: labels and query masking

70 seconds

This plot isolates the two training factors at hidden width 64. Adding more labels while masking queries increases AP by 5.20, 3.04 and 3.20 points across A, B and C. Adding masking when labels are expanded increases AP by 2.71, 2.82 and 2.51 points. The controls share the graph, candidate construction and query sampling, so these are more informative than simply comparing models trained at different times. The masking effect is conditional: with the smaller legacy label set, it does not help every partition. These are secondary factorial results. They do not replace the validation-selected main model after looking at test outcomes. The project-specific positive finding is the combined recipe, rather than a universal claim for neighborhood masking.

Sources: docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; docs/completed_experiments/rna_cold_training/factorial_effects.csv

## 11. Encoder comparison: matched prefix results

95 seconds

The encoder comparison is now complete: 54 full fits across three encoders, prefix and window pooling, three partitions and three seeds. This table uses the newly trained matched RNA-FM control. RNA-FM reaches 77.73, 80.64 and 64.03 on A, B and C. RiNALMo is lower on A, then slightly higher on B and C. Its positive paired estimates are only 0.36 and 0.06 points, with intervals crossing zero. RNAErnie is lower on all three prefix comparisons. The plot on the right emphasizes the changes rather than hiding them among similar absolute scores. Full-window pooling is disclosed in the appendix and also has no consistent gain. Different model sizes and projection dimensions remain a limitation. The working choice remains RNA-FM for this recipe. Its fresh control differs from historical checkpoints, so these values are kept separate from the 77.53 controlled-training result.

Sources: docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/verified_results.json; docs/completed_experiments/rna_encoder_comparison/per_seed.csv

## 12. Protein-context comparisons: negative findings

65 seconds

The protein-context studies are complete and retained as negative evidence. In the distillation study, the RNA-only MLP is 55.00 AP, the RNA student is 55.88 and the protein student is 55.76. That is not a protein-specific improvement over the matched RNA student. The later residual study learns a pair-specific correction from protein paths and null controls. Its null-penalty version is 54.35, essentially the same as no penalty, and below shuffled context at 54.47. These are separate held-out cohorts from the latest RNA pairing study. The conclusion is not that protein biology is uninformative, but that these implemented treatments did not establish a predictive benefit. The integrated graph remains a useful representation, while the successful controlled signal so far is RNA sequence pairing.

Sources: docs/protein_context_results.md; docs/protein_residual_results.md

## 13. Candidate audit: what changed after source checking

95 seconds

The discovery pilot began with 3,782 sampled unlabeled records. One same-name pair was excluded, leaving 3,781 records and 3,595 unique pairs. The initial exact-ID filter did not resolve accession versions well enough. The broader audit scanned 2,734,562 raw NPInter rows and flagged 94 unique pairs with prior evidence under conservative identifier or name matching. Two additional pairs involve the quarantined CASC21 node. The remaining 3,499 are unmatched in those checked raw files, not established novel interactions. Some still have prior external literature. The leading miR-106a–CTD-2651B20.6 pair is explicitly catalogued under NPInter record ncRI-40001062, PMID 25531890. The missed alias was NONHSAG016771 versus NONHSAG016771.2. This is a candidate-filtering and label-quality finding. Frozen scores are preserved, and the impact of rebuilding the evaluation pool remains unmeasured.

Sources: docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; docs/rna_candidate_pilot_results.md; docs/completed_experiments/rna_candidate_pilot/shortlist.json; https://doi.org/10.1038/nchembio.1713

## 14. CASC21: unresolved transcript identity

140 seconds

This is the identity problem found while reviewing the second prominent candidate. The graph node is NONHSAG051250 and its label is CASC21. Its actual model-input sequence has 2,938 nucleotides and exactly matches RNAcentral URS0002338A7B, NONCODE transcript NONHSAT216395.1 and LncBook transcript HSALNT0143599. The official CASC21 RefSeq NR_117099.1 has 585 nucleotides and matches a different RNAcentral sequence. The stored sequence is neither equal to that RefSeq nor a full container of it. The bar figure only compares lengths; a length difference by itself does not demonstrate a wrong-gene assignment. Alternative transcripts and changing reference annotations remain possible. The broader LncBook gene group lists both PCAT1 and CASC21, which does not establish transcript equivalence. The stored RNAcentral record also links to ENSG00000309748. Its relationship to the named CASC21 gene needs genomic-coordinate and accession reconciliation. We repeated RNA-FM on the stored sequence and reproduced its vector, so this is not a fake-embedding issue. Both pilot pairs involving the node are excluded from the revised queue. Its genuine-pairing score is also below the baseline and shuffled scores, so there was no special pairing gain to preserve. The useful meeting question is whether to resolve this transcript directly before broader inference, or first enforce the same identity audit across the candidate cohort.

Sources: docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; https://rnacentral.org/api/v1/rna/URS0002338A7B/xrefs; https://rnacentral.org/api/v1/rna/URS000075BF52; https://www.ncbi.nlm.nih.gov/datasets/gene/103021164/; https://ngdc.cncb.ac.cn/lncbook/gene?geneid=HSALNG0068395; docs/completed_experiments/rna_embedding_audit/summary.json; configs/rna_embedding_audit.yaml; scripts/audit_rna_embeddings.py; docs/rna_candidate_pilot_results.md; docs/completed_experiments/rna_candidate_pilot/shortlist.json

## 15. Next work for discussion

95 seconds

The next steps follow from the findings rather than adding more model variants immediately. First, reconcile the CASC21-labelled input at transcript and genomic-coordinate level, and retain the quarantine until that is supported. Second, apply the raw-source and accession-aware exclusion logic during candidate construction and run a fresh versioned evaluation. That will measure the effect of the label corrections without replacing historical results silently. Third, review the revised candidate queue with transcript- and mature-arm-specific prior-evidence checks before proposing experiments. The source audit is complete, but those three follow-up outputs are not complete. The remaining 3,499 unmatched pairs are a review pool, not a discovery count. For this meeting I would prioritize agreement on the repaired evaluation and the identity audit before launching a much broader inference screen.

Sources: docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; docs/rna_candidate_pilot_results.md; docs/completed_experiments/rna_candidate_pilot/shortlist.json

## 16. Backup: all encoder and pooling results

Backup

All six encoder and pooling combinations are shown. Prefix was the primary comparison and window pooling the secondary analysis. Each mean uses the same three initialization seeds. Input dimensions and projection counts differ across encoders. Prefix clustering does not guarantee similarity separation over the full sequences used by the windows treatment. The fresh RNA-FM prefix rerun differs from the historical result, with maximum individual-seed AP change 1.459 points. These controls stay separate. Neither switching encoders nor full-window pooling consistently improves the fixed recipe.

Sources: docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/verified_results.json; docs/completed_experiments/rna_encoder_comparison/per_seed.csv

## 17. Backup: paired effects and intervals

Backup

These are descriptive query-head-cluster bootstrap intervals for paired differences, with 1,000 replicates. They are not external validation. On C, the lower bound against shuffled pairing is negative, and only two of three initializations improve. The same candidates and saved protocol apply within each contrast. No result here has been recomputed using the alias-corrected negative-candidate construction.

Sources: docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 18. Backup: selected RNA model configuration

Backup

The current predictor uses frozen RNA-FM vectors, full-sequence unary attributes and RNA-type indicators. The graph branch is a projection plus two mean GraphSAGE layers. A symmetric pair decoder uses elementwise products and absolute differences. The 48-dimensional pairing interface is zeroed for the baseline, uses genuine mature-arm seed evidence for the primary condition, and uses composition-preserving decoys in the shuffled control. The availability gate is shared. Adam and early stopping train only the downstream predictor. This is task-specific integration of established components, with no claim to invent GraphSAGE or to pretrain a new foundation model.

Sources: docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml; src/models/rna_pairing.py; src/models/protein_context.py

## 19. Backup: covered KG composition and explorer

Backup

The covered graph contains 7,472 lncRNA, 1,255 miRNA, 800 source-labelled ncRNA, 216 snRNA and 92 snoRNA entities. These sum to 9,835 and are not the supervised-pair class distribution. The offline explorer supports entity search, relation filters and neighborhood inspection. MALAT1 has 389 RNA and 790 protein neighbors in this export. The screenshot shows a capped neighborhood rather than every graph edge. The primary RNA edges come from NPInter; protein bridges are mapped NPInter records and PPI comes from human STRING physical associations with score at least 700. Rfam is a family annotation source only.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; docs/ncRNA_kg_explorer.html

## 20. Backup: candidate scores and evidence status

Backup

Scores are mean logits across three initialization seeds from separately trained conditions. They are not probabilities and the cross-condition differences are not causal explanations for individual examples. The CTD pair has a large genuine-pairing score, but is already catalogued in raw NPInter. The CASC21-labelled pair is not preferentially supported by the genuine pairing model and remains identity-quarantined. MI0000113 is a precursor accession; the raw hsa-miR-106a-3p name is not sufficient to establish a 3p-specific mechanism. The CTD record cites PMID 25531890, a pre-miR-106a capture study. These cases demonstrate missing local knowledge or identity uncertainty, not verified new biology.

Sources: docs/rna_candidate_pilot_results.md; docs/completed_experiments/rna_candidate_pilot/shortlist.json; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; https://doi.org/10.1038/nchembio.1713