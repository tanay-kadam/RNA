# Stronger path-search check: stop this prototype

Completed November 11, 2026. Run: `rna_path_controls_20261111_v1`.

**Do not spend time on a full run of the current frontier method.** Its earlier modest gain disappears against stronger known search controls, including on two previously unused RNA activity assays. Simple controls attain the minimum possible measurement cost on the fresh endpoints.

| Cohort | Frontier prototype | Control fixed using the old validation families | Success, both |
|---|---:|---:|---:|
| Old control-selection families | 13.71 | **5.00** | 100% |
| Other three previously used families | 12.14 | **5.19** | 100% |
| Fresh CPEB3, Beck 2022 | 21.08 | **5.00** | 100% |
| Fresh hammerhead, Roberts 2023 | 11.58 | **5.00** | 100% |

Values are mean distinct measurements per certified path, including both endpoints. The selected control is `lazy_probability_failfast`: a probability-weighted lazy-path search with a fail-fast query selector. It was chosen on the old first-two-family cohort, before using fresh results for any choice. The candidate and policy parameters were unchanged throughout.

On the fresh assays, the frontier uses **4.22 times** as many measurements for CPEB3 and **2.32 times** for hammerhead. Its required 20% saving fails in both cases. More training repetitions or RNG seeds on this version are not justified by these results.

## What ran

The [frozen protocol](path_controls_plan_20261111.md) and [configuration](../configs/rna_path_controls_20261111.yaml) were preserved before downloading fresh outcomes. The five Janzen families were already used in the previous pilot, so they are explicitly reused diagnostics here. The genuinely unused path-outcome assays were:

- **Beck 2022 CPEB3:** 21,321 measured self-cleavage variants. [Primary study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9421044/).
- **Roberts 2023 hammerhead:** 9,045 measured self-cleavage variants. [Primary study](https://elifesciences.org/articles/80360).

Both author-hosted RNAGym tables passed the fixed data checks: no missing/nonfinite scores, no negative activities, and no exact sequence overlap with the old path datasets. Both yielded 12 qualifying endpoint pairs, and all selected endpoints were positive. No endpoint pair was replaced after looking at its activity. An investigated switching-ratio assay was excluded before outcome download because its phenotype did not match direct activity.

There were **2,772 policy trajectories**: seven assays, twelve endpoint pairs each, eleven policies, three RNG seeds. All pairs were chosen by sequence and known topology, with Hamming distance four. The activity floor was half the weaker endpoint. All other labels were hidden until purchased. The fixed maximum budget was 80 measurements; failures contribute 81 to restricted mean cost. Three seeds are not three independent biological replicates.

The eleven policies were the unchanged frontier, optimistic-path uncertainty and correlated Thompson policies; bidirectional BFS and goal-directed search; and lazy forward, backward, alternating, bisection, fail-fast and probability-weighted fail-fast controls. All returned paths had to be certified from actual purchased measurements. New controls are explicit adaptations of existing search ideas to node assays, not claimed exact author-code or BISECT reproductions.

## The stronger controls change the conclusion

| Policy | Old control-selection cost | Fresh cost, assays weighted equally | Fresh success |
|---|---:|---:|---:|
| Frontier prototype | 13.7083 | 16.3333 | 100% |
| Previous optimistic-path control | 14.3333 | 23.2917 | 95.83% |
| Correlated Thompson | 16.7917 | 30.3472 | 97.22% |
| Bidirectional BFS | 36.4583 | 59.4167 | 58.33% |
| Model-free bidirectional goal search | 5.1250 | **5.0000** | 100% |
| Lazy forward | 5.0417 | **5.0000** | 100% |
| Lazy backward | 5.0833 | **5.0000** | 100% |
| Lazy alternating | 5.0833 | **5.0000** | 100% |
| Lazy bisection | 5.0417 | **5.0000** | 100% |
| Lazy fail-fast | 5.0833 | **5.0000** | 100% |
| Lazy probability-weighted fail-fast | **5.0000** | **5.0000** | 100% |

The old 4.36% validation saving was relative to the restricted optimistic-path baseline. It was a real result for that comparison, but it did not survive stronger controls. Even the simple model-free goal-directed search matches the selected belief-based control on both fresh assays. Activity prediction is unnecessary to attain the best possible cost for these particular fresh endpoint pairs.

As a **post-run descriptive diagnostic**, a path between sequences at Hamming distance four requires at least four single-substitution edges and five distinct measured nodes. This is a lower bound on every successful policy under the certificate requirement. The selected control reaches exactly five for every endpoint pair in both fresh assays, across all three seeds. There is no remaining measurement-cost improvement possible on those selected cases. This diagnostic changed no algorithm or gate.

This also identifies a limitation of the task/data: the sampled local-mutant neighborhoods admit very cheap feasible paths at the selected activity floor. The check rejects the current prototype on this task. It does not resolve the broader original problem of finding a bottleneck-optimal route between distant functional peaks.

## Novelty assessment

[LazySP, Dellin and Srinivasa 2016](https://arxiv.org/abs/1603.03490), already formulates expensive path checks around a choice of which unobserved part of a candidate path to evaluate. Its established selectors include forward, backward, alternating and bisection strategies. [Subsequent query-cost analysis](https://cdn.aaai.org/ojs/13879/13879-40-17397-1-2-20201228.pdf) studies this setting, while [Bayesian active edge evaluation](https://arxiv.org/abs/1711.07329) addresses belief-informed evaluation decisions.

The RNA feasibility component maps to expensive-edge checking by splitting each RNA vertex into an input and output vertex, putting its unknown viability on the connecting edge, and connecting adjacent RNA variants with known edges. The continuous activity observation can provide additional posterior information, but the current frontier rule establishes neither a new general objective nor a new acquisition result. Its candidate-path scoring and query selector operate inside an existing framework, and the stronger empirical comparison is unfavorable.

This was a targeted closest-prior-art check, not an exhaustive novelty proof. It supplies enough evidence to stop scaling this implementation; it does not establish that every future RNA path-search method would be unpublishable.

## Verification and limits

- **508 complete-repo tests passed**, zero failures/errors/skips, including sixteen new parser/search-control tests. [Test log](completed_experiments/path_controls_20261111/pytest_full.log).
- **540 historical trajectories reproduced exactly** for the three unchanged policies across the five old families. Thus the stronger comparison did not quietly change the original method or its query history.
- **All 2,772 trajectories were verified**, including unique query charges and purchased activities. All **2,718 successful certificates** use only purchased nodes above the declared floor, with single-substitution edges.
- Every assay had 12 oracle-feasible selected pairs. Metrics were recomputed from saved trajectories. Frozen source files and downloaded source hashes matched their preserved receipts.
- RNG seeds were averaged within endpoint pairs, then pairs within assays; aggregate cohort scores weight assays equally. The two fresh families contribute 24 distinct endpoint pairs, not 72 independent experiments. Pairs share nodes, and the assays share some experimental lineage. The recorded paired bootstrap intervals are descriptive, not independent biological evidence.
- Runtime was recorded, but parallel CPU contention and common preprocessing prevent interpreting it as a controlled deployment benchmark. The measurement-cost conclusion does not depend on timing.
- These are retrospective experiments on measured data. No new wet-lab assay or neural training was performed. Verification is by the implementing author, not independent replication.

[Aggregate results](completed_experiments/path_controls_20261111/summary.json), [verification and lower-bound diagnostics](completed_experiments/path_controls_20261111/verification.json), and the [evidence manifest](completed_experiments/path_controls_20261111/evidence_manifest.json) are saved locally. The downloaded 44-file evidence archive was SHA256 `69ac5f3b2b448e73a8a0fb750c831e7001341fbb4eb3dc5cc64d11fd066710c7`; its hash and every listed file hash were verified after transfer. Full trajectories, measured sequences and graphs remain on Seeklab under `/home/tkadam/rna_remote/results/runs/rna_path_controls_20261111_v1/`.

No files were committed or pushed. The current frontier version should be dropped from the IJCAI candidate list. The existing mature-miRNA pairing project remains the supported deadline deliverable.
