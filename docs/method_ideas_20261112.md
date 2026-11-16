# Five bounded methodological proposals for November 12–13

Prepared November 12, 2026 (America/Indianapolis). The user now prioritizes a finished project with a modest methodological contribution by today or tomorrow. These are proposed algorithms/objectives, not established new discoveries, successful experiments, or five cleared priority claims. A targeted literature search can identify close precedents; it cannot certify absence from the literature.

**Recommendation:** give proposal 1 the first short implementation/pilot slot, with proposal 2 as the fastest backup. Complete one evaluated contribution and its report. The estimates below are per proposal; completing all five rigorous evaluations in one day is not a realistic commitment.

The strongest existing deliverable remains the ncRNA graph and internally evaluated mature-miRNA pairing predictor. Nothing here revises the historical negative studies or claims external biological validation.

## Available inputs checked today

Seeklab SSH worked. Read-only inspection confirmed the sequence bank, trained baselines and strict grouped protocol. No new models were fitted and no held-out outcomes were scored during this search.

Files on Seeklab, under `/home/tkadam/rna_remote/`:

- `results/runs/rna_pairing_20261102_v1/sequence_bank.json`
- `results/runs/rna_one_week_tests_20261110_leakage_envfix/leakage/combined_protocol.npz`
- `results/runs/rna_one_week_tests_20261110_leakage_envfix/leakage/relations.npz`
- Existing RNA-FM receipt: `data/embeddings/meeting_20261022/feature_coverage.json`; recheck it before any future training.

The saved protocol has 5,260 training candidates, 3,540 validation candidates, 2,420 test candidates, and 21,248 message edges. The sequence bank has 9,835 RNAs: 8,615 with no mapped arm, 408 with one, and 812 with two. Unreported candidate edges are not experimentally confirmed negatives.

Training-input audit only:

| Property | Count | Interpretation |
|---|---:|---|
| Candidates with at least one mapped arm/orientation | 2,558 | Pairing branch has inputs |
| Candidates with multiple arm/orientation alternatives | 2,011 | Coherent pooling can matter |
| Coordinatewise maximum not equal to any one alternative's complete feature vector | 398 | Actual representational mixing, not evidence of a wrong label |
| Candidates where some arm has exactly one canonical six-base match | 841 | Starting pool for edit-quartet eligibility; stricter checks still needed |
| Candidates where some arm has multiple six-base matches | 1,702 | Multi-site information exists |
| Candidates where some arm has overlapping six-base matches | 67 | Hard exclusion alone affects a small subset |
| Nodes with message neighbors | 3,585 | Training graph support |
| Such nodes with repeated nonempty neighbor seed-set keys | 797 | Family concentration exists; not proof of duplicated biology |

Counts include both observed and unreported training candidates. The 841 count does not certify an isolated site across all mapped arms or that a valid compensatory/sham edit can be made. The 797 count uses equality of each neighbor's set of mapped six-base seeds, not an exhaustive family or identity annotation. No raw sequences or new large artifacts were copied to the laptop. `/home` had approximately 3.2 GB free, so proposed runs must use small heads/caches and avoid new large downloads.

## 1. Compensatory-edit interaction regularization

**Question.** Can a predictor learn pair compatibility more reliably when its training objective distinguishes a matching edit on both RNAs from unrelated edits?

**Algorithm.** Add a small local sequence branch for a mature guide and a candidate target window. For a training-only canonical match, construct an original pair `(g,t)`, guide-only edit `(g',t)`, target-only edit `(g,t')`, and a double edit `(g',t')` that restores the selected Watson–Crick match. Choose substitutions for which both single edits break the selected canonical pair. Rescan every edited local sequence to exclude unintended additional canonical sites.

For the branch logit `h`, define the interaction contrast:

`C_pair = h(g,t) + h(g',t') - h(g',t) - h(g,t')`.

Construct a second quartet using the same guide edit and a composition-matched target edit outside the selected paired position, where possible. Let its contrast be `C_sham`. Add a soft penalty `softplus(margin - (C_pair - C_sham))`, with strength selected on validation. Keep real observed-link supervision as the primary objective. The graph and original full-sequence features remain fixed across a synthetic quartet; only the local branch sees the edits. All controls receive the same local branch and real training inputs.

**Specific contribution sought.** A correspondence-specific, sham-controlled interaction regularizer for weakly labeled RNA-pair prediction. Additive guide-only and target-only terms cancel in each quartet. The potentially new part is the chemically specified contrast between paired and matched sham edits, integrated with pair-level supervision; the four-term epistasis formula itself is established.

Synthetic variants are **not** labeled experimentally binding/nonbinding, and double editing is **not** asserted to restore actual affinity, folding, Ago loading, or regulation. This is a soft modeling assumption about a local compatibility component. Success on generated quartets alone does not establish biological validity.

**Prior work and novelty boundary.** [Minimum epistasis interpolation](https://www.nature.com/articles/s41467-020-15512-5) regularizes local epistasis; [Epistatic Net](https://www.nature.com/articles/s41467-021-25371-3) imposes sparse epistasis through spectral regularization. [CFHAN](https://pubmed.ncbi.nlm.nih.gov/39382820/) already uses counterfactual links for lncRNA–miRNA prediction. These prevent claims of inventing epistasis regularization, counterfactual RNA learning, or compensatory mutations. The proposed paired-versus-sham local sequence constraint is the distinction to investigate. The targeted search did not establish an exact matching implementation; this is provisional.

**Decisive controls.** Same local encoder without the penalty; ordinary edit augmentation with identical compute; generic curvature/smoothness penalty; sham-only or scrambled pairing correspondence; existing seed-count predictor. Check real grouped validation AP and performance by mapped-arm/source category. A generated-quartet diagnostic is secondary. If simply using explicit seed counts matches the benefit, narrow the contribution accordingly.

**Difference from earlier work here.** The old mutation-and-rescue proposal required experimental rescue measurements. This proposal makes no rescue-discovery claim and needs no such labels. The old conditional-specificity pilot used swaps among observed/unreported entity pairs; this regularizer instead operates on paired nucleotide edits and matched sham edits, with an explicit local sequence branch.

**Estimate:** 4–8 hours for implementation, eligibility checks, unit tests and an initial pilot; allow the remaining day for repeated fits and reporting. Highest-priority method hypothesis, with moderate literature-overlap risk and substantial empirical risk.

## 2. Arm-coherent pooling with matched null evidence

**Question.** Does aggregating complete mature-arm evidence preserve useful compatibility information that our current featurewise maxima discard?

**Observed code issue.** `SeedEvidence.features` in `src/models/rna_pairing.py` takes an elementwise maximum across mapped arms and both orientations. Different feature coordinates can consequently come from different alternatives. This is a valid engineered summary, but it does not represent the evidence vector of any single arm in 398 audited training candidates.

**Algorithm.** Retain one complete record for each `(orientation, mature sequence)` alternative, along with its matched dinucleotide-shuffled references. Use a shared encoder for observed and reference records. Compute an arm-specific observed-minus-reference representation before pooling. Apply one scalar weight per complete record, shared across every coordinate. Pool the records and their dispersion; use an explicit zero-evidence fallback when no mapped arm exists. Duplicate identical mature sequences are canonicalized before pooling.

The core ablation is an arm-coupled null contrast: each observed record is compared with shuffles of that same arm, rather than combining unrelated per-coordinate winners. A fixed split of reference shuffles can separate gate construction from reference evaluation, swapping the halves and averaging. This is a learned evidence representation, not a calibrated p-value or an inferred arm-expression distribution. A convex mixture of complete records is still a mixture, not proof that one physical arm is responsible.

**Specific contribution sought.** A mature-arm-aware evidence fusion module that keeps observed/reference correspondence and shared weighting intact. The claim must concern this joint constraint and its measured utility. Replacing max pooling with attention by itself is existing methodology.

**Closest prior work.** [MBSTAR](https://www.nature.com/articles/srep08004) already uses multiple-instance learning for miRNA target sites; [attention-based MIL](https://proceedings.mlr.press/v80/ilse18a.html) provides learned instance pooling. These are required conceptual baselines. Our previous decoy-referenced model already supplied null-derived features, so adding shuffled references alone is also not new here.

**Decisive controls.** Current featurewise maximum; scoring each complete record then max/mean pooling; ordinary attention MIL; coherent pooling without null contrast; the previous decoy-reference representation. Equal scorer capacity and shuffle budgets. Report multi-alternative and single-alternative subsets, with no test-driven selection. If ordinary MIL explains the improvement, describe it as a useful architectural adaptation rather than a new pooling principle.

**Estimate:** 3–6 hours for an initial controlled implementation/pilot. Fastest backup with verified input coverage; novelty is narrower than proposal 1.

## 3. Seed-family budgets for graph messages

**Question.** Can related miRNA neighbors overwhelm graph aggregation simply because a seed family has many represented members?

**Algorithm.** Start from ordinary neighbor attention, then project its weights onto constraints that cap the total weight assigned to each known seed family. A precursor neighbor with multiple mature arms belongs to multiple seed constraints. Retain a self/sequence channel to absorb unused mass and keep the projection feasible. Unknown families are explicitly unknown rather than merged into one artificial family.

One possible operator minimizes `KL(alpha || ordinary_attention)` subject to nonnegative weights, total mass one including the self channel, and `sum(alpha[j] for j carrying seed s) <= cap[s]`. Use only training-available sequences/topology and fixed or validation-selected caps. Handle exact duplicate records before this operation.

**Specific contribution sought.** An aggregation layer with overlapping biological family budgets that limits correlated neighborhood influence while retaining individual neighbor features. This differs from a single learned edge gate or unweighted family collapse. The KL projection and constrained attention are known tools; the candidate contribution is the RNA-specific overlapping constraints and demonstrated utility.

**Closest prior work.** [Constrained graph attention](https://arxiv.org/abs/1910.11945) already constrains attention and aggregation. Group averaging and deduplication are necessary simple controls. There is no claim of inventing constrained optimization or proving biological equivalence of same-seed RNAs.

**Decisive controls.** Ordinary attention; inverse-family-size weights; family-mean graph aggregation; capped attention with shuffled family memberships; exact deduplication. Check clean grouped validation AP and sensitivity to adding related training neighbors. Synthetic redundancy stress tests must be labeled synthetic. Do not claim exact invariance to arbitrary near-duplicate RNAs: a weight cap only bounds total influence.

**Difference from previous pilots.** Region routing used binding-location overlap. Few-shot adaptation used newly revealed support links. Here the change is to training-graph aggregation under overlapping seed-family mass constraints.

**Estimate:** 4–8 hours for a small one-hop implementation and pilot. Plausible project-scale extension, but lower novelty confidence than proposal 1.

## 4. Jointly balanced assignment of unreported training pairs

**Question.** Can constructing an entire batch of unreported pairs jointly reduce endpoint and family shortcuts that independent negative draws retain?

**Algorithm.** In the oriented mapped-miRNA subset, construct a sparse admissible candidate graph excluding known positives. Select unreported pairs using a capacity-constrained assignment: preserve chosen endpoint/family quotas, match nuisance strata such as target length/composition, limit reuse of the same target, and report explicit slack where all constraints cannot be met. Freeze candidate generation independently of evaluation outcomes. Feed these pairs to the same predictor with the same observed/unreported objective as controls.

**Specific contribution sought.** A finite-pool sampling procedure that jointly controls biological dependence and nuisance imbalance, with an auditable feasibility/slack certificate. This is a training methodology contribution only if the joint constraints provide something the simpler matched samplers do not. An ordinary min-cost-flow or Sinkhorn solver applied to RNA is not a new optimization algorithm.

**Closest prior work.** [Regularized-OT hard negative sampling](https://arxiv.org/abs/2111.03169) already constructs constrained negative couplings. [MiRformer](https://doi.org/10.1093/bioinformatics/btag222) uses miRNA-stratified, degree-preserving negative construction. These make the novelty risk high. Endpoint balancing alone is not a viable claim.

**Decisive controls.** Existing matched sampling; degree-preserving swaps; independent nuisance matching; joint assignment without family constraints; identical selected pairs with the ordinary loss. Measure candidate coverage, constraint slack, wall time, and ranking on independently constructed fixed candidate pools. Do not present high-scoring unreported pairs as confirmed negatives or claim false-negative-rate control without labels.

**Estimate:** 4–7 hours for a sparse matching prototype and pilot. Lower-priority methodological backup; reject as a novelty direction if it reduces to existing degree-preserving sampling.

## 5. Exclusion-aware pooling of candidate sites

**Question.** Can a learned pair score accumulate evidence across distinct sites without counting mutually overlapping hypotheses as independent simultaneous sites?

**Algorithm.** Canonicalize nested seed descriptions at the same physical candidate site. Assign a learned log weight `a_i` to each candidate interval. Sort by interval end and compute a differentiable interval-set partition function:

`Z_0 = 1; Z_i = Z_(i-1) + exp(a_i) * Z_(p(i))`,

where `p(i)` is the last compatible preceding interval. Use log-space arithmetic. Combine log-partition features from observed and matched shuffled-arm candidates with the existing pair representation. Intervals denote a declared candidate footprint; this is not an experimentally established Ago footprint or a full molecular partition function.

**Specific contribution sought.** A learned local evidence-pooling module with explicit candidate-exclusion structure and a matched null comparison. The recurrence is a standard weighted interval construction, and exclusion biology is established. Any novelty would be the particular integration and a controlled advantage over simpler site aggregation.

**Closest prior work.** [RNAhybrid](https://pmc.ncbi.nlm.nih.gov/articles/PMC1370637/) already predicts nonoverlapping hits; [site-arrangement research](https://pmc.ncbi.nlm.nih.gov/articles/PMC2374997/) studies overlapping-site effects; [differentiable RNA partition functions](https://doi.org/10.1093/nar/gkad1168) already connect thermodynamic recurrences to learning. None of those broad concepts can be claimed as ours.

**Decisive controls.** Nested-site deduplication alone; best-site pooling; sum/log-sum-exp; attention over sites; fixed-weight interval pooling; shuffled coordinates preserving site counts. The audit found overlapping six-base sites in only 67/5,260 training candidates, so the specific exclusion effect may be too sparse to support a useful result. Multiple sites without overlaps are much more common, but gains there cannot establish the exclusion mechanism.

**Estimate:** 5–8 hours for implementation, gradient/brute-force correctness tests and a pilot. Last priority because of prior-work overlap and limited affected data.

## Bounded execution and honest completion criteria

1. Implement proposal 1 and its closest cheap controls first. Audit edit eligibility before a large fit. Use a small local encoder; do not re-embed all synthetic sequences with RNA-FM. The original RNA-FM features describe original RNAs only.
2. Start with one seed and a small, equal search for failure detection. If promising, use three seeds and the same validation budget for candidate and controls. Proposal 2 is the fallback if proposal 1 has insufficient eligible examples or no signal. Keep each method separate before considering any combination.
3. Fit feature transforms on training RNAs only. Remove supervised query edges from message topology as in the existing pipeline. Use the stricter grouping constraints and disclose that existing test partitions have already been inspected in earlier work; a new random split of the same corpus is not independent external confirmation.
4. Freeze any new continuation rule before fitting. A modest contribution can concern better accuracy, comparable accuracy with a useful computational/robustness property, or a well-supported architectural guarantee. A synthetically imposed property by itself does not establish empirical usefulness or literature novelty. The former 10% screen was never a publication requirement.
5. Before claiming success, write the exact difference from the closest method in one sentence. If that difference disappears against an ordinary MIL, grouping, matching, or fixed-feature control, report the useful engineering result without claiming a new method principle.
6. Future runs must use YAML configs and fresh `results/runs/<run_name>/` outputs with summaries, links and logs. Add appropriate parser/graph/objective tests and run the required repository suite. Today only literature review, code reading and a read-only input audit were performed; no fresh training result or fresh full-suite pass is claimed.

**A realistic finish by November 13 is one implemented method, a controlled comparison, limitations, and a reproducible report. A successful outcome or publication-level novelty cannot be guaranteed by the deadline.**
