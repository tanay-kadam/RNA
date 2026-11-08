# More labels and cold-query training: completed follow-up

Finding: **stronger_internal_improvement**.

On the original cohort, the frozen selected predictor reached **AP 0.77535**, versus **0.75705** for the previous ensemble: **+1.83 AP percentage points**, positive on all three initialization seeds; descriptive 95% interval **[0.49, 3.38] pp**. It uses one width64 network per seed rather than a four-network ensemble per seed.

The study tests two separate factors: additional eligible warm-node evidence labels and masking training-query neighborhoods to resemble cold RNAs. It keeps message topology identical between label regimes, removes every eligible supervised evidence pair from that topology, and holds pairing-channel normalization fixed on the legacy training subset. Each condition receives the same search effort.

## Locked validation choices

- **RNA baseline:** expanded labels / masked neighborhoods / width64; mean development validation AP **0.74643**.
- **Genuine pairing:** expanded labels / masked neighborhoods / width64; mean development validation AP **0.78446**.
- **Shuffled pairing:** expanded labels / masked neighborhoods / width64; mean development validation AP **0.74838**.

Frozen previous raw-pairing ensemble validation AP: **0.76372**. The new raw model must exceed this by >0.002 and both equally selected controls by >0.01 before further test evaluation.

![Study outcome](completed_experiments/rna_cold_training/study_result.png)

## Available supervision and topology

- Partition **20261117**: 4483 eligible warm evidence pairs; legacy 1243 vs expanded 4216 retained labels; 267 additional pairs lack a strict matched negative. Common message graph 37942 edges; validation/test observed pairs 623/977.
- Partition **20261119**: 4841 eligible warm evidence pairs; legacy 1398 vs expanded 4569 retained labels; 272 additional pairs lack a strict matched negative. Common message graph 38604 edges; validation/test observed pairs 500/814.
- Partition **20261120**: 3597 eligible warm evidence pairs; legacy 1010 vs expanded 3371 retained labels; 226 additional pairs lack a strict matched negative. Common message graph 38792 edges; validation/test observed pairs 432/1991.

## Held-out outcomes

- Partition 20261117, **RNA baseline:** AP **0.74838 +/- 0.00229**.
- Partition 20261117, **Genuine pairing:** AP **0.77535 +/- 0.01068**.
- Partition 20261117, **Shuffled pairing:** AP **0.74818 +/- 0.00521**.
- Partition 20261119, **RNA baseline:** AP **0.78939 +/- 0.00390**.
- Partition 20261119, **Genuine pairing:** AP **0.80830 +/- 0.01018**.
- Partition 20261119, **Shuffled pairing:** AP **0.78361 +/- 0.00998**.
- Partition 20261120, **RNA baseline:** AP **0.62203 +/- 0.00368**.
- Partition 20261120, **Genuine pairing:** AP **0.64049 +/- 0.01502**.
- Partition 20261120, **Shuffled pairing:** AP **0.62366 +/- 0.01030**.

Across the three overlapping partitions (mean of partition means +/- sample SD of those means):

- RNA baseline: **0.71993 +/- 0.08723**. This describes split variability, not independent external replication.
- Genuine pairing: **0.74138 +/- 0.08891**. This describes split variability, not independent external replication.
- Shuffled pairing: **0.71848 +/- 0.08401**. This describes split variability, not independent external replication.

## Paired differences for selected genuine pairing

- Partition 20261117 vs **unary**: **+2.70 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.31, 4.06] pp.
- Partition 20261117 vs **decoy_seed**: **+2.72 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.22, 4.04] pp.
- Partition 20261117 vs **prior_ensemble**: **+1.83 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [0.49, 3.38] pp.
- Partition 20261117 vs **prior_single**: **+2.36 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.11, 3.85] pp.
- Partition 20261119 vs **unary**: **+1.89 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [0.64, 3.29] pp.
- Partition 20261119 vs **decoy_seed**: **+2.47 AP percentage points**; 3/3 positive seeds; descriptive 95% interval [1.19, 3.78] pp.
- Partition 20261120 vs **unary**: **+1.85 AP percentage points**; 2/3 positive seeds; descriptive 95% interval [0.20, 5.99] pp.
- Partition 20261120 vs **decoy_seed**: **+1.68 AP percentage points**; 2/3 positive seeds; descriptive 95% interval [-0.41, 6.35] pp.

**Scope of replication:** additional-partition mean gains are positive against both controls, but individual-seed and interval support is weaker on the harder partition. Specifically: partition 20261120 vs unary: 2/3 positive seeds, lower descriptive bound 0.20 pp; partition 20261120 vs decoy_seed: 2/3 positive seeds, lower descriptive bound -0.41 pp. Do not describe every split/control comparison as conclusive. The large absolute AP variation across partitions also rules out a claim of uniformly high generalization.


All four genuine-pairing factorial cells at the selected width are disclosed as secondary ablations. They cannot replace the validation-selected primary cell after test. Their matched graph and sampler isolate label utilization and query masking; historical comparisons also change topology/sampling, so the entire historical difference cannot be assigned to a single factor.

## What the factorial comparison explains

- Partition 20261117: adding cold-query masking to expanded-label training changes AP by **+2.71 points**, with 3/3 positive seeds at the same width and graph.
- Partition 20261119: adding cold-query masking to expanded-label training changes AP by **+2.82 points**, with 3/3 positive seeds at the same width and graph.
- Partition 20261120: adding cold-query masking to expanded-label training changes AP by **+2.51 points**, with 3/3 positive seeds at the same width and graph.

Full conditional effects for both factors are exported in [factorial_effects.csv](completed_experiments/rna_cold_training/factorial_effects.csv). Masking with only the legacy label set does not improve every partition, so the result supports the combined recipe rather than a universal standalone masking benefit.


## Method, verification and limits

Every epoch samples a mask over warm nodes (fraction0.25) and keeps positive/negative query blocks with a masked head. Both recipes use these same blocks. The masked recipe additionally removes all message edges incident to the sampled mask; the intact recipe retains the common graph. Features, model architecture, optimizer budget and head-sampling rule are shared. The fixed graph already excludes validation/test RNA nodes. No protein features or fabricated embeddings are introduced.

The original partition test was previously inspected. The two extra partitions were fixed before development, and only frozen configurations are repeated there. They still reuse the same corpus and overlapping RNA/source evidence; they are not external independent confirmation. CD-HIT groups are representative prefix-sequence clusters, not guaranteed family/homology disjointness. Source tags are not independent wet-lab certification; negatives are unlabeled; AP on matched balanced candidates is not all-pairs precision or classification accuracy.

Training ideas have established antecedents: [GraphSAGE](https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html) and [DropEdge](https://arxiv.org/abs/1907.10903). The project-specific contribution remains mature-miRNA evidence integration with controlled ncRNA link learning; no claim to invent neighborhood dropout or establish global novelty.

Audit: **108 full fits and individual smokes checked**, **54 final prediction sets independently recomputed**, **381 repository tests passed**. Selected checkpoints are replayed against saved canonical validation scores, a fresh device reload and an explicit CPU reference at score atol=rtol2e-5. Source, plan, split, model and selection hashes are preserved.

- [Audited result](completed_experiments/rna_cold_training/audited_results.json), [all fits](completed_experiments/rna_cold_training/training_trials.csv), [locked selection](completed_experiments/rna_cold_training/selection.json), [evidence manifest](completed_experiments/rna_cold_training/evidence_manifest.json), [source and prediction archive](completed_experiments/rna_cold_training/verified_evidence.zip).
- [Fixed experiment plan](rna_cold_training_plan.md), [original positive pairing study](rna_pairing_results.md), [previous ensemble study](rna_pairing_ensemble_results.md). Prior negative/failed studies are retained. Your proposal remains unchanged.
