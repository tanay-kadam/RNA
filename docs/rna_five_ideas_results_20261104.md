# Five research ideas: pilot results and claim assessment

November 4, 2026. **None of the five broader research claims is currently established.** The source-robustness structural prototype and the full-window branch failed their planned practical gates. Observation-bias optimization has a positive result only under constructed assumptions. Mutation transfer and assay/context transport could not reach a performance test because the checked sources lack the required outcome/design information.

This completes the feasible pilot and data checks, not five full neural-method studies. No new GPU model was trained. SSH to `seeklab` timed out; local CPU mechanism tests, source reconstruction, and archived prediction replays were used explicitly. It would be inaccurate to describe any of these as a successful IJCAI method or a verified biological discovery.

## Evidence and execution

- Design: [frozen test plan](rna_five_ideas_test_plan_20261104.md).
- Executed configuration: [rna_five_ideas_v2.yaml](../configs/rna_five_ideas_v2.yaml).
- Run: `results/runs/rna_five_ideas_20261104_v2/`.
- [Run summary](../results/runs/rna_five_ideas_20261104_v2/summary.json), [input/code manifest](../results/runs/rna_five_ideas_20261104_v2/manifest.json), and [artifact verification](../results/runs/rna_five_ideas_20261104_v2/verification.json).
- [Source download receipts](../results/runs/rna_five_ideas_20261104_v1/source_receipts.json). Four official NPInter dumps, the primary CopomuS article XML, and RIME release metadata were retrieved. ZIP/gzip magic was checked rather than assuming NPInter's `.gz` files are gzip streams.

The first attempt was preserved as failed: its 3,000-example guard excluded an archived partition containing 3,982 examples. Version 2 raises that resource guard to 5,000, retains all examples, and leaves hypotheses, policies, seeds and success thresholds unchanged. Its smoke and full feasible stages completed. This was an execution repair, not selection of a more favorable cohort.

The source preparation scanned **2,733,193 records** and retained **8,292 eligible publication-backed ncRNA pairs**. It excluded the configured quarantine and pairs touching conflicting RNA-type identifiers. These counts refer to a newly reconstructed, literal-identifier cohort, not the earlier sequence-covered 4,776-pair pilot. Alias adjudication, sequence-family independence and historical temporal freezing were not established here. Metrics must not be compared as a common leaderboard with earlier runs.

## 1. Source-group robustness

**Verdict: the tested structural prototype is UNSUPPORTED; the broader learned-method claim remains UNVERIFIED.**

Implemented a source-aware common-neighbor lower score that preserves an edge when another publication witness survives. Compared it with common neighbors, degree-product ranking, and a label-independent constant/tie control. Each of three publication-separated partitions was tested under thirteen scenarios: the original graph, deletion of each of its six largest publication witnesses, and deletion of six seeded random other witnesses. The worst result across these scenarios is a finite stress-test minimum, not a universal worst-case retrieval guarantee.

At K=20, worst-evaluated observed-positive recovery was:

- Partition 20261104: source-aware **4.487%**, common neighbors **4.487%**, degree-product **6.090%**.
- Partition 20261105: source-aware **2.989%**, common neighbors **3.261%**, degree-product **5.435%**.
- Partition 20261106: source-aware **2.186%**, common neighbors **2.186%**, degree-product **5.191%**.

The source-aware score improved in **0/3 partitions**. Its mean difference from common neighbors was **−0.091 percentage points**, below the planned +1-point gate. Scores were often zero, exposing limited graph signal rather than evidence for useful robust prediction. The constant control was comparable to the source-aware ranking in these stress minima.

The mathematical implementation behaved as intended on ten reference conditions: five generated graphs with one- and two-source failure budgets. All bounds were sound against complete enumeration; the one-source lower bound was exact. This supports the narrow implementation property. It does not establish a new certificate for a trained GNN, comparative novelty, or biological truth. Publication IDs are also proxies for evidence groups; they were not independently adjudicated as separate experiments.

The pilot stops at a negative structural mechanism result. Source-dropout training, group DRO, a sequence-only comparator, learned-model certificates, and independent experiment replication remain untested. Equal-edge-count random perturbations were not executed. The result is consequently insufficient for the stronger methods claim, regardless of bound correctness.

Evidence: [partition metrics](../results/runs/rna_five_ideas_20261104_v2/A/20261104/metrics.json), corresponding folders for 20261105 and 20261106, and the `A_reference` field in the run summary.

## 2. Ranking under uncertain observation bias

**Verdict: conditional optimization behavior is SUPPORTED WITH CAVEAT; reliable RNA-discovery ranking remains UNVERIFIED.**

Evaluated 200 finite-world problems: five seeds × twenty problems × two uncertainty families. Every method received the same observation probabilities, source memberships and shortlist budget. Compared exact maximin selection with recorded-positive ranking, mean-world ranking and sorting marginal lower bounds.

Under the deliberately coupled model, the exact optimizer improved worst-case expected positive yield per selected item over marginal lower-bound sorting by **0.04254**, or **4.254 percentage points** on that expected-yield scale. Under rectangular uncertainty, the improvement was zero up to floating-point precision, as expected: lower-bound sorting was already optimal.

All 200 optimizations were checked independently by exhaustive evaluation of **1,820 possible four-item subsets per problem**. Thus the optimization result is real for the specified finite worlds. Its advantage depends on the constructed coupling: exactly one source group has low capture propensity in each coupled world. The data did not identify that assumption. An existing generic robust optimizer can exploit the same information; this experiment does not establish methodological novelty.

A separate two-world counterexample had identical recorded-positive probabilities but reversed true interaction rankings. It demonstrates why unrestricted observation bias cannot be resolved from recorded positives alone.

The archived nnPU sensitivity diagnostic was also recomputed across all fifteen old partition/initialization combinations. Changing the supplied prior among 0.3/0.5/0.7 gave a mean AP range of **3.384 percentage points**; on average only **4.93 of the top twenty candidates** appeared under all three priors. This is old-model sensitivity, not evaluation of the new selection rule. The saved verification permutation was applied before aligning labels to model scores.

This idea has a valid conditional mechanism, but no identified RNA probabilities, population calibration, external outcome evaluation, new identifiability theorem, or demonstrated new algorithm. It cannot currently support the broader claim.

Evidence: [finite-world results](../results/runs/rna_five_ideas_20261104_v2/B_worlds.json), [observational-equivalence example](../results/runs/rna_five_ideas_20261104_v2/B_nonidentifiability.json), [exact subset checks](../results/runs/rna_five_ideas_20261104_v2/verification/B_exhaustive_checks.json), and [archived sensitivity](../results/runs/rna_five_ideas_20261104_v2/B_archived_sensitivity.json).

## 3. Shared adaptive computation

**Verdict: the tested full-window branch is UNSUPPORTED as a consistently better expensive predictor; the proposed general computation policy remains UNVERIFIED.**

Recomputed the nine matched RNA-FM prefix/full-window model comparisons against their archived labels. Full minus prefix AP, averaged over three initialization seeds within each partition, was:

- Partition 20261117: **−2.575 percentage points**.
- Partition 20261119: **+1.101 percentage points**.
- Partition 20261120: **−0.100 percentage points**.

The mean was **−0.525 percentage points**, with a positive mean in only one of three partitions. It failed both the +1-point mean-gain requirement and the two-positive-partitions requirement. These partitions were previously inspected; this is a development gate, not a new external confirmation.

Also ran **108 shared-node acquisition replays**: nine matched model pairs × three budgets × four policies. Expensive pair scores became available only after both endpoints were acquired. Uncertainty scheduling, group-size scheduling, a cheap-score cascade and random scheduling received identical caching and node budgets. Policy choices never received expensive scores or test labels.

At each tested budget, every policy's mean AP change from prefix-only prediction was negative. This supplies no overall advantage for deploying the existing full-window branch selectively. It does not rule out a different pair-conditioned computation.

The replay used one proxy cost unit per RNA and archived scores from separately fitted models. It did not execute partially acquired window embeddings, measure actual GPU savings, or retrain a predictor that handles mixed feature availability. A real end-to-end speed/quality claim is therefore unverified. All eighteen relevant saved checkpoint hashes, the nine AP comparisons and all 108 visibility/cost/score replays were checked.

Evidence: [matched-model values](../results/runs/rna_five_ideas_20261104_v2/C_matched_models.json), [acquisition replay metrics](../results/runs/rna_five_ideas_20261104_v2/C_acquisition_replay.json), and saved per-replay arrays under `C/`.

## 4. Mutation disruption and rescue

**Verdict: UNVERIFIED because the checked labels are insufficient; no graph-transfer model was trained.**

Parsed the primary CopomuS article's mutation-design tables. They contain **59 parent-pair designs across fourteen sRNA families**. However, these are published successful designs, not a table of four measured response values per design with unsuccessful-rescue outcomes.

The source itself discusses the lack of unsuccessful/comparable experimental outcomes as a limit on ranking evaluation. See [CopomuS, Section 5 and Appendix A](https://pmc.ncbi.nlm.nih.gov/articles/PMC7311995/). The retrieved examples are bacterial sRNA–mRNA interactions; direct transfer from our human ncRNA graph is also not an established eligible setup.

The design-count screen passes, but the measured-outcome screen fails. No thermodynamic energies were substituted for experimental measurements. This does not show that the biological idea fails; it means the tested source cannot establish the proposed graph-to-intervention advantage. Other primary experimental datasets remain a possible future route.

Evidence: [mutation inventory](../results/runs/rna_five_ideas_20261104_v2/D_mutation_inventory.json) and the checksummed primary XML receipt.

## 5. Separating assay effects from cell context

**Verdict: UNVERIFIED; the checked metadata did not meet the prespecified paired-design screen, and no transport model was fitted.**

The eligible NPInter ledger contains **2,231 distinct method-annotation/context cells**, involving 936 method strings and 1,662 context strings. These form 545 disconnected components. The additive incidence design has rank 2,053. These counts are annotation groups, not verified counts of independent assays or distinct biological states.

Although aggregate metadata contain 1,076 two-by-two rectangles, **zero individual RNA pairs had a complete two-assay/two-context rectangle**. Only 197 pairs had more than one annotated method/context cell. Thus aggregate crossings do not supply the repeated measurements required by this pilot's conservative thirty-pair screen. That screen is a feasibility choice for this proposed setup, not a theorem that every possible transport model requires thirty crossed pairs.

The checked records also lack systematic measured non-detections and quantitative responses. Treating absent database rows as assay failures would invent outcome labels. RIME release metadata were retrieved and inventory-checked; its 70 MB dataset archive and neural models were not run as a substitute for the missing paired outcome cohort.

The design/connectivity routines distinguish confounded and fully crossed fixtures correctly, but that software property cannot establish latent biological identifiability or predictive transport performance.

Evidence: [assay-design inventory](../results/runs/rna_five_ideas_20261104_v2/E_assay_design.json).

## Verification, tests, and limits

The verification script independently recalculated source-score AP/recovery and publication separation, exhaustively checked finite-world optimization, verified archived checkpoint hashes, and reconstructed every acquisition replay. Source downloads, archives, code and configuration hashes were checked. This is a main-agent artifact audit, not an independent external scientific review. The [verification receipt](../results/runs/rna_five_ideas_20261104_v2/verification.json) records the checks and repository-test outcome.

[Descriptive uncertainty](../results/runs/rna_five_ideas_20261104_v2/descriptive_uncertainty.json) retains all partition/seed means. Resampling gives intervals of −0.272 to 0.000 percentage points for A, +3.714 to +4.767 points for B's constructed-world yield gain, and −2.575 to +1.101 points for C. These are descriptive ranges from 1,000 resamples, not confidence in biological generalization: A/C partitions overlap, and B's worlds are constructed. The three effects also use different metrics and must not be compared as one performance scale.

All **14 new tests passed**. They cover alternative surviving witnesses, exhaustive source-failure bounds, duplicate invariance, exact robust selection, nonidentifiability, shared-cache visibility, crossed-design rank, mutation parsing, AP ties, safe ZIP handling and source-ledger construction. The full repository suite was attempted: **345 passed, 21 failed, 2 errored and 92 skipped**. It is not wholly green. The failures/errors concern optional author-model paths requiring their pinned Transformers environment, complete author repositories and libraries such as `torch_sparse`, DGL and OGB, including mismatched/missing author APIs. Their errors/failures are preserved, and no tests were weakened to conceal them. See [final repository test artifact](../results/runs/rna_five_ideas_20261104_v2/repository_tests_final.xml).

Raw source data and generated graphs remain in ignored directories. The user's original presentation and historical experiments were preserved. No new interaction has been biologically verified, and experiment performance alone cannot prove global novelty.

## Decision

These checks do **not** justify promoting any of the five ideas to a supported paper claim. Idea 2 has a conditional mathematical mechanism worth considering only if realistic source constraints can be justified. Idea 1 requires a stronger model and useful robust signal beyond the current structural score. Idea 3 requires an expensive branch that improves quality before designing a sophisticated scheduler. Ideas 4 and 5 first require suitable measured cohorts.

The earlier recommendation to investigate source robustness was a research bet. Its simplest tested prototype did not support that bet. Retain the existing KG and evaluated link-prediction deliverable; do not describe these five feasibility checks as five successful new methods.

## Reproduction

Use a Python 3.11 environment with NumPy, SciPy, scikit-learn and PyYAML. The recorded execution used the available local CPU environment; full repository tests additionally used an ignored `.five_ideas_deps/` overlay. Its missing optional author dependencies remain documented.

```powershell
python scripts/fetch_five_ideas_sources.py --config configs/rna_five_ideas.yaml
python scripts/test_five_research_ideas.py --config configs/rna_five_ideas_v2.yaml --smoke
python scripts/test_five_research_ideas.py --config configs/rna_five_ideas_v2.yaml
python scripts/verify_five_ideas.py --config configs/rna_five_ideas_v2.yaml
```

Completed run directories refuse overwrite. For replication, change only the run name in a copied YAML and preserve the original artifacts. The saved prediction archives are required for B's diagnostic and C's replay. The verifier also expects the recorded repository-test XML or a new corresponding test run.
