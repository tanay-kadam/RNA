# RNA/protein link prediction: completed experiments

## Completed scope and provenance

Training completed on seeklab on 22 October 2026. Audited on 24 October 2026. All 468 full runs completed: 456 controlled comparisons and 12 unified-checkpoint runs; zero failed shards. Forty-five smoke runs are excluded. The implementing agent recomputed all 492 task-level metric records, checked 15 split protocols, verified validation checkpoint selection, and replayed 60 representative scorers/checkpoints, including all four unified models on all three tasks. This is an artifact audit, not an independent scientific review.

The suite contains 20 methods: popularity, common_neighbor, adamic_adar, resource_allocation, jaccard, mlp, matrix_factorization, gcn, sage, rgcn, hgt, distmult, complex, rotate, transe, deepwalk, node2vec, ncn, buddy, elph. Only the four message-passing encoders and five structural controls receive all three graph contexts. The OGB source snapshot contains 183 entries and 117 distinct method names. The remaining named leaderboard variants have NOT been run; zero official OGB benchmark scores were reproduced. NCN/BUDDY/ELPH use pinned author code with project adapters. HGT is the repository's HGT-style implementation.

## How training and splits work

Random-edge evaluation uses 85% training, 5% validation and 10% test positive pairs. Canonical undirected pairs are split before graph construction. The identical saved splits and candidates are reused across methods and contexts within each seed.

Cold-node evaluation assigns 5% of target nodes to validation and 10% to test, disjointly. All edges touching test/validation cold nodes are excluded from training labels, training negatives and auxiliary message-passing structure. Edges joining a validation-cold node to a test-cold node are dropped and counted. Cold evaluation includes cold–warm and same-group cold–cold pairs; it is not exclusively cold–cold prediction. Reference sequence features remain available at evaluation.

Classification uses one filtered nonedge per retained positive with matching endpoint subtype and tie-preserving training-degree bins (200 bins). Known positives and classification negatives from other splits are excluded. Candidate shortages drop the affected positive query and are recorded; scores therefore apply to the retained candidate population. Uniform negatives are a separate diagnostic. Ranking retains at most 1,000 positive queries with exactly 100 unique matched negative tails per query (20 degree bins), filtered against known positives and prior classification negatives. Ties use mean optimistic/pessimistic rank.

Neural runs use hidden size 64, two layers, dropout 0.2, Adam lr 0.001, at most 150 epochs, minimum 20 epochs and patience 15. At most 100,000 supervised pairs are sampled per epoch. NCN instead uses target-masked minibatches and multiple optimizer steps per epoch. Checkpoints are selected on fixed validation AUROC; F1 thresholds use validation labels only. Three seeds (0, 1, 2) are reported as mean ± sample SD. Walks use five length-20 walks/node, window 5 and three unsupervised epochs; isolated cold nodes receive zero vectors. The common budget is not equivalent optimization or hyperparameter tuning across methods.

## Which model should I present?

Models below are selected by mean validation AUROC among the 20 target-only methods, then their untouched test scores are reported.

RRI / random: ncn; test AUROC 0.7726 ± 0.0076, AP 0.7776 ± 0.0088, MRR 0.2819 ± 0.0153.

RRI / cold_node: elph; test AUROC 0.5492 ± 0.0069, AP 0.5417 ± 0.0060, MRR 0.0704 ± 0.0012.

PPI / random: ncn; test AUROC 0.9902 ± 0.0013, AP 0.9905 ± 0.0014, MRR 0.8593 ± 0.0152.

PPI / cold_node: mlp; test AUROC 0.8565 ± 0.0089, AP 0.8548 ± 0.0081, MRR 0.2947 ± 0.0090.

RNA performance falls sharply on held-out node IDs: ELPH reaches only about 0.55 AUROC, while PPI cold-node MLP reaches about 0.86. Cold-node RNA generalization remains weak under this protocol. PPI sequence features provide a useful cold-node signal, but a homology-cluster split has not been tested. NCN's random-split PPI score is very high; target held-out pairs are absent from the message-passing graph and checkpoint scores were replayed. Strong structural baselines and the diagnostic common-neighbor distributions indicate this split is substantially easier than unseen-protein evaluation. Do not call this an OGB result or prospective biological validation.

## Protein–protein data in detail

Human STRING v12 physical associations at combined score ≥700 produce 10,746 proteins and 86,519 unique undirected pairs. These are physical associations, including shared complexes; they are not all experimentally established direct binary binding. No edge weights are used by the predictors. PPI has 344 components, a largest component of 9,830 (91.48%), median degree 6, mean degree 16.10, and maximum degree 434. Highest-degree proteins: RPS27A (434), UBA52 (347), H4C6 (287), UBC (279), H3C13 (265). These hubs illustrate why uniform-negative and degree-matched comparisons must be distinguished.

ESM-2 t6/8M layer-6 mean-pooled features cover all 10,746 proteins (320 dimensions). 1,484 sequences are prefix-truncated to 1,022 residues. RNA-FM provides 640-dimensional features for 9,835/15,427 RNA nodes (63.75%); 5,518 encoded RNA sequences are truncated at 1,022 nucleotides. Unmapped RNA rows remain zero with explicit coverage/type flags. RNA and protein channels are separate and scaled using training-domain nodes; the other domain uses its shared available reference set. The same feature matrix is used across contexts.

NPInter yielded 516,032 human RNA–protein source rows; 170,496 mapped rows collapse to 163,835 unique bridges. 319,368 rows failed the RNA stage and 26,168 failed the subsequent protein stage. Ambiguous aliases are dropped. This restriction to existing RNA nodes creates selection bias and should be disclosed.

## Can we make one big network?

Yes, a mostly connected heterogeneous network is feasible. The graph has 26,173 nodes and 377,602 pairs: 127,248 RNA–RNA, 163,835 RNA–protein and 86,519 protein–protein. Adding the bridges reduces components from 1,002 in the disconnected union to 312; the largest component contains 25,461 nodes (97.28%). It still has 312 components, so describing it as one fully connected component would be inaccurate.

Predictive improvement is not consistent. Across the four neural models and two targets/splits, several paired differences are negative or small relative to seed variability. For random RNA prediction, GCN, GraphSAGE and R-GCN all lose AUROC when bridges are added. Cold RNA R-GCN gains 0.0138 ± 0.0117 AUROC, but absolute performance remains weak. Random PPI HGT gains 0.00238 ± 0.00065 over both target-only and disconnected-union controls; it does not exceed target-only NCN. These are initial three-seed observations without multiplicity correction or significance claims. A large mean GCN gain on random PPI has SD 0.0575 and is not a stable general benefit.

One model can also predict all three relation types from one checkpoint. The unified experiment holds out each relation separately, message-passes only their training-edge union, and selects one checkpoint by macro validation AUROC. GraphSAGE yields RNA–RNA AUROC 0.6813 ± 0.0049, RNA–protein 0.7598 ± 0.0050, and PPI 0.9531 ± 0.0015. These scores demonstrate feasibility, not superiority: the unified and controlled experiments have different auxiliary-edge visibility. All four shared model checkpoints were reloaded and all three task predictions reproduced.

## What can and cannot be claimed

SUPPORTED: the declared 468-run suite completed with reproducible saved metrics; RNA/protein bridges connect most nodes; a single shared checkpoint can score all three edge types.

SUPPORTED WITH CAVEAT: NCN is the validation-selected random-split winner among these fixed-budget target-only methods; cold PPI sequence-feature MLP generalizes to held-out IDs. These results use three seeds, one dataset construction and one shared hyperparameter budget.

UNSUPPORTED: joint training universally improves both RNA and PPI; all 117 leaderboard variants were tested; these scores match OGB protocols; or predicted nonedges are experimentally verified interactions.

Limitations: candidate nonedges are unlabeled, not verified negatives; random partitions preserve complexes, homologs and study-specific evidence; cold IDs are not cold sequence families; source annotation and pretrained encoders may contain unsupervised sequence overlap. No temporal, leave-study-out, homology-cluster, tissue-specific or prospective validation was performed. The original RNA graph's source study provenance cannot be reconstructed solely from this bundle. Feature missingness and transcript mapping affect RNA coverage. Protein features are smaller-model embeddings, and long-sequence prefix truncation loses information. Small paired gains need more seeds and properly tuned models before strong claims. No hyperparameter search was run. Existing historical metrics are not directly comparable to this corrected protocol and feature bundle.

## Run time and reproducibility

The full training matrix ran concurrently on eight NVIDIA L40S GPUs from 2026-10-22T19:41:20+00:00 to 2026-10-22T19:52:40+00:00, 11.3 minutes wall time. This excludes downloads, mapping, sequence feature generation, smoke tests and audit. Actual per-model per-run median/min/max timings are in diagnostics.json and the interactive review. Every run retains summary.json, resolved YAML, links_report.txt, logs and predictions; learned models retain checkpoints and histories. run_artifact_manifest.json hashes the artifacts. environment.json records dependencies and pinned author commits. final_source.tar.gz and its manifest preserve the finalized source.

Recompute: env PYTHONPATH=/home/tkadam/rna_remote/.meeting_deps python3 scripts/audit_meeting_results.py --config results/runs/meeting_linkpred_20261022/execution_config.yaml --replay-gpu 0

Remote root: /home/tkadam/rna_remote. Suite: results/runs/meeting_linkpred_20261022. Individual directories use the same prefix followed by target, split, context, model and seed. Raw data, generated graphs and checkpoints stay on SSH and are not committed.

Preparation failures are preserved: initial missing-ptflops encoder smoke, an initial YAML version-string setup failure, failed live Ensembl retrieval attempts, and a corrupted overlapping-download archive detected by CRC and replaced before the graph/features/training were built. The downloader now uses unique temporary paths and CRC checks. NONCODE coordinate retrieval used an expired-certificate exception recorded in config/source provenance. The original unverified legacy features were not reused. The full test log records 184 passed tests before the matrix.

## How this differs from OGB

ogbl-ppa covers proteins across 58 species and mixed biological associations; its throughput split evaluates Hits@100 against 3 million negative edges. This experiment uses human STRING v12 physical associations, random/cold-ID splits, AUROC/AP and MRR against 100 negatives/query. The scores are not comparable. OGB's biomedical knowledge graph has protein, disease, drug, side-effect and function entities; adding RNA requires mapped biological bridge edges. The linked leaderboard spans seven datasets and many specialized variants. Remaining methods such as SEAL, Neo-GNN, NCNC, SUREL and GraphGPT require separate faithful adapters/pilots; they are not silently represented by this suite's baselines.

OGB leaderboard snapshot (method inventory): https://ogb.stanford.edu/docs/leader_linkprop/

OGB link prediction dataset/protocol definitions: https://ogb.stanford.edu/docs/linkprop/

NCN author implementation: https://github.com/GraphPKU/NeuralCommonNeighbor

BUDDY/ELPH author implementation: https://github.com/melifluos/subgraph-sketching

ESM author repository: https://github.com/facebookresearch/esm
