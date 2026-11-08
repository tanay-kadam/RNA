## 1. ncRNA knowledge graph
and link prediction

30 seconds

This presentation explains the completed non-coding RNA knowledge graph and the link-prediction work built around it. I will show what the graph contains, how real RNA sequences become model features, and exactly what the training and testing split permits the model to see. Then I will discuss the models and their results, including comparisons that did not show an improvement. I will finish with the discovery audit and the unresolved CASC21 sequence identity. The main distinction throughout is between a documented association, a model prediction, and a biologically validated new interaction.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 2. Project workflow

45 seconds

The project has three connected outputs. First, we assemble a graph from source interaction records and preserve stable identifiers, entity types, relation types and evidence where the export provides it. Second, we make it inspectable through an offline explorer. Third, we learn to rank candidate RNA associations and evaluate that ranking under saved splits. The arrows represent processing steps rather than increasing certainty. A high model score does not turn an unknown pair into an observed edge. Predictions remain separate from the observed knowledge graph, and identity and prior-evidence checks come before any novelty claim. This gives us a working end-to-end project even when the final biological interpretation is uncertain.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 3. Knowledge graph sources and schema

60 seconds

The primary graph is human RNA–RNA association data from NPInter. Optional protein context comes from NPInter RNA–protein records and human STRING physical associations. STRING is filtered at a combined score of at least 700 in this bundle. RNAcentral, miRBase, NONCODE and Ensembl help resolve identifiers and sequences. Rfam supplies family categories, not interaction edges. Construction involves organism filtering, identifier mapping, deduplication and removal of self-links. At a schema level, there are RNA and protein entities and three relation families. Source evidence can mean direct experiments, literature-curated records or prediction-derived associations, so a graph edge does not have one uniform biological meaning. The latest supervised RNA study uses experimental-direct and literature-curated tags for positive labels.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml; docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json; src/models/rna_pairing.py; src/models/protein_context.py; scripts/run_rna_cold_training.py; NPInter v5: https://doi.org/10.1093/nar/gkac1002; RNA-FM: https://arxiv.org/abs/2204.00300; GraphSAGE: https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html; seed-targeting concepts: https://elifesciences.org/articles/05005

## 4. Graph size and the integrated network

70 seconds

These counts describe the sequence-covered network used for the current graph demonstration. The RNA-only view has 9,835 RNAs and 82,160 unique undirected associations. Adding 10,746 proteins, 130,598 RNA–protein bridges and 86,519 protein–protein pairs gives 20,581 nodes and 299,277 associations. The largest component contains 19,841 nodes, about 96.4 percent of the covered network. There are still 399 connected components, so one integrated network does not mean every entity belongs to a single connected component. The original full catalog is larger: 26,173 total entities and 377,602 pairs. Those populations must not be mixed. Integration was also tested with shared checkpoints, establishing technical feasibility but not a universal prediction improvement.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml; docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 5. The offline graph explorer

50 seconds

This is a screenshot of the offline explorer. It allows entity search, stable-identifier lookup, RNA or protein filtering and neighborhood inspection. MALAT1 is a useful example because the covered export includes 389 RNA neighbors and 790 protein neighbors. These are observed export neighborhoods, not newly predicted interactions. The displayed neighborhood is capped to keep it readable, while graph totals describe the whole exported network. A short demonstration would search MALAT1, inspect an RNA neighbor, then enable protein context. Biological literature can explain why MALAT1 is interesting, but it should not be treated as the evidence source for every displayed edge. The current presentation supplies the latest prediction results separately from the explorer’s older result panel.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml; docs/completed_experiments/protein_residual/case_studies.json; docs/ncRNA_kg_explorer.html

## 6. Real sequence embeddings and their limits

65 seconds

RNA-FM is a pretrained RNA language model used here as a frozen feature extractor. It produces 640-dimensional RNA vectors. We checked more than a flag saying RNA-FM was used: checkpoint and matrix hashes matched, six uncached forward passes reproduced historical vectors within one millionth, and the standardized embedding columns exactly reconstructed the saved training inputs for all three partitions. The larger RNA set contains 15,427 rows, including 5,592 explicit zero rows without embeddings. Those rows are excluded from the 9,835-RNA covered cohort. Historical RNA inputs are truncated at 1,022 nucleotides, affecting 5,518 covered sequences. Protein context has separate ESM-2 features. Genuine embedding output tells us the supplied sequence was encoded, but does not certify that a database gene name belongs to that sequence.

Sources: docs/completed_experiments/rna_embedding_audit/summary.json; scripts/audit_rna_embeddings.py; configs/rna_embedding_audit.yaml; docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml

## 7. What link prediction measures

45 seconds

The model takes two RNAs and produces a score for their association. To evaluate it, we hide selected observed associations and ask whether they are ranked above matched unobserved pairs. This is a reconstruction and ranking task under a defined information budget. It is not a laboratory binding test. The score is a raw logit rather than a calibrated binding probability. The model can support a candidate reading list, but it does not automatically produce newly discovered biological knowledge. Candidate screening across all possible RNA pairs would also be a different task from the sampled held-out evaluation used here. Keeping these distinctions clear helps explain both the useful model results and the later novelty correction.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_candidate_pilot_results.md

## 8. Training, validation and test RNA groups

80 seconds

A random-edge split hides associations while usually keeping their RNA endpoints familiar. Our latest controlled study asks a harder question: can the model score an RNA whose interaction neighborhood was unavailable during training? We first form representative clusters from encoder-prefix sequences using CD-HIT at 90 percent identity and 80 percent coverage. About 85, 5 and 10 percent of groups are assigned to training, validation and test. For the original partition, that becomes 8,364 warm RNAs, 488 validation RNAs and 983 test RNAs. The diagram shows node counts, not edge percentages. Held-out RNA nodes have no incident edges in the training graph and do not appear in training candidate pairs. Sequence features remain available. Representative prefix clusters reduce some sequence overlap, but they do not establish family-disjoint or full-homology-disjoint generalization.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/completed_experiments/protein_residual/cluster_summary.json; scripts/run_rna_cold_training.py

## 9. Exact data flow in the main partition

80 seconds

Now distinguish the graph used for message passing from the labels used for training. The permitted warm graph contains 37,942 unique RNA–RNA message edges. The expanded supervised set has 4,216 positive pairs and one matched unlabeled pair per positive. Every eligible supervised evidence pair is excluded from message topology, so the model cannot simply read the target edge. Validation contains 623 observed positives and 623 unlabeled candidates. Test contains 977 of each. The sets of candidate pairs are saved and shared across compared models. Validation chooses settings and checkpoints, and then those choices are frozen. The original test was already inspected in earlier project work, which limits any claim that this entire project is a fresh untouched-test experiment. Two additional fixed partitions provide internal robustness checks, not external replication.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; scripts/run_rna_cold_training.py; src/graph/cold_training.py

## 10. Unlabeled candidates and average precision

60 seconds

Most interaction databases do not provide a complete set of experimentally disproven pairs. Our negative candidates are therefore currently unobserved pairs, matched by the protocol and filtered against known mapped positives. One candidate is paired with each retained positive, and the candidates stay fixed across models. Average precision summarizes precision and recall along the ranking of these candidates. An AP of 0.775 does not mean 77.5 percent classification accuracy, or that 77.5 percent of predicted biological links are true. The novelty audit later found known raw-source associations inside the unlabeled candidate pool because identifier mapping missed them. Historical scores remain reproducible against the saved labels, but those labels are imperfect. A corrected, alias-aware evaluation has not yet measured the effect on model performance.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; configs/rna_candidate_source_audit.yaml

## 11. Link-prediction models we tested

65 seconds

The earlier benchmark explored several model families under project-specific adaptations. Feature MLPs test how much sequence alone can explain. GCN, GraphSAGE and heterogeneous GNNs use neighborhoods and relations. SEAL classifies local enclosing subgraphs, NCN uses common-neighbor structure, and A*Net uses learned path reasoning. DiffPredictor is another specialized decoder, while GraphGPT represents a larger graph-model adaptation. The table shows selected historical examples, not a single comparable ranking with today’s RNA-specific model. Those runs used the original full graph and separate protocols, with seeds zero, one and two. In particular, random-edge RNA prediction is easier than cold-node prediction, and the A*Net result depends on query-batch context. The latest controlled RNA experiment uses a different covered, evidence-filtered cohort.

Sources: docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 12. The current RNA-specific predictor

75 seconds

The current model keeps RNA-FM frozen and trains a small graph predictor. Each RNA starts with 640 RNA-FM dimensions, 70 unary sequence attributes and five RNA-type indicators. Warm-node statistics standardize the continuous inputs. A learned projection and two mean GraphSAGE layers produce node representations from the permitted graph. For a pair, elementwise products and absolute differences make the decoder symmetric to endpoint order. A second branch adds canonical mature-miRNA seed evidence. Mature arms are linked through official precursor-accession relationships. The branch uses full resolved target sequences, which may contain a site outside the RNA-FM prefix. Its 48-dimensional interface is availability-gated. These features describe exact sequence motifs, not accessibility, folding energy or experimental binding. The model combines established methods rather than introducing a new RNA foundation model.

Sources: src/models/rna_pairing.py; src/models/protein_context.py; scripts/run_rna_cold_training.py; NPInter v5: https://doi.org/10.1093/nar/gkac1002; RNA-FM: https://arxiv.org/abs/2204.00300; GraphSAGE: https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html; seed-targeting concepts: https://elifesciences.org/articles/05005

## 13. Training recipe and matched controls

70 seconds

We changed two training factors: use of additional eligible labels and masking the neighborhoods of training queries. In each epoch we sample warm RNA heads with a fraction of 0.25. The masked recipe removes message edges incident to those sampled heads, making the query resemble a cold RNA at evaluation. Both intact and masked conditions use the same sampled query blocks, so query selection is controlled. Development crosses legacy versus expanded labels, intact versus masked neighborhoods, and hidden widths 64 and 128, with three initialization seeds. Mean validation AP selected expanded labels, masked neighborhoods and width 64 in all three signal conditions. Adam uses a learning rate of 0.001, dropout 0.3 and at most 250 epochs, with a minimum of 30 and patience 30. Genuine, zeroed and shuffled pairing conditions share the backbone, candidates and search budget.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; src/models/rna_pairing.py; src/models/protein_context.py; scripts/run_rna_cold_training.py; configs/rna_cold_training.yaml

## 14. Main held-out result

70 seconds

On the original partition, genuine pairing reaches mean AP 0.77535 across three initialization seeds. The matched RNA baseline reaches 0.74838 and the shuffled control reaches 0.74818. The gain over the baseline is 2.70 AP percentage points. The descriptive paired bootstrap interval is 1.31 to 4.06 points, and all three seeds improve. The genuine model’s sample standard deviation is 0.01068, while the baseline’s is 0.00229. These numbers describe different aspects of uncertainty from the bootstrap interval. The frozen study checked 108 full fits and replayed 54 final prediction sets. We can say the added pairing information improved the ranking under this internal protocol. Because the unlabeled candidate pool is imperfect and the corpus has been examined before, we cannot translate that into a claim of verified new biological interactions.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 15. Internal robustness across partitions

60 seconds

We repeated the frozen choices on two additional partitions of the same corpus. Genuine pairing has a positive mean gain over both matched controls in every partition, but absolute performance varies substantially. The harder partition drops to about 0.64 AP, compared with about 0.81 on the second partition. The harder partition improves over the baseline in only two of three seeds, and its interval against shuffled pairing includes zero. That prevents a claim that every comparison is conclusive or that performance is uniformly high. These are overlapping internal partitions, not independent datasets. They help assess sensitivity to which RNAs are held out, while leaving questions about future studies, RNA families, tissues and external validation unresolved.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json

## 16. Alternative RNA encoders

65 seconds

We also tested whether a different frozen RNA language model would improve the same downstream recipe. The comparison uses RNA-FM, RNAErnie and RiNALMo giga, all covering the same 9,835 RNAs. Three saved partitions and three initialization seeds are crossed with prefix and full-sequence-window pooling, giving 54 full fits and 54 checkpoint replays. The table shows the primary prefix comparison. RiNALMo is slightly higher on two partitions, but the descriptive paired intervals for those positive differences cross zero. RNAErnie does not improve consistently. Full-sequence windows also do not give a consistent advantage. The RNA-FM control was newly extracted and retrained, so these numbers are kept separate from historical RNA-FM results. RNA-FM remains a reasonable project choice under the tested recipe, without claiming universal superiority.

Sources: docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/report.md; configs/rna_encoder_comparison.yaml; docs/completed_experiments/rna_embedding_audit/summary.json; scripts/audit_rna_embeddings.py; configs/rna_embedding_audit.yaml

## 17. Protein context: integration without a clear gain

45 seconds

Protein bridges are useful for constructing a shared graph and exploring context, but more edges did not consistently improve RNA link prediction. We tested protein-context distillation, then a pair-specific residual using RNA–protein–RNA and longer protein paths with degree-preserving null controls. In the residual study, the null-penalty version reached AP 0.54353, while shuffled context reached 0.54473. This does not support the intended protein-specific gain. These numbers belong to separate protocols and must not be compared directly with the RNA pairing study’s 0.775 result. The honest conclusion is that integrated modeling is technically feasible, while evidence for predictive benefit from these particular protein-context treatments is negative or inconclusive.

Sources: docs/protein_context_results.md; docs/protein_residual_results.md; docs/protein_context_novelty_brief.md; docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 18. Prediction candidates and the novelty correction

60 seconds

We took a first discovery-oriented step by exporting saved unlabeled evaluation candidates. This was not an exhaustive all-pairs screen. The pilot contained 3,595 unique RNA pairs and selected a diversity-limited reading list. Initially, literal graph and mapped-export comparisons missed prior associations. A broader audit scanned 2,734,562 raw NPInter rows using conservative accession-version and name checks. It flagged 94 pairs with prior raw-source evidence and quarantined two additional pairs involving the CASC21-labelled node. The remaining 3,499 were simply not matched in those files. They are not 3,499 novel discoveries, and some already have external literature evidence. The leading miR-106a–CTD-2651B20.6 pair is explicitly catalogued as ncRI-40001062, citing PMID 25531890. The initial novelty suggestion for that pair is withdrawn.

Sources: docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; docs/rna_candidate_pilot_results.md; https://doi.org/10.1038/nchembio.1713

## 19. Unresolved identity: the CASC21-labelled node

80 seconds

The second candidate illustrates a different issue. Its node is called CASC21, with accession NONHSAG051250, but the stored sequence is 2,938 nucleotides. That sequence exactly matches RNAcentral URS0002338A7B, LncBook transcript HSALNT0143599 and NONCODE transcript NONHSAT216395.1. Its broad LncBook gene group lists PCAT1 and CASC21, which is not a transcript-specific identity guarantee. The NCBI CASC21 RefSeq NR_117099.1 is 585 nucleotides and does not match, or occur fully inside, the stored sequence. Different lengths alone do not prove the wrong gene: alternative isoforms or changing annotations are possible. However, we cannot interpret the score as a reliable CASC21 prediction until the transcript-to-gene mapping is reconciled. Fresh RNA-FM encoding reproduced the stored vector, confirming that the vector is genuine. It does not resolve the name. The candidate remains quarantined.

Sources: docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; https://rnacentral.org/api/v1/rna/URS0002338A7B/xrefs; https://ngdc.cncb.ac.cn/lncbook/gene?geneid=HSALNG0068395; https://www.ncbi.nlm.nih.gov/datasets/gene/103021164/; https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=NR_117099.1&rettype=fasta&retmode=text; docs/completed_experiments/rna_embedding_audit/summary.json; scripts/audit_rna_embeddings.py; configs/rna_embedding_audit.yaml

## 20. Conclusions and next validation

25 seconds

The project delivers an inspectable ncRNA knowledge graph and reproducible link-prediction experiments using genuine sequence embeddings. Pairing evidence improves the internal matched-candidate ranking, while alternative encoders and protein context do not consistently improve the tested recipes. Biological discovery remains unverified. The next work is identity reconciliation, alias-aware candidate filtering and a fresh versioned evaluation, followed by independent validation of the remaining candidates.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/report.md; configs/rna_encoder_comparison.yaml; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 21. Appendix: exact split and label counts

Appendix

The node counts shown in the main talk apply to partition 20261117. The table here lists the retained positive-pair counts and warm message topology across the three saved partitions. Every supervised set has one matched unlabeled candidate per positive. Expanded training retains fewer pairs than the available eligible set because strict matched candidates are not available for every query. The message graph is shared across label regimes, and supervised evidence is removed from topology. There are 9,276 representative prefix clusters across 9,835 RNA sequences. The operational cluster threshold is 90 percent identity with 80 percent shorter- and longer-sequence coverage. It is not a guarantee that every training–test sequence pair is below a homology threshold.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/protein_residual_results.md

## 22. Appendix: result variation and uncertainty

Appendix

Values are mean plus or minus sample standard deviation over initialization seeds 11, 23 and 37. The three partitions overlap in their underlying corpus, so they are not independent external replications. On the original partition, the paired bootstrap interval for genuine minus unary AP is 1.31 to 4.06 percentage points. On partition 20261120, genuine minus shuffled is 1.68 points with interval minus 0.41 to plus 6.35 points. This comparison is inconclusive. The saved-label audit has not rerun the model after exclusion of alias-recovered known associations from unlabeled candidates. Those results must remain a separate future version.

Sources: docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json

## 23. Appendix: prefix and full-window encoders

Appendix

The primary encoder comparison uses the first 1,022 nucleotides. The secondary treatment pools representations from overlapping windows over full resolved sequences, with overlap correction. Each cell is mean AP across three initialization seeds under the same downstream recipe and candidate partitions. Window pooling is not uniformly better and may change the relevance of prefix-only clustering, since long-sequence similarity beyond the prefix was not used to create the held-out groups. The fresh RNA-FM prefix control differs from the historical RNA-FM study, with a maximum individual-seed AP change of 0.01459. Do not combine the fresh and historical controls as one identical result. Input dimensions and projection parameter counts also differ across encoders.

Sources: docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/report.md; configs/rna_encoder_comparison.yaml

## 24. Appendix: historical benchmark and shared models

Appendix

The historical sweep recorded 1,752 full protocol runs and 1,776 task-level metric rows. It covered 114 applicable named methods from a saved OGB snapshot through project adaptations. These are not official leaderboard reproductions, and the sweep is not an equal-compute tuning comparison. Winners were selected using validation AUROC. A*Net cold-RNA inference depends on query batching and had unstable ranking metrics, so it needs a dedicated stability study. A shared GraphSAGE checkpoint predicted all three relation types, with AUROC 0.6813 for RNA–RNA, 0.7598 for RNA–protein and 0.9531 for PPI in its separate visibility regime. These show feasibility, not superiority. GraphGPT did not beat the specialized leaders under the project budget, including cold-RNA AUROC 0.5022.

Sources: docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json

## 25. Appendix: CTD prior evidence and arm ambiguity

Appendix

The raw NPInter witness ncRI-40001062 appears in both lncRNA and miRNA interaction files. It gives CTD-2651B20.6, accession NONHSAG016771, with hsa-miR-106a-3p, accession MI0000113, CLIP evidence, HeLa and PMID 25531890. The paper was published online in December 2014 and in the 2015 journal issue. This is sufficient to exclude a novelty claim for the catalogued association. However, MI0000113 is a precursor accession, and the primary experiment uses a pre-miR-106a probe, so the raw arm annotation is not independent proof of a specific 3p mechanism. The target’s 308-nt sequence matches RNAcentral URS000006E1E3 and Ensembl ENST00000563103.1. Its CAUUGCAA motif at positions 75 to 82 is a sequence observation, not experimental validation of that site.

Sources: docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; https://doi.org/10.1038/nchembio.1713; https://rnacentral.org/api/v1/rna/URS000006E1E3; https://rest.ensembl.org/lookup/id/ENSG00000260035?expand=1&content-type=application/json

## 26. Appendix: evidence, limitations and next steps

Appendix

The graph statistics, run plans, per-seed results and correction audits are saved in the project evidence folder. The current repository test suite passes 415 tests. Tests and replay support implementation reproducibility, not biological truth. The remaining limitations include source-study dependence, representative prefix rather than homology-family splits, sampled unlabeled negatives, prior test inspection and identity uncertainty. The next priority is to reconcile the CASC21-labelled input, extend alias-aware exclusion to candidate construction and run a new versioned evaluation. New hypotheses then require transcript- and arm-specific prior-evidence checks, relevant biological context and independent experimental or external-data confirmation. The project makes no global architecture-novelty claim.

Sources: docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml; docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json; docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/report.md; configs/rna_encoder_comparison.yaml; docs/completed_experiments/rna_embedding_audit/summary.json; scripts/audit_rna_embeddings.py; configs/rna_embedding_audit.yaml; docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json; NPInter v5: https://doi.org/10.1093/nar/gkac1002; RNA-FM: https://arxiv.org/abs/2204.00300; GraphSAGE: https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html; seed-targeting concepts: https://elifesciences.org/articles/05005