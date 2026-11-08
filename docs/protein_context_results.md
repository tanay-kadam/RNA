# Protein-context transfer: completed contribution and results

Status: 60/60 full training runs completed on seeklab, 60/60 checkpoint replays passed, and all 345 repository tests passed (zero failures/errors/skips). Three seeds: 17, 29, 43. These are new experiments on the sequence-covered graph, separate from the earlier leaderboard sweep.

## What was added

An original, AI-assisted plain-PyTorch implementation of an availability-aware, three-view RNA interaction teacher and a graph-free sequence student. The teacher separately models RNA sequence, RNA neighbors, and protein/PPI context. A masked gate gives exactly zero weight to unavailable neighborhood views. The student receives only sequence/type features and learns from training labels plus detached teacher predictions. It cannot consume graph edges through its encoding interface.

The course-project contribution is the task-specific method, its implementation and the controlled investigation of **whether biologically assigned protein context transfers useful information to RNA-RNA prediction when evaluation RNA topology is completely unavailable**. It does not establish invention of gating, distillation or heterogeneous GNNs. See the [frozen design and related-work boundaries](protein_context_contribution.md).

Important implementation files:

- [Graph preparation and protocols](../src/graph/protein_context.py): sequence-covered induced graph, exact encoder-input groups, disjoint message-passing/supervised edges, degree/subtype matching and degree-preserving bridge shuffling.
- [Models and objective](../src/models/protein_context.py): mean GraphSAGE references, three-view fusion, symmetric decoder, sequence student and temperature-scaled Bernoulli KL distillation.
- [Training](../scripts/run_protein_context_transfer.py): verification of genuine feature provenance, fixed configurations, teacher dependencies and validation-AP checkpoint selection.
- [Recommended scheduler](../scripts/queue_protein_context_transfer_v2.py): independent same-GPU smoke-to-training pipelines, failed-teacher propagation, controller lock and final verification after all training.
- [Versioned verifier](../scripts/verify_protein_context_transfer_v3.py): checkpoint replay, prediction preservation, metric recomputation and predeclared paired contrasts.

## Data and evaluation

The induced graph contains **20,581 nodes** (9,835 RNAs and 10,746 proteins) and **299,277 unique undirected edges**: 82,160 RNA-RNA, 130,598 RNA-protein and 86,519 protein-protein. Missing-sequence nodes and incident edges are removed. RNA-FM and ESM-2 remain frozen.

Ten conditions were evaluated on random-edge and cold-sequence-group splits. Cold grouping keeps identical normalized RNA-FM inputs together, including transcripts sharing the encoded 1,022-base prefix. There are 9,400 distinct encoder-input groups. This is exact-input independence, **not homology-family independence**. All held-out RNA IDs are excluded from training labels, negatives and every auxiliary edge. Cold validation/test cross-edges are dropped.

Seventy percent of each split's training positives form the message-passing graph; the remaining 30% supply supervised positives. Supervised pairs never appear in message passing. All conditions use the same saved positive/nonedge and ranking candidates. Nonedges are unlabeled candidates, not experimentally established negatives. All target test edges stay hidden at inference.

Maximum 150 epochs per stage, minimum 20, patience 15, hidden width 64, Adam lr 0.001, dropout 0.2. Checkpoints are selected by validation AP. Distillation weight 0.5 and temperature 2 were fixed before training. Student architecture, initialization and minibatch ordering are matched across student conditions. Teacher plus student costs more than a plain student; stage times are reported separately. GPU training is small and fast at this graph/model size; data preparation, imports and verification have additional wall time.

## Primary result: protein-specific benefit was not established

Cold-sequence-group test average precision, mean +/- sample SD across three seeds:

- Plain sequence MLP: **0.54997 +/- 0.00282**.
- Student distilled from RNA-only teacher: **0.55878 +/- 0.00367**.
- Student distilled from correct-protein teacher: **0.55755 +/- 0.00474**.
- Student distilled from shuffled-protein teacher: **0.55660 +/- 0.00374**.

The protein-distilled student improves over the identical plain MLP by **+0.00758 AP**, or **+0.758 percentage points**, with paired sample SD 0.00751 and positive changes on all three seeds. However, it is **-0.00122 AP below RNA-only distillation** on average, with only one positive seed. Its advantage over degree-preserving shuffled bridges is **+0.00095 AP**, with paired SD 0.00133 and only two positive seeds.

Therefore the predeclared protein-context hypothesis is **not supported under these controls**. Distillation shows a descriptive benefit over the plain student, but this cannot be credited specifically to biologically assigned protein partners. This does not establish that proteins are uninformative in every setting; it concerns this construction, graph availability, candidates and fixed training budget.

## Secondary observations

- On random edges, RNA-only GraphSAGE obtains AP **0.70946 +/- 0.00221**, versus **0.69281 +/- 0.00599** for ordinary joint GraphSAGE. A larger connected graph does not automatically improve RNA interaction prediction.
- Learned fusion obtains cold AP **0.56339 +/- 0.00326**, versus mean fusion **0.55437 +/- 0.00720**. The paired gain is +0.00902 +/- 0.00996 AP: positive on all three seeds but variable. This does not establish superiority to all baselines or isolate a protein-specific effect.
- On cold RNA groups, the protein-context teacher has AP **0.56339**, while shuffled-protein fusion has **0.56331** on average. Their near-equality further cautions against attributing performance to specific biological bridges.
- All graph views are unavailable for truly isolated cold RNAs; teacher fusion then falls back exactly to its sequence branch. The student's deployment interface makes that constraint explicit.

No test-set winner switching or post-result hyperparameter search was performed. The protein-specific hypothesis was retained and reported as unsupported, rather than relabeled as a success after seeing the test data.

## A defensible proposal/report statement

"We construct a sequence-covered ncRNA/protein knowledge graph and develop an availability-aware multi-view teacher with a sequence-only distilled student for ncRNA interaction prediction. Our evaluation separates training supervision from message passing, holds identical encoder inputs in the same cold partition, and uses RNA-only and degree-preserving bridge controls to test the source of transfer. Initial three-seed experiments show that distillation improves over a plain sequence predictor, while a specific benefit from protein context is not established. The contribution is a reproducible method and controlled analysis of when graph connectivity translates into predictive utility."

This is suitable as a truthful account of completed work, not a promise of a future improvement or a claim of global method priority. The course's novelty criterion still requires a careful comparison with related methods and accurate disclosure of code/tool assistance. A polished graph explorer and biological case studies are separate demo work and are not claimed completed here.

## Verification and evidence

All 60 full runs used the full configured budget/early-stopping rule; smoke runs are separate. All checkpoints/prediction hashes were checked during export. All 60 checkpoint replays and symmetric/different-query-batch checks passed, using score atol/rtol 2e-5. Saved arrays are the canonical metric source.

The first verifier stopped on GPU inference's tiny AP rank drift. A subsequent check also exposed an inappropriate exact comparison between metrics from fresh versus saved floating-point scores. Separate versioned verifiers preserve the original training code, plan, failed checks, predictions and checkpoints. The final verifier permits AP scalar drift no greater than 1e-6 **and** requires compatibility with the AP interval induced by the unchanged score tolerance. The largest observed AP difference was **8.51915e-8**. No training was rerun, no checkpoint was changed, and score replay tolerances were not widened. This is an implementing-agent audit, not independent external review.

- [All verified results and paired contrasts](completed_experiments/protein_context_transfer/verified_results.json).
- [All 60 per-seed result rows](completed_experiments/protein_context_transfer/per_seed_results.csv).
- [Evidence receipt](completed_experiments/protein_context_transfer/evidence_summary.json).
- [345-test JUnit result](completed_experiments/protein_context_transfer/final_tests.xml).
- [Verified source/evidence bundle](completed_experiments/protein_context_transfer/verified_evidence.zip): 412 files, all file hashes checked after SSH download; no raw databases, feature matrices or large checkpoints included. Full inputs/checkpoints/predictions remain under `/home/tkadam/rna_remote/results/runs/` on seeklab.

The original frozen design file describes its status at design time; this results document is the completion update. Existing leaderboard scores must not be compared numerically as if this new filtered graph and stricter supervision protocol were unchanged.
