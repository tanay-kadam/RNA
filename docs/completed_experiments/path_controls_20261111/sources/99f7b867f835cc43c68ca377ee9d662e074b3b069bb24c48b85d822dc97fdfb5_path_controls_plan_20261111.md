# Frozen stronger-control check: RNA path acquisition

Frozen November 11, 2026 before downloading fresh outcomes or replaying new controls. Configuration: [rna_path_controls_20261111.yaml](../configs/rna_path_controls_20261111.yaml).

## Decision

Check whether the fixed frontier prototype retains its modest gain against simple bidirectional and LazySP-based controls. Continue to a full study only if it saves at least 20% of restricted mean queries at no lower success on the previous validation families and independently on both eligible fresh families, and if a genuinely distinct algorithmic contribution survives the prior-art audit. These thresholds are practical triage, not publication criteria.

The five Janzen families have all been examined previously. Their results here are exploratory reused-cohort diagnostics. The first two remain the control-selection cohort, and the last three remain a reused comparison cohort. Do not call any of them fresh or reinterpret their previous test outcomes as newly untouched confirmation.

## Fresh outcomes

Freeze two previously unused path-outcome assays: Beck 2022 CPEB3 and Roberts 2023 hammerhead. RNAGym's reference sheet identifies direct self-cleavage outcomes. The investigated Kobori 2018 entry instead uses ON/OFF switching and is excluded before downloading scores. Do not substitute another family after seeing results.

Download author-hosted parquet and source metadata with hashes and byte limits. Preserve duplicate empty parquet columns by ordinal; read the named mutant, sequence and score columns. Missing/nonfinite scores are reported. Require nonnegative activity, unique valid RNA/DNA sequences and a measured single-substitution component with at least 50 nodes, at most 50,000 nodes in the full assay, and at least 12 endpoint pairs with Hamming distance at least four. Choose endpoints by sequence hash only using the same algorithm as the previous pilot. No outcome-dependent component or endpoint selection.

For fresh assays, use the largest eligible component and stop after the configured 12 pairs. Retain the entire known topology as the search graph; no unmeasured intermediates are added.

After purchasing both endpoints, nonpositive endpoint cases are explicitly ineligible and are not replaced by favorable pairs. Require at least eight eligible pairs per fresh assay. The activity floor is half the weaker endpoint, with no clipping that could certify a zero endpoint as viable. Every other label is hidden until purchased. The topology and all candidate sequences are known in advance, matching the existing transductive task.

Posterior targets are log(activity/floor); measured zero activity is represented by -20 for numerical stability and always counts as inactive. Nonzero positive values are not clipped. This leaves the previous positive-rate assays unchanged.

## Controls

All controls count the same two initial endpoint measurements and every distinct node query, use the same 80-measurement budget, and terminate only when a measured safe path is certified or no optimistic path remains. Failures contribute 81 to restricted mean query cost. Success includes only observed active intermediates, not predicted ones.

- Preserve the previous `frontier`, `optimistic` and correlated `thompson` policies and posterior settings exactly. Confirm old saved trajectories replay before interpreting new comparisons.
- Bidirectional BFS expands the smaller unevaluated boundary of the two observed-safe components, prioritizing depth and then node ID. The goal-directed variant prioritizes distance to the opposite endpoint using known topology. Neither uses activity predictions.
- LazySP controls repeatedly find a shortest path avoiding already observed inactive nodes. They query its first unobserved node, last unobserved node, alternating ends, or the unobserved node farthest from an evaluated path position (bisection).
- A fail-fast selector queries the lowest posterior probability of viability on the shortest optimistic path. A probability-weighted variant searches for a most-probable optimistic path before applying fail-fast. These are explicit node-query adaptations of known lazy/belief-based search ideas, not claimed exact author-code reproductions or full BISECT replications.
- Node queries correspond to expensive edge checks through the standard node-splitting construction: replace each vertex with an in/out pair and place its unknown viability on their connecting edge. Thus changing from robot edges to RNA nodes does not itself establish algorithmic novelty.

The prior-art comparison is against [LazySP](https://arxiv.org/abs/1603.03490), [its query-cost analysis](https://cdn.aaai.org/ojs/13879/13879-40-17397-1-2-20201228.pdf), and [Bayesian active edge evaluation](https://arxiv.org/abs/1711.07329). Literature coverage is targeted, not an exhaustive novelty proof.

## Analysis

Use three existing seeds, no policy tuning on the fresh outcomes. Average seeds within each endpoint pair, then pairs within each assay. Weight assays equally for aggregate summaries. Select a fixed control using the old first-two-family cohort: highest success, then lowest restricted query cost, with configured policy order breaking ties. Compare the fixed candidate to that control on fresh assays. Also report every control and the strongest per-family control as a conservative descriptive reference; do not use it to modify the candidate.

Report measurement cost, success at fixed budgets, planner runtime, oracle reachability, per-assay effects, and paired bootstrap intervals over endpoint pairs where informative. Pairs share nodes, assays may share experimental lineage, and three RNG seeds are not three biological replicates. With only two new families, no broad universal claim is justified.

Verify every successful path, oracle label purchase, absence of duplicate charges, endpoint eligibility and model-free control independence from posterior inputs. Run parsing/graph/search tests and the complete repository suite. Preserve code, configuration, source hashes, trajectory records and failure receipts under the fresh run name. Historical runs remain intact.
