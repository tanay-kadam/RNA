# From closest prior work to a testable ncRNA contribution

## Decision

Proceed with a **null-regularized protein-context correction for RNA-RNA link prediction**, evaluated under explicitly different auxiliary-information regimes. Preserve the completed distillation study as preliminary negative evidence. Do not call the new method globally novel or claim it meets the instructor's novelty requirement automatically.

## Closest prior work and the actual overlap

- **LLP, ICML 2023** ([paper](https://proceedings.mlr.press/v202/guo23f.html)): distills GNN link predictors into MLPs using relational objectives; direct logit matching is an existing comparator. Our completed student is close to this family. Distillation is not the new contribution.
- **SgCPI-KD, 2024** ([paper](https://doi.org/10.1016/j.str.2024.02.004)): heterogeneous subgraph learning and distillation for unseen compound/protein interactions. Biological graph integration and unseen-entity distillation are established.
- **rna2rna** ([paper](https://arxiv.org/abs/1906.07289)): learns RNA sequence representations preserving interaction/functional network proximity. Combining RNA sequences and interaction topology is established.
- **NPI-HGNN, 2025** ([paper](https://doi.org/10.1007/s12539-025-00689-4)): integrates ncRNA/protein networks for ncRNA-protein prediction. A heterogeneous RNA/protein graph is not itself novel.
- **EGRL, 2026 preprint** ([paper](https://arxiv.org/abs/2608.12906)): relation fusion and generated soft edges for cold-start RNA-protein prediction. Predicting missing neighbors is not an unoccupied idea.
- **Hetnet connectivity search, 2023** ([manuscript](https://greenelab.github.io/connectivity-search-manuscript/)): compares degree-weighted path counts against permuted-network distributions. Null-adjusted path features are not themselves novel.
- **Residual2Vec, NeurIPS 2021** ([paper](https://papers.nips.cc/paper_files/paper/2021/hash/ca9541826e97c4530b07dda2eba0e013-Abstract.html)): learns graph representations relative to random-graph baselines. Removing degree-related structural bias is established.
- **CFHAN, published online 2024** ([paper](https://doi.org/10.1007/s12539-024-00652-9)): counterfactual heterogeneous graph attention for plant lncRNA-miRNA prediction. Counterfactual graph learning for RNA interactions is already represented in the literature. We do not claim a new causal method.

This is a bounded review of primary papers/author manuscripts, not an exhaustive proof of priority. Abstract-level comparisons cannot rule out overlapping details in every supplement or unpublished method.

## Unresolved limitation in this project

The completed study improved over a plain student but not an RNA-only distillation control. Correct and degree-preserving shuffled protein graphs performed similarly. Ordinary fusion therefore does not establish that the model uses assignment-specific protein evidence. In the strict isolated-RNA protocol, every held-out RNA-protein edge is unavailable; a protein branch has no direct query context to exploit.

## Proposed mechanism and its bounded contribution

Freeze a validation-selected RNA-only GraphSAGE predictor b(i,j). Build symmetric RNA-protein-RNA and RNA-protein-protein-RNA path features c(i,j), their degree-preserving-null means/variances, and a standardized excess over that null. Learn a pair-conditioned correction r_theta to the fixed baseline:

    logit(i,j) = b(i,j) + availability(i,j) * r_theta(sequence/graph pair representation, c(i,j)).

The training loss combines supervised BCE on the real protein graph with an explicit penalty forcing the correction toward zero on independently shuffled protein graphs. An ablation uses the identical normalized features and architecture without this penalty. Another trains the full method on a shuffled observed graph with an independent null ensemble. Zero protein availability forces exact baseline recovery.

The incremental method contribution is **training an availability-masked correction to a frozen RNA predictor against a degree-preserving protein-context null ensemble**, together with a matched test of whether that training change helps. It is not simply appending protein edges or presenting a shuffled graph only as a post-hoc diagnostic. This combination is a candidate problem-specific extension; global novelty and improved performance remain unestablished until assessed against prior work and experiments.

## Decisive experiment

Use sequence-cluster-held-out RNA identities with identical RRI partitions/candidates across methods. Distinguish (A) unknown RNA-RNA interactions with known RNA-protein partners at inference, and (B) fully isolated RNA identities with no auxiliary query edges. Setting A is the primary application; B is a separate stress test and cannot be relabeled as a successful cold-start result if A improves.

Compare frozen RNA-only prediction, ordinary joint GraphSAGE, ordinary gated fusion, raw residual correction, null-feature correction without the penalty, the proposed penalty, a shuffled-context control, and a linear path correction. All baseline implementations are attributed; use own repository code rather than claim author-code runs as original implementation. Primary outcome: paired held-out AP difference against both the no-penalty and shuffled controls; report ranking, uncertainty, availability strata, and failure cases. All improvements remain hypotheses.

## Deliverables

Original model/protocol code and tests, immutable configs/artifacts, a measured outcome with honest claim classification, an offline KG explorer with real RNA examples, and a two-page NeurIPS-style proposal draft that states completed versus proposed work separately. The proposal must disclose assistance and distinguish implementation originality from scientific priority.
