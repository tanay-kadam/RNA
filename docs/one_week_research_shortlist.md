# Five candidates under a one-week project deadline

Completed pilot results: [one_week_tests_results_20261110.md](one_week_tests_results_20261110.md). Four proposed method extensions missed their validation gates; the grouping audit produced a useful result and a positive internal comparison for existing pairing features. The proposals below preserve their pre-test status.

Status: literature-screened proposals, not trained results or established IJCAI contributions. Prepared after the November 9 five-pilot report. Existing negative results remain unchanged. The deadline changes the selection rule: reuse available data and implementation, require an early stop decision, and protect the completed course KG deliverable.

This is a targeted literature search, not an exhaustive novelty clearance. A missing exact match in search results does not establish priority. Time estimates below are engineering estimates assuming the existing Seeklab environment remains available. Do not interpret proposed numerical continuation gates as statistical significance or publication standards.

## 1. Route graph messages through candidate RNA binding regions

**Question.** Does a whole-RNA graph spread irrelevant information because different partners contact different parts of the same RNA?

**Proposed method.** Retain RNA nodes but add a small set of candidate target-region states. For a query involving a mapped mature miRNA, condition neighbor-to-query messages on the compatibility between candidate regions supported by that neighbor and the query's candidate regions. Use an ungated fallback for missing site evidence; missing annotations cannot mean no binding. Pool duplicate/overlapping windows before message passing. Remove supervised query edges from topology as in the existing pipeline.

**Specific contribution sought.** A query-specific, region-resolved route through an interaction graph, tested against an otherwise identical model that pools sites before graph propagation. This differs from simply concatenating seed counts with GraphSAGE, the existing positive result. Candidate sites remain hypotheses, not experimentally localized contacts. Region overlap is a routing feature, not proof of competition or simultaneous occupancy.

**Closest work.** [MBSTAR](https://pmc.ncbi.nlm.nih.gov/articles/PMC4648438/) already learns sites from pair-level labels. [PAIR-Former, preprint](https://arxiv.org/abs/2602.00465) already models relations between candidate sites under an encoding budget. [DAGFN](https://www.sciencedirect.com/science/article/pii/S1746809426005033) already builds graphs over miRNA-mRNA pairs and addresses degree bias. Thus neither site attention, site selection, nor a pair graph is sufficient novelty. The proposed distinction is routing across training interactions using their locations on a shared RNA. Full method/code comparisons are still required before asserting that distinction is absent from these papers.

**Available starting point.** RNA-only graph, resolved sequences, accession-linked mature arms, RNA-FM features, pairing scanner and cold-query training. Actual region-support coverage must be counted first; do not assume every NPInter edge is a direct duplex.

**First-day decision.** Count eligible training neighborhoods with at least two distinct candidate regions. Compare site pooling, ordinary query attention, region routing, and shuffled region coordinates under identical parameter/search budgets. Continue only if routing improves validation AP by at least 0.01 over both learned baselines and the coordinate shuffle loses the gain. Inspect the direct-evidence subset separately. Stop if support is too sparse or coordinate information does not matter.

**Estimate/rank.** One day for coverage and initial pilot; two to three days for a convincing controlled comparison. Best research-method candidate here, with substantial novelty and signal risk.

## 2. Learn partner specificity after cancelling individual RNA effects

**Question.** Does the predictor recognize compatible partners, or mostly recognize RNAs that are popular in the database?

**Proposed method.** Construct type-compatible four-RNA blocks with observed pairs (a,b) and (c,d), and eligible swapped candidates (a,d) and (c,b). Train a conditional score difference:

`D = s(a,b) + s(c,d) - s(a,d) - s(c,b)`.

Any additive endpoint score cancels exactly. Compare ordinary edge loss, a known conditional-logit baseline, and a shared neural pairing scorer trained on these blocks. Match source categories and sequence/length strata where possible. Never call swapped unreported pairs confirmed noninteractions; report this as observed-link specificity under incomplete labels.

**Specific contribution sought.** An RNA benchmark and learning protocol showing whether biochemical pair information survives removal of additive endpoint shortcuts, especially for held-out families. This is a different objective from the prior source-aware PU pilot. It does not remove arbitrary observation bias, pair-specific confounding, or nonlinear degree interactions.

**Closest work.** [Graham's tetrad logit](https://bryangraham.github.io/econometrics/downloads/publications/Econometrica_v85n4_2017/BSG_Econometrica_v85n4_2017.pdf) already conditions out degree heterogeneity. The cancellation formula is not a new theorem or loss invention. DAGFN above is a relevant degree-aware RNA comparator. Any research contribution must come from a distinct incomplete-label treatment or a substantial empirical finding, beyond applying known conditional inference to RNA.

**First-day decision.** Count blocks without reusing held-out sequence groups in training. Compare unary-only, current pairing, conditional linear, and conditional neural models on frozen validation blocks; report ordinary query ranking as well. Require at least a five-percentage-point validation block-accuracy gain over the strongest non-neural control, then check that ordinary ranking does not collapse. If usable blocks are few or gains match the conditional linear model, retain only the diagnostic.

**Estimate/rank.** Half to one day for the first diagnostic. Fastest informative experiment; more credible as an evaluation contribution than a new general algorithm.

## 3. Adapt to a new RNA from a few partners without letting one misleading partner dominate

**Question.** When one to five interactions become available for a previously unseen RNA, when should they change its sequence-based predictions?

**Proposed method.** Use the sequence/pairing score as a prior. For each support interaction, compute a candidate-specific residual update from its partner representation and pairing evidence. Learn bounded update weights using held-out support episodes, with a consistency penalty across subsets of the same support set. Empty support must recover the original prior exactly. The intended benefit is controlled adaptation when support partners are redundant or unrepresentative, rather than simply averaging all neighbors.

**Specific contribution sought.** Candidate-dependent support transfer tied to RNA pairing, with demonstrated resistance to a single unhelpful support edge. A reliability gate or meta-learning alone is not novelty.

**Closest work.** [GEN, NeurIPS 2020](https://papers.nips.cc/paper/2020/hash/0663a4ddceacb40b095eda264a85f15c-Abstract.html) already addresses few-shot out-of-graph prediction. [Relational anonymous-walk neural processes](https://arxiv.org/abs/2307.01204) already address unseen entities with few observed links. The exact proposed update needs comparison with these and ordinary attention/residual shrinkage. Novelty confidence is currently lower than candidate 1.

**Available starting point.** Existing graph and cold-node pipeline. Reveal support only from each evaluation RNA's support partition; query labels and query edges must stay hidden. Support links are existing recorded evidence, not newly conducted experiments.

**First-day decision.** Evaluate support budgets 0, 1, 3, 5 using fixed support/query episodes. Controls: current GraphSAGE, partner average, nearest neighbor, linear residual shrinkage, and ordinary attention. Require a validation query-AP gain of at least 0.01 over the strongest simple adaptation baseline. Separately measure redundant-support sensitivity and explicitly simulated incorrect-support stress tests; synthetic corruption does not demonstrate robustness to real annotation mistakes.

**Estimate/rank.** One day for baseline episodes; two days for an initial adaptive model. Backup method candidate only if it beats shrinkage and attention.

## 4. Measure biological leakage that RNA-ID or prefix splits miss

**Question.** Which published-looking model gains survive when near-duplicate full sequences, precursor/mature links, and shared miRNA seeds cannot cross the train/test boundary?

**Proposed study.** Construct an auditable family of split constraints: current prefix clusters; full-sequence similarity; verified precursor/mature relationships; and, separately, mature-seed families. Quantify retained coverage and performance under each and under their feasible combinations. Keep a matched common evaluation cohort where possible, because otherwise changing the test composition can masquerade as a leakage effect. Do not force all RNAs with an incidental short motif into one family.

**Specific contribution sought.** Evidence of a task-specific leakage mechanism and any resulting changes in model ranking, with reusable split manifests. This is a benchmark contribution, not a new clustering algorithm. The old prefix clusters are an approximation; the study must measure problems rather than assume every old test result is contaminated.

**Closest work.** [GraphPart](https://pmc.ncbi.nlm.nih.gov/articles/PMC10578201/) already provides homology partitioning, including RNA. A [2025 RNA-RNA base-pair prediction benchmark](https://academic.oup.com/bioinformatics/article/41/6/btaf289/8125807) already removes sequence redundancy. The proposed addition is the joint audit of RNA processing identity, seed specificity, full-sequence relationships and graph evaluation; homology splitting itself is established.

**Available starting point.** Resolved sequences, mature-arm mapping, graph and existing models. Not every RNA has a verified family or processing annotation. Report unknowns. Do not promise publication-disjoint evaluation: exact per-edge publications are not available in the current primary cohort.

**First-day decision.** Produce cross-boundary relationship counts and retained-cohort sizes before retraining. Stop the method-novelty pitch if there is little extra dependence. Even a small effect still supports a useful project validation. A substantive benchmark paper would need broader model/data coverage than one internal graph.

**Estimate/rank.** One day for the audit, two to three for model comparisons. Safest addition to the course project; lowest claim of new algorithmic novelty.

## 5. Predict changes in lncRNA dependency across cell contexts

**Question.** Can a model predict which of two cell contexts depends more on the same lncRNA, rather than learn that the lncRNA is generally important?

**Proposed method.** Form within-gene differences from a single CasRx study, and learn the interaction between RNA features and measured context features. A useful restricted model is `difference(g,c1,c2) = h(g,c1)-h(g,c2)`, which enforces antisymmetry and cycle consistency. Add a graph residual only after a no-KG model is competitive. These algebraic constraints are established modeling devices, not a new theorem.

**Specific contribution sought.** Generalization of selective dependency to held-out genes and contexts, compared with absolute essentiality prediction. This is a new specific experiment but a refinement of the previously suggested, untrained CasRx context pivot. It is not a wholly unrelated biological idea. Unlike the failed RNA-versus-locus proposal, it does not require matching CasRx with CRISPRi cell lines and makes no claim to identify RNA-mediated versus locus-mediated causality.

**Closest work/data.** [Montero et al., CasRx screen](https://www.nature.com/articles/s41592-024-02190-0) supplies the assay basis already downloaded in the project. [iEssLnc](https://academic.oup.com/bib/article/24/3/bbad097/7078170) already predicts lncRNA essentiality; [ELE](https://onlinelibrary.wiley.com/doi/10.1002/qub2.70053) already predicts tissue-specific essentiality. Therefore neither essentiality nor context awareness is new. The candidate distinction is the within-gene contrast task with simultaneous gene/context holdouts. No priority claim is established by this search.

**First-day decision.** Check matched quantitative scores, assay normalization, context features available at inference, repeated-gene coverage, and identifier mapping. Stop if only incomparable hit calls are available or context descriptors cannot support a held-out cell. Controls: zero difference, context mean, gene/context additive model, ordinary bilinear model, multi-output regression, no-KG. Require at least 5% validation MAE reduction over the strongest simple control; report cell-level results because six contexts do not constitute a large independent sample.

**Estimate/rank.** Half a day for eligibility; two to three days if eligible. Higher data risk and a larger departure from the course RNA-RNA task, so last priority.

## Deadline decision

Start with candidate 2's inexpensive diagnostic and candidate 1's coverage count. Candidate 4 supplies a defensible evaluation improvement even if neither new model helps. Candidates 3 and 5 are reserves, not five simultaneous full projects.

- Day 1: freeze eligibility, validation choices and stop rules; run the two short screens and leakage counts.
- Days 2-3: develop only the strongest surviving candidate against equal-budget controls.
- Days 4-5: freeze the model, evaluate held-out groups, replay scores and make figures. Previously inspected tests remain reused evidence; another split of the same corpus is not independent external validation.
- Days 6-7: complete the report, slides and demo around verified results and the existing KG. Preserve a reproducible negative conclusion if the new contribution fails.

Implementation, if undertaken, must use YAML configs, fresh `results/runs/<run_name>/` directories, required logs/reports, actual RNA-FM coverage checks, and parser/graph tests under AGENTS.md. No new models were trained during this shortlist search.
