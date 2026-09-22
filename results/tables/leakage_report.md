# Leakage measurement report

Covers Task A step 2 (miRNA seed-family leakage under the `random` split) and
all of Task B (cross-tier and identity-redundancy pair overlap). All numbers
below are measured directly from the shipped graph
(`data/processed/rna_interactions/`) and the integrated feature bundle
(`data/embeddings/rna_interactions/integrated/`); nothing here modifies the
shipped graph. Raw artifacts:
`results/tables/family_leakage_measurement.json`,
`results/tables/tier_pair_overlap.json`,
`results/runs/rna_rna_kg/mirna_families.json` (gitignored; rebuild via
`scripts/build_mirna_families.py`).

## Task A.2 — miRNA seed-family leakage under the `random` split

### Family mapping (Task A.1)

`miFam.dat` (the real miRBase family file) is **not** present in this repo's
downloaded miRBase snapshot (`data/raw/mirbase/` has only `mature.fa` and
`hairpin.fa`), so the documented fallback in
`src/graph/mirna_families.py` was used: cluster the 1,382 miRNA nodes by their
resolved mature-sequence seed region (nt 2-8), merging seeds that are
identical or differ by <=1 mismatch (bucketed by the first 3 nt of the seed
for tractability -- a conservative, leakage-safe approximation that can only
under-merge, never over-merge).

Sequence resolution: of 1,382 miRNA nodes, **427** resolved to a true
arm-specific mature sequence (via `mature.fa`, looked up by display name),
**797** fell back to the hairpin/precursor sequence (via `hairpin.fa`, node id
is a miRBase precursor `MI...` accession even when the display name is
arm-specific -- an NPInter quirk), and **158** were unresolved (mostly
non-human orthologs recorded on an edge with a human partner, e.g.
`mmu-mir-34a`, out of scope for the human-only sequence indices). Precursor
fallback rows have a less precise "seed" (the first 8 nt of a ~60-100 nt
hairpin is not necessarily either mature arm's true seed) -- flagged via
`seq_source` in `mirna_families.json`, not filtered out.

Result: **687 families** total, of which **197 have >1 member** (892 nodes,
64.5% of all miRNA nodes) -- most miRNA nodes belong to a multi-member family.

### Measured leakage (random split, seeds 0-4)

For each seed, the existing `split_edges` random split was rebuilt exactly as
`scripts/train_kg.py` does it. A test edge is counted as **family-leaked** if
either endpoint belongs to a multi-member family that has a *different*
member touched by a train edge.

| seed | test edges | family-leaked | % leaked |
|---|---|---|---|
| 0 | 12,726 | 9,227 | 72.51% |
| 1 | 12,726 | 9,335 | 73.35% |
| 2 | 12,726 | 9,395 | 73.83% |
| 3 | 12,726 | 9,275 | 72.88% |
| 4 | 12,726 | 9,343 | 73.42% |
| **mean** | | | **73.20%** |

Nearly every test edge that touches a family-mapped miRNA node is leaked
(99.2-100% of the ~9,300-9,420 family-touching test edges per seed) -- i.e.
almost any test edge whose miRNA endpoint has siblings at all will have at
least one sibling's edges in train. This is a large, real leakage channel:
the random split is not just "a little" contaminated, the majority of the
matched-negative headline numbers reported so far are computed on a test set
where ~73% of positives have a near-duplicate positive in train.

### Embedding cosine similarity: within- vs across-family

| | n | mean | std | p10 | p50 | p90 |
|---|---|---|---|---|---|---|
| within-family | 4,048 pairs | 0.9814 | 0.0122 | 0.9669 | 0.9845 | 0.9924 |
| across-family | 20,000 pairs (sampled) | 0.9783 | 0.0138 | 0.9604 | 0.9818 | 0.9916 |

**Contradiction flag:** the task description's premise that family members
have "near-identical RNA-FM embeddings" (implying a *specific* within-family
signal) is only weakly true in a relative sense -- within-family cosine
similarity (0.981) is barely higher than across-family (0.978). RNA-FM
embeddings for these short (~20-24 nt) miRNA sequences are packed into a
narrow cone of the embedding space regardless of family (a known anisotropy
effect for very short sequences through a model pretrained mostly on longer
RNAs), so embedding similarity alone is a weak leakage signal here. The
dominant, unambiguous leakage channel is the **graph-topology** one measured
above (shared/overlapping neighborhoods across family members), not the
embedding-similarity one the task hypothesized as a second channel.

### Target-set Jaccard overlap: within- vs across-family

| | n | mean | p50 | p90 |
|---|---|---|---|---|
| within-family | 4,048 pairs | 0.0257 | 0.0 | 0.0718 |
| across-family | 20,000 pairs (sampled) | 0.0203 | 0.0 | 0.0690 |

A real but modest effect (within-family mean is ~27% relatively higher than
across-family; medians are both 0, reflecting that most miRNA pairs share no
targets at all regardless of family, consistent with a heavy-tailed/sparse
bipartite degree distribuion). This is consistent with, but much weaker than,
the edge-count leakage above -- the leakage that matters here is "this
family's edges are split across train/test," not "these two miRNAs target an
unusually similar set."

**Bottom line for Task A:** the leakage is real and large by the
edge-split-membership measure (73% of test edges), not by the embedding- or
target-overlap-similarity measures (both show only small within-vs-across
differences). `family_disjoint` (Task A.3) removes exactly the
edge-split-membership channel; see `results/tables/family_split_5seeds.md`
for whether the reported AUROC actually drops once it is used.

## Task B — cross-tier node-pair overlap

Re-derived from the raw NPInter dumps (253,601 in-scope rows -> 127,248
distinct pairs, matching the shipped graph's edge count exactly, confirming
this measurement's row/pair reconciliation is consistent with the build
pipeline).

### 1. Cross-tier pair overlap

- **383 of 127,248 pairs (0.30%)** are recorded under more than one evidence
  tier in the raw rows. The only combination observed is
  `clip_anchored_prediction + literature_curated` (383 pairs) -- no pair in
  this graph carries `experimental_direct` alongside either tier.
- Counterfactual ("train on `clip_anchored_prediction`, test on
  `literature_curated`+`experimental_direct`, after removing any pair with
  `clip_anchored_prediction` support"): of 9,510 raw pairs carrying an
  `experimental_direct` or `literature_curated` tier, **9,127 survive**
  (383 dropped). **9,127 exactly equals the shipped graph's
  `experimental_direct` (2,635) + `literature_curated` (6,492) edge counts.**
  This is not a coincidence: `src.graph.build._finalize_evidence` already
  applies `best_tier()`, which ranks `clip_anchored_prediction` above
  `literature_curated`, so any pair with both tiers is *already* filed under
  `clip_anchored_prediction` in the shipped graph, not under
  `literature_curated`. **The counterfactual dedup this task asked to measure
  has, in effect, already happened at graph-build time** -- no further
  edges need to be dropped for the planned provenance-shift experiment.
- **9,127 >> the ~500-edge feasibility floor** flagged in the task -- the
  provenance-shift experiment (train on `clip_anchored_prediction`, test on
  `literature_curated`/`experimental_direct`) remains feasible as scoped.

### 2. Reverse-edge duplication

345 of 127,248 distinct pairs (0.27%) appear as raw rows in both `(a,b)` and
`(b,a)` order (e.g. once from the miRNA dump with mol_a=miRNA, once from the
lncRNA dump with mol_a=lncRNA). Harmless in the shipped graph -- it is an
`nx.Graph` (inherently undirected, both orders collapse to one edge) -- but
worth recording as a raw-data hygiene fact since a from-scratch reimplementation
that processed rows into a directed structure would double-count these.

### 3. Transcript-vs-gene identifier redundancy

Only **2 redundant edge triples** found (both are the same
`(NONHSAG041905, NONHSAT104512, MI0019142)` triple, listed twice because the
gene->transcript map's BED-derived and xref-derived halves both dropped a copy
of the same pair). This is negligible: the shipped graph has 11,358
NONCODE-gene-id (`NONHSAG...`) nodes but only **7** NONCODE-transcript-id
(`NONHSAT...`) nodes total (NPInter overwhelmingly reports NONCODE lncRNAs at
gene granularity), so there is very little surface area for this redundancy
to occur on.

## Summary

- Task A leakage is real and large (73% of random-split test edges) but by a
  different mechanism (train/test family co-membership) than the task's
  embedding-similarity hypothesis (which measured as a weak effect here).
- Task B tier overlap is small (0.30% of pairs) and, for the specific
  experimental_direct/literature_curated-vs-clip_anchored_prediction
  contamination this task worried about, **already resolved** by the existing
  `best_tier` collapse at graph-build time. The planned provenance-shift
  experiment has 9,127 clean pairs to work with, comfortably above the
  feasibility floor.
