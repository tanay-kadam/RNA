# Five IJCAI candidates: completed bounded pilots

November 9, 2026. These experiments tested restricted implementations and data prerequisites for the [five proposals](five_ijcai_candidates_20261109.md). **No candidate is established as a successful new IJCAI method.** This is a conclusion about the evidence obtained here, not a proof that every future method in these directions must fail.

The initial [evaluation plan](five_ijcai_pilots_plan_20261109.md) and YAML were saved before fitting. Computational and regularization controls were added after initial results were inspected and are explicitly post-pilot. Detailed outcomes are in the [consolidated summary](completed_experiments/ijcai_pilots_20261109/summary.json), [verification receipt](completed_experiments/ijcai_pilots_20261109/verification.json), and [artifact hashes](completed_experiments/ijcai_pilots_20261109/artifact_manifest.json).

## What worked and what did not

| Idea | Actual test | Finding | Decision from this pilot |
|---|---|---|---|
| Repair models after entity corrections | 15 controlled merge/correction cases using real RNA topology and verified features | Exact ridge updates matched rebuilding, maximum prediction discrepancy 2.96e-13. Median solver speedup 0.765x; feature rebuilding was not incremental. | Restricted correctness works. Standard sufficient statistics already gives the result; no new efficiency or methods contribution established. |
| Certified full-sequence interaction search | 36 real-sequence cases for each of two branch-and-bound versions and one ordinary filtering baseline | All score comparisons matched exhaustive evaluation. Cached branch-and-bound median speedup 0.494x; ordinary exact filtering 12.425x. | Both branch-and-bound versions fail the preset 2x speed gate. The simple filter is a strong required baseline. No trained predictive improvement was tested. |
| Compact uncertainty over valid folds | 120 calibration and 120 test reference structures, with exact grammar checks | Test reference coverage 100/120 = 83.3% against nominal 90%; mean fraction of individually possible allowed pairs = 100%. | The implementation runs, but its pair-level conclusions are uninformative in this setting. No useful new inference contribution demonstrated. |
| Select RNA libraries with controlled cross-reactivity | Real-source format audit and a separately labeled synthetic panel stress test | None of seven purported XLSX supplements was an XLSX archive. Synthetic ordinary simultaneous calibration achieved 90.2% panel coverage. | Biological evaluation remains data-gated. The synthetic result demonstrates an established calibration mechanism. |
| Transfer chemical-edit effects | 3,521 metadata-matched contrasts; three source/scaffold-separated partitions; additive versus contextual edit models | Contextual test MAE averaged 9.963 inhibition percentage points, versus 8.707 for zero change. All contextual test R2 values were negative. | No reliable transfer advantage over the simple control. The small contextual gain over additive features is insufficient. |

## 1. Entity correction: exactness is supported, the proposed contribution is not

Each of five seeds selected 1,800 sequence-covered RNA nodes from the existing graph. Three error sizes introduced 5, 20 or 50 controlled identifier merges. Rebuilding the corrected problem changed pooled node features, one-hop neighborhood features, canonical pairs and supervised examples. Standard remove/add sufficient-statistics updates then reproduced the corrected ridge-regression solution in all 15 cases.

Median changed/inserted row fraction was 38.5%. The median retrain-solver-time divided by update-solver-time was 0.765, offering no observed solver advantage in these small problems. These timings exclude the feature reconstruction and change-detection work; they must not be called end-to-end incremental speedups. The inputs were real, but the identity errors were generated and their corrections supplied. No naturally adjudicated revision cohort or GNN unlearning result was produced.

**Interpretation:** the motivating propagation problem can be instantiated, and exact restricted repair is feasible. This implementation reduces to a standard algebraic baseline. A future contribution would need efficient dependency-aware reconstruction and an advantage over ordinary update/retraining methods.

## 2. Search: ordinary filtering beats the tested branch-and-bound methods

The benchmark uses complete sequences as supplied in the public bacterial target-prediction benchmark. It scores every eligible ungapped 8-nt window pair using a fixed additive pairing score plus a bounded neural residual. The residual weights are randomly initialized across three seeds. This is an algorithmic overhead/soundness test, not training or biological interaction validation, and the sequences supplied by a benchmark need not represent entire native transcripts.

The initial branch-and-bound implementation evaluated very few full neural scores but spent excessive time computing bounds: median speedup 0.0139x. Caching occupancy masks and vectorizing terminal blocks improved runtime to 0.494x, still approximately twice as slow as exhaustive vectorized scoring. The coarse terminal blocks evaluated about 98.9% of candidates.

A stronger ordinary baseline computes the cheap additive score `b` everywhere. If the residual is bounded by `s`, any candidate with `b < max(b) - 2s` cannot beat the guaranteed lower bound on the best candidate. Evaluating the neural score only on the remaining candidates was exact and achieved median 12.425x speedup over exhaustive scoring. This is an established bounded-residual filtering argument, not a new learned search algorithm.

**Interpretation:** efficient exact filtering works for this restricted scorer. The proposed branch-and-bound constructions do not improve on it. Full duplex grammars, accessibility, trained representations, predictive accuracy and learned tight bounds remain untested. No universal complexity or biological guarantee follows from these results.

## 3. Folds: broad sets with weak observed usefulness

The downloaded bpRNA-new archive contains 5,401 structure records. Four records fail strict parser validation and are recorded individually rather than repaired. The length filter excludes 2,753 validly parsed records; a further 43 fail the declared canonical, minimum-loop, pseudoknot-free grammar. Of 2,601 eligible records, a preset hash ordering selects 240 for this bounded pilot, split equally into calibration and test sets.

The scorer is a fixed Nussinov-style score. Split-conformal calibration defines a whole-structure score threshold; ordinary max-sum inside/outside computes the best score containing each potential pair. The implementation is checked against exhaustive enumeration on tiny independent test cases.

Observed reference-label coverage is 83.3%, and every individually allowed pair remains possible at the calibrated threshold on every test record. This does not imply that every combination of those pairs belongs to the exact structure set. It means the tested pair-level queries provide no exclusions. Finite observed coverage on one correlated sequence split does not refute a marginal conformal theorem; the data also lack the family independence needed for a stronger transfer interpretation.

**Interpretation:** a feasible packed grammar and its standard queries are implementable. A new useful representation/learning method and an advantage over existing structured conformal inference were not demonstrated. Reference structures are not measurements of complete physical conformational ensembles.

## 4. Libraries: real evaluation not completed

Seven PMC supplement URLs returned small HTML responses instead of usable spreadsheets. The Europe PMC supplement endpoint returned an XML response saying the article was not open access for that service. HTTP 200 and a filename ending in XLSX were not treated as evidence of a valid data table. The [source receipts](completed_experiments/ijcai_pilots_20261109/source_receipts.json) preserve those outcomes.

A separate simulation uses 2,000 panels of 26 components with shared-endpoint and individual residuals, split into calibration and test halves. Pointwise calibration covered all entries of zero out of 1,000 test panels; ordinary maximum-residual calibration covered 902/1,000. This illustrates the known distinction between marginal and simultaneous coverage. It does not validate a new library selector, an RNA error model or biological risk control.

Under a simple independent-panel binomial evaluation, observing zero failed panels would require 29 independent panels to put a one-sided 95% upper bound below 10% failure probability. This is a requirement of that particular assessment, not an impossibility result for other assumptions or methods. A single published cross-reactivity matrix is not hundreds of independent panels.

**Interpretation:** this idea remains untested biologically with the sources successfully obtained here. It should not be reported as successful or experimentally refuted.

## 5. Chemistry: available matched contrasts, poor source/scaffold transfer

Twelve usable per-target downloads supplied 38,896 unique row IDs. This is the downloaded subset, not the complete advertised database. Strict sequence, outcome, metadata and in-vitro-compatible concentration checks retain 24,018 rows; positional-annotation parsing excludes 3,773 of those. Compatible same-scaffold/source/cell/dose/time/target/accession groups yield 3,521 contrasts across 2,285 groups, 768 exact two-strand scaffolds and 22 patent-title groups.

The additive model shares positional chemical-effect features. The contextual model adds local base context and neighboring modification interactions with the same feature-hashing size and validation budget. Both are small ridge contrast models. Each partition holds out source-title groups and removes exact validation/test scaffolds from training. Each test partition has four held-out source groups. Patent titles approximate patent families; more rigorous family and similarity-level exclusions remain future work.

The initial four-value regularization search selected its largest penalty in every case. A disclosed post-pilot control extends the search to 1,000,000 and includes predicting zero change as a validation-selectable option. The selected models remain nonzero, but their test transfer is weak:

| Partition seed | Zero-change MAE | Additive-edit MAE | Contextual-edit MAE | Contextual test R2 |
|---|---:|---:|---:|---:|
| 11 | 3.061 | 3.039 | 3.034 | -0.105 |
| 23 | 9.944 | 13.877 | 13.859 | -0.432 |
| 37 | 13.115 | 13.016 | 12.995 | -0.032 |
| Mean of partition values | 8.707 | 9.977 | 9.963 | — |

MAE units are inhibition percentage points. Context improves over additive features by only about 0.0145 points on average. It slightly beats zero change in two partitions and loses substantially in the third; its average error is about 14.4% higher. These overlapping partitions are not three independent datasets.

All six selected control-model coefficient files were reloaded and replayed against saved sparse test designs. Test MAE and R2 were recomputed directly from saved predictions and truth. They agree with the reported metrics. No cross-patent difference is interpreted as a causal chemical-edit effect. ENsiRNA, FRAMEs and MoCHI were not reproduced in this bounded pilot, and no external or prospective validation was performed.

**Interpretation:** the source contains enough metadata-matched comparisons for an actual pilot, which is a useful feasibility finding. The tested edit-transfer implementation does not demonstrate robust utility or the proposed methodological contribution.

## Reproduction and evidence

The final remote repository test run passed **458 tests, zero failures, zero errors and zero skips**. The first run's five GraphGPT failures/errors were due to using the wrong Transformers environment. Prepending the existing `.leaderboard_envs/graphgpt_deps` restored its required dependencies; the final complete suite passed after the search-filter implementation was added. The new pilot file contains nine tests covering parsing, graph transformation, exact updates and search/folding correctness. [Final test receipt](completed_experiments/ijcai_pilots_20261109/final_tests.xml).

Runs were executed on `seeklab-01.ece.ncsu.edu`, under `/home/tkadam/rna_remote`, with Python 3.10.12. These bounded probes use CPU algorithms; the prior RNA-FM bundle carries its genuine GPU-forward provenance. Its `feature_coverage.json` was checked for `rna_fm_used: true` before the graph probe. The server's existing data and prior runs were preserved. Source snapshots for the initial runs and subsequent controls remain in separate archives, and the finalizer verifies their code hashes rather than assuming current files are identical to every earlier version.

```sh
cd /home/tkadam/rna_remote
export PYTHONPATH=.leaderboard_envs/graphgpt_deps:.meeting_deps:.integrated_deps:.pivot_deps
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4
python3 -m pytest tests/ -q
python3 scripts/finalize_ijcai_pilots.py
```

The three run directories are:

- `results/runs/rna_ijcai_pilots_20261109_v1/` — initial probes, receipts and consolidated summary.
- `results/runs/rna_ijcai_pilot_controls_20261109_v1/` — corrected parser, cached search and expanded chemical regularization controls.
- `results/runs/rna_ijcai_search_filter_20261109_v1/` — ordinary exact-filter baseline and final repository tests.

The corresponding YAMLs, runner, source-fetcher, restricted algorithm module, tests and finalizer are versioned source. Raw datasets, sparse matrices, coefficient arrays and detailed machine artifacts remain in ignored directories. The local small evidence export contains 23 hashed files plus its artifact manifest. Verification is same-author scripted recomputation, not independent review.

**Research decision:** retain the data and exact baselines, but do not present these five pilots as five novelty successes. Continuing any candidate requires a specifically new algorithm or useful capability that exceeds the controls above; launching a larger model alone would not establish that contribution.
