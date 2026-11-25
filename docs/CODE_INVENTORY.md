# Python code inventory

Generated from the repository source by `scripts/build_code_inventory.py`.
Entries quote interface docstrings; undocumented behavior is marked explicitly.
Repository-authored means implemented for this project, with AI assistance;
it does not imply that the underlying architecture or algorithm was invented here.
See the README for maintained final-project entry points and reused foundations.

## `src/__init__.py`

[Source](../src/__init__.py)

ncRNA-ncRNA interaction knowledge-graph construction.


## `src/datasets/__init__.py`

[Source](../src/datasets/__init__.py)

Dataset parsers for RNA-RNA interaction and RNA-disease association sources.


## `src/datasets/disease_ontology.py`

[Source](../src/datasets/disease_ontology.py)

Parser for the Human Disease Ontology (``HumanDO.obo``). The Disease Ontology (DO) supplies standardized human disease terms with stable ``DOID`` accessions, definitions, synonyms, and ``is_a`` parent relations. We use it to *ground* the free-text disease names that appear in association databases (HMDD, LncRNADisease) to DOIDs, and to provide disease-node text (name + definition) for featurization and optional disease-disease ``is_a`` edges. DO is never a source of RNA-disease edges itself.

- **Class `DiseaseTerm`** ([line 23](../src/datasets/disease_ontology.py#L23)): One Disease Ontology term.
- **Class `DiseaseOntology`** ([line 35](../src/datasets/disease_ontology.py#L35)): Grounding index over Disease Ontology terms. ``match`` grounds a free-text disease name to a DOID, preferring an exact (normalized) primary-name match over a synonym match.
  - `DiseaseOntology.match` ([line 46](../src/datasets/disease_ontology.py#L46)): Ground a name to a DOID, trying comma-reversed (MeSH-style) variants. Association databases store inverted names ("Carcinoma, Hepatocellular") while DO stores natural order ("hepatocellular carcinoma"), so we also try the comma-reversed form. Primary-name matches beat synonym matches across all candidate forms.
  - `DiseaseOntology.get` ([line 67](../src/datasets/disease_ontology.py#L67)): No interface docstring; inspect the linked implementation.
  - `DiseaseOntology.__len__` ([line 70](../src/datasets/disease_ontology.py#L70)): No interface docstring; inspect the linked implementation.
- **Function `_name_candidates`** ([line 74](../src/datasets/disease_ontology.py#L74)): Normalized lookup keys for a disease name (raw + comma-reversed).
- **Function `_quoted`** ([line 95](../src/datasets/disease_ontology.py#L95)): Extract the first double-quoted substring (OBO ``def``/``synonym`` value).
- **Function `load_disease_ontology`** ([line 106](../src/datasets/disease_ontology.py#L106)): Parse an OBO file into a :class:`DiseaseOntology`. Non-``[Term]`` stanzas (e.g. ``[Typedef]``) and obsolete terms are skipped for the grounding indexes; obsolete terms are still recorded in ``terms``.

## `src/datasets/evidence.py`

[Source](../src/datasets/evidence.py)

Canonical source witnesses for the integrated ncRNA graph.

- **Class `EvidenceRecord`** ([line 18](../src/datasets/evidence.py#L18)): One database row; publication witnesses remain separate from graph pairs.
  - `EvidenceRecord.to_dict` ([line 33](../src/datasets/evidence.py#L33)): Return a JSON-compatible source-faithful record.
- **Function `publication_ids`** ([line 38](../src/datasets/evidence.py#L38)): Parse PMID fields without interpreting years or DOIs as PubMed identifiers.
- **Function `_column`** ([line 49](../src/datasets/evidence.py#L49)): No interface docstring; inspect the linked implementation.
- **Function `iter_rnadisease`** ([line 59](../src/datasets/evidence.py#L59)): Read official experimental TSV/CSV archives, rejecting unexpected schemas.
- **Function `_rnadisease_text`** ([line 76](../src/datasets/evidence.py#L76)): No interface docstring; inspect the linked implementation.
- **Function `iter_xlsx_rows`** ([line 82](../src/datasets/evidence.py#L82)): Stream source worksheet cells, retaining empty columns and shared strings.
- **Function `_rnadisease_rows`** ([line 113](../src/datasets/evidence.py#L113)): No interface docstring; inspect the linked implementation.
- **Function `stable_hash`** ([line 143](../src/datasets/evidence.py#L143)): Use reproducible lexical keys rather than Python's randomized hash.
- **Function `assertion_witnesses`** ([line 148](../src/datasets/evidence.py#L148)): Deduplicate copied assertions/publications while retaining every source row elsewhere.
- **Function `publication_split`** ([line 159](../src/datasets/evidence.py#L159)): Keep publications sharing an assertion in one indivisible split component.

## `src/datasets/hmdd.py`

[Source](../src/datasets/hmdd.py)

Parser for HMDD v4 (``alldata_v4.txt``): human miRNA-disease associations. The file is tab-separated with a header:: code PMID miRNA disease description Each row is one literature-supported miRNA-disease association. We yield source-faithful :class:`RnaDiseaseAssociation` records; canonicalization and deduplication happen in :func:`src.datasets.rna_disease.build_processed_dataset`.

- **Function `iter_hmdd_associations`** ([line 24](../src/datasets/hmdd.py#L24)): Yield one :class:`RnaDiseaseAssociation` per well-formed HMDD row.

## `src/datasets/lncrna_disease.py`

[Source](../src/datasets/lncrna_disease.py)

Parser for LncRNADisease (``all_ncrna_disease_information.tsv``). The file is tab-separated with a header whose leading columns are:: ncRNA Symbol ncRNA Category Species Disease Name ... It mixes ncRNA categories (LncRNA, CircRNA, miRNA, ...) and organisms. Callers select a category (default ``LncRNA``) and, by default, restrict to ``Homo sapiens``. We yield source-faithful :class:`RnaDiseaseAssociation` records; canonicalization happens downstream.

- **Function `iter_lncrna_disease_associations`** ([line 25](../src/datasets/lncrna_disease.py#L25)): Yield associations for one ncRNA ``category`` (and optional ``species``). ``category`` and ``species`` are matched case-insensitively. Pass ``species=None`` to keep all organisms.

## `src/datasets/npinter.py`

[Source](../src/datasets/npinter.py)

Parser for NPInter v5 interaction tables into a normalized edge schema. NPInter rows are tab-separated with **no header**. The column layout (observed in the v5 per-RNA-type downloads) is:: 0 interaction_id e.g. ncRI-40970488 1 mol_a_name e.g. SNORD27 2 mol_a_id e.g. ENSG... or '-' 3 mol_a_type e.g. snoRNA 4 mol_b_name e.g. E2F7 5 mol_b_id e.g. ENSG... / UniProt / '-' 6 mol_b_type e.g. mRNA / protein / lncRNA 7 description free text 8 methods experimental methods 9 pubmed PubMed id(s) 10 organism e.g. Homo sapiens 11 tissue_or_cell e.g. HeLa S3 12 interaction_class e.g. regulatory;RNA-RNA interaction 13 level e.g. binding / regulatory 14 pair_category e.g. RNA-RNA / RNA-Protein / RNA-DNA 15 data_source e.g. Literature Mining The parser normalizes the two molecule types to the controlled vocabulary in :mod:`src.preprocessing.id_normalization` and leaves all filtering decisions (RNA-RNA only, organism, mRNA inclusion) to the graph builder.

- **Class `InteractionEdge`** ([line 43](../src/datasets/npinter.py#L43)): One molecule-molecule interaction with normalized molecule types.
  - `InteractionEdge.node_key` ([line 63](../src/datasets/npinter.py#L63)): Stable node identifier for endpoint 'a' or 'b'. Prefers the database id; falls back to the (case-folded) name when the id is missing so that named-only molecules still merge consistently.
- **Function `_clean`** ([line 78](../src/datasets/npinter.py#L78)): No interface docstring; inspect the linked implementation.
- **Function `iter_npinter_rows`** ([line 83](../src/datasets/npinter.py#L83)): Yield a normalized :class:`InteractionEdge` for every well-formed row.
- **Function `parse_npinter_dir`** ([line 119](../src/datasets/npinter.py#L119)): Parse every ``*_interaction.txt`` / ``interaction_*.txt`` file in a dir.

## `src/datasets/pivot_sources.py`

[Source](../src/datasets/pivot_sources.py)

Format readers for provenance-preserving RNA pivot eligibility audits.

- **Function `parse_geo_metadata`** ([line 11](../src/datasets/pivot_sources.py#L11)): Read SOFT metadata without conflating repeated characteristics or tables.
- **Function `sample_characteristics`** ([line 26](../src/datasets/pivot_sources.py#L26)): Retain all repeated characteristic values under their own key.
- **Function `article_media`** ([line 36](../src/datasets/pivot_sources.py#L36)): Discover unique supplementary objects and official cloud paths in JATS.
- **Function `parse_sprite_cluster`** ([line 52](../src/datasets/pivot_sources.py#L52)): Parse one tab-separated barcode cluster without inventing pair labels.
- **Function `annotated_rna_identity`** ([line 60](../src/datasets/pivot_sources.py#L60)): Accept only reads whose annotation identifies one allowed RNA entity.

## `src/datasets/rfam.py`

[Source](../src/datasets/rfam.py)

Rfam family catalog for categorizing RNA nodes. Rfam does NOT contain RNA-RNA interactions; it is a catalog of RNA *families* (alignments + covariance models). We use ``family.txt`` only to annotate nodes with a family and a coarse RNA category, as a best-effort enrichment on top of NPInter's own molecule typing. ``family.txt`` is a tab-separated MySQL dump. Relevant columns:: 0 rfam_acc e.g. RF00001 1 rfam_id e.g. 5S_rRNA 3 description e.g. 5S ribosomal RNA 18 type e.g. 'Gene; rRNA;' / 'Gene; snRNA; snoRNA; CD-box;' Mapping individual NPInter molecules to Rfam families is only possible when a node is identified by an Rfam accession (``RF#####``) or its name matches an Rfam family id; coverage is therefore partial by design.

- **Function `_coarse_category`** ([line 37](../src/datasets/rfam.py#L37)): Reduce an Rfam type string to a single coarse RNA category.
- **Class `RfamFamily`** ([line 52](../src/datasets/rfam.py#L52)): No interface docstring; inspect the linked implementation.
- **Class `RfamCatalog`** ([line 61](../src/datasets/rfam.py#L61)): No interface docstring; inspect the linked implementation.
  - `RfamCatalog.__len__` ([line 65](../src/datasets/rfam.py#L65)): No interface docstring; inspect the linked implementation.
  - `RfamCatalog.annotate` ([line 68](../src/datasets/rfam.py#L68)): Return the matching family for a node, or None. Matches when the id is an Rfam accession or the name equals an Rfam family id (case-insensitive).
- **Function `load_rfam_families`** ([line 86](../src/datasets/rfam.py#L86)): Parse Rfam ``family.txt`` into a :class:`RfamCatalog`.

## `src/datasets/rna_disease.py`

[Source](../src/datasets/rna_disease.py)

Shared types and builder for RNA-disease association datasets. Association parsers (HMDD, LncRNADisease) yield :class:`RnaDiseaseAssociation` records; :func:`build_processed_dataset` canonicalizes RNA and disease identifiers, deduplicates edges, and writes the processed layout consumed by ``src.graph.build.add_disease_edges``:: <out_dir>/rna_ids.tsv idx, canonical_id, source, rna_type <out_dir>/disease_ids.tsv idx, canonical_id, display_name <out_dir>/edges.npy int64 (num_edges, 2) of (rna_idx, disease_idx) <out_dir>/manifest.json counts + degree summary

- **Class `RnaDiseaseAssociation`** ([line 33](../src/datasets/rna_disease.py#L33)): One curated RNA-disease association (source-faithful, pre-canonical).
- **Function `build_processed_dataset`** ([line 43](../src/datasets/rna_disease.py#L43)): Canonicalize, deduplicate, and persist an RNA-disease dataset. Returns the manifest dict. RNA and disease indexes follow first-appearance order so runs are deterministic; ``(rna_idx, disease_idx)`` pairs are unique.
- **Function `_degree_summary`** ([line 124](../src/datasets/rna_disease.py#L124)): No interface docstring; inspect the linked implementation.

## `src/graph/__init__.py`

[Source](../src/graph/__init__.py)

ncRNA-ncRNA interaction knowledge-graph construction and statistics.


## `src/graph/build.py`

[Source](../src/graph/build.py)

Build an ncRNA-ncRNA interaction knowledge graph from parsed edges. The graph is undirected by default (interactions are symmetric). Nodes are RNA molecules; edges are interactions. All filtering is centralized here so the parsers stay source-faithful: * keep only edges whose *both* endpoints normalize to an in-scope RNA type (this drops RNA-protein and RNA-DNA links automatically); * optionally restrict to a set of organisms; * optionally keep ncRNA-mRNA edges (mRNA is coding, off by default); * optionally prune low-degree nodes. Disease nodes can be folded in afterwards (optional; enable via ``graph.include_disease``) via :func:`add_disease_edges`.

- **Class `GraphConfig`** ([line 43](../src/graph/build.py#L43)): No interface docstring; inspect the linked implementation.
  - `GraphConfig.from_dict` ([line 51](../src/graph/build.py#L51)): No interface docstring; inspect the linked implementation.
  - `GraphConfig.allowed_types` ([line 64](../src/graph/build.py#L64)): No interface docstring; inspect the linked implementation.
- **Function `_edge_in_scope`** ([line 71](../src/graph/build.py#L71)): No interface docstring; inspect the linked implementation.
- **Function `_derived_pair_category`** ([line 78](../src/graph/build.py#L78)): Category derived from endpoint types, ignoring NPInter's stale label. Both endpoints are guaranteed to be RNA here; we only distinguish whether a coding mRNA partner is involved.
- **Function `_annotate_node`** ([line 91](../src/graph/build.py#L91)): No interface docstring; inspect the linked implementation.
- **Function `build_graph`** ([line 113](../src/graph/build.py#L113)): Construct the filtered, deduplicated RNA-RNA knowledge graph.
- **Function `normalize_token_strip`** ([line 174](../src/graph/build.py#L174)): No interface docstring; inspect the linked implementation.
- **Function `_append_set`** ([line 178](../src/graph/build.py#L178)): Maintain a ';'-joined, normalized, deduplicated set of tokens. Both the already-accumulated value and the incoming value are re-tokenized and normalized on every call, so merging is idempotent regardless of the order dumps are processed in and regardless of whitespace/case noise in the raw NPInter fields (see ``src.graph.evidence`` normalizers).
- **Function `_merge_evidence`** ([line 194](../src/graph/build.py#L194)): Track de-duplicated (pubmed, method, data_source) evidence tuples. ``n_sources`` in the released ``edges.tsv`` counts distinct evidence tuples, not raw NPInter rows: the same undirected pair is emitted once per per-RNA-type dump it appears in (e.g. once from the miRNA dump, once from the lncRNA dump), so counting rows double-counts identical evidence and cannot be used as a confidence signal.
- **Function `_finalize_evidence`** ([line 213](../src/graph/build.py#L213)): Collapse the per-edge evidence bookkeeping into serializable fields.
- **Function `_prune_min_degree`** ([line 222](../src/graph/build.py#L222)): No interface docstring; inspect the linked implementation.
- **Class `DiseaseMergeStats`** ([line 231](../src/graph/build.py#L231)): Outcome of folding RNA-disease datasets into the graph.
  - `DiseaseMergeStats.match_rate` ([line 241](../src/graph/build.py#L241)): No interface docstring; inspect the linked implementation.
- **Function `_add_disease_node`** ([line 246](../src/graph/build.py#L246)): No interface docstring; inspect the linked implementation.
- **Function `add_disease_edges`** ([line 263](../src/graph/build.py#L263)): Fold processed RNA-disease datasets into the graph. Reads the ``rna_ids.tsv`` / ``disease_ids.tsv`` / ``edges.npy`` layout and adds ``disease`` nodes plus ``rna_disease`` edges. Each dataset RNA is reconciled to an existing RNA node via ``crosswalk``; unmatched RNAs are dropped (counted) unless ``add_unmatched_rna`` is set, in which case an RNA node keyed by the canonical id is created. When ``crosswalk`` is None, the canonical id is used directly as the node key (legacy behavior).
- **Function `_annotate_orphan_rna`** ([line 348](../src/graph/build.py#L348)): No interface docstring; inspect the linked implementation.
- **Function `add_disease_ontology_edges`** ([line 357](../src/graph/build.py#L357)): Add one-hop ``is_a`` edges between disease nodes using the Disease Ontology. For every disease node carrying a ``doid``, connect it to its direct DO parents (creating parent disease nodes as needed) so the ontology backbone links otherwise disconnected diseases. Returns the number of edges added.
- **Function `save_graph`** ([line 395](../src/graph/build.py#L395)): Persist the graph as nodes.tsv, edges.tsv, and graph.graphml.
- **Function `load_graph`** ([line 452](../src/graph/build.py#L452)): Load a previously saved graph from graph.graphml.

## `src/graph/cold_training.py`

[Source](../src/graph/cold_training.py)

Label expansion and training-query isolation without changing held-out candidates.

- **Function `expanded_protocol`** ([line 10](../src/graph/cold_training.py#L10)): Preserve legacy query blocks and append strictly matched warm-only labels.
- **Function `sample_cold_heads`** ([line 47](../src/graph/cold_training.py#L47)): Keep each observed/negative query block together under the same node mask.
- **Function `isolate_heads`** ([line 59](../src/graph/cold_training.py#L59)): Drop every edge touching a sampled training mask, in both directions.

## `src/graph/dedup.py`

[Source](../src/graph/dedup.py)

Pair-level dedup / overlap utilities for the RNA-RNA edge tables. Used to *measure* (not fix -- the shipped graph is not modified) three data-hygiene risks that must be ruled out before any provenance-shift experiment (train on ``clip_anchored_prediction``, test on ``literature_curated``/``experimental_direct``) can be trusted: 1. Cross-tier pair overlap: the same ``(u, v)`` pair recorded under more than one evidence tier across the raw per-dump rows. The shipped graph already collapses this to a single "best" (most direct) tier per pair and discards the rest (see ``src.graph.build._finalize_evidence``), so overlap can only be measured by re-deriving per-row tiers from the raw NPInter dumps before that collapse. 2. Reverse-edge duplication: the literal same ordered ``(a, b)`` / ``(b, a)`` pair appearing as two separate raw rows (harmless once collapsed into an undirected graph, but worth quantifying as a data-hygiene fact). 3. Transcript-vs-gene identifier redundancy: the same interaction represented once under a NONCODE gene id (``NONHSAG...``) and once under one of its transcript ids (``NONHSAT...``), which would otherwise silently double-count one biological interaction as two independent node pairs.

- **Function `canonical_pair`** ([line 30](../src/graph/dedup.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `collect_pair_tiers`** ([line 34](../src/graph/dedup.py#L34)): ``rows``: ``(node_a, node_b, evidence_tier)``. Returns pair -> tier set.
- **Function `tier_overlap_summary`** ([line 42](../src/graph/dedup.py#L42)): No interface docstring; inspect the linked implementation.
- **Function `surviving_after_removing_clip_overlap`** ([line 59](../src/graph/dedup.py#L59)): How many pairs carrying a ``target_tiers`` label would survive if any pair also seen under ``contaminant_tier`` were removed.
- **Function `count_reverse_duplicate_rows`** ([line 81](../src/graph/dedup.py#L81)): ``rows``: raw ordered ``(node_a, node_b)`` as literally recorded per row.
- **Function `find_transcript_gene_redundant_edges`** ([line 96](../src/graph/dedup.py#L96)): Detect edges present under both a gene id and one of its transcript ids, connected to the SAME partner node -- a duplicate representation of one biological interaction under two node identities. Returns a list of ``(gene_id, transcript_id, shared_partner)`` triples.

## `src/graph/evidence.py`

[Source](../src/graph/evidence.py)

Evidence-field normalization and provenance classification for KG edges. NPInter free-text fields (``interaction_class``, ``level``, ``methods``, ``data_source``) are merged across five per-RNA-type dumps into a single undirected edge. Raw values differ only by whitespace, case, or a trailing GEO accession list (``GSE12345``) far more often than by actual content, so a naive ``';'.join(sorted(set(...)))`` merge (the pre-existing behavior) creates spurious distinct tokens such as ``'binding'`` vs ``' binding'`` vs ``'Binding'``, and ``'miRanda with Ago CLIP data'`` vs the same string suffixed with a dozen different GSE ids. This module provides the deterministic normalizers used by :mod:`src.graph.build` so merging is idempotent regardless of dump order, plus the (mechanism, evidence_tier) classification used to build the relation vocabulary in :mod:`src.graph.relations`.

- **Function `_norm_ws`** ([line 38](../src/graph/evidence.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `canonicalize_data_source_token`** ([line 42](../src/graph/evidence.py#L42)): Canonicalize one ``data_source`` token. Strips trailing GSE-accession suffixes (the underlying dataset is the same regardless of which GEO series is cited) and collapses case-only duplicates to one display string.
- **Function `normalize_token_set`** ([line 58](../src/graph/evidence.py#L58)): Split a ``';'``-joined field, normalize+dedupe tokens, stable-sort, rejoin.
- **Function `normalize_case_fold_set`** ([line 70](../src/graph/evidence.py#L70)): Token-set normalizer for fields used programmatically (interaction_class, level, methods): strip, casefold, dedupe, stable sort.
- **Function `normalize_data_source_set`** ([line 76](../src/graph/evidence.py#L76)): Token-set normalizer for ``data_source``: GSE-suffix-stripped + canonicalized.
- **Function `normalize_display_set`** ([line 81](../src/graph/evidence.py#L81)): Token-set normalizer that dedupes by casefold but preserves display casing (used for free-text provenance fields like ``tissue_or_cell`` that are not consumed by any classification rule).
- **Function `_has_any`** ([line 129](../src/graph/evidence.py#L129)): No interface docstring; inspect the linked implementation.
- **Function `classify_evidence`** ([line 133](../src/graph/evidence.py#L133)): Classify one (already-normalized-or-raw) evidence row into a tier. ``data_source``/``methods``/``level`` may be ``';'``-joined token sets, in either raw or normalized form; comparisons are casefolded internally so callers do not need to pre-normalize. Returns ``evidence_tier`` only (mechanism is derived from ``interaction_class`` in :mod:`src.graph.relations`, an orthogonal axis).
- **Function `best_tier`** ([line 159](../src/graph/evidence.py#L159)): Most-direct tier among a collection (an edge may carry several).

## `src/graph/five_ideas.py`

[Source](../src/graph/five_ideas.py)

Auditable mechanism and feasibility tests for five research proposals.

- **Function `canonical_pair`** ([line 15](../src/graph/five_ideas.py#L15)): Represent an undirected pair in one orientation.
- **Function `witness_adjacency`** ([line 20](../src/graph/five_ideas.py#L20)): Retain an edge while any independent publication witness survives.
- **Function `common_neighbor_bounds`** ([line 33](../src/graph/five_ideas.py#L33)): Bound common-neighbor counts; the one-source lower bound is exact.
- **Function `enumerate_failure_scores`** ([line 64](../src/graph/five_ideas.py#L64)): Evaluate every allowed source failure for a small exact reference.
- **Function `reference_average_precision`** ([line 77](../src/graph/five_ideas.py#L77)): Recompute threshold AP, treating tied scores as a single threshold.
- **Function `select_top`** ([line 90](../src/graph/five_ideas.py#L90)): Break ties independently of labels, preserving a common ordering across methods.
- **Function `maximin_shortlist`** ([line 98](../src/graph/five_ideas.py#L98)): Solve finite-world worst-case expected positive yield without outcome labels.
- **Function `acquire_shared_nodes`** ([line 122](../src/graph/five_ideas.py#L122)): Choose reusable node computations without receiving expensive scores or labels.
- **Function `assay_design`** ([line 158](../src/graph/five_ideas.py#L158)): Measure connectedness and crossings of an additive assay/context design.
- **Function `mutation_inventory`** ([line 192](../src/graph/five_ideas.py#L192)): Inventory primary mutation designs without inventing experimental response labels.

## `src/graph/integrated_protocol.py`

[Source](../src/graph/integrated_protocol.py)

Training-only sequence partitions and ontology features for the integrated study.

- **Function `ontology_features`** ([line 7](../src/graph/integrated_protocol.py#L7)): Hash ontology ancestors, never similarities derived from association labels.
- **Function `encoder_protocol`** ([line 25](../src/graph/integrated_protocol.py#L25)): Use only permitted witnesses and keep complete sequence groups out of training.
- **Function `mean_adjacency`** ([line 66](../src/graph/integrated_protocol.py#L66)): Build a row-normalized undirected sparse mean without added self loops.

## `src/graph/joint.py`

[Source](../src/graph/joint.py)

Source-faithful human RNA/protein integration and strict pair partitions.

- **Function `unique_aliases`** ([line 16](../src/graph/joint.py#L16)): Retain aliases mapping to exactly one source identifier.
- **Function `read_string_physical`** ([line 25](../src/graph/joint.py#L25)): Read physical association pairs, removing reversed duplicates and loops.
- **Function `read_string_aliases`** ([line 39](../src/graph/joint.py#L39)): Use only unambiguous names and aliases of retained STRING proteins.
- **Function `read_bridges`** ([line 58](../src/graph/joint.py#L58)): Read NPInter RNA–protein bridges with explicit ambiguity rejection.
- **Class `PairPartition`** ([line 90](../src/graph/joint.py#L90)): Indices of pair-disjoint positives and node-disjoint cold groups.
- **Function `partition_pairs`** ([line 100](../src/graph/joint.py#L100)): Partition unique unordered pairs; separate cold validation/test entities.
- **Function `average_ranks`** ([line 125](../src/graph/joint.py#L125)): Average optimistic and pessimistic ranks, as in OGB's MRR evaluator.
- **Function `sample_candidates`** ([line 131](../src/graph/joint.py#L131)): Sample unique filtered candidates without silent type/degree fallback. Hold the same cold endpoint fixed for a cold query, preventing negatives from encoding an easier warm-versus-cold distinction.

## `src/graph/mirna_families.py`

[Source](../src/graph/mirna_families.py)

miRNA family/cluster mapping for seed-family leakage control. miRNA family membership (e.g. ``hsa-let-7a-1`` / ``hsa-let-7b``) is the mechanism behind the leakage a plain random edge split introduces: family members share a seed region (nt 2-8), so they have near-identical RNA-FM embeddings and largely overlapping target sets. A random split places some family members' edges in train and others in test, letting the model "cheat" by recognizing a near-duplicate of a training example rather than generalizing. Rule used (documented per the miRBase-family-first, seed-fallback policy): 1. Prefer a real miRBase family file (``miFam.dat``) if present on disk under the mirbase raw directory. It is not present in this repo's downloaded snapshot (only ``mature.fa``/``hairpin.fa``), so the fallback below is what is actually used; :func:`build_mirna_families` records which path was taken. 2. Fallback: cluster by seed region identity. Two miRNA nodes are placed in the same family if their resolved mature-miRNA seed regions (nt 2-8, 1-indexed -- the region that dictates target complementarity and is therefore the leakage-relevant unit, not the full mature sequence or the precursor) are identical, OR differ by at most one mismatch (a documented, biologically motivated relaxation: single-nucleotide seed variants, e.g. across paralogous hairpins of the same family, still share the bulk of their target repertoire). Nodes lacking a resolvable sequence each form their own singleton family (conservative: we never claim two unresolved nodes are the same family). Sequence resolution prefers the true arm-specific *mature* sequence (from ``mature.fa``, looked up by the node's display name, e.g. ``hsa-miR-93-3p``) over the *precursor/hairpin* sequence (from ``hairpin.fa``, looked up by the node's ``MI...`` accession) because NPInter stores miRNA nodes under their hairpin accession but names them with the mature arm -- the precursor sequence is ~60-100 nt and its first 8 nt are not the seed of either mature arm, so it is only used as a last resort (and is flagged via ``seq_source`` in the output so a reader can discount those rows).

- **Function `seed_region`** ([line 47](../src/graph/mirna_families.py#L47)): Return the nt-``start+1``..``start+length`` seed substring (may be shorter than ``length`` if the sequence itself is shorter).
- **Function `resolve_mirna_sequence`** ([line 53](../src/graph/mirna_families.py#L53)): Resolve one miRNA node to a sequence, preferring the mature arm. Returns ``(sequence, seq_source)`` where ``seq_source`` is ``"mature"``, ``"precursor"``, or ``""`` (unresolved).
- **Function `_hamming_at_most`** ([line 70](../src/graph/mirna_families.py#L70)): No interface docstring; inspect the linked implementation.
- **Class `FamilyBuildResult`** ([line 78](../src/graph/mirna_families.py#L78)): No interface docstring; inspect the linked implementation.
- **Function `cluster_by_seed`** ([line 88](../src/graph/mirna_families.py#L88)): Union-find clustering of ``node_ids`` by seed-region identity/near-identity. Candidate pairs are restricted to those sharing the first ``bucket_prefix_len`` nt of the seed (an efficiency bucketing, not a correctness relaxation for the exact-match case; for the ``mismatch_tolerance`` case it is a documented approximation that misses near-duplicates whose single mismatch falls within the prefix -- accepted here because it only ever *under*-merges, which is the conservative (leakage-safe) direction for a disjointness guarantee).
- **Function `build_mirna_families`** ([line 135](../src/graph/mirna_families.py#L135)): Build the family mapping for a list of ``(node_id, name)`` miRNA nodes. ``mismatch_tolerance=0`` reduces to strict seed-identity clustering; ``mismatch_tolerance=1`` additionally merges single-mismatch seed variants (see module docstring). Unresolved nodes are singleton families keyed by their own node_id, so they never spuriously merge with anything.

## `src/graph/protein_context.py`

[Source](../src/graph/protein_context.py)

Sequence-covered graph construction and locked protein-transfer protocols.

- **Function `induce_covered_graph`** ([line 12](../src/graph/protein_context.py#L12)): Retain covered nodes and induced unique edges, preserving RNA-first order.
- **Function `exact_sequence_groups`** ([line 46](../src/graph/protein_context.py#L46)): Group exact normalized encoder inputs, without claiming homology clustering.
- **Function `partition_sequence_groups`** ([line 60](../src/graph/protein_context.py#L60)): Hold entire exact-sequence groups out of labels and auxiliary topology.
- **Function `shuffle_bridges`** ([line 79](../src/graph/protein_context.py#L79)): Bipartite double-edge swaps preserve both endpoint degree sequences.
- **Function `build_transfer_protocol`** ([line 109](../src/graph/protein_context.py#L109)): Construct disjoint structure/supervision and matched saved candidates.

## `src/graph/publication_paths.py`

[Source](../src/graph/publication_paths.py)

Source-controlled typed paths with query-specific evidence exclusion.

- **Class `WitnessPath`** ([line 13](../src/graph/publication_paths.py#L13)): One simple path and one explicit publication witness per constituent edge.
  - `WitnessPath.publications` ([line 21](../src/graph/publication_paths.py#L21)): A publication used twice on one path consumes its budget only once.
- **Class `PublicationPaths`** ([line 26](../src/graph/publication_paths.py#L26)): Index verified RRI/RPI/RD witnesses; STRING alone cannot enter these paths.
  - `PublicationPaths.__init__` ([line 29](../src/graph/publication_paths.py#L29)): No interface docstring; inspect the linked implementation.
  - `PublicationPaths.query` ([line 67](../src/graph/publication_paths.py#L67)): Bound witnesses by a label-independent hash after direct-answer removal.
- **Function `publication_incidence`** ([line 110](../src/graph/publication_paths.py#L110)): Build grouping metadata; the shuffle changes assignments, not just PMID names.
- **Function `budget_weights`** ([line 129](../src/graph/publication_paths.py#L129)): Solve the exact fractional publication packing and reject infeasible solutions.

## `src/graph/relations.py`

[Source](../src/graph/relations.py)

Link-type (relation) vocabulary for the RNA-RNA knowledge graph. NPInter stores a free-text ``interaction_class`` on each edge (e.g. ``miRNA target interaction``, ``regulatory``, ``expression correlation``). This module collapses those raw tokens into a small controlled set of canonical *mechanism* relations, each with a curated human-readable description. A mechanism alone is not the final relation on an edge: 96.4% of edges share the ``mirna_target`` mechanism (priority-collapse used to pick that one token and discard the rest of ``interaction_class``), but the *evidence* behind that mechanism call ranges from a curated database entry to an AGO-CLIP-anchored sequence prediction with no PubMed id -- collapsing those into one relation embedding would erase exactly the provenance distinction this resource exists to make visible (see ``src.graph.evidence``). The final relation composed here is therefore ``mechanism x evidence_tier``, e.g. ``mirna_target__clip_anchored_prediction`` vs ``mirna_target__experimental_direct``, each with its own description for the relation text encoder to embed. The composed vocabulary is built from the (mechanism, evidence_tier) pairs actually observed in the graph (:func:`build_composed_relation_types`) rather than the full cross product, so every relation in ``relation_vocab.json`` has a nonzero edge count and ``relation_embeddings.npy`` stays exactly row-aligned with what :mod:`scripts.build_relation_embeddings` assigns to edges. ``RELATION_SCHEMA_VERSION`` is recorded in ``relation_vocab.json`` so a consumer can tell whether a vocabulary predates this mechanism x tier scheme.

- **Class `RelationType`** ([line 40](../src/graph/relations.py#L40)): No interface docstring; inspect the linked implementation.
- **Function `_normalize_token`** ([line 143](../src/graph/relations.py#L143)): No interface docstring; inspect the linked implementation.
- **Function `classify_token`** ([line 147](../src/graph/relations.py#L147)): Map one raw interaction_class token to a canonical relation id.
- **Function `primary_relation`** ([line 152](../src/graph/relations.py#L152)): Pick the single most specific canonical relation for an edge. Edge ``interaction_class`` may be a ';'-joined set of tokens; we choose the canonical relation with the highest priority among them.
- **Function `compose_canonical_id`** ([line 218](../src/graph/relations.py#L218)): No interface docstring; inspect the linked implementation.
- **Function `compose_label`** ([line 222](../src/graph/relations.py#L222)): No interface docstring; inspect the linked implementation.
- **Function `compose_description`** ([line 226](../src/graph/relations.py#L226)): No interface docstring; inspect the linked implementation.
- **Function `relation_for_edge`** ([line 231](../src/graph/relations.py#L231)): Canonical relation for an edge from its kind, mechanism, and evidence tier. Non-RNA-RNA edges (disease association/ontology) get a fixed relation by ``edge_kind``. RNA-RNA edges compose the mechanism (from ``interaction_class``, via :func:`primary_relation`) with ``evidence_tier`` so that, e.g., a CLIP-anchored sequence prediction and a curated database entry sharing the same ``mirna_target`` mechanism get distinct relations instead of collapsing into one (the pre-existing, priority-collapse-only behavior). An ``evidence_tier`` outside :data:`src.graph.evidence.EVIDENCE_TIERS` (including ``""``) falls back to ``"unspecified"``.
- **Function `build_composed_relation_types`** ([line 250](../src/graph/relations.py#L250)): One :class:`RelationType` per (mechanism, evidence_tier) pair observed on an RNA-RNA edge, plus the fixed disease relations. Building the vocabulary from the pairs actually present -- rather than statically enumerating the full mechanism x tier cross product, most of which never occurs -- keeps every relation non-empty and keeps ``relation_embeddings.npy`` exactly row-aligned with what :mod:`scripts.build_relation_embeddings` assigns to edges: both are ordered by the same ``sorted(set(observed))``.
- **Function `_edge_mechanism_tier`** ([line 276](../src/graph/relations.py#L276)): No interface docstring; inspect the linked implementation.
- **Function `observed_mechanism_tier_pairs`** ([line 284](../src/graph/relations.py#L284)): Distinct (mechanism, evidence_tier) pairs among the graph's RNA-RNA edges.
- **Function `relation_tier_crosstab`** ([line 293](../src/graph/relations.py#L293)): mechanism_id -> evidence_tier -> edge count, for the relation x tier table.
- **Function `categorize_link_types`** ([line 304](../src/graph/relations.py#L304)): Count edges per canonical relation and per raw token. Returns a dict keyed by canonical relation id with the label, description, edge count (by primary relation), and the raw tokens that mapped to it.

## `src/graph/reliable_discovery.py`

[Source](../src/graph/reliable_discovery.py)

Evidence grouping, identity stress tests and budgeted verification primitives.

- **Function `pair_key`** ([line 11](../src/graph/reliable_discovery.py#L11)): Canonicalize an undirected RNA pair.
- **Function `source_partitions`** ([line 16](../src/graph/reliable_discovery.py#L16)): Keep duplicate assertions and all their publications in indivisible groups.
- **Function `sample_unlabeled`** ([line 59](../src/graph/reliable_discovery.py#L59)): Match one endpoint, other-endpoint type and quantile degree stratum.
- **Function `binary_metrics`** ([line 89](../src/graph/reliable_discovery.py#L89)): Report metrics against supplied benchmark labels, not binding truth.
- **Function `capture_propensities`** ([line 98](../src/graph/reliable_discovery.py#L98)): Configured simulated observation probabilities; never inferred biological truth.
- **Function `estimate_capture_union`** ([line 105](../src/graph/reliable_discovery.py#L105)): Estimate union propensity from observed overlaps without latent positive labels.
- **Function `event_weights`** ([line 136](../src/graph/reliable_discovery.py#L136)): Copies of the same event never create independent support when deduplicating.
- **Function `identity_actions`** ([line 147](../src/graph/reliable_discovery.py#L147)): Return no/broad/fine claim levels and identity choices using visible beliefs only.
- **Function `claim_metrics`** ([line 176](../src/graph/reliable_discovery.py#L176)): Score simulated identity truth and benchmark association correctness separately.
- **Function `calibrate_claims`** ([line 187](../src/graph/reliable_discovery.py#L187)): Select empirical risk/utility operating points on validation only.
- **Class `VerificationState`** ([line 202](../src/graph/reliable_discovery.py#L202)): Visible acquisition state; unrevealed labels/identities are deliberately absent.
- **Function `acquisition`** ([line 210](../src/graph/reliable_discovery.py#L210)): Select a paid action without access to oracle truth.
- **Function `verification_replay`** ([line 265](../src/graph/reliable_discovery.py#L265)): Run an explicitly simulated oracle, revealing truth only after each paid action.

## `src/graph/splits.py`

[Source](../src/graph/splits.py)

Train/val/test edge splits and negative sampling for link prediction. Supports both random edge splits and *cold-start* splits (hold out RNA and/or disease nodes so evaluation edges involve entities unseen at train time), plus random, degree-matched-hard, and type-constrained (bipartite) negatives.

- **Class `LinkSplit`** ([line 18](../src/graph/splits.py#L18)): No interface docstring; inspect the linked implementation.
- **Function `_canonical`** ([line 26](../src/graph/splits.py#L26)): No interface docstring; inspect the linked implementation.
- **Function `split_edges`** ([line 30](../src/graph/splits.py#L30)): Shuffle and split positive edges; no node is held out (random split).
- **Function `select_cold_nodes`** ([line 51](../src/graph/splits.py#L51)): Randomly hold out ``frac`` of ``candidates`` as cold (unseen) nodes.
- **Function `cold_start_split`** ([line 63](../src/graph/splits.py#L63)): Cold-start split: eval edges touch a held-out node; train edges do not. Edges with neither endpoint held out form the training pool; edges touching a held-out node are the evaluation pool, split into val/test by ``val_frac``. This mirrors the realistic setting of predicting links for entities unseen during training (cold RNA / cold disease / cold both).
- **Function `assign_family_partitions`** ([line 94](../src/graph/splits.py#L94)): Greedily bin-pack families into train/val/test by their edge weight. Families are shuffled then assigned largest-first (LPT heuristic) to whichever partition is currently furthest below its target share of the total edge weight -- this keeps the realized train/val/test sizes close to ``train_frac``/``val_frac``/``1-train_frac-val_frac`` even though whole families (of very different sizes) are indivisible units, unlike a plain per-edge random split.
- **Function `family_disjoint_split`** ([line 134](../src/graph/splits.py#L134)): Split edges so every miRNA *family* (see ``src.graph.mirna_families``) lies entirely within one of train/val/test -- unlike :func:`split_edges`, which places family members on both sides and lets a model "solve" test edges via a near-duplicate seen in train. ``node_family`` maps a (miRNA) node index to its family id; nodes absent from the mapping (non-miRNA endpoints) are not family-constrained. When an edge's two endpoints belong to families assigned to different partitions, the more eval-strict partition wins (test > val > train) so the disjointness guarantee holds for every edge landing in val/test, at the cost of dropping a small number of conflicting edges from train rather than ever leaking a family across the train/eval boundary. Edges touching no family-mapped node fall back to a plain random assignment at the same target fractions.
- **Function `_node_degrees`** ([line 197](../src/graph/splits.py#L197)): No interface docstring; inspect the linked implementation.
- **Function `sample_negatives`** ([line 205](../src/graph/splits.py#L205)): Sample non-edges; optionally degree-matched hard and/or type-constrained. When ``src_nodes``/``dst_nodes`` are given the negatives are drawn from that bipartite pool (e.g. RNA x disease for RNA-disease link prediction); each returned pair is ``(src, dst)`` with ``src`` from ``src_nodes``. Otherwise both endpoints are drawn from ``range(num_nodes)``.
- **Function `degree_bins`** ([line 260](../src/graph/splits.py#L260)): Assign each node a degree bin under ``strategy`` ("log" or "quantile"). Log-base-``base`` spacing keeps hubs (degree in the hundreds) from sharing a bin with the long tail of degree-1 nodes. On this graph (median degree 1, a heavy hub tail), log-base-2 spacing still leaves the bulk of nodes in bins 0-2, coarse enough that a matched-negative popularity baseline can still separate degree within a bin (measured: H@1 0.134 vs ~0.0099 chance under degree_and_type_matched ranking). "quantile" instead assigns nodes to ``n_quantile_bins`` equal-count rank buckets, giving every bin the same number of candidate nodes regardless of how skewed the raw distribution is -- a strictly finer-grained match for popularity than any fixed log base can give on a heavy-tailed distribution.
- **Function `_candidate_buckets`** ([line 294](../src/graph/splits.py#L294)): Group pool nodes by (type, degree-bin); -1 means that axis is unused.
- **Function `sample_matched_negatives`** ([line 308](../src/graph/splits.py#L308)): Corrupt one endpoint per positive, matching type and/or degree. Uniformly sampled negatives make link prediction trivially solvable by node degree and node type: a random RNA pair is almost always two low-degree nodes of the same type, while positives are hub-attached and cross-type. Matching the replacement endpoint's type and degree bin to the endpoint it replaces removes that shortcut, so the score has to come from the pair. Returns ``(u, v, relation)`` triples. ``node_type``/``degrees`` may each be None, giving type-only, degree-only, or uniform (both None) corruption.
- **Function `build_labeled_split`** ([line 362](../src/graph/splits.py#L362)): Return u, v, rel, label arrays for one split (pos + sampled neg). Negatives inherit each positive's relation index so relation-aware decoders score them under the correct relation. Pass ``src_nodes``/``dst_nodes`` to constrain negatives to a bipartite pool (RNA-disease link prediction). Set ``matched`` to corrupt one endpoint per positive under ``match_type`` and/or ``match_degrees`` instead of drawing unconditioned pairs.

## `src/graph/stats.py`

[Source](../src/graph/stats.py)

Statistics and link summaries over the RNA-RNA knowledge graph.

- **Function `_type_pair_label`** ([line 10](../src/graph/stats.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `graph_statistics`** ([line 16](../src/graph/stats.py#L16)): Compute counts that answer 'are there links between RNAs, and which?'.
- **Function `example_links`** ([line 109](../src/graph/stats.py#L109)): Return up to k example RNA-RNA links for the human-readable report.

## `src/graph/verification_controls.py`

[Source](../src/graph/verification_controls.py)

Additional paid-action controls; no training or access to unrevealed truth.

- **Function `myopic_action`** ([line 11](../src/graph/verification_controls.py#L11)): Use expected immediate yield/cost, including identity cost after positive queries.
- **Function `myopic_replay`** ([line 37](../src/graph/verification_controls.py#L37)): Replay paid queries with the same oracle contract as the original policy.

## `src/models/__init__.py`

[Source](../src/models/__init__.py)

Sequence/text encoders and link-prediction models for the KG.


## `src/models/arm_sensitivity.py`

[Source](../src/models/arm_sensitivity.py)

Finite-region rank sensitivity for a frozen single-hidden-layer ReLU head.

- **Class `ArmCurve`** ([line 11](../src/models/arm_sensitivity.py#L11)): Scores b[t] + sum_h w[t,h] relu(a[t,h] + p*d[t,h]).
  - `ArmCurve.__post_init__` ([line 19](../src/models/arm_sensitivity.py#L19)): No interface docstring; inspect the linked implementation.
  - `ArmCurve.evaluate` ([line 30](../src/models/arm_sensitivity.py#L30)): Evaluate all target scores, retaining only one point's hidden activations.
  - `ArmCurve.regions` ([line 38](../src/models/arm_sensitivity.py#L38)): Return every activation boundary and each open region's affine scores.
- **Function `pessimistic_ranks`** ([line 55](../src/models/arm_sensitivity.py#L55)): Count all ties against the candidate, with a conservative numerical margin.
- **Function `certify_curve`** ([line 63](../src/models/arm_sensitivity.py#L63)): Enumerate activation regions and target-specific score-crossing events. Completeness is algebraic over real arithmetic. Float64 evaluation and a conservative tie margin are numerical checks, not interval-arithmetic proof.

## `src/models/arm_training.py`

[Source](../src/models/arm_training.py)

Query-shared mature-arm stress objectives for the existing pairing GNN.

- **Class `TorchArmCurve`** ([line 16](../src/models/arm_training.py#L16)): Differentiable scores base[t] + sum_h weight[t,h] ReLU(offset+p*slope).
  - `TorchArmCurve.evaluate` ([line 24](../src/models/arm_training.py#L24)): Evaluate one or more shared mixtures against all supplied targets.
  - `TorchArmCurve.boundary_points` ([line 29](../src/models/arm_training.py#L29)): Return detached finite-region boundaries and their flattened root owners.
  - `TorchArmCurve.live_point` ([line 40](../src/models/arm_training.py#L40)): Differentiate through an interior boundary after discrete event selection. Holding the selected root constant would omit its motion as head weights change. The argmax event is discrete; its root formula remains live.
- **Function `pairing_curve`** ([line 51](../src/models/arm_training.py#L51)): Extract the actual deterministic single-ReLU evidence branch without copying weights.
- **Function `hinge_ranking`** ([line 71](../src/models/arm_training.py#L71)): Mean all recorded-versus-unreported hinge comparisons at each mixture.
- **Function `worst_mixture`** ([line 79](../src/models/arm_training.py#L79)): Find a shared worst loss, or an independent per-comparison upper objective. A sum of hinges of affine scores is convex inside each ReLU region. Its maximum over that region therefore occurs at a region endpoint. NumPy selects events in float64; the selected expressions are rebuilt in PyTorch.

## `src/models/author_linkpred.py`

[Source](../src/models/author_linkpred.py)

Adapters around pinned author implementations, preserving their learned layers.

- **Function `load_module`** ([line 14](../src/models/author_linkpred.py#L14)): Load author modules under isolated names to avoid their `src` collisions.
- **Class `AuthorNCN`** ([line 28](../src/models/author_linkpred.py#L28)): Use the original NCN encoder and common-neighbor predictor.
  - `AuthorNCN.__init__` ([line 30](../src/models/author_linkpred.py#L30)): No interface docstring; inspect the linked implementation.
  - `AuthorNCN.encode` ([line 39](../src/models/author_linkpred.py#L39)): Encode the supplied, possibly target-masked, training graph.
  - `AuthorNCN.score` ([line 46](../src/models/author_linkpred.py#L46)): Score an undirected pair with the author's symmetric NCN predictor.
- **Class `AuthorSketch`** ([line 51](../src/models/author_linkpred.py#L51)): Use original BUDDY/ELPH layers and cached, fixed-graph author sketches.
  - `AuthorSketch.__init__` ([line 53](../src/models/author_linkpred.py#L53)): No interface docstring; inspect the linked implementation.
  - `AuthorSketch.encode` ([line 84](../src/models/author_linkpred.py#L84)): Cache nonlearned hashes; ELPH's original feature convolutions still train.
  - `AuthorSketch.directional` ([line 94](../src/models/author_linkpred.py#L94)): Look up exact author-computed sketches for the declared candidate set.
  - `AuthorSketch.score` ([line 106](../src/models/author_linkpred.py#L106)): Average the original directional scorer over both undirected orientations.

## `src/models/deadline_projects.py`

[Source](../src/models/deadline_projects.py)

Exact sequence utilities and small retrospective measurement-design algorithms.

- **Function `normalize_rna`** ([line 16](../src/models/deadline_projects.py#L16)): Normalize an unambiguous RNA sequence without silently dropping bases.
- **Function `canonical_motifs`** ([line 24](../src/models/deadline_projects.py#L24)): Deduplicate canonical 6mer/7mer-m8/7mer-A1/8mer motif strings.
- **Class `MotifIndex`** ([line 38](../src/models/deadline_projects.py#L38)): Complete four-letter Aho–Corasick scanner with explicit motif identities.
  - `MotifIndex.__init__` ([line 41](../src/models/deadline_projects.py#L41)): No interface docstring; inspect the linked implementation.
  - `MotifIndex.scan` ([line 80](../src/models/deadline_projects.py#L80)): Return every overlapping `(start, motif_id)` occurrence.
  - `MotifIndex.windows` ([line 89](../src/models/deadline_projects.py#L89)): Independently scan fixed-length dictionary windows, without automaton state.
- **Function `valid_edit`** ([line 100](../src/models/deadline_projects.py#L100)): Independently check protected bases, selected removal and no new dictionary sites.
- **Function `minimum_motif_edit`** ([line 111](../src/models/deadline_projects.py#L111)): Minimize substitutions exactly over a position-by-automaton shortest path.
- **Function `exhaustive_motif_edit`** ([line 152](../src/models/deadline_projects.py#L152)): Enumerate mutations in increasing Hamming cost as an independent exact control.
- **Function `greedy_motif_edit`** ([line 170](../src/models/deadline_projects.py#L170)): Break motifs greedily with immediate full constraints and optional adjacent pairs.
- **Function `motif_seed_score`** ([line 208](../src/models/deadline_projects.py#L208)): Score strongest canonical class at each 6mer anchor, with no learned labels.
- **Function `mixture_certificates`** ([line 228](../src/models/deadline_projects.py#L228)): Find pessimistic maximum ranks at all affine crossing cells and their boundaries.
- **Function `group_weights`** ([line 258](../src/models/deadline_projects.py#L258)): Give each independent group equal total fitting weight.
- **Function `group_metrics`** ([line 265](../src/models/deadline_projects.py#L265)): Report equal-group mean and maximum, retaining all group means.
- **Function `segment_costs`** ([line 271](../src/models/deadline_projects.py#L271)): Fit a group-balanced raw histogram template and additive per-parent KL costs.
- **Function `optimal_partition`** ([line 291](../src/models/deadline_projects.py#L291)): Solve mean-cost segmentation by DP or maximum-parent segmentation by a path MILP.
- **Function `enumerate_partition`** ([line 333](../src/models/deadline_projects.py#L333)): Check a small partition optimum by independent complete cut enumeration.
- **Function `merge_histograms`** ([line 350](../src/models/deadline_projects.py#L350)): Reveal only contiguous merged histogram masses.
- **Function `reconstruct_merged`** ([line 357](../src/models/deadline_projects.py#L357)): Reconstruct with only the observed merged masses and training-fitted template.
- **Function `histogram_kl`** ([line 367](../src/models/deadline_projects.py#L367)): Compute zero-safe per-record KL against a strictly supported reconstruction.
- **Function `mutate_sequence`** ([line 372](../src/models/deadline_projects.py#L372)): Apply substitution batches after checking positions and alphabet.
- **Function `affected_windows`** ([line 382](../src/models/deadline_projects.py#L382)): Union all motif windows that intersect any substituted coordinate.
- **Function `local_mutation_delta`** ([line 391](../src/models/deadline_projects.py#L391)): Elementary strong baseline: scan old and new affected dictionary windows.
- **Class `MutationIndex`** ([line 405](../src/models/deadline_projects.py#L405)): Index original motif occurrences by covered coordinates for variant batches.
  - `MutationIndex.__init__` ([line 408](../src/models/deadline_projects.py#L408)): No interface docstring; inspect the linked implementation.
  - `MutationIndex.delta` ([line 416](../src/models/deadline_projects.py#L416)): Remove indexed affected originals and scan only changed new windows.

## `src/models/followup_pilots.py`

[Source](../src/models/followup_pilots.py)

Observable-assay parsing and compact distribution/dynamics pilot models.

- **Function `clean_sequence`** ([line 19](../src/models/followup_pilots.py#L19)): Normalize assay alphabets without accepting ambiguous or empty sequences.
- **Function `sequence_features`** ([line 27](../src/models/followup_pilots.py#L27)): Encode composition, local position and length using no measured outcomes.
- **Function `parse_bin_counts`** ([line 47](../src/models/followup_pilots.py#L47)): Aggregate mapped variant/bin counts over explicitly chosen technical primers.
- **Function `correct_bin_distributions`** ([line 70](../src/models/followup_pilots.py#L70)): Undo bin-specific sampling using measured cell fractions and total bin reads.
- **Function `group_partition`** ([line 88](../src/models/followup_pilots.py#L88)): Create deterministic disjoint, nonempty group cohorts without outcome access.
- **Function `macro_error`** ([line 100](../src/models/followup_pilots.py#L100)): Give each independent source group equal weight in an error aggregate.
- **Function `distribution_scores`** ([line 105](../src/models/followup_pilots.py#L105)): Measure ordered-bin distribution and low-output-tail errors by parent context.
- **Class `DistributionPredictor`** ([line 112](../src/models/followup_pilots.py#L112)): Compare direct count models with a restricted reference-to-edit bin operator.
  - `DistributionPredictor.__init__` ([line 115](../src/models/followup_pilots.py#L115)): No interface docstring; inspect the linked implementation.
  - `DistributionPredictor.forward` ([line 125](../src/models/followup_pilots.py#L125)): Return population-bin probabilities, without measured reference histograms.
- **Class `DecayPredictor`** ([line 146](../src/models/followup_pilots.py#L146)): Fit small sequence-conditioned observable clearance curves.
  - `DecayPredictor.__init__` ([line 149](../src/models/followup_pilots.py#L149)): No interface docstring; inspect the linked implementation.
  - `DecayPredictor.forward` ([line 154](../src/models/followup_pilots.py#L154)): Predict log abundance using constrained survival or an unconstrained curve.
- **Class `RegisterPredictor`** ([line 180](../src/models/followup_pilots.py#L180)): Compare unrestricted sequence regression with a limited module interaction.
  - `RegisterPredictor.__init__` ([line 183](../src/models/followup_pilots.py#L183)): No interface docstring; inspect the linked implementation.
  - `RegisterPredictor.forward` ([line 193](../src/models/followup_pilots.py#L193)): Predict reporter response from sequence modules only.

## `src/models/graphgpt_author.py`

[Source](../src/models/graphgpt_author.py)

Load pinned GraphGPT modules and native Eulerian tokenization in isolation.

- **Function `package`** ([line 22](../src/models/graphgpt_author.py#L22)): Assign a private package namespace without invoking unrelated dataset loaders.
- **Function `load_graphgpt_sources`** ([line 31](../src/models/graphgpt_author.py#L31)): Import native model/tokenizer definitions with their pinned Transformers API.
- **Class `NativeGraphTokenizer`** ([line 66](../src/models/graphgpt_author.py#L66)): Sample training structure and use the author's complete stacked GST tokenizer.
  - `NativeGraphTokenizer.__init__` ([line 68](../src/models/graphgpt_author.py#L68)): No interface docstring; inspect the linked implementation.
  - `NativeGraphTokenizer.set_native_rng` ([line 94](../src/models/graphgpt_author.py#L94)): Keep native Python sampling reproducible without perturbing model dropout RNG.
  - `NativeGraphTokenizer.query_graph` ([line 102](../src/models/graphgpt_author.py#L102)): Delete the query before neighbor sampling, including isolated cold endpoints.
  - `NativeGraphTokenizer.tokenize` ([line 125](../src/models/graphgpt_author.py#L125)): Return native stacked tokens and compact raw-feature gather indexes.
- **Class `AuthorGraphGPT`** ([line 148](../src/models/graphgpt_author.py#L148)): Native stacked GraphGPT with training-only SMTP and a native binary head.
  - `AuthorGraphGPT.__init__` ([line 150](../src/models/graphgpt_author.py#L150)): No interface docstring; inspect the linked implementation.
  - `AuthorGraphGPT._tokenize` ([line 171](../src/models/graphgpt_author.py#L171)): No interface docstring; inspect the linked implementation.
  - `AuthorGraphGPT.batch` ([line 174](../src/models/graphgpt_author.py#L174)): Right-pad native token sequences; gather real sequence vectors by index.
  - `AuthorGraphGPT.encode` ([line 199](../src/models/graphgpt_author.py#L199)): No interface docstring; inspect the linked implementation.
  - `AuthorGraphGPT.score` ([line 202](../src/models/graphgpt_author.py#L202)): No interface docstring; inspect the linked implementation.
  - `AuthorGraphGPT.pretrain` ([line 212](../src/models/graphgpt_author.py#L212)): Optimize native SMTP only on immutable training edges, before fine tuning.

## `src/models/hetero_gnn.py`

[Source](../src/models/hetero_gnn.py)

Heterogeneous graph neural networks for knowledge-graph link prediction. Pure-PyTorch message passing (no PyTorch Geometric dependency) so the models run anywhere a plain ``torch`` wheel installs -- important for HPC portability. Three encoders are provided, selected by name: * ``rgcn`` -- relation-specific weight matrices (R-GCN). * ``sage`` -- mean-aggregation GraphSAGE (relation-agnostic structure). * ``hgt`` -- type- and relation-aware multi-head attention (HGT-style). Each encoder maps per-node-type input features (e.g. RNA-FM 640-d for RNA, PubMedBERT 768-d for disease) through type-specific input projections into a shared hidden space, then runs ``num_layers`` of message passing over a homogeneous view (global node index + edge_type ids). A :class:`KGDecoder` scores (head, relation, tail) triples.

- **Function `scatter_add`** ([line 35](../src/models/hetero_gnn.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `scatter_mean`** ([line 41](../src/models/hetero_gnn.py#L41)): No interface docstring; inspect the linked implementation.
- **Function `scatter_softmax`** ([line 51](../src/models/hetero_gnn.py#L51)): Softmax over incoming edges per destination node. ``scores`` is (E, C).
- **Class `NoSequenceEmbedding`** ([line 67](../src/models/hetero_gnn.py#L67)): Learned per-RNA-subtype fallback vector for nodes with no sequence. Backprop-updated (unlike a precomputed hash vector), and shared across all no-sequence nodes of the same fine-grained RNA subtype (miRNA/lncRNA/...).
  - `NoSequenceEmbedding.__init__` ([line 74](../src/models/hetero_gnn.py#L74)): No interface docstring; inspect the linked implementation.
  - `NoSequenceEmbedding.forward` ([line 79](../src/models/hetero_gnn.py#L79)): No interface docstring; inspect the linked implementation.
- **Class `SequenceFeatureBlock`** ([line 83](../src/models/hetero_gnn.py#L83)): Assemble RNA input features from real sequence content plus a learned fallback for nodes with no sequence, with an explicit indicator column. Given raw per-node sequence features ``(N, seq_dim)`` (zeros where ``has_sequence == 0``), a ``has_sequence`` mask ``(N,)``, and an integer ``subtype_id`` ``(N,)``, returns ``(N, seq_dim + 1)``: rows with a real sequence pass their feature unchanged; rows without one get the learned per-subtype fallback. The indicator is appended as an explicit last column rather than left implicit in the vector norm.
  - `SequenceFeatureBlock.__init__` ([line 95](../src/models/hetero_gnn.py#L95)): No interface docstring; inspect the linked implementation.
  - `SequenceFeatureBlock.forward` ([line 100](../src/models/hetero_gnn.py#L100)): No interface docstring; inspect the linked implementation.
- **Class `TypedInputProjection`** ([line 112](../src/models/hetero_gnn.py#L112)): Project per-node-type features into a shared hidden space.
  - `TypedInputProjection.__init__` ([line 115](../src/models/hetero_gnn.py#L115)): No interface docstring; inspect the linked implementation.
  - `TypedInputProjection.forward` ([line 122](../src/models/hetero_gnn.py#L122)): No interface docstring; inspect the linked implementation.
- **Class `RGCNLayer`** ([line 142](../src/models/hetero_gnn.py#L142)): No interface docstring; inspect the linked implementation.
  - `RGCNLayer.__init__` ([line 143](../src/models/hetero_gnn.py#L143)): No interface docstring; inspect the linked implementation.
  - `RGCNLayer.forward` ([line 151](../src/models/hetero_gnn.py#L151)): No interface docstring; inspect the linked implementation.
- **Class `SAGELayer`** ([line 167](../src/models/hetero_gnn.py#L167)): No interface docstring; inspect the linked implementation.
  - `SAGELayer.__init__` ([line 168](../src/models/hetero_gnn.py#L168)): No interface docstring; inspect the linked implementation.
  - `SAGELayer.forward` ([line 174](../src/models/hetero_gnn.py#L174)): No interface docstring; inspect the linked implementation.
- **Class `HGTLayer`** ([line 180](../src/models/hetero_gnn.py#L180)): Type- and relation-aware multi-head attention (HGT-style).
  - `HGTLayer.__init__` ([line 183](../src/models/hetero_gnn.py#L183)): No interface docstring; inspect the linked implementation.
  - `HGTLayer._by_type` ([line 204](../src/models/hetero_gnn.py#L204)): No interface docstring; inspect the linked implementation.
  - `HGTLayer.forward` ([line 212](../src/models/hetero_gnn.py#L212)): No interface docstring; inspect the linked implementation.
- **Class `HeteroGNNEncoder`** ([line 238](../src/models/hetero_gnn.py#L238)): No interface docstring; inspect the linked implementation.
  - `HeteroGNNEncoder.__init__` ([line 239](../src/models/hetero_gnn.py#L239)): No interface docstring; inspect the linked implementation.
  - `HeteroGNNEncoder.forward` ([line 277](../src/models/hetero_gnn.py#L277)): No interface docstring; inspect the linked implementation.
- **Class `KGDecoder`** ([line 304](../src/models/hetero_gnn.py#L304)): Score (head, relation, tail) triples from node embeddings.
  - `KGDecoder.__init__` ([line 307](../src/models/hetero_gnn.py#L307)): No interface docstring; inspect the linked implementation.
  - `KGDecoder.forward` ([line 333](../src/models/hetero_gnn.py#L333)): No interface docstring; inspect the linked implementation.
- **Class `HeteroLinkPredictor`** ([line 347](../src/models/hetero_gnn.py#L347)): Full heterogeneous GNN link predictor: encoder + relation-aware decoder.
  - `HeteroLinkPredictor.__init__` ([line 350](../src/models/hetero_gnn.py#L350)): No interface docstring; inspect the linked implementation.
  - `HeteroLinkPredictor.encode` ([line 373](../src/models/hetero_gnn.py#L373)): No interface docstring; inspect the linked implementation.
  - `HeteroLinkPredictor.score` ([line 389](../src/models/hetero_gnn.py#L389)): No interface docstring; inspect the linked implementation.

## `src/models/ijcai_pilots.py`

[Source](../src/models/ijcai_pilots.py)

Restricted, auditable algorithmic probes for the five November 9 proposals.

- **Function `parse_bpseq`** ([line 15](../src/models/ijcai_pilots.py#L15)): Read reciprocal one-based BPSEQ partners without silently repairing labels.
- **Function `structure_records`** ([line 35](../src/models/ijcai_pilots.py#L35)): Stream archive members in stable order without extracting their paths.
- **Function `feasible_pairs`** ([line 53](../src/models/ijcai_pilots.py#L53)): Check the exact grammar used by the probe, including absence of pseudoknots.
- **Function `fold_weights`** ([line 61](../src/models/ijcai_pilots.py#L61)): A declared simple Nussinov score, not a physical ensemble probability.
- **Function `fold_max_marginals`** ([line 72](../src/models/ijcai_pilots.py#L72)): Exact inside/outside max-sum inference for a leftmost-base folding grammar.
- **Function `enumerate_folds`** ([line 99](../src/models/ijcai_pilots.py#L99)): Enumerate tiny grammar instances as an independent correctness oracle.
- **Function `conformal_quantile`** ([line 118](../src/models/ijcai_pilots.py#L118)): Finite-sample split-conformal rank, including a genuinely infinite cutoff.
- **Function `ridge_solution`** ([line 126](../src/models/ijcai_pilots.py#L126)): Regularized least squares with an exact sufficient-statistics replay target.
- **Function `repair_ridge`** ([line 133](../src/models/ijcai_pilots.py#L133)): Standard remove/add sufficient-statistics baseline; no new-method claim.
- **Function `graph_design`** ([line 139](../src/models/ijcai_pilots.py#L139)): Rebuild pooled identity features, one-hop structure and deduplicated labels.
- **Function `rna_windows`** ([line 162](../src/models/ijcai_pilots.py#L162)): Encode every full-length window; invalid bases make the record ineligible.
- **Function `score_windows`** ([line 171](../src/models/ijcai_pilots.py#L171)): Additive alignment plus a bounded neural residual for all supplied pairs.
- **Function `exhaustive_windows`** ([line 180](../src/models/ijcai_pilots.py#L180)): Vectorized exhaustive baseline using precisely the proposed scorer.
- **Function `filtered_windows`** ([line 186](../src/models/ijcai_pilots.py#L186)): Ordinary exact cheap-score filtering under a uniformly bounded residual.
- **Function `window_bound`** ([line 195](../src/models/ijcai_pilots.py#L195)): Sound coordinate relaxation; the neural residual lies in [-scale, scale].
- **Function `bounded_windows`** ([line 201](../src/models/ijcai_pilots.py#L201)): Branch-and-bound over exact window pairs, with an exhaustive fallback.
- **Function `fast_bounded_windows`** ([line 233](../src/models/ijcai_pilots.py#L233)): The same relaxation with cached occupancy masks and vectorized terminal blocks.
- **Function `parse_modifications`** ([line 278](../src/models/ijcai_pilots.py#L278)): Keep positional chemistry labels and terminal conjugates as separate tokens.
- **Function `chemical_tokens`** ([line 296](../src/models/ijcai_pilots.py#L296)): Shared edit features; descriptors are defined independently of labels.
- **Function `zero_failure_panels`** ([line 317](../src/models/ijcai_pilots.py#L317)): Independent panels needed for a one-sided zero-failure binomial bound.

## `src/models/leaderboard_remaining.py`

[Source](../src/models/leaderboard_remaining.py)

Native sampled-training adapters for the fixed RNA/PPI protocols.

- **Function `native_persistence`** ([line 15](../src/models/leaderboard_remaining.py#L15)): Preserve native persistence/image formulas and define the empty-diagram limit.
- **Function `native_classes`** ([line 48](../src/models/leaderboard_remaining.py#L48)): Load released classes without executing dataset downloads or CLI imports.
- **Class `AuthorSampled`** ([line 59](../src/models/leaderboard_remaining.py#L59)): Use native encoders with actual neighborhood, partition, or walk sampling.
  - `AuthorSampled.__init__` ([line 61](../src/models/leaderboard_remaining.py#L61)): No interface docstring; inspect the linked implementation.
  - `AuthorSampled.encode` ([line 92](../src/models/leaderboard_remaining.py#L92)): Inference uses all available training edges, as in the released baselines.
  - `AuthorSampled.score` ([line 103](../src/models/leaderboard_remaining.py#L103)): Retain the released symmetric Hadamard prediction head.
  - `AuthorSampled.training_loss` ([line 107](../src/models/leaderboard_remaining.py#L107)): Sample structure while retaining the common, fixed supervised pairs.
- **Class `AuthorSampledAGDN`** ([line 140](../src/models/leaderboard_remaining.py#L140)): Run the released AGDN with native DGL GraphSAINT walk sampling.
  - `AuthorSampledAGDN.__init__` ([line 142](../src/models/leaderboard_remaining.py#L142)): No interface docstring; inspect the linked implementation.
  - `AuthorSampledAGDN.encode` ([line 167](../src/models/leaderboard_remaining.py#L167)): No interface docstring; inspect the linked implementation.
  - `AuthorSampledAGDN.score` ([line 172](../src/models/leaderboard_remaining.py#L172)): No interface docstring; inspect the linked implementation.
  - `AuthorSampledAGDN.training_loss` ([line 175](../src/models/leaderboard_remaining.py#L175)): No interface docstring; inspect the linked implementation.
- **Class `AuthorAnchorSAGE`** ([line 188](../src/models/leaderboard_remaining.py#L188)): Preserve the released SAGE ensemble and learned anchor-distance decoder.
  - `AuthorAnchorSAGE.__init__` ([line 190](../src/models/leaderboard_remaining.py#L190)): No interface docstring; inspect the linked implementation.
  - `AuthorAnchorSAGE.encode` ([line 217](../src/models/leaderboard_remaining.py#L217)): No interface docstring; inspect the linked implementation.
  - `AuthorAnchorSAGE.score` ([line 222](../src/models/leaderboard_remaining.py#L222)): No interface docstring; inspect the linked implementation.
- **Class `TreatmentLookup`** ([line 228](../src/models/leaderboard_remaining.py#L228)): Represent native k-core co-membership without a quadratic dense allocation.
  - `TreatmentLookup.__init__` ([line 230](../src/models/leaderboard_remaining.py#L230)): No interface docstring; inspect the linked implementation.
  - `TreatmentLookup.__getitem__` ([line 233](../src/models/leaderboard_remaining.py#L233)): No interface docstring; inspect the linked implementation.
- **Class `AuthorCFLP`** ([line 238](../src/models/leaderboard_remaining.py#L238)): Native JKNet, treatment-conditioned decoder and counterfactual objective.
  - `AuthorCFLP.__init__` ([line 240](../src/models/leaderboard_remaining.py#L240)): No interface docstring; inspect the linked implementation.
  - `AuthorCFLP.encode` ([line 292](../src/models/leaderboard_remaining.py#L292)): No interface docstring; inspect the linked implementation.
  - `AuthorCFLP.treatment` ([line 295](../src/models/leaderboard_remaining.py#L295)): No interface docstring; inspect the linked implementation.
  - `AuthorCFLP.score` ([line 298](../src/models/leaderboard_remaining.py#L298)): No interface docstring; inspect the linked implementation.
  - `AuthorCFLP.training_loss` ([line 301](../src/models/leaderboard_remaining.py#L301)): No interface docstring; inspect the linked implementation.

## `src/models/leaderboard_variants.py`

[Source](../src/models/leaderboard_variants.py)

Pinned author architectures exposed to the fixed RNA/PPI evaluation protocol.

- **Function `resolve_adapter`** ([line 23](../src/models/leaderboard_variants.py#L23)): Resolve declared configuration inheritance without changing its parent.
- **Class `AuthorKGE`** ([line 34](../src/models/leaderboard_variants.py#L34)): Use the unmodified author scorer, averaging undirected query orientations.
  - `AuthorKGE.__init__` ([line 36](../src/models/leaderboard_variants.py#L36)): No interface docstring; inspect the linked implementation.
  - `AuthorKGE.encode` ([line 49](../src/models/leaderboard_variants.py#L49)): Return trainable author embeddings without using evaluation structure.
  - `AuthorKGE.score` ([line 54](../src/models/leaderboard_variants.py#L54)): Retain native scores and symmetrize the explicitly undirected task.
- **Class `AutoBLMScorerBase`** ([line 62](../src/models/leaderboard_variants.py#L62)): Provide the released scorer's two configuration accesses without a dataset loader.
  - `AutoBLMScorerBase.__init__` ([line 64](../src/models/leaderboard_variants.py#L64)): No interface docstring; inspect the linked implementation.
  - `AutoBLMScorerBase.get_option` ([line 68](../src/models/leaderboard_variants.py#L68)): Expose the pinned searched structure and block count.
- **Class `AuthorAutoBLM`** ([line 73](../src/models/leaderboard_variants.py#L73)): Native published searched bilinear structure with project pair supervision.
  - `AuthorAutoBLM.__init__` ([line 75](../src/models/leaderboard_variants.py#L75)): No interface docstring; inspect the linked implementation.
  - `AuthorAutoBLM.encode` ([line 88](../src/models/leaderboard_variants.py#L88)): Use native lookup embeddings; topology enters the saved training pairs.
  - `AuthorAutoBLM.score` ([line 93](../src/models/leaderboard_variants.py#L93)): Keep the exact released block scorer and symmetrize project queries.
- **Class `AuthorStarGraph`** ([line 102](../src/models/leaderboard_variants.py#L102)): Native two-hop anchor/path tokenizer, attention stack and TripleRE scorer.
  - `AuthorStarGraph.__init__` ([line 104](../src/models/leaderboard_variants.py#L104)): No interface docstring; inspect the linked implementation.
  - `AuthorStarGraph.encode` ([line 130](../src/models/leaderboard_variants.py#L130)): Native endpoint encoding happens inside scoring to limit training memory.
  - `AuthorStarGraph.score` ([line 135](../src/models/leaderboard_variants.py#L135)): Average native forward and reverse TripleRE scores for undirected edges.
- **Class `AuthorAStar`** ([line 142](../src/models/leaderboard_variants.py#L142)): Use the native learned A* frontier and relational message passing.
  - `AuthorAStar.__init__` ([line 144](../src/models/leaderboard_variants.py#L144)): No interface docstring; inspect the linked implementation.
  - `AuthorAStar.encode` ([line 167](../src/models/leaderboard_variants.py#L167)): Create the native relation graph; the author adds inverse edges itself.
  - `AuthorAStar.score` ([line 179](../src/models/leaderboard_variants.py#L179)): Use native query-edge removal during training and canonical orientation.
- **Function `author_module`** ([line 199](../src/models/leaderboard_variants.py#L199)): Load author modules while renaming their conflicting sibling imports.
- **Function `author_definitions`** ([line 276](../src/models/leaderboard_variants.py#L276)): Load exact definitions without unguarded dataset downloads/training cells.
- **Class `AuthorMPLP`** ([line 304](../src/models/leaderboard_variants.py#L304)): Use native signature propagation with fixed evaluation randomness.
  - `AuthorMPLP.__init__` ([line 306](../src/models/leaderboard_variants.py#L306)): No interface docstring; inspect the linked implementation.
  - `AuthorMPLP.encode` ([line 315](../src/models/leaderboard_variants.py#L315)): Rebuild structure for masked training; freeze author sketches at evaluation.
  - `AuthorMPLP.score` ([line 329](../src/models/leaderboard_variants.py#L329)): Evaluation uses one immutable cache across every candidate batch.
- **Class `AuthorPairMLP`** ([line 335](../src/models/leaderboard_variants.py#L335)): Native MLP+CN&RA&AA features and two-class author MLP.
  - `AuthorPairMLP.__init__` ([line 337](../src/models/leaderboard_variants.py#L337)): No interface docstring; inspect the linked implementation.
  - `AuthorPairMLP.encode` ([line 353](../src/models/leaderboard_variants.py#L353)): Native pair features use the fixed training graph and reference attributes.
  - `AuthorPairMLP.score` ([line 358](../src/models/leaderboard_variants.py#L358)): Average native two-class log-odds over both orientations.
- **Class `AuthorPyG`** ([line 372](../src/models/leaderboard_variants.py#L372)): Keep author encoders/predictors, converting their sigmoid to BCE logits.
  - `AuthorPyG.__init__` ([line 374](../src/models/leaderboard_variants.py#L374)): No interface docstring; inspect the linked implementation.
  - `AuthorPyG.encode` ([line 388](../src/models/leaderboard_variants.py#L388)): Use only the declared stage's nodes for global-attention variants.
  - `AuthorPyG.score` ([line 425](../src/models/leaderboard_variants.py#L425)): Symmetrize concatenation decoders while preserving native pair scoring.
- **Class `AuthorDGL`** ([line 432](../src/models/leaderboard_variants.py#L432)): Use the original NGNN or refined-GAE DGL layers and pair decoder.
  - `AuthorDGL.__init__` ([line 434](../src/models/leaderboard_variants.py#L434)): No interface docstring; inspect the linked implementation.
  - `AuthorDGL.encode` ([line 459](../src/models/leaderboard_variants.py#L459)): Retain isolated evaluation nodes with self loops, never held-out pairs.
  - `AuthorDGL.score` ([line 468](../src/models/leaderboard_variants.py#L468)): Refined-GAE returns logits; the original NGNN returns probabilities.
- **Class `AuthorEPS`** ([line 475](../src/models/leaderboard_variants.py#L475)): Native GraphSAGE ranking on an explicitly predicted augmented graph.
  - `AuthorEPS.__init__` ([line 477](../src/models/leaderboard_variants.py#L477)): No interface docstring; inspect the linked implementation.
  - `AuthorEPS.encode` ([line 492](../src/models/leaderboard_variants.py#L492)): Add only saved filter guesses as structure, retaining original training labels.
- **Class `AuthorDeeperGCN`** ([line 504](../src/models/leaderboard_variants.py#L504)): Native residual GENConv stack with a declared feature-width projection.
  - `AuthorDeeperGCN.__init__` ([line 506](../src/models/leaderboard_variants.py#L506)): No interface docstring; inspect the linked implementation.
  - `AuthorDeeperGCN.encode` ([line 517](../src/models/leaderboard_variants.py#L517)): Retain native residual, message-normalization and checkpoint behavior.
  - `AuthorDeeperGCN.score` ([line 522](../src/models/leaderboard_variants.py#L522)): Convert the native Hadamard decoder probability to a BCE logit.
- **Function `structural_node_features`** ([line 528](../src/models/leaderboard_variants.py#L528)): Compute DEA statistics with sparse walks and exact disconnected closeness.
- **Function `split_native_dea`** ([line 565](../src/models/leaderboard_variants.py#L565)): Factor native forward at its endpoint gather, preserving all layer code.
- **Class `AuthorDEA`** ([line 584](../src/models/leaderboard_variants.py#L584)): Native DEA TAGConv/JK stack and its structural node encodings.
  - `AuthorDEA.__init__` ([line 586](../src/models/leaderboard_variants.py#L586)): No interface docstring; inspect the linked implementation.
  - `AuthorDEA.encode` ([line 600](../src/models/leaderboard_variants.py#L600)): Encode the training graph with the author's original forward prefix.
  - `AuthorDEA.score` ([line 605](../src/models/leaderboard_variants.py#L605)): Apply the author's symmetric Hadamard MLP and batch normalization.
- **Class `AuthorAugmentedLRGA`** ([line 610](../src/models/leaderboard_variants.py#L610)): Preserve the released Node2Vec parameterization and five augmentation columns.
  - `AuthorAugmentedLRGA.__init__` ([line 612](../src/models/leaderboard_variants.py#L612)): No interface docstring; inspect the linked implementation.
  - `AuthorAugmentedLRGA.encode` ([line 625](../src/models/leaderboard_variants.py#L625)): Native release trains these embeddings with link loss, without walk loss.
- **Function `nodepiece_tokens`** ([line 632](../src/models/leaderboard_variants.py#L632)): Mine native BFS tokens from training structure, including isolated nodes.
- **Class `AuthorNodePiece`** ([line 670](../src/models/leaderboard_variants.py#L670)): Native NodePiece encoder and scoring family with training-only BFS tokens.
  - `AuthorNodePiece.__init__` ([line 672](../src/models/leaderboard_variants.py#L672)): No interface docstring; inspect the linked implementation.
  - `AuthorNodePiece.encode` ([line 699](../src/models/leaderboard_variants.py#L699)): Encode queried entities with the native anchor/relation pooling path.
  - `AuthorNodePiece.score` ([line 704](../src/models/leaderboard_variants.py#L704)): Average the two native directed scores for the undirected task.
- **Function `digpiece_files`** ([line 712](../src/models/leaderboard_variants.py#L712)): Execute the released DigPiece selection cells on project training triples.
- **Class `AuthorNodePiecePlus`** ([line 752](../src/models/leaderboard_variants.py#L752)): Native InterHT+ DigPiece attention with rebuilt project graph artifacts.
  - `AuthorNodePiecePlus.__init__` ([line 754](../src/models/leaderboard_variants.py#L754)): No interface docstring; inspect the linked implementation.
- **Class `AuthorMAD`** ([line 775](../src/models/leaderboard_variants.py#L775)): Native MAD fields and memory with cold-safe support sampling.
  - `AuthorMAD.__init__` ([line 777](../src/models/leaderboard_variants.py#L777)): No interface docstring; inspect the linked implementation.
  - `AuthorMAD.encode` ([line 805](../src/models/leaderboard_variants.py#L805)): Cache exact native nearest supports once per evaluation checkpoint.
  - `AuthorMAD.score` ([line 825](../src/models/leaderboard_variants.py#L825)): Canonical undirected queries and native deterministic nearest evaluation.
- **Function `split_native_predictor`** ([line 830](../src/models/leaderboard_variants.py#L830)): Factor the exact native graph pass from its query decoder for batching.
- **Class `AuthorHeuristicEncoding`** ([line 853](../src/models/leaderboard_variants.py#L853)): Native GNNHE predictor and quantized training-graph heuristics.
  - `AuthorHeuristicEncoding.__init__` ([line 855](../src/models/leaderboard_variants.py#L855)): No interface docstring; inspect the linked implementation.
  - `AuthorHeuristicEncoding.encode` ([line 908](../src/models/leaderboard_variants.py#L908)): Run native graph layers once, rather than once per candidate batch.
  - `AuthorHeuristicEncoding.score` ([line 917](../src/models/leaderboard_variants.py#L917)): Use the unchanged native heuristic embeddings and native pair decoder.
- **Class `AuthorDistanceSAGE`** ([line 929](../src/models/leaderboard_variants.py#L929)): Native path-aware edge-message encoders with training-only anchor distances.
  - `AuthorDistanceSAGE.__init__` ([line 931](../src/models/leaderboard_variants.py#L931)): No interface docstring; inspect the linked implementation.
  - `AuthorDistanceSAGE.encode` ([line 961](../src/models/leaderboard_variants.py#L961)): Use native edge-aware messages; every fitted statistic comes from train.
  - `AuthorDistanceSAGE.score` ([line 968](../src/models/leaderboard_variants.py#L968)): Keep native Hadamard pair prediction and declared probability semantics.
- **Class `AuthorNativeKBC`** ([line 974](../src/models/leaderboard_variants.py#L974)): Use author KBC classes, including genuine relation-prediction objectives.
  - `AuthorNativeKBC.__init__` ([line 976](../src/models/leaderboard_variants.py#L976)): No interface docstring; inspect the linked implementation.
  - `AuthorNativeKBC.encode` ([line 991](../src/models/leaderboard_variants.py#L991)): Scoring indexes native entity tables directly; input features are unused.
  - `AuthorNativeKBC.triples` ([line 996](../src/models/leaderboard_variants.py#L996)): Expose the task's declared coarse relation to the native implementation.
  - `AuthorNativeKBC.score` ([line 1000](../src/models/leaderboard_variants.py#L1000)): Preserve native potentials and optionally log nonnegative densities.
  - `AuthorNativeKBC.auxiliary_loss` ([line 1008](../src/models/leaderboard_variants.py#L1008)): Use positive training triples only; never derive objectives from test labels.
- **Function `load_subgraph_cache`** ([line 1032](../src/models/leaderboard_variants.py#L1032)): Share immutable structure across sequential SEAL variants in a worker.
- **Function `native_walk_tokens`** ([line 1037](../src/models/leaderboard_variants.py#L1037)): Cache single-threaded seeded native walk encodings for the training graph.
- **Class `AuthorSUREL`** ([line 1088](../src/models/leaderboard_variants.py#L1088)): Native random walks, relative landing encodings, joins and SUREL models.
  - `AuthorSUREL.__init__` ([line 1090](../src/models/leaderboard_variants.py#L1090)): No interface docstring; inspect the linked implementation.
  - `AuthorSUREL.encode` ([line 1103](../src/models/leaderboard_variants.py#L1103)): Walks use the immutable training graph; inference never samples test edges.
  - `AuthorSUREL.score` ([line 1108](../src/models/leaderboard_variants.py#L1108)): Canonical orientation makes the explicitly undirected query reproducible.
- **Class `AuthorS3GRL`** ([line 1125](../src/models/leaderboard_variants.py#L1125)): Native PoSPlus MLP with exact query-deleted diffusion on cached graphs.
  - `AuthorS3GRL.__init__` ([line 1127](../src/models/leaderboard_variants.py#L1127)): No interface docstring; inspect the linked implementation.
  - `AuthorS3GRL.encode` ([line 1135](../src/models/leaderboard_variants.py#L1135)): Sequence features are gathered by the exact enclosing node lists.
  - `AuthorS3GRL.diffusion_batch` ([line 1140](../src/models/leaderboard_variants.py#L1140)): Block diagonal propagation equals native per-graph powers times features.
  - `AuthorS3GRL.score` ([line 1175](../src/models/leaderboard_variants.py#L1175)): Retain the native operator MLP, endpoint product and neighbor pooling.
- **Class `AuthorSEAL`** ([line 1181](../src/models/leaderboard_variants.py#L1181)): Native SEAL DGCNN with exact cached query-deleted enclosing subgraphs.
  - `AuthorSEAL.__init__` ([line 1183](../src/models/leaderboard_variants.py#L1183)): No interface docstring; inspect the linked implementation.
  - `AuthorSEAL.encode` ([line 1241](../src/models/leaderboard_variants.py#L1241)): Features are gathered only for each cached enclosing graph at scoring.
  - `AuthorSEAL.score` ([line 1246](../src/models/leaderboard_variants.py#L1246)): Assemble native PyG batches; cached graphs are canonical and undirected.
- **Function `make_adapter`** ([line 1302](../src/models/leaderboard_variants.py#L1302)): Create only explicitly implemented author adapters; reject unknown kinds.

## `src/models/link_predictor.py`

[Source](../src/models/link_predictor.py)

MLP node encoder + relation-aware DistMult link predictor.

- **Class `NodeEncoder`** ([line 11](../src/models/link_predictor.py#L11)): No interface docstring; inspect the linked implementation.
  - `NodeEncoder.__init__` ([line 12](../src/models/link_predictor.py#L12)): No interface docstring; inspect the linked implementation.
  - `NodeEncoder.forward` ([line 21](../src/models/link_predictor.py#L21)): No interface docstring; inspect the linked implementation.
- **Class `DistMultDecoder`** ([line 25](../src/models/link_predictor.py#L25)): score(u,r,v) = sum(z_u * diag_r * z_v); relation ignored when feature_only.
  - `DistMultDecoder.__init__` ([line 28](../src/models/link_predictor.py#L28)): No interface docstring; inspect the linked implementation.
  - `DistMultDecoder.forward` ([line 41](../src/models/link_predictor.py#L41)): No interface docstring; inspect the linked implementation.
- **Class `LinkPredictor`** ([line 55](../src/models/link_predictor.py#L55)): No interface docstring; inspect the linked implementation.
  - `LinkPredictor.__init__` ([line 56](../src/models/link_predictor.py#L56)): No interface docstring; inspect the linked implementation.
  - `LinkPredictor.score_batch` ([line 70](../src/models/link_predictor.py#L70)): No interface docstring; inspect the linked implementation.

## `src/models/meeting_linkpred.py`

[Source](../src/models/meeting_linkpred.py)

Explicit small-budget link-prediction implementations for the meeting suite.

- **Class `GCNLayer`** ([line 16](../src/models/meeting_linkpred.py#L16)): Kipf–Welling symmetric normalized convolution with self loops.
  - `GCNLayer.__init__` ([line 18](../src/models/meeting_linkpred.py#L18)): No interface docstring; inspect the linked implementation.
  - `GCNLayer.forward` ([line 23](../src/models/meeting_linkpred.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `normalized_adjacency`** ([line 27](../src/models/meeting_linkpred.py#L27)): Return D^-1/2 (A+I) D^-1/2 without dense adjacency allocation.
- **Class `MeetingPredictor`** ([line 38](../src/models/meeting_linkpred.py#L38)): Symmetric binary predictors; HGT uses the repository's HGT-style layer.
  - `MeetingPredictor.__init__` ([line 40](../src/models/meeting_linkpred.py#L40)): No interface docstring; inspect the linked implementation.
  - `MeetingPredictor.encode` ([line 76](../src/models/meeting_linkpred.py#L76)): Encode only the provided training structure.
  - `MeetingPredictor.directional` ([line 86](../src/models/meeting_linkpred.py#L86)): Score standard KGE triples before symmetrizing the undirected task.
  - `MeetingPredictor.score` ([line 102](../src/models/meeting_linkpred.py#L102)): Return scores invariant to reversal of an undirected query.
- **Function `structural_scores`** ([line 113](../src/models/meeting_linkpred.py#L113)): Exact pairwise structural heuristics using the full training graph.

## `src/models/method_tests.py`

[Source](../src/models/method_tests.py)

Small RNA method prototypes with explicit sequence and graph constraints.

- **Function `onehot_local`** ([line 18](../src/models/method_tests.py#L18)): Encode a guide and an anchor-centered target window, padding with unknowns.
- **Function `seed_sites`** ([line 29](../src/models/method_tests.py#L29)): Canonicalize nested seed classes at a common six-base anchor.
- **Function `interval_predecessors`** ([line 61](../src/models/method_tests.py#L61)): Return compatible-prefix lengths for intervals sorted by their right endpoint.
- **Function `interval_log_partition`** ([line 70](../src/models/method_tests.py#L70)): Sum weights of all nonoverlapping interval subsets, including the empty set.
- **Function `quartet_contrast`** ([line 84](../src/models/method_tests.py#L84)): Compute original plus double minus the two single-edit logits.
- **Function `edit_quartets`** ([line 91](../src/models/method_tests.py#L91)): Generate isolated canonical-pair edits and composition-matched outside-site shams.
- **Function `family_neighborhoods`** ([line 135](../src/models/method_tests.py#L135)): Build training-only neighbors and overlapping seed-family memberships.
- **Function `cap_family_weights`** ([line 189](../src/models/method_tests.py#L189)): Satisfy every overlapping family cap by contraction, moving lost mass to self.
- **Function `assign_unreported`** ([line 203](../src/models/method_tests.py#L203)): Sample or assign capacity-one pairs, preserving declared endpoint marginals.
- **Function `small_network`** ([line 298](../src/models/method_tests.py#L298)): Construct a shared-size small logit regressor.
- **Class `EditPredictor`** ([line 303](../src/models/method_tests.py#L303)): Fixed original-RNA context plus a local edited-sequence compatibility branch.
  - `EditPredictor.__init__` ([line 305](../src/models/method_tests.py#L305)): No interface docstring; inspect the linked implementation.
  - `EditPredictor.forward` ([line 310](../src/models/method_tests.py#L310)): No interface docstring; inspect the linked implementation.
  - `EditPredictor.penalty` ([line 315](../src/models/method_tests.py#L315)): No interface docstring; inspect the linked implementation.
- **Class `ArmPredictor`** ([line 329](../src/models/method_tests.py#L329)): Complete-record multiple-instance and matched-reference arm pooling.
  - `ArmPredictor.__init__` ([line 331](../src/models/method_tests.py#L331)): No interface docstring; inspect the linked implementation.
  - `ArmPredictor.pool` ([line 339](../src/models/method_tests.py#L339)): No interface docstring; inspect the linked implementation.
  - `ArmPredictor.forward` ([line 349](../src/models/method_tests.py#L349)): No interface docstring; inspect the linked implementation.
- **Class `FamilyPredictor`** ([line 369](../src/models/method_tests.py#L369)): One-hop graph scorer with overlapping seed-family mass constraints.
  - `FamilyPredictor.__init__` ([line 371](../src/models/method_tests.py#L371)): No interface docstring; inspect the linked implementation.
  - `FamilyPredictor.encode` ([line 378](../src/models/method_tests.py#L378)): No interface docstring; inspect the linked implementation.
  - `FamilyPredictor.forward` ([line 402](../src/models/method_tests.py#L402)): No interface docstring; inspect the linked implementation.
- **Class `SitePredictor`** ([line 410](../src/models/method_tests.py#L410)): Learned candidate-site scores with count, attention or exclusion pooling.
  - `SitePredictor.__init__` ([line 412](../src/models/method_tests.py#L412)): No interface docstring; inspect the linked implementation.
  - `SitePredictor.forward` ([line 419](../src/models/method_tests.py#L419)): No interface docstring; inspect the linked implementation.

## `src/models/new_directions.py`

[Source](../src/models/new_directions.py)

Small, falsifiable primitives for measured RNA function pilots.

- **Function `normalized_sequence`** ([line 18](../src/models/new_directions.py#L18)): Normalize assay DNA/RNA alphabets while rejecting ambiguous inputs.
- **Function `sequence_bucket`** ([line 26](../src/models/new_directions.py#L26)): Partition sequences or layouts without outcome-dependent selection.
- **Function `aug_events`** ([line 31](../src/models/new_directions.py#L31)): Return start, first in-frame stop end, and frame relative to main CDS.
- **Function `layout_signature`** ([line 47](../src/models/new_directions.py#L47)): Describe uORF arrangement without encoding measured activity or exact sequence.
- **Function `sequence_features`** ([line 53](../src/models/new_directions.py#L53)): Build transparent composition and reading-frame controls from sequence only.
- **Function `translation_tensors`** ([line 68](../src/models/new_directions.py#L68)): Encode right-aligned sequences and a forward-only uAUG/stop transition graph.
- **Class `TranslationPredictor`** ([line 103](../src/models/new_directions.py#L103)): Compare feature, CNN/frame-pooling and probabilistic scanning predictors.
  - `TranslationPredictor.__init__` ([line 106](../src/models/new_directions.py#L106)): No interface docstring; inspect the linked implementation.
  - `TranslationPredictor.scanning_mass` ([line 117](../src/models/new_directions.py#L117)): Propagate scanning and post-termination mass on an acyclic event graph.
  - `TranslationPredictor.forward` ([line 138](../src/models/new_directions.py#L138)): Predict normalized mean ribosome load with the selected mechanism.
- **Class `MappingAssay`** ([line 157](../src/models/new_directions.py#L157)): One RDAT construct with explicitly indexed experimental profiles.
- **Function `parse_rdat`** ([line 170](../src/models/new_directions.py#L170)): Parse scalar construct headers and indexed RDAT profiles without inferred rows.
- **Function `structure_pairs`** ([line 204](../src/models/new_directions.py#L204)): Recover nested and bracket-encoded pseudoknotted reference pairs.
- **Function `measured_adjacency`** ([line 222](../src/models/new_directions.py#L222)): Connect unique measured sequences separated by exactly one substitution.
- **Function `connected_components`** ([line 238](../src/models/new_directions.py#L238)): Find components without using activity labels or thresholds.

## `src/models/new_function_pilots.py`

[Source](../src/models/new_function_pilots.py)

Assay-specific module parsing and constrained energetic corrections.

- **Function `canonical_module`** ([line 12](../src/models/new_function_pilots.py#L12)): Map the publisher's C/I identifiers to the S/M table identifiers.
- **Function `parse_valve_modules`** ([line 21](../src/models/new_function_pilots.py#L21)): Read one-based inclusive module intervals and the source's empty-part sentinel.
- **Class `FunctionalRegressor`** ([line 47](../src/models/new_function_pilots.py#L47)): Match direct neural controls to restricted boundary/energetic operators.
  - `FunctionalRegressor.__init__` ([line 50](../src/models/new_function_pilots.py#L50)): No interface docstring; inspect the linked implementation.
  - `FunctionalRegressor.forward` ([line 59](../src/models/new_function_pilots.py#L59)): Predict using only sequence/physics inputs and shared energy arithmetic.
- **Function `widest_path`** ([line 79](../src/models/new_function_pilots.py#L79)): Find a bottleneck-optimal path without accessing any separate label oracle.
- **Function `choose_path_query`** ([line 103](../src/models/new_function_pilots.py#L103)): Choose a query using sequence features and purchased labels only.

## `src/models/node_embeddings.py`

[Source](../src/models/node_embeddings.py)

node2vec / DeepWalk graph embeddings via biased random walks + skip-gram. DeepWalk (Perozzi et al., 2014) is the special case of node2vec (Grover & Leskovec, 2016) with return parameter ``p=1`` and in-out parameter ``q=1`` (unbiased second-order walks reduce to first-order random walks), so one implementation covers both baselines. Skip-gram with negative sampling is implemented directly in PyTorch rather than via gensim (not a repository dependency, and the vocabulary here -- one token per RNA node -- is small enough that a torch training loop is simpler than adding a new dependency). These are pure structure embeddings: no node features are used, so they serve as a sequence-free, learned-topology baseline alongside popularity and Adamic-Adar.

- **Function `build_adjacency`** ([line 30](../src/models/node_embeddings.py#L30)): Undirected adjacency list: one sorted, deduplicated int64 array per node.
- **Function `_contains_sorted`** ([line 39](../src/models/node_embeddings.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `_biased_next`** ([line 46](../src/models/node_embeddings.py#L46)): node2vec 2nd-order biased step via rejection sampling (no alias tables). Unnormalized transition weight from (prev, cur) to a candidate ``nxt``: ``1/p`` if ``nxt == prev`` (return), ``1`` if ``nxt`` is also a neighbor of ``prev`` (stay local), ``1/q`` otherwise (explore outward). Rejection sampling against the max weight avoids precomputing per-edge alias tables, trading a few extra draws per step for a much simpler implementation.
- **Function `generate_walks`** ([line 81](../src/models/node_embeddings.py#L81)): Generate ``num_walks`` biased random walks of length ``walk_length`` per node. ``p == q == 1.0`` reduces every step to a uniform draw over ``cur``'s neighbors (DeepWalk); other values give node2vec's biased walk.
- **Function `walks_to_skipgram_pairs`** ([line 123](../src/models/node_embeddings.py#L123)): Flatten walks into (center, context) index pairs within ``window_size``.
- **Class `SkipGramNegativeSampling`** ([line 142](../src/models/node_embeddings.py#L142)): Word2vec-style skip-gram with negative sampling over node ids.
  - `SkipGramNegativeSampling.__init__` ([line 145](../src/models/node_embeddings.py#L145)): No interface docstring; inspect the linked implementation.
  - `SkipGramNegativeSampling.forward` ([line 152](../src/models/node_embeddings.py#L152)): No interface docstring; inspect the linked implementation.
- **Class `Node2VecConfig`** ([line 165](../src/models/node_embeddings.py#L165)): No interface docstring; inspect the linked implementation.
- **Function `train_node_embeddings`** ([line 179](../src/models/node_embeddings.py#L179)): Train node2vec/DeepWalk embeddings; returns an (num_nodes, dim) array. ``cfg.p == cfg.q == 1.0`` is DeepWalk; any other values give node2vec's biased walk.

## `src/models/one_week.py`

[Source](../src/models/one_week.py)

Restricted RNA specificity, region routing and adaptation pilot primitives.

- **Function `binding_intervals`** ([line 17](../src/models/one_week.py#L17)): Return unique exact seed-match intervals, retaining overlapping matches.
- **Function `interval_overlap`** ([line 32](../src/models/one_week.py#L32)): Maximum intersection over union of two candidate binding interval sets.
- **Function `region_neighborhoods`** ([line 38](../src/models/one_week.py#L38)): Construct label-free query-specific location weights on training topology.
- **Function `specificity_blocks`** ([line 82](../src/models/one_week.py#L82)): Sample four-distinct-node swaps with matching endpoint subtype roles.
- **Function `block_difference`** ([line 108](../src/models/one_week.py#L108)): Cancel additive endpoint effects in a four-pair score block.
- **Function `relation_components`** ([line 114](../src/models/one_week.py#L114)): Take transitive closure of explicit sequence/processing split constraints.
- **Function `parse_structure`** ([line 128](../src/models/one_week.py#L128)): Validate the source's exon-count and length annotations.
- **Function `transcript_accessions`** ([line 138](../src/models/one_week.py#L138)): Extract stable Ensembl/RNAcentral identifiers without substring matching.
- **Class `RegionPredictor`** ([line 143](../src/models/one_week.py#L143)): Equal-width whole-RNA versus query-location-routed neighborhood model.
  - `RegionPredictor.__init__` ([line 145](../src/models/one_week.py#L145)): No interface docstring; inspect the linked implementation.
  - `RegionPredictor.forward` ([line 155](../src/models/one_week.py#L155)): No interface docstring; inspect the linked implementation.
- **Class `PairScorer`** ([line 181](../src/models/one_week.py#L181)): Shared small pair scorer for ordinary and conditional objectives.
  - `PairScorer.__init__` ([line 183](../src/models/one_week.py#L183)): No interface docstring; inspect the linked implementation.
  - `PairScorer.forward` ([line 188](../src/models/one_week.py#L188)): No interface docstring; inspect the linked implementation.
- **Class `SupportPredictor`** ([line 192](../src/models/one_week.py#L192)): Bounded residual support adaptation with an exact zero-support fallback.
  - `SupportPredictor.__init__` ([line 194](../src/models/one_week.py#L194)): No interface docstring; inspect the linked implementation.
  - `SupportPredictor.forward` ([line 200](../src/models/one_week.py#L200)): No interface docstring; inspect the linked implementation.

## `src/models/path_controls.py`

[Source](../src/models/path_controls.py)

Known lazy and bidirectional node-query controls for RNA path discovery.

- **Function `topology_distances`** ([line 11](../src/models/path_controls.py#L11)): Compute label-free unweighted distances, retaining unreachable nodes as infinity.
- **Function `optimistic_shortest_path`** ([line 25](../src/models/path_controls.py#L25)): Search known topology while excluding only purchased inactive nodes.
- **Function `observed_safe_path`** ([line 68](../src/models/path_controls.py#L68)): Return a certificate whose vertices have all been purchased and found active.
- **Function `safe_boundary`** ([line 89](../src/models/path_controls.py#L89)): Find unqueried neighbors and their depths from an observed-safe component.
- **Function `viability_probabilities`** ([line 107](../src/models/path_controls.py#L107)): Use the same Gaussian predictive model for belief-aware control selectors.
- **Function `choose_control_query`** ([line 117](../src/models/path_controls.py#L117)): Adapt established search selectors to unit-cost, thresholded node observations.

## `src/models/pivot_diagnostics.py`

[Source](../src/models/pivot_diagnostics.py)

Small exact-normalization and forecast controls for RNA pilot diagnostics.

- **Function `binary_state_features`** ([line 9](../src/models/pivot_diagnostics.py#L9)): Enumerate all binary states with unique monomials through a fixed order.
- **Function `conditional_log_prob`** ([line 16](../src/models/pivot_diagnostics.py#L16)): Normalize each bin independently over states of the same selected size.
- **Class `ForecastRegressor`** ([line 22](../src/models/pivot_diagnostics.py#L22)): Equal-input linear or single-hidden-layer measurement predictor.
  - `ForecastRegressor.__init__` ([line 24](../src/models/pivot_diagnostics.py#L24)): No interface docstring; inspect the linked implementation.
  - `ForecastRegressor.forward` ([line 28](../src/models/pivot_diagnostics.py#L28)): No interface docstring; inspect the linked implementation.

## `src/models/protein_adaptive.py`

[Source](../src/models/protein_adaptive.py)

Two-stage finite-population correction of frozen protein-model scores.

- **Function `validate_variant`** ([line 14](../src/models/protein_adaptive.py#L14)): Require exact agreement between a substitution label and sequence edits.
- **Class `QueryOracle`** ([line 38](../src/models/protein_adaptive.py#L38)): Reveal requested entries only; charge each unique non-WT-alias once.
  - `QueryOracle.__post_init__` ([line 44](../src/models/protein_adaptive.py#L44)): No interface docstring; inspect the linked implementation.
  - `QueryOracle.query` ([line 48](../src/models/protein_adaptive.py#L48)): Return observations and update the unique masked-input count.
- **Function `make_strata`** ([line 59](../src/models/protein_adaptive.py#L59)): Partition nonmutated positions, preserving finite-population identity.
- **Function `two_stage_total`** ([line 71](../src/models/protein_adaptive.py#L71)): Conditionally unbiased total after an adaptively chosen fresh sample size.
- **Function `correct_scores`** ([line 79](../src/models/protein_adaptive.py#L79)): Allocate pilot/fresh samples without reading unrequested oracle values. ``query`` returns exact per-position variant-minus-WT log probabilities. Budget excludes a shared full WT profile and includes all unique mutant masked inputs. Single-edit mutation sites alias that shared profile.

## `src/models/protein_context.py`

[Source](../src/models/protein_context.py)

Original plain-PyTorch protein-context fusion and sequence distillation.

- **Function `mean_adjacency`** ([line 12](../src/models/protein_context.py#L12)): Make a row-normalized adjacency without self loops; rows receive messages.
- **Class `MeanSAGE`** ([line 24](../src/models/protein_context.py#L24)): Standard self-plus-neighbor mean aggregation, implemented in this repo.
  - `MeanSAGE.__init__` ([line 27](../src/models/protein_context.py#L27)): No interface docstring; inspect the linked implementation.
  - `MeanSAGE.forward` ([line 33](../src/models/protein_context.py#L33)): Aggregate only the explicitly supplied training adjacency.
- **Class `PairDecoder`** ([line 40](../src/models/protein_context.py#L40)): Symmetric interaction logits; no entity-ID parameters or query batching state.
  - `PairDecoder.__init__` ([line 43](../src/models/protein_context.py#L43)): No interface docstring; inspect the linked implementation.
  - `PairDecoder.forward` ([line 48](../src/models/protein_context.py#L48)): Score unordered pairs without materializing a dense pair matrix.
- **Class `SequenceStudent`** ([line 54](../src/models/protein_context.py#L54)): Identical sequence-only architecture for plain and distilled conditions.
  - `SequenceStudent.__init__` ([line 57](../src/models/protein_context.py#L57)): No interface docstring; inspect the linked implementation.
  - `SequenceStudent.encode` ([line 63](../src/models/protein_context.py#L63)): Accept RNA sequence/type features only; no graph argument exists.
- **Class `ContextStructure`** ([line 69](../src/models/protein_context.py#L69)): Fixed structure; all matrices index the full RNA-first node space.
- **Function `context_structure`** ([line 80](../src/models/protein_context.py#L80)): Build relation branches and availability from training edges alone.
- **Class `ContextTeacher`** ([line 91](../src/models/protein_context.py#L91)): Availability-gated sequence, RNA-neighbor and protein-neighbor views.
  - `ContextTeacher.__init__` ([line 94](../src/models/protein_context.py#L94)): No interface docstring; inspect the linked implementation.
  - `ContextTeacher.encode` ([line 109](../src/models/protein_context.py#L109)): Return RNA representations and diagnostic view weights.
- **Function `bernoulli_distillation`** ([line 136](../src/models/protein_context.py#L136)): KL(teacher \|\| student), with stopped teacher gradients and T-squared scaling.

## `src/models/protein_residual.py`

[Source](../src/models/protein_residual.py)

Protein-path features and a null-regularized correction to a frozen RNA model.

- **Function `read_cdhit_clusters`** ([line 13](../src/models/protein_residual.py#L13)): Parse complete CD-HIT membership; union clusters sharing exact encoder inputs.
- **Function `degree_preserving_shuffle`** ([line 49](../src/models/protein_residual.py#L49)): Fast pre-sampled bipartite swaps; preserves both endpoint degree sequences.
- **Class `ProteinPaths`** ([line 82](../src/models/protein_residual.py#L82)): Symmetric three-channel path features without a dense RNA-pair matrix.
  - `ProteinPaths.__init__` ([line 85](../src/models/protein_residual.py#L85)): No interface docstring; inspect the linked implementation.
  - `ProteinPaths.features` ([line 101](../src/models/protein_residual.py#L101)): Return log1p path counts/masses and both-endpoint availability.
- **Function `context_inputs`** ([line 115](../src/models/protein_residual.py#L115)): Normalize observed/null contexts using the same unlabeled null moments.
- **Class `ProteinResidual`** ([line 132](../src/models/protein_residual.py#L132)): Pair-conditioned correction with exact baseline recovery when context is absent.
  - `ProteinResidual.__init__` ([line 135](../src/models/protein_residual.py#L135)): No interface docstring; inspect the linked implementation.
  - `ProteinResidual.correction` ([line 148](../src/models/protein_residual.py#L148)): Availability multiplies the output, including all biases.
  - `ProteinResidual.forward` ([line 154](../src/models/protein_residual.py#L154)): The baseline tensor is treated as fixed privileged stage output.

## `src/models/publication_disease.py`

[Source](../src/models/publication_disease.py)

RNA/disease prediction with learned, publication-budgeted graph evidence.

- **Class `PublicationDiseaseModel`** ([line 12](../src/models/publication_disease.py#L12)): Shared feature scorer and typed-path scorer; PMIDs never enter learned features.
  - `PublicationDiseaseModel.__init__` ([line 15](../src/models/publication_disease.py#L15)): No interface docstring; inspect the linked implementation.
  - `PublicationDiseaseModel.encode` ([line 22](../src/models/publication_disease.py#L22)): Keep node-type projections separate, then use a common feature space.
  - `PublicationDiseaseModel.score` ([line 26](../src/models/publication_disease.py#L26)): The LP optimum has an envelope subgradient equal to its selected weights.
  - `PublicationDiseaseModel.score_batch` ([line 46](../src/models/publication_disease.py#L46)): Vectorize neural path scoring while keeping independent per-query budgets.
- **Class `RelationalDiseaseGNN`** ([line 75](../src/models/publication_disease.py#L75)): Two relation-specific mean aggregation layers without learned entity IDs.
  - `RelationalDiseaseGNN.__init__` ([line 78](../src/models/publication_disease.py#L78)): No interface docstring; inspect the linked implementation.
  - `RelationalDiseaseGNN.encode` ([line 85](../src/models/publication_disease.py#L85)): Adjacency contains permitted training witnesses and omits every target assertion.
  - `RelationalDiseaseGNN.score` ([line 92](../src/models/publication_disease.py#L92)): Use the same feature decoder family as the path model.

## `src/models/relation_encoder.py`

[Source](../src/models/relation_encoder.py)

Text encoder for relation (link-type) descriptions. Embeds each relation's curated description with a local BioBERT-style model (mean-pooled token states). Falls back to a deterministic per-text vector when the model cannot be loaded offline, so relation embeddings are always available.

- **Function `_fallback_vector`** ([line 23](../src/models/relation_encoder.py#L23)): No interface docstring; inspect the linked implementation.
- **Class `TextEncoder`** ([line 29](../src/models/relation_encoder.py#L29)): No interface docstring; inspect the linked implementation.
  - `TextEncoder.__init__` ([line 30](../src/models/relation_encoder.py#L30)): No interface docstring; inspect the linked implementation.
  - `TextEncoder._cache_key` ([line 48](../src/models/relation_encoder.py#L48)): No interface docstring; inspect the linked implementation.
  - `TextEncoder._ensure_model` ([line 52](../src/models/relation_encoder.py#L52)): No interface docstring; inspect the linked implementation.
  - `TextEncoder._embed_batch` ([line 76](../src/models/relation_encoder.py#L76)): No interface docstring; inspect the linked implementation.
  - `TextEncoder.encode` ([line 94](../src/models/relation_encoder.py#L94)): Return an (N, embed_dim) matrix aligned to ``texts``.

## `src/models/reliable_discovery.py`

[Source](../src/models/reliable_discovery.py)

Shared inductive predictor and observed/unlabeled risk objectives.

- **Class `ReliablePredictor`** ([line 11](../src/models/reliable_discovery.py#L11)): Symmetric pair predictor with no identifier or source-count parameters.
  - `ReliablePredictor.__init__` ([line 14](../src/models/reliable_discovery.py#L14)): No interface docstring; inspect the linked implementation.
  - `ReliablePredictor.encode` ([line 21](../src/models/reliable_discovery.py#L21)): Represent every RNA from its verified features and training topology.
  - `ReliablePredictor.score` ([line 25](../src/models/reliable_discovery.py#L25)): Score pairs without orientation dependence.
- **Function `observed_risk`** ([line 31](../src/models/reliable_discovery.py#L31)): Evaluate BCE or nonnegative PU risk on the same full candidate population.

## `src/models/rna_encoder.py`

[Source](../src/models/rna_encoder.py)

RNA-FM sequence encoder with caching. Produces a fixed-size embedding per RNA by mean-pooling RNA-FM's final-layer token representations. Sequences longer than ``max_len`` are truncated (RNA-FM positional limit). When a sequence is missing, cannot be embedded (e.g. it reduces to an empty string after cleaning), or the model cannot be loaded, the feature row is left as zeros and ``encoded_mask`` is ``False`` at that index -- a per-id hash fallback would give every no-sequence node a distinct, trivially separable fingerprint (see the ``has_sequence`` + learned per-subtype fallback embedding in ``src.models.hetero_gnn`` for how those rows are actually filled).

- **Class `RNAFMEncoder`** ([line 28](../src/models/rna_encoder.py#L28)): No interface docstring; inspect the linked implementation.
  - `RNAFMEncoder.__init__` ([line 29](../src/models/rna_encoder.py#L29)): No interface docstring; inspect the linked implementation.
  - `RNAFMEncoder._cache_key` ([line 53](../src/models/rna_encoder.py#L53)): No interface docstring; inspect the linked implementation.
  - `RNAFMEncoder._resolve_checkpoint` ([line 64](../src/models/rna_encoder.py#L64)): Prefer an explicit local checkpoint; CUHK hub URL often returns 403.
  - `RNAFMEncoder._ensure_model` ([line 76](../src/models/rna_encoder.py#L76)): No interface docstring; inspect the linked implementation.
  - `RNAFMEncoder._embed_batch` ([line 121](../src/models/rna_encoder.py#L121)): Return (vectors, encoded_mask) for one batch. ``encoded_mask[i]`` is ``False`` when the sequence reduces to empty after cleaning (no valid RNA-FM tokens); that row stays zeros.
  - `RNAFMEncoder.encode` ([line 154](../src/models/rna_encoder.py#L154)): Return an (N, embed_dim) matrix aligned to ``ids``.

## `src/models/rna_pairing.py`

[Source](../src/models/rna_pairing.py)

Accession-linked mature-arm pairing features and a shared RNA graph decoder.

- **Class `ReferenceText`** ([line 19](../src/models/rna_pairing.py#L19)): Recover text from the official download server's p/br wrapper only.
  - `ReferenceText.__init__` ([line 22](../src/models/rna_pairing.py#L22)): No interface docstring; inspect the linked implementation.
  - `ReferenceText.handle_starttag` ([line 26](../src/models/rna_pairing.py#L26)): No interface docstring; inspect the linked implementation.
  - `ReferenceText.handle_endtag` ([line 30](../src/models/rna_pairing.py#L30)): No interface docstring; inspect the linked implementation.
  - `ReferenceText.handle_data` ([line 34](../src/models/rna_pairing.py#L34)): No interface docstring; inspect the linked implementation.
- **Function `reference_text`** ([line 38](../src/models/rna_pairing.py#L38)): Decode an HTML-wrapped reference while leaving ordinary FASTA/GFF intact.
- **Function `normalize_sequence`** ([line 48](../src/models/rna_pairing.py#L48)): Use the RNA alphabet without changing unknown nucleotides into real bases.
- **Function `mature_references`** ([line 56](../src/models/rna_pairing.py#L56)): Map precursor/mature accessions through GFF Derives_from, never guessed names.
- **Function `dinucleotide_shuffle`** ([line 105](../src/models/rna_pairing.py#L105)): Random Euler trails preserve length, endpoints, and every dinucleotide count.
- **Function `reverse_complement`** ([line 125](../src/models/rna_pairing.py#L125)): Return Watson-Crick complement; N remains unknown.
- **Function `count_sites`** ([line 130](../src/models/rna_pairing.py#L130)): Count overlapping exact sites; unknown bases never match a canonical motif.
- **Function `unary_composition`** ([line 139](../src/models/rna_pairing.py#L139)): Give all conditions the same full-sequence composition, length and coverage.
- **Class `SeedEvidence`** ([line 152](../src/models/rna_pairing.py#L152)): Symmetric mature-arm seed scans over full sequences with independent decoys.
  - `SeedEvidence.__init__` ([line 155](../src/models/rna_pairing.py#L155)): No interface docstring; inspect the linked implementation.
  - `SeedEvidence.scan` ([line 167](../src/models/rna_pairing.py#L167)): Canonical seed channels, densities, and additional full-versus-prefix sites.
  - `SeedEvidence.features` ([line 178](../src/models/rna_pairing.py#L178)): Aggregate both orientations and all accession-linked mature arms symmetrically.
- **Function `pairing_channels`** ([line 191](../src/models/rna_pairing.py#L191)): Matched 48-dimensional ablations with an independent observed decoy.
- **Class `PairingPredictor`** ([line 205](../src/models/rna_pairing.py#L205)): Joint RNA graph encoder and availability-gated pairing-evidence branch.
  - `PairingPredictor.__init__` ([line 208](../src/models/rna_pairing.py#L208)): No interface docstring; inspect the linked implementation.
  - `PairingPredictor.encode` ([line 216](../src/models/rna_pairing.py#L216)): Use training RNA structure only; no entity-ID parameters.
  - `PairingPredictor.score` ([line 220](../src/models/rna_pairing.py#L220)): The same architecture is used for genuine, zeroed and decoy channels.

## `src/models/rna_representations.py`

[Source](../src/models/rna_representations.py)

Frozen encoder adapters and overlap-corrected full-sequence representations.

- **Function `sequence_windows`** ([line 11](../src/models/rna_representations.py#L11)): Cover every nucleotide without shifting the terminal window past the sequence.
- **Function `pool_sequence`** ([line 27](../src/models/rna_representations.py#L27)): Give each covered nucleotide one unit mass, split over its contextual copies.
- **Class `FrozenRNAEncoder`** ([line 45](../src/models/rna_representations.py#L45)): Expose nucleotide representations and reject tokenizer alignment discrepancies.
  - `FrozenRNAEncoder.__init__` ([line 48](../src/models/rna_representations.py#L48)): No interface docstring; inspect the linked implementation.
  - `FrozenRNAEncoder.nucleotide_embeddings` ([line 84](../src/models/rna_representations.py#L84)): Return one vector per nucleotide, omitting all special tokens.

## `src/preprocessing/__init__.py`

[Source](../src/preprocessing/__init__.py)

No interface docstring; inspect the linked implementation.


## `src/preprocessing/id_normalization.py`

[Source](../src/preprocessing/id_normalization.py)

RNA identifier and RNA-type canonicalization. RNA identifiers Input formats we see across NPInter / RNAInter / miRBase / Rfam: - miRBase IDs: 'hsa-miR-21-5p', 'hsa-mir-21', 'MIMAT0000076' - miRBase acc: 'MI0000001' - HGNC symbols: 'HOTAIR', 'MALAT1' - Ensembl IDs: 'ENSG00000245694', 'ENST00000424518' - RNAcentral: 'URS0000A15E5E_9606' - NONCODE: 'NONHSAT...' We canonicalize to a tuple (source, id) and provide helpers to strip version suffixes, normalize case, and collapse mir/miR aliases. RNA types NPInter / RNAInter label molecules with free-text RNA classes ('lncRNA', 'miRNA', 'circRNA', 'snoRNA', 'snRNA', 'mRNA', 'pseudo', ...). `normalize_rna_type` collapses common spellings to a small controlled vocabulary so the knowledge graph can filter and categorize cleanly.

- **Function `canonicalize_rna_id`** ([line 33](../src/preprocessing/id_normalization.py#L33)): Classify + normalize a raw RNA identifier. Returns (source, canonical_id) where: source in {"mirbase", "mimat", "mirbase_acc", "ensembl_gene", "ensembl_tx", "rnacentral", "noncode", "hgnc", "unknown"} The canonical form strips version numbers and normalizes 'mir' vs 'miR' for miRBase-style identifiers (miRBase itself uses 'mir' for hairpins and 'miR' for mature forms; we preserve the distinction when possible).
- **Function `build_rna_alias_map`** ([line 80](../src/preprocessing/id_normalization.py#L80)): Build an alias map: raw_id -> (source, canonical_id). Pure and cheap.
- **Function `normalize_rna_type`** ([line 129](../src/preprocessing/id_normalization.py#L129)): Map a free-text molecule/RNA class to the controlled vocabulary. Returns the canonical type label, or 'unknown' when unrecognized.
- **Function `is_noncoding_rna_type`** ([line 146](../src/preprocessing/id_normalization.py#L146)): True if the (already normalized) type is a non-coding RNA in scope.
- **Class `_OntologyMatcher`** ([line 158](../src/preprocessing/id_normalization.py#L158)): Anything that can ground a free-text disease name to a DOID.
  - `_OntologyMatcher.match` ([line 161](../src/preprocessing/id_normalization.py#L161)): No interface docstring; inspect the linked implementation.
- **Function `normalize_disease_name`** ([line 165](../src/preprocessing/id_normalization.py#L165)): Lowercase and strip punctuation to a whitespace-collapsed key. ``"Carcinoma, Non-Small-Cell Lung"`` -> ``"carcinoma non small cell lung"``. Used both to build the Disease Ontology name index and to look names up in it, so the two sides normalize identically.
- **Function `canonicalize_disease_id`** ([line 177](../src/preprocessing/id_normalization.py#L177)): Ground a free-text disease name to a canonical id + display name. Returns ``(canonical_id, display_name)`` where ``canonical_id`` is ``"doid:DOID:<n>"`` when the name (or one of its synonyms) resolves against the supplied Disease Ontology, else ``"freetext:<normalized>"``. Returns ``("", "")`` for empty input. ``display_name`` preserves the original text.

## `src/preprocessing/id_reconcile.py`

[Source](../src/preprocessing/id_reconcile.py)

Reconcile canonical RNA ids from disease datasets to graph node keys. The RNA-RNA graph keys nodes by NPInter raw identifiers (miRNA -> miRBase accession like ``MI0000095``; lncRNA/circRNA -> a lowercased name or a NONCODE id). The processed disease datasets key RNAs canonically (``mirbase:hsa-mir-40``, ``hgnc:ARHGAP5-AS1``). This module builds a crosswalk so RNA-disease edges attach to existing RNA nodes instead of creating orphan ``unknown`` nodes. Matching is tiered by confidence: 1. full canonical form of a node's id / name (``src:cid``) 2. exact node id / name (case-insensitive) 3. bare canonical id (``cid`` without the source prefix) 4. miRBase name<->accession bridge (precursor names -> ``MI...`` accessions)

- **Function `build_mirbase_name_to_acc`** ([line 30](../src/preprocessing/id_reconcile.py#L30)): Map lowercased miRBase names to their MI/MIMAT accession. Header format: ``>hsa-mir-93 MI0000095 Homo sapiens miR-93 ...``.
- **Class `RnaCrosswalk`** ([line 52](../src/preprocessing/id_reconcile.py#L52)): Resolve a canonical disease-RNA id to an existing graph node key.
  - `RnaCrosswalk.resolve` ([line 60](../src/preprocessing/id_reconcile.py#L60)): Return a graph node key for ``source:cid``, or None if unmatched.
- **Function `build_crosswalk`** ([line 86](../src/preprocessing/id_reconcile.py#L86)): Build an :class:`RnaCrosswalk` from the RNA nodes of ``graph``.
- **Function `_read_canonical_ids`** ([line 117](../src/preprocessing/id_reconcile.py#L117)): Read (idx-ordered) canonical ids and display names from a *_ids.tsv.

## `src/preprocessing/reference_sequences.py`

[Source](../src/preprocessing/reference_sequences.py)

Resolve reference transcript FASTAs without relying on live REST responses.

- **Function `compressed_fasta`** ([line 11](../src/preprocessing/reference_sequences.py#L11)): Read complete FASTA headers and sequences, including the final record.
- **Function `reference_keys`** ([line 26](../src/preprocessing/reference_sequences.py#L26)): Parse gene/transcript identifiers and symbols from GENCODE/Ensembl.
- **Function `resolve_reference_sequences`** ([line 43](../src/preprocessing/reference_sequences.py#L43)): Select the longest transcript of one unambiguous matched reference gene. Linear reference transcripts cannot establish circular RNA sequences.

## `src/preprocessing/sequence_retrieval.py`

[Source](../src/preprocessing/sequence_retrieval.py)

Retrieve RNA sequences for graph nodes. Resolution order for a node: 1. miRBase FASTA (local, offline) -- covers miRNAs by name or accession. 2. RNAcentral (online) -- direct URS lookup, or EBI Search to resolve an external id (NONCODE / Ensembl / gene symbol) to an RNAcentral URS. Results (including "not found", stored as an empty string) are cached on disk so repeated runs do not re-hit the network.

- **Function `_to_rna`** ([line 39](../src/preprocessing/sequence_retrieval.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `iter_fasta`** ([line 43](../src/preprocessing/sequence_retrieval.py#L43)): Yield (header, sequence) pairs from a FASTA file.
- **Class `LocalFastaIndex`** ([line 62](../src/preprocessing/sequence_retrieval.py#L62)): Case-insensitive sequence index keyed by accession (upper) and name (lower).
  - `LocalFastaIndex.__len__` ([line 68](../src/preprocessing/sequence_retrieval.py#L68)): No interface docstring; inspect the linked implementation.
  - `LocalFastaIndex.lookup` ([line 71](../src/preprocessing/sequence_retrieval.py#L71)): No interface docstring; inspect the linked implementation.
  - `LocalFastaIndex.add_acc` ([line 107](../src/preprocessing/sequence_retrieval.py#L107)): No interface docstring; inspect the linked implementation.
- **Function `load_mirbase`** ([line 118](../src/preprocessing/sequence_retrieval.py#L118)): Build a miRBase index from mature/hairpin FASTA files. Header format: ``>hsa-miR-93-3p MIMAT0004509 Homo sapiens miR-93-3p``.
- **Function `load_noncode`** ([line 144](../src/preprocessing/sequence_retrieval.py#L144)): Index NONCODE lncRNA sequences, exposing lookups by gene (NONHSAG) id. The FASTA is keyed by transcript (``NONHSAT``); node ids in the graph are genes (``NONHSAG``). We index transcripts directly, then attach each gene to its longest transcript. The gene<->transcript link is recovered from the BED annotation, which stores gene and transcript records on *separate* lines, so it has to be joined on genomic interval rather than by finding both ids on one line. Extra ``xref_paths`` (e.g. the RNAcentral NONCODE id-mapping TSV) are joined per line where both id types are present.
- **Function `_strip_version`** ([line 196](../src/preprocessing/sequence_retrieval.py#L196)): No interface docstring; inspect the linked implementation.
- **Function `noncode_gene_to_transcripts`** ([line 200](../src/preprocessing/sequence_retrieval.py#L200)): Map ``NONHSAG`` gene ids to their ``NONHSAT`` transcript ids. Two independent sources are unioned: genomic-interval containment in the NONCODE BED, and any id-mapping file that lists a gene and a transcript on the same line.
- **Function `load_circbase`** ([line 263](../src/preprocessing/sequence_retrieval.py#L263)): Index circBase spliced circRNA sequences by circBase id (``hsa_circ_...``). Also registers zero-padded / hyphen variants so ``hsa_circ-4099`` and ``hsa_circ_0004099`` resolve to the same entry.
- **Function `load_rnacentral_xrefs`** ([line 300](../src/preprocessing/sequence_retrieval.py#L300)): Build external-id -> URS map from RNAcentral database_mappings TSVs. TSV columns: ``URS DATABASE EXTERNAL_ID TAXID RNA_TYPE NAME``. For NONCODE, the NAME column often holds the gene id (``NONHSAGxxxx.N``).
- **Function `_xref_tokens`** ([line 334](../src/preprocessing/sequence_retrieval.py#L334)): Normalize xref identifiers into lookup keys (upper, strip versions).
- **Function `fetch_urs_sequences`** ([line 358](../src/preprocessing/sequence_retrieval.py#L358)): Fetch RNA sequences for URS accessions from the RNAcentral REST API.
- **Function `_mirna_name_aliases`** ([line 397](../src/preprocessing/sequence_retrieval.py#L397)): Expand loose miRNA labels (``miR-379``) to miRBase-style names.
- **Function `build_rnacentral_fasta_index`** ([line 418](../src/preprocessing/sequence_retrieval.py#L418)): Resolve needed node ids/names via RNAcentral xrefs into a local index.
- **Class `SequenceFetcher`** ([line 458](../src/preprocessing/sequence_retrieval.py#L458)): Resolve node ids/names to RNA sequences with on-disk caching.
  - `SequenceFetcher.__init__` ([line 461](../src/preprocessing/sequence_retrieval.py#L461)): No interface docstring; inspect the linked implementation.
  - `SequenceFetcher.fetch` ([line 477](../src/preprocessing/sequence_retrieval.py#L477)): Return an RNA sequence for the node, or None if unresolved.
  - `SequenceFetcher.fetch_with_source` ([line 481](../src/preprocessing/sequence_retrieval.py#L481)): Return (sequence, source) for the node; source is '' when unresolved. Local indexes are consulted first (instant, authoritative) so newly added sources take effect even if a stale negative result is cached.
  - `SequenceFetcher._resolve_local` ([line 511](../src/preprocessing/sequence_retrieval.py#L511)): No interface docstring; inspect the linked implementation.
  - `SequenceFetcher._resolve_remote` ([line 525](../src/preprocessing/sequence_retrieval.py#L525)): No interface docstring; inspect the linked implementation.
  - `SequenceFetcher._rnacentral` ([line 535](../src/preprocessing/sequence_retrieval.py#L535)): No interface docstring; inspect the linked implementation.
  - `SequenceFetcher._resolve_urs` ([line 553](../src/preprocessing/sequence_retrieval.py#L553)): Resolve an external id to an RNAcentral URS via EBI Search.
- **Function `looks_like_ensg`** ([line 569](../src/preprocessing/sequence_retrieval.py#L569)): No interface docstring; inspect the linked implementation.
- **Function `looks_like_symbol`** ([line 573](../src/preprocessing/sequence_retrieval.py#L573)): No interface docstring; inspect the linked implementation.
- **Class `EnsemblResolver`** ([line 579](../src/preprocessing/sequence_retrieval.py#L579)): Batch-resolve Ensembl gene ids / HGNC symbols to spliced cDNA sequences. Uses the Ensembl REST POST endpoints (server-side batching) so ~12k nodes resolve in a few hundred requests rather than one-by-one: symbol/id -> canonical transcript (lookup, expand=1) transcript -> cDNA sequence (sequence/id, type=cdna)
  - `EnsemblResolver.__init__` ([line 591](../src/preprocessing/sequence_retrieval.py#L591)): No interface docstring; inspect the linked implementation.
  - `EnsemblResolver._post` ([line 599](../src/preprocessing/sequence_retrieval.py#L599)): No interface docstring; inspect the linked implementation.
  - `EnsemblResolver._post_batches` ([line 625](../src/preprocessing/sequence_retrieval.py#L625)): Run many POST batches concurrently, yielding each batch's response.
  - `EnsemblResolver._canonical_transcript` ([line 635](../src/preprocessing/sequence_retrieval.py#L635)): No interface docstring; inspect the linked implementation.
  - `EnsemblResolver._lookup` ([line 644](../src/preprocessing/sequence_retrieval.py#L644)): Return mapping value -> canonical transcript id.
  - `EnsemblResolver.lookup_symbols` ([line 660](../src/preprocessing/sequence_retrieval.py#L660)): No interface docstring; inspect the linked implementation.
  - `EnsemblResolver.lookup_ids` ([line 664](../src/preprocessing/sequence_retrieval.py#L664)): No interface docstring; inspect the linked implementation.
  - `EnsemblResolver.fetch_cdna` ([line 667](../src/preprocessing/sequence_retrieval.py#L667)): No interface docstring; inspect the linked implementation.
  - `EnsemblResolver.resolve` ([line 686](../src/preprocessing/sequence_retrieval.py#L686)): Resolve nodes to sequences. ``items`` are (node_key, ensembl_gene_id_or_empty, symbol_or_empty). Returns node_key -> RNA sequence for those that resolved.

## `src/utils/__init__.py`

[Source](../src/utils/__init__.py)

No interface docstring; inspect the linked implementation.


## `src/utils/cache.py`

[Source](../src/utils/cache.py)

Tiny on-disk cache for expensive idempotent computations. We cache two things heavily: 1. RNA sequences fetched from external APIs (keyed by canonical ID). 2. RNA-FM and BioBERT embeddings (keyed by canonical ID + encoder config). The cache is a flat directory of pickle files for simplicity and portability.

- **Function `save_pickle`** ([line 17](../src/utils/cache.py#L17)): No interface docstring; inspect the linked implementation.
- **Function `load_pickle`** ([line 24](../src/utils/cache.py#L24)): No interface docstring; inspect the linked implementation.
- **Class `DiskCache`** ([line 29](../src/utils/cache.py#L29)): A simple key-value cache that persists each entry as a pickle file. Keys are sha1-hashed strings; values are any picklable Python object.
  - `DiskCache.__init__` ([line 35](../src/utils/cache.py#L35)): No interface docstring; inspect the linked implementation.
  - `DiskCache._path` ([line 39](../src/utils/cache.py#L39)): No interface docstring; inspect the linked implementation.
  - `DiskCache.has` ([line 43](../src/utils/cache.py#L43)): No interface docstring; inspect the linked implementation.
  - `DiskCache.get` ([line 46](../src/utils/cache.py#L46)): No interface docstring; inspect the linked implementation.
  - `DiskCache.put` ([line 55](../src/utils/cache.py#L55)): No interface docstring; inspect the linked implementation.
  - `DiskCache.get_or_compute` ([line 58](../src/utils/cache.py#L58)): No interface docstring; inspect the linked implementation.

## `src/utils/config.py`

[Source](../src/utils/config.py)

Minimal YAML config loader with 'defaults' composition. We deliberately avoid a Hydra dependency to keep installation simple. The semantics we support are: defaults: data: data.yaml model: model.yaml <rest of the file> When encountered, each file listed under `defaults` is loaded relative to the current file's directory and merged (deep-merge) beneath the current file. `model_override:` entries are deep-merged on top of `model:` if present.

- **Function `_deep_merge`** ([line 24](../src/utils/config.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `merge_configs`** ([line 34](../src/utils/config.py#L34)): No interface docstring; inspect the linked implementation.
- **Function `load_config`** ([line 41](../src/utils/config.py#L41)): Load a YAML config, resolving `defaults:` by loading sibling files.

## `src/utils/integrated_artifacts.py`

[Source](../src/utils/integrated_artifacts.py)

Immutable manifests and bounded source retrieval for versioned studies.

- **Function `digest`** ([line 15](../src/utils/integrated_artifacts.py#L15)): Hash a file without loading large artifacts into memory.
- **Function `write_json`** ([line 24](../src/utils/integrated_artifacts.py#L24)): Atomically publish a complete JSON status document.
- **Function `disk_precheck`** ([line 32](../src/utils/integrated_artifacts.py#L32)): Refuse allocations when the shared volume falls below the configured reserve.
- **Function `download_source`** ([line 39](../src/utils/integrated_artifacts.py#L39)): Retrieve a TLS-verified source and record cache-busting retries explicitly.

## `src/utils/integrated_metrics.py`

[Source](../src/utils/integrated_metrics.py)

Independent ranking metrics for recorded complete RNA candidate vectors.

- **Function `average_precision`** ([line 7](../src/utils/integrated_metrics.py#L7)): Integrate precision at distinct score thresholds, including exact ties.
- **Function `disease_metrics`** ([line 20](../src/utils/integrated_metrics.py#L20)): Recompute AP/MRR/Hits from saved predictions with a separate implementation.
- **Function `paired_interval`** ([line 35](../src/utils/integrated_metrics.py#L35)): Bootstrap paired diseases after averaging the matched seed differences.

## `src/utils/logging_utils.py`

[Source](../src/utils/logging_utils.py)

Logging helpers. One logger per module, one root format.

- **Function `setup_logging`** ([line 13](../src/utils/logging_utils.py#L13)): Configure root logger. Call once at script entry.
- **Function `get_logger`** ([line 29](../src/utils/logging_utils.py#L29)): No interface docstring; inspect the linked implementation.

## `src/utils/seed.py`

[Source](../src/utils/seed.py)

Deterministic seeding across numpy, torch, python, and CUDA.

- **Function `set_seed`** ([line 10](../src/utils/seed.py#L10)): Seed all common RNGs and optionally enforce deterministic CUDA kernels. `deterministic=True` slows down some ops but is essential for reproducing reported numbers. Set to False for throughput-critical sweeps.

## `scripts/aggregate_seeds.py`

[Source](../scripts/aggregate_seeds.py)

Aggregate multiple seeded scripts/train_kg.py runs into mean +/- std tables. Reads <results_dir>/runs/<run_name>/train_kg_summary.json for each run and writes <results_dir>/tables/<out_name>.json (raw mean/std/n per model x split@scheme x metric) and a human-readable <out_name>.md. Usage: python scripts/aggregate_seeds.py --runs rna_rna_seed0 rna_rna_seed1 rna_rna_seed2 --out-name random_split

- **Function `_load_summary`** ([line 30](../scripts/aggregate_seeds.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `collect_metric_values`** ([line 40](../scripts/aggregate_seeds.py#L40)): model -> "split@scheme" -> metric_name -> [values across seeds].
- **Function `mean_std`** ([line 54](../scripts/aggregate_seeds.py#L54)): No interface docstring; inspect the linked implementation.
- **Function `_render_markdown`** ([line 62](../scripts/aggregate_seeds.py#L62)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 82](../scripts/aggregate_seeds.py#L82)): No interface docstring; inspect the linked implementation.

## `scripts/analyze_features.py`

[Source](../scripts/analyze_features.py)

Real downstream analysis of the featurized RNA-RNA graph. All analyses use ONLY nodes with a real sequence-derived RNA-FM embedding (``source != fallback``) so no synthetic/fallback vectors contaminate results: 1. RNA-type structure in embedding space (PCA scatter + silhouette). 2. Do interacting RNAs have more similar embeddings than random pairs? (cosine-similarity distributions + ROC-AUC of similarity ranking edges). 3. kNN RNA-type purity vs the random baseline. Writes results/runs/<run>/analysis_summary.json and figures/*.png. Usage: python scripts/analyze_features.py

- **Function `_load_node_index`** ([line 43](../scripts/analyze_features.py#L43)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 57](../scripts/analyze_features.py#L57)): No interface docstring; inspect the linked implementation.

## `scripts/audit_followup_data.py`

[Source](../scripts/audit_followup_data.py)

Audit whether public files support the proposed joint-observation tasks.

- **Function `excerpts`** ([line 23](../scripts/audit_followup_data.py#L23)): Record bounded evidence passages instead of inferring measurements from titles.
- **Function `main`** ([line 28](../scripts/audit_followup_data.py#L28)): Check read metadata and actual source schemas without purchasing raw-signal space.

## `scripts/audit_leaderboard_variants.py`

[Source](../scripts/audit_leaderboard_variants.py)

Recompute every completed expansion result without training or selecting tests.

- **Function `audit_native_embedding`** ([line 25](../scripts/audit_leaderboard_variants.py#L25)): Verify every native budget and replay all saved prediction groups.
- **Function `audit_ensemble`** ([line 65](../scripts/audit_leaderboard_variants.py#L65)): Recompute validation selection and all ensemble scores from frozen experts.
- **Function `main`** ([line 136](../scripts/audit_leaderboard_variants.py#L136)): No interface docstring; inspect the linked implementation.

## `scripts/audit_meeting_results.py`

[Source](../scripts/audit_meeting_results.py)

Recompute saved scores, check partitions, and aggregate the meeting suite.

- **Function `pairs_set`** ([line 28](../scripts/audit_meeting_results.py#L28)): Canonicalize undirected queries independently of their scored orientation.
- **Function `independent_auc`** ([line 33](../scripts/audit_meeting_results.py#L33)): Compute Mann-Whitney AUROC with averaged ranks for score ties.
- **Function `independent_threshold`** ([line 41](../scripts/audit_meeting_results.py#L41)): Search every unique validation threshold using cumulative label counts.
- **Function `recompute`** ([line 53](../scripts/audit_meeting_results.py#L53)): Verify every reported metric against the persisted prediction arrays.
- **Function `audit_protocol`** ([line 82](../scripts/audit_meeting_results.py#L82)): Check split disjointness, known positives, cold roles and candidate types.
- **Function `checkpoint_check`** ([line 133](../scripts/audit_meeting_results.py#L133)): Ensure selected checkpoints match the first maximum in validation history.
- **Function `aggregate`** ([line 157](../scripts/audit_meeting_results.py#L157)): Report all seeds with sample standard deviations, retaining raw values.
- **Function `flatten`** ([line 172](../scripts/audit_meeting_results.py#L172)): Preserve run provenance beside each metric row.
- **Function `graph_details`** ([line 181](../scripts/audit_meeting_results.py#L181)): Describe PPI topology and the connected component gained from bridges.
- **Function `replay`** ([line 207](../scripts/audit_meeting_results.py#L207)): Reload a selected checkpoint and independently reproduce saved logits.
- **Function `main`** ([line 254](../scripts/audit_meeting_results.py#L254)): No interface docstring; inspect the linked implementation.

## `scripts/audit_rna_candidate_sources.py`

[Source](../scripts/audit_rna_candidate_sources.py)

Screen discovery candidates against raw source identifiers and conservative aliases.

- **Function `identifier_keys`** ([line 28](../scripts/audit_rna_candidate_sources.py#L28)): Expand accession versions only; punctuation in biological names stays intact.
- **Function `alias_index`** ([line 40](../scripts/audit_rna_candidate_sources.py#L40)): Preserve every possible match; discovery exclusion does not merge graph nodes.
- **Function `endpoint_matches`** ([line 50](../scripts/audit_rna_candidate_sources.py#L50)): Conservatively screen all supported accession/name matches for prior evidence.
- **Function `audit`** ([line 59](../scripts/audit_rna_candidate_sources.py#L59)): Create a separate correction report without changing frozen training artifacts.
- **Function `main`** ([line 140](../scripts/audit_rna_candidate_sources.py#L140)): Audit the configured candidate pool against original source records.

## `scripts/audit_rna_embeddings.py`

[Source](../scripts/audit_rna_embeddings.py)

Trace saved encoder features to training inputs and fresh RNA-FM forwards.

- **Function `digest`** ([line 25](../scripts/audit_rna_embeddings.py#L25)): Hash large artifacts without loading them into memory.
- **Function `audit`** ([line 34](../scripts/audit_rna_embeddings.py#L34)): Verify coverage, saved provenance, feature alignment and sampled forwards.
- **Function `main`** ([line 143](../scripts/audit_rna_embeddings.py#L143)): Write a versioned audit without modifying embedding or training artifacts.

## `scripts/audit_rna_pivot_eligibility.py`

[Source](../scripts/audit_rna_pivot_eligibility.py)

Audit all five proposed endpoints against downloaded primary source tables.

- **Function `canonical_cell`** ([line 26](../scripts/audit_rna_pivot_eligibility.py#L26)): Normalize punctuation/case without equating different cell lines.
- **Function `audit_interventions`** ([line 31](../scripts/audit_rna_pivot_eligibility.py#L31)): Check cell-context intersection directly from the two screen tables.
- **Function `audit_aso`** ([line 49](../scripts/audit_rna_pivot_eligibility.py#L49)): Count actual intervention diversity rather than treating doses as reagents.
- **Function `audit_outcomes`** ([line 58](../scripts/audit_rna_pivot_eligibility.py#L58)): Inspect the experimentally evaluated TDMD cohort without using predictions as truth.
- **Function `main`** ([line 71](../scripts/audit_rna_pivot_eligibility.py#L71)): Record checked failures and distinguish them from the two narrower GPU tests.

## `scripts/build_code_inventory.py`

[Source](../scripts/build_code_inventory.py)

Generate a source-linked inventory of repository Python interfaces.

- **Function `describe`** ([line 10](../scripts/build_code_inventory.py#L10)): Extract documented purpose without inventing undocumented behavior.
- **Function `main`** ([line 16](../scripts/build_code_inventory.py#L16)): List maintained Python files and their source-level classes and functions.

## `scripts/build_disease_edges.py`

[Source](../scripts/build_disease_edges.py)

Build processed RNA-disease datasets from raw HMDD + LncRNADisease sources. Reads the raw association tables and the Disease Ontology, grounds disease names to DOIDs, canonicalizes RNA ids, and writes the processed layout consumed by the graph builder (``rna_ids.tsv`` / ``disease_ids.tsv`` / ``edges.npy`` / ``manifest.json``) under ``data/processed/<name>/``. This regenerates the disease datasets reproducibly; nothing here touches the network. Run ``scripts/download_data.py --only hmdd`` etc. first if the raw files are missing. Usage: python scripts/build_disease_edges.py python scripts/build_disease_edges.py --config configs/rna_interaction.yaml

- **Function `_load_ontology`** ([line 56](../scripts/build_disease_edges.py#L56)): No interface docstring; inspect the linked implementation.
- **Function `_iter_for`** ([line 68](../scripts/build_disease_edges.py#L68)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 85](../scripts/build_disease_edges.py#L85)): No interface docstring; inspect the linked implementation.

## `scripts/build_final_project.py`

[Source](../scripts/build_final_project.py)

Build source-linked final tables, scientific figures and an offline evidence demo.

- **Function `read_json`** ([line 27](../scripts/build_final_project.py#L27)): Read a UTF-8 evidence receipt.
- **Function `digest`** ([line 32](../scripts/build_final_project.py#L32)): Fingerprint a source or output file.
- **Function `write_json`** ([line 37](../scripts/build_final_project.py#L37)): Write strict finite JSON for use across the report and deck.
- **Function `write_csv`** ([line 42](../scripts/build_final_project.py#L42)): Export complete unrounded scalar table data.
- **Function `build`** ([line 49](../scripts/build_final_project.py#L49)): Require verified evidence before generating the submission's shared data.
- **Function `main`** ([line 265](../scripts/build_final_project.py#L265)): Generate submission assets from the frozen evidence configuration.

## `scripts/build_graph.py`

[Source](../scripts/build_graph.py)

Build the ncRNA-ncRNA interaction knowledge graph from NPInter + Rfam. Reads the downloaded raw files, filters to RNA-RNA links between in-scope RNA types, annotates nodes with Rfam families, and writes the graph to ``data/processed/rna_interactions/`` as nodes.tsv, edges.tsv, and graph.graphml. Usage: python scripts/build_graph.py python scripts/build_graph.py --config configs/rna_interaction.yaml

- **Function `_maybe_add_disease`** ([line 40](../scripts/build_graph.py#L40)): Optionally fold RNA-disease (and disease-ontology) edges into the graph. Controlled by ``graph.include_disease`` (default False). Uses the RNA crosswalk so disease edges attach to existing RNA nodes.
- **Function `main`** ([line 87](../scripts/build_graph.py#L87)): No interface docstring; inspect the linked implementation.

## `scripts/build_kg_explorer.py`

[Source](../scripts/build_kg_explorer.py)

Export an offline, identifier-aware browser of the verified sequence-covered KG.

- **Function `registry_names`** ([line 23](../scripts/build_kg_explorer.py#L23)): Use only unambiguous same-organism accession/name registry matches.
- **Function `collect_rna_evidence`** ([line 33](../scripts/build_kg_explorer.py#L33)): Join actual exported relation/evidence annotations by stable node IDs.
- **Function `make_graph_data`** ([line 50](../scripts/build_kg_explorer.py#L50)): Keep distinct identifiers separate even when names or sequences coincide.
- **Function `main`** ([line 84](../scripts/build_kg_explorer.py#L84)): Build a self-contained HTML artifact without downloading browser assets.

## `scripts/build_leaderboard_smore.py`

[Source](../scripts/build_leaderboard_smore.py)

Compile pinned native algorithms with graph-size and deterministic-seed adapters.

- **Function `main`** ([line 20](../scripts/build_leaderboard_smore.py#L20)): No interface docstring; inspect the linked implementation.

## `scripts/build_meeting_bundle.py`

[Source](../scripts/build_meeting_bundle.py)

Build the RNA/PPI extension and regenerate RNA-FM provenance independently.

- **Function `read_nodes`** ([line 30](../scripts/build_meeting_bundle.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `topology`** ([line 35](../scripts/build_meeting_bundle.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `fasta_records`** ([line 96](../scripts/build_meeting_bundle.py#L96)): Yield RNAcentral identifiers and sequences from a compressed FASTA.
- **Function `features`** ([line 111](../scripts/build_meeting_bundle.py#L111)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 195](../scripts/build_meeting_bundle.py#L195)): No interface docstring; inspect the linked implementation.

## `scripts/build_meeting_protein_features.py`

[Source](../scripts/build_meeting_protein_features.py)

Encode retained STRING proteins with the published ESM-2 8M model.

- **Function `main`** ([line 25](../scripts/build_meeting_protein_features.py#L25)): No interface docstring; inspect the linked implementation.

## `scripts/build_mirna_families.py`

[Source](../scripts/build_mirna_families.py)

Build the miRNA seed-family map used by the ``family_disjoint`` split. Reads the processed RNA-RNA graph's miRNA nodes, resolves each to a mature (or precursor-fallback) sequence via the local miRBase FASTA files, clusters them by seed-region (nt 2-8) identity/near-identity (see ``src.graph.mirna_families`` for the exact rule and why a miRBase family file was not used -- ``miFam.dat`` is not present in this repo's downloaded miRBase snapshot), and writes the mapping plus summary statistics to ``results/runs/<run_name>/mirna_families.json``. Usage: python scripts/build_mirna_families.py

- **Function `_read_mirna_nodes`** ([line 32](../scripts/build_mirna_families.py#L32)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 44](../scripts/build_mirna_families.py#L44)): No interface docstring; inspect the linked implementation.

## `scripts/build_relation_embeddings.py`

[Source](../scripts/build_relation_embeddings.py)

Embed link-type (relation) descriptions and assign a relation to each edge. Reads data/processed/rna_interactions/edges.tsv, composes each RNA-RNA edge's relation as mechanism (from interaction_class) x evidence_tier -- see src/graph/relations.py -- embeds each relation's curated description with the text encoder, and writes: <out_dir>/relation_vocab.json canonical relations + index + counts + meaning <out_dir>/relation_embeddings.npy (R, H) aligned to relation_vocab order <out_dir>/edges_relation.tsv node_a, node_b, relation_id The vocabulary (and hence the row order of relation_embeddings.npy) is built from the (mechanism, evidence_tier) pairs actually observed on this build's edges, not a fixed cross product, so it changes if the graph changes; relation_vocab.json records RELATION_SCHEMA_VERSION so a stale vocabulary built under a prior scheme (e.g. priority-collapsed mechanism-only) can be detected. Usage: python scripts/build_relation_embeddings.py

- **Function `main`** ([line 53](../scripts/build_relation_embeddings.py#L53)): No interface docstring; inspect the linked implementation.

## `scripts/build_report_kg_figure.py`

[Source](../scripts/build_report_kg_figure.py)

Render the final report's KG construction and prediction diagram.

- **Function `main`** ([line 18](../scripts/build_report_kg_figure.py#L18)): Write the editable-vector PDF used by the NeurIPS report.

## `scripts/cache_leaderboard_circles.py`

[Source](../scripts/cache_leaderboard_circles.py)

Add native CFG circle encodings without mutating any existing SIEG cache.

- **Function `circle_chunk`** ([line 29](../scripts/cache_leaderboard_circles.py#L29)): Run released swing and cycle-basis formulas on exact deleted-query graphs.
- **Function `main`** ([line 42](../scripts/cache_leaderboard_circles.py#L42)): No interface docstring; inspect the linked implementation.

## `scripts/cache_leaderboard_pair_features.py`

[Source](../scripts/cache_leaderboard_pair_features.py)

Cache native SIEG pair encodings on exact query-deleted SEAL subgraphs.

- **Function `count_shortest_paths`** ([line 33](../scripts/cache_leaderboard_pair_features.py#L33)): Count exactly the paths enumerated by NetworkX without listing them.
- **Function `load_preprocessor`** ([line 53](../scripts/cache_leaderboard_pair_features.py#L53)): Retain native formulas; replace path enumeration with an exact BFS count.
- **Function `process_chunk`** ([line 68](../scripts/cache_leaderboard_pair_features.py#L68)): Read immutable fork-shared arrays; return small structural feature records.
- **Function `main`** ([line 84](../scripts/cache_leaderboard_pair_features.py#L84)): No interface docstring; inspect the linked implementation.

## `scripts/cache_leaderboard_proposals.py`

[Source](../scripts/cache_leaderboard_proposals.py)

Rank native EPS two-hop candidates using a frozen training-only filter.

- **Function `two_hop_candidates`** ([line 27](../scripts/cache_leaderboard_proposals.py#L27)): Use native A squared minus observed edges, canonicalized for undirected graphs.
- **Function `prepare`** ([line 38](../scripts/cache_leaderboard_proposals.py#L38)): Load the selected native filter, score candidates, and freeze its proposals.
- **Function `main`** ([line 100](../scripts/cache_leaderboard_proposals.py#L100)): No interface docstring; inspect the linked implementation.

## `scripts/cache_leaderboard_subgraphs.py`

[Source](../scripts/cache_leaderboard_subgraphs.py)

Cache exact author SEAL subgraphs, excluding every queried target edge.

- **Function `extract_one`** ([line 34](../scripts/cache_leaderboard_subgraphs.py#L34)): Call native extraction and DRNL, checking removal in both orientations.
- **Function `initialize_worker`** ([line 49](../scripts/cache_leaderboard_subgraphs.py#L49)): Initialize CPU-only source and immutable graph independently per worker.
- **Function `extract_chunk`** ([line 58](../scripts/cache_leaderboard_subgraphs.py#L58)): Keep process serialization bounded by the declared query chunk size.
- **Function `build_cache`** ([line 63](../scripts/cache_leaderboard_subgraphs.py#L63)): Prevent overlapping preparation controllers from publishing the same cache.
- **Function `write_cache_archive`** ([line 71](../scripts/cache_leaderboard_subgraphs.py#L71)): Retain lossless NumPy arrays while bounding expensive zlib compression.
- **Function `_build_cache`** ([line 79](../scripts/cache_leaderboard_subgraphs.py#L79)): Write aligned flattened arrays and provenance using atomic publication.
- **Function `main`** ([line 125](../scripts/cache_leaderboard_subgraphs.py#L125)): No interface docstring; inspect the linked implementation.

## `scripts/cache_leaderboard_walks.py`

[Source](../scripts/cache_leaderboard_walks.py)

Prepare pinned native walk encodings without claiming model training results.

- **Function `prepare`** ([line 23](../scripts/cache_leaderboard_walks.py#L23)): Bind the native sampler to one immutable training-positive protocol.
- **Function `main`** ([line 41](../scripts/cache_leaderboard_walks.py#L41)): No interface docstring; inspect the linked implementation.

## `scripts/check_coverage_shortcut.py`

[Source](../scripts/check_coverage_shortcut.py)

Phase 2 gate: does RNA-FM sequence-feature *coverage* alone predict edge existence once negatives are already matched on node degree AND RNA type? Mirrors ``scripts/check_shortcuts.py`` (same split/negative-sampling machinery, same train-only-statistics discipline) but scores a different, 3-valued signal: each candidate pair's coverage class -- how many of its two endpoints are genuinely RNA-FM-encoded (``has_sequence``) vs. falling back to the learned no-sequence embedding: 0 = neither encoded, 1 = exactly one encoded, 2 = both encoded If coverage predicts edge existence even after degree+type matching, it is an independent confound entangled with evidence tier (measured separately in ``resource_report.json``: 89% both-encoded for clip_anchored_prediction edges vs 35% for experimental_direct) and worth a dedicated Phase 3 method. If not (AUROC <= 0.53), that confound is fully absorbed by degree/type and the encodability-confound method idea is dead. Usage: python scripts/check_coverage_shortcut.py python scripts/check_coverage_shortcut.py --splits random family_disjoint cold_rna --seeds 0 1 2 3 4

- **Function `coverage_class`** ([line 52](../scripts/check_coverage_shortcut.py#L52)): Per-pair coverage class in {0, 1, 2} = number of encoded endpoints. This is the ONLY signal the probe sees -- no degree, no RNA type, no RNA-FM embedding content, nothing correlated with them.
- **Function `coverage_contingency`** ([line 63](../scripts/check_coverage_shortcut.py#L63)): Fraction of positives / negatives falling in each coverage class.
- **Function `matching_quality`** ([line 76](../scripts/check_coverage_shortcut.py#L76)): Degree-sum and type-indicator AUROC as a matching-quality check. These should land near 0.50 under ``degree_and_type_matched`` (as already established by ``check_shortcuts.py``); if they don't here too, the matching used for this specific probe run is broken and the coverage number below is not trustworthy regardless of its value.
- **Function `_has_sequence_provenance_vs_zero_heuristic`** ([line 97](../scripts/check_coverage_shortcut.py#L97)): Genuine ``has_sequence`` provenance flag (global index), plus a mismatch count against the naive "row is all-zero" heuristic -- confirms we are using real provenance, not a proxy that could disagree with it.
- **Function `_probe_one`** ([line 112](../scripts/check_coverage_shortcut.py#L112)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 155](../scripts/check_coverage_shortcut.py#L155)): No interface docstring; inspect the linked implementation.

## `scripts/check_deadline_controls.py`

[Source](../scripts/check_deadline_controls.py)

Challenge initial positive project diagnostics with stronger, prespecified controls.

- **Function `bounded_enumeration`** ([line 26](../scripts/check_deadline_controls.py#L26)): Search globally in increasing cost, explicitly distinguishing resource bounds.
- **Function `lookahead_edit`** ([line 46](../scripts/check_deadline_controls.py#L46)): Greedily choose one- or two-base moves without requiring valid intermediate strings.
- **Function `edit_controls`** ([line 72](../scripts/check_deadline_controls.py#L72)): Check generic search and lookahead against the exact constrained algorithm.
- **Function `ambiguity_controls`** ([line 111](../scripts/check_deadline_controls.py#L111)): Compare to coupled pairwise endpoint intervals and audit heuristic certificates.
- **Function `timing_controls`** ([line 143](../scripts/check_deadline_controls.py#L143)): Replay identical variants after other fits finish, rotating benchmark order.
- **Function `main`** ([line 197](../scripts/check_deadline_controls.py#L197)): Run only after primary fits and checks have finished, preserving original receipts.

## `scripts/check_path_controls.py`

[Source](../scripts/check_path_controls.py)

Freeze, replay and verify stronger controls for measured RNA path acquisition.

- **Function `task_root`** ([line 29](../scripts/check_path_controls.py#L29)): Return the fresh result directory without touching historical runs.
- **Function `load_activity_table`** ([line 34](../scripts/check_path_controls.py#L34)): Read named activity fields by ordinal despite duplicate unused parquet columns.
- **Function `endpoint_pairs`** ([line 46](../scripts/check_path_controls.py#L46)): Select nontrivial endpoints by sequence hash on the largest eligible component.
- **Function `prepare`** ([line 65](../scripts/check_path_controls.py#L65)): Preserve the frozen plan, fetch unused assays and audit measured connectivity.
- **Function `sequence_basis`** ([line 144](../scripts/check_path_controls.py#L144)): Reproduce the original transductive sequence-only posterior representation.
- **Function `run_assay`** ([line 161](../scripts/check_path_controls.py#L161)): Run every frozen policy on one assay, preserving every purchased observation.
- **Function `aggregate`** ([line 257](../scripts/check_path_controls.py#L257)): Average RNG seeds within pairs, pairs within assays and assays equally.
- **Function `finish`** ([line 275](../scripts/check_path_controls.py#L275)): Verify trajectory certificates and summarize the untouched confirmation separately.
- **Function `main`** ([line 351](../scripts/check_path_controls.py#L351)): Execute one explicit stage without rerunning completed experiments.

## `scripts/check_ready.py`

[Source](../scripts/check_ready.py)

Verify the repo is ready to train on SSH (does not train). Checks CUDA, raw/processed data, featurized integrated bundle, and that ``train_kg.Bundle`` can load. Exits 0 if ready, 1 otherwise. Usage: python scripts/check_ready.py python scripts/check_ready.py --config configs/rna_interaction.yaml

- **Function `_ok`** ([line 23](../scripts/check_ready.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `_fail`** ([line 27](../scripts/check_ready.py#L27)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 32](../scripts/check_ready.py#L32)): No interface docstring; inspect the linked implementation.

## `scripts/check_shortcuts.py`

[Source](../scripts/check_shortcuts.py)

Shortcut sanity check for the matched negative-sampling schemes. Verifies that under the ``degree_and_type_matched`` regime, two cheap non-relational signals -- summed endpoint degree, and a same/cross RNA-type indicator -- carry no residual discriminative power between positive edges and sampled negatives. A high AUROC here means the negative sampler leaks a shortcut that any model (including a trivial one) could exploit instead of learning the interaction itself; re-run after any change to ``src/graph/splits.py`` or ``linkpred.degree_bin_*`` in the config. Usage: python scripts/check_shortcuts.py python scripts/check_shortcuts.py --scheme uniform

- **Function `_shortcut_pairs`** ([line 35](../scripts/check_shortcuts.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 55](../scripts/check_shortcuts.py#L55)): No interface docstring; inspect the linked implementation.

## `scripts/collect_deadline_evidence.py`

[Source](../scripts/collect_deadline_evidence.py)

Verify a downloaded experiment archive and its local score-consistency receipts.

- **Function `suite_receipt`** ([line 24](../scripts/collect_deadline_evidence.py#L24)): Read complete JUnit counts, including failures, errors and skips.
- **Function `score_checks`** ([line 30](../scripts/collect_deadline_evidence.py#L30)): Independently check mixture ranks and saved action-to-prediction correspondence.
- **Function `main`** ([line 68](../scripts/collect_deadline_evidence.py#L68)): Extract only a hash-verified archive inside the explicitly configured workspace path.

## `scripts/consolidate_presentation_results.py`

[Source](../scripts/consolidate_presentation_results.py)

Consolidate audited experiment artifacts into reproducible presentation data.

- **Function `read`** ([line 23](../scripts/consolidate_presentation_results.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `estimate`** ([line 27](../scripts/consolidate_presentation_results.py#L27)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 31](../scripts/consolidate_presentation_results.py#L31)): No interface docstring; inspect the linked implementation.

## `scripts/develop_rna_pairing.py`

[Source](../scripts/develop_rna_pairing.py)

Validation-led pairing development with a locked final-test selection manifest.

- **Function `suite_path`** ([line 41](../scripts/develop_rna_pairing.py#L41)): Resolve this independent development suite.
- **Function `trial_path`** ([line 46](../scripts/develop_rna_pairing.py#L46)): Resolve immutable trials, including all search conditions and initializations.
- **Function `cohort_pairs`** ([line 53](../scripts/develop_rna_pairing.py#L53)): Use evidence labels fixed before model fitting; exclude prediction-only positives.
- **Function `filter_primary_pairs`** ([line 67](../scripts/develop_rna_pairing.py#L67)): Retain each selected positive together with its original matched negative.
- **Function `feature_bank`** ([line 86](../scripts/develop_rna_pairing.py#L86)): Reload frozen full sequences and reference-linked arms, independent of labels.
- **Function `prepare`** ([line 92](../scripts/develop_rna_pairing.py#L92)): Freeze the new split and development features; keep test features uncomputed.
- **Function `diagnose`** ([line 155](../scripts/develop_rna_pairing.py#L155)): Screen train/validation only; this is development, not a reported test gain.
- **Function `load_development`** ([line 187](../scripts/develop_rna_pairing.py#L187)): Expose only development features to the optimizer; scale channels on training pairs.
- **Function `score`** ([line 202](../scripts/develop_rna_pairing.py#L202)): Score query batches independently with explicit aligned evidence rows.
- **Function `train`** ([line 213](../scripts/develop_rna_pairing.py#L213)): Run one immutable validation-selected trial without test inference.
- **Function `select`** ([line 287](../scripts/develop_rna_pairing.py#L287)): Lock validation-only search choices before constructing any final-test features.
- **Function `evaluate`** ([line 319](../scripts/develop_rna_pairing.py#L319)): Evaluate selected configurations once, with complete checkpoint and metric replay.
- **Function `main`** ([line 394](../scripts/develop_rna_pairing.py#L394)): Expose explicit development/selection/test stages without automatic test peeking.

## `scripts/download_data.py`

[Source](../scripts/download_data.py)

Download structured RNA-RNA interaction sources (no LLM, no scraping). We fetch: * NPInter v5 per-RNA-type interaction tables -- the source of RNA-RNA links. * Rfam ``family.txt`` -- used to categorize RNA nodes by family. NPInter serves files with a ``.gz`` suffix that are in fact ZIP archives, so we detect the container from the magic bytes (``PK`` = zip, ``\x1f\x8b`` = gzip) and extract the inner text file into ``data/raw/<source>/``. Usage: python scripts/download_data.py python scripts/download_data.py --only npinter python scripts/download_data.py --config configs/rna_interaction.yaml

- **Function `_download_bytes`** ([line 81](../scripts/download_data.py#L81)): GET a URL and return the raw body, or None after exhausting retries.
- **Function `_extract_to_text`** ([line 102](../scripts/download_data.py#L102)): Write decompressed text to ``dest_txt``. Handles ZIP archives (NPInter), gzip streams (Rfam), and plain text by inspecting the leading magic bytes.
- **Function `_fetch_source`** ([line 138](../scripts/download_data.py#L138)): Download every declared file for a source. Returns (ok_paths, failed_urls).
- **Function `main`** ([line 161](../scripts/download_data.py#L161)): No interface docstring; inspect the linked implementation.

## `scripts/execute_checkpoint_repair.py`

[Source](../scripts/execute_checkpoint_repair.py)

Retry failed checkpoint replays in isolated GPU processes, then reverify results.

- **Function `main`** ([line 21](../scripts/execute_checkpoint_repair.py#L21)): No interface docstring; inspect the linked implementation.

## `scripts/execute_gpu_pipelines.py`

[Source](../scripts/execute_gpu_pipelines.py)

Run independent smoke-to-training pipelines, preserving in-flight smoke workers.

- **Function `main`** ([line 22](../scripts/execute_gpu_pipelines.py#L22)): No interface docstring; inspect the linked implementation.

## `scripts/execute_graphgpt_width_repair.py`

[Source](../scripts/execute_graphgpt_width_repair.py)

Run token-width retries while preserving active large-model smoke workers.

- **Function `resume_scheduler`** ([line 22](../scripts/execute_graphgpt_width_repair.py#L22)): Resume only the exact recorded scheduler, never a reused process ID.
- **Function `main`** ([line 32](../scripts/execute_graphgpt_width_repair.py#L32)): No interface docstring; inspect the linked implementation.

## `scripts/execute_leaderboard_auxiliary.py`

[Source](../scripts/execute_leaderboard_auxiliary.py)

Run frozen CPU evaluation stages after their recorded dependencies complete.

- **Function `main`** ([line 23](../scripts/execute_leaderboard_auxiliary.py#L23)): No interface docstring; inspect the linked implementation.

## `scripts/execute_leaderboard_batch.py`

[Source](../scripts/execute_leaderboard_batch.py)

Freeze and execute one expanding batch without relabeling incomplete scope.

- **Function `main`** ([line 22](../scripts/execute_leaderboard_batch.py#L22)): No interface docstring; inspect the linked implementation.

## `scripts/execute_leaderboard_cache.py`

[Source](../scripts/execute_leaderboard_cache.py)

Prepare exact protocol caches concurrently, protected by per-cache locks.

- **Function `execute`** ([line 21](../scripts/execute_leaderboard_cache.py#L21)): Keep independent process logs and actual completion codes.
- **Function `main`** ([line 32](../scripts/execute_leaderboard_cache.py#L32)): No interface docstring; inspect the linked implementation.

## `scripts/execute_leaderboard_cpu.py`

[Source](../scripts/execute_leaderboard_cpu.py)

Schedule declared CPU-only author scorers independently of GPU training.

- **Function `execute`** ([line 23](../scripts/execute_leaderboard_cpu.py#L23)): Retain each command's completion status, timing and full console log.
- **Function `main`** ([line 38](../scripts/execute_leaderboard_cpu.py#L38)): No interface docstring; inspect the linked implementation.

## `scripts/execute_leaderboard_extension.py`

[Source](../scripts/execute_leaderboard_extension.py)

Run the frozen remaining variants serially, preserving failures per stage.

- **Function `main`** ([line 23](../scripts/execute_leaderboard_extension.py#L23)): No interface docstring; inspect the linked implementation.

## `scripts/execute_leaderboard_queue.py`

[Source](../scripts/execute_leaderboard_queue.py)

Serialize frozen experiment batches behind an explicitly named predecessor.

- **Function `main`** ([line 21](../scripts/execute_leaderboard_queue.py#L21)): No interface docstring; inspect the linked implementation.

## `scripts/execute_leaderboard_verification.py`

[Source](../scripts/execute_leaderboard_verification.py)

Persistently wait for the training plan, then verify actual result artifacts.

- **Function `terminal_state`** ([line 24](../scripts/execute_leaderboard_verification.py#L24)): Propagate recorded dependency failures so verification cannot wait forever.
- **Function `main`** ([line 39](../scripts/execute_leaderboard_verification.py#L39)): No interface docstring; inspect the linked implementation.

## `scripts/execute_meeting_matrix.py`

[Source](../scripts/execute_meeting_matrix.py)

Schedule the declared experiment matrix on idle SSH GPUs and record exits.

- **Function `prepare_protocol`** ([line 25](../scripts/execute_meeting_matrix.py#L25)): Prepare one uniquely owned protocol before GPU workers read it.
- **Function `available_gpus`** ([line 35](../scripts/execute_meeting_matrix.py#L35)): Use idle GPUs without stopping or reconfiguring existing processes.
- **Function `execute_jobs`** ([line 46](../scripts/execute_meeting_matrix.py#L46)): Run one process per GPU and retain the exact command and exit code.
- **Function `main`** ([line 90](../scripts/execute_meeting_matrix.py#L90)): No interface docstring; inspect the linked implementation.

## `scripts/execute_parallel_graphgpt.py`

[Source](../scripts/execute_parallel_graphgpt.py)

Admit independent GraphGPT protocols through one GPU scheduler after smoke gates.

- **Function `process_alive`** ([line 21](../scripts/execute_parallel_graphgpt.py#L21)): Zombie processes have released GPU resources and are terminal.
- **Function `ready_jobs`** ([line 27](../scripts/execute_parallel_graphgpt.py#L27)): Full protocols require all smoke outcomes for their own model to pass.
- **Function `main`** ([line 40](../scripts/execute_parallel_graphgpt.py#L40)): No interface docstring; inspect the linked implementation.

## `scripts/export_arm_training_demo.py`

[Source](../scripts/export_arm_training_demo.py)

Export deterministic held-out examples of the newly trained pairing heads.

- **Function `export`** ([line 24](../scripts/export_arm_training_demo.py#L24)): Use node hashes, independent of prediction outcomes, to select demo examples.
- **Function `main`** ([line 54](../scripts/export_arm_training_demo.py#L54)): Export compact coefficients without sequences or checkpoints.

## `scripts/export_rna_candidate_pilot.py`

[Source](../scripts/export_rna_candidate_pilot.py)

Turn frozen unlabeled predictions into explicitly provisional RNA hypotheses.

- **Function `pair_key`** ([line 26](../scripts/export_rna_candidate_pilot.py#L26)): Use an unordered key for undirected associations.
- **Function `eligible_pair`** ([line 31](../scripts/export_rna_candidate_pilot.py#L31)): Return an exclusion reason without treating a missing edge as a true negative.
- **Function `rank_candidates`** ([line 45](../scripts/export_rna_candidate_pilot.py#L45)): Keep a complete ranking and an explicitly diversity-limited reading list.
- **Function `export`** ([line 66](../scripts/export_rna_candidate_pilot.py#L66)): Reuse saved scores, audit identities and expose context without refitting.
- **Function `main`** ([line 170](../scripts/export_rna_candidate_pilot.py#L170)): Export a configuration-defined pilot without changing completed experiments.

## `scripts/extract_disease_features.py`

[Source](../scripts/extract_disease_features.py)

Extract disease-node text embeddings for the knowledge graph. Reads the disease nodes from ``data/processed/rna_interactions/nodes.tsv``, builds a short text per disease (name + Disease Ontology definition when the node is DO-grounded), embeds it with a biomedical text encoder (PubMedBERT), and writes: <out_dir>/disease_features.npy (D, H) aligned to disease_index.tsv <out_dir>/disease_index.tsv idx, node_id, doid, has_definition <out_dir>/disease_feature_coverage.json This is a no-op (writes empty artifacts) when the graph has no disease nodes, so it is safe to run on an RNA-only KG. Usage: python scripts/extract_disease_features.py

- **Function `_doid_from_node_id`** ([line 38](../scripts/extract_disease_features.py#L38)): Recover the DOID from a disease node key like ``disease::doid:DOID:5082``.
- **Function `_read_disease_nodes`** ([line 46](../scripts/extract_disease_features.py#L46)): No interface docstring; inspect the linked implementation.
- **Function `_disease_text`** ([line 60](../scripts/extract_disease_features.py#L60)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 71](../scripts/extract_disease_features.py#L71)): No interface docstring; inspect the linked implementation.

## `scripts/extract_integrated_embeddings.py`

[Source](../scripts/extract_integrated_embeddings.py)

Resume pooled frozen-encoder extraction without storing nucleotide tensors.

- **Function `main`** ([line 24](../scripts/extract_integrated_embeddings.py#L24)): Extract both treatments per RNA; publish a success receipt only after all rows pass.

## `scripts/extract_node_features.py`

[Source](../scripts/extract_node_features.py)

Extract RNA-FM node embeddings for the RNA-RNA knowledge graph. Reads data/processed/rna_interactions/nodes.tsv, resolves a sequence for each node (miRBase local, then RNAcentral), runs RNA-FM, and writes: <out_dir>/node_features.npy (N, 640) aligned to node_index.tsv <out_dir>/node_index.tsv idx, node_id, rna_type, has_sequence, seq_len <out_dir>/feature_coverage.json real vs fallback counts, by RNA type Usage: python scripts/extract_node_features.py python scripts/extract_node_features.py --config configs/rna_interaction.yaml

- **Function `_read_nodes`** ([line 45](../scripts/extract_node_features.py#L45)): Read RNA nodes only (disease nodes are featurized separately).
- **Function `main`** ([line 60](../scripts/extract_node_features.py#L60)): No interface docstring; inspect the linked implementation.

## `scripts/extract_rinalmo_compatible.py`

[Source](../scripts/extract_rinalmo_compatible.py)

Run the frozen extractor with the FlashAttention padding API adapter.

- **Function `main`** ([line 12](../scripts/extract_rinalmo_compatible.py#L12)): Retain the official kernels while accepting the added padding return value.

## `scripts/featurize_graph.py`

[Source](../scripts/featurize_graph.py)

Assemble the integrated, featurized ncRNA knowledge graph. Combines the graph topology with RNA-FM node embeddings, PubMedBERT disease-node embeddings (when the graph includes disease nodes), and relation embeddings into a single heterogeneous bundle under <out_dir>/integrated/, and writes a featurize_summary.json with link-type categories and connectivity stats. Bundle layout (integrated/): nodes.tsv node_id, name, node_kind, node_type, feat_row, degree edges.tsv node_a, node_b, edge_kind, relation_id, relation_index, interaction_class rna_features.npy (num_rna, rna_dim) -- feat_row for node_kind=rna rna_has_sequence.npy (num_rna,) float32 0/1 -- aligned to rna_features.npy rows, sourced from node_index.tsv's has_sequence column disease_features.npy (num_disease, dis_dim) -- feat_row for node_kind=disease relation_embeddings.npy (num_relations, rel_dim) relation_vocab.json manifest.json Prerequisites: extract_node_features.py, build_relation_embeddings.py, and (for disease-augmented graphs) extract_disease_features.py. Usage: python scripts/featurize_graph.py

- **Class `_UnionFind`** ([line 45](../scripts/featurize_graph.py#L45)): No interface docstring; inspect the linked implementation.
  - `_UnionFind.__init__` ([line 46](../scripts/featurize_graph.py#L46)): No interface docstring; inspect the linked implementation.
  - `_UnionFind.find` ([line 49](../scripts/featurize_graph.py#L49)): No interface docstring; inspect the linked implementation.
  - `_UnionFind.union` ([line 58](../scripts/featurize_graph.py#L58)): No interface docstring; inspect the linked implementation.
- **Function `_read_has_sequence`** ([line 64](../scripts/featurize_graph.py#L64)): Read node_index.tsv's has_sequence column, aligned by row position. node_index.tsv's ``idx`` column equals the row position in node_features.npy (both are written in the same node-iteration order by extract_node_features.py), so this array lines up 1:1 with rna_features.npy rows once copied by ``main()``.
- **Function `_assert_no_feature_contamination`** ([line 83](../scripts/featurize_graph.py#L83)): Guard against a stale hash-vector fallback (or an all-zero collision) leaking into a genuine RNA-FM row. Compares by exact byte content via a hash set, so this stays O(N) even at tens of thousands of rows (a naive N x M comparison would not).
- **Function `_component_stats`** ([line 114](../scripts/featurize_graph.py#L114)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 135](../scripts/featurize_graph.py#L135)): No interface docstring; inspect the linked implementation.
- **Function `_read_index`** ([line 294](../scripts/featurize_graph.py#L294)): No interface docstring; inspect the linked implementation.
- **Function `_read_json`** ([line 304](../scripts/featurize_graph.py#L304)): No interface docstring; inspect the linked implementation.
- **Function `_load_disease_features`** ([line 308](../scripts/featurize_graph.py#L308)): Return (disease_features, node_id->row) if present and non-empty, else (None, {}).

## `scripts/fetch_five_ideas_sources.py`

[Source](../scripts/fetch_five_ideas_sources.py)

Retrieve bounded primary inputs for the five-idea feasibility study.

- **Function `fetch_one`** ([line 23](../scripts/fetch_five_ideas_sources.py#L23)): Preserve failed attempts and accept only complete, bounded responses.
- **Function `main`** ([line 67](../scripts/fetch_five_ideas_sources.py#L67)): Fetch independent sources with an immutable input/config receipt.

## `scripts/fetch_followup_pilots.py`

[Source](../scripts/fetch_followup_pilots.py)

Fetch bounded source inventories for the November 11 RNA pilots.

- **Function `fetch_source`** ([line 22](../scripts/fetch_followup_pilots.py#L22)): Save a bounded response and its provenance, including failed attempts.
- **Function `main`** ([line 47](../scripts/fetch_followup_pilots.py#L47)): Download configured metadata and preserve the frozen plan/config.

## `scripts/fetch_ijcai_pilot_sources.py`

[Source](../scripts/fetch_ijcai_pilot_sources.py)

Fetch bounded public inputs for the November 9 five-idea falsification pilots.

- **Function `fetch`** ([line 22](../scripts/fetch_ijcai_pilot_sources.py#L22)): Download with a hard byte bound and preserve content hashes, including errors.
- **Function `main`** ([line 43](../scripts/fetch_ijcai_pilot_sources.py#L43)): No interface docstring; inspect the linked implementation.

## `scripts/fetch_new_directions.py`

[Source](../scripts/fetch_new_directions.py)

Fetch bounded experimental inputs for the five new RNA directions.

- **Function `download`** ([line 22](../scripts/fetch_new_directions.py#L22)): Preserve bounded public responses with source receipts and actual magic bytes.
- **Function `main`** ([line 48](../scripts/fetch_new_directions.py#L48)): Download direct tables and bounded RMDB assay assets without fitting models.

## `scripts/fetch_rna_pivot_sources.py`

[Source](../scripts/fetch_rna_pivot_sources.py)

Fetch bounded, provenance-tracked inputs for the five-direction screen.

- **Function `fetch_source`** ([line 23](../scripts/fetch_rna_pivot_sources.py#L23)): Persist bytes and an explicit receipt; retain unsuccessful attempts.
- **Function `main`** ([line 63](../scripts/fetch_rna_pivot_sources.py#L63)): Resolve the config, acquire independent sources and preserve run metadata.

## `scripts/finalize_ijcai_pilots.py`

[Source](../scripts/finalize_ijcai_pilots.py)

Recompute saved pilot metrics and export small receipts without raw datasets.

- **Function `read_json`** ([line 24](../scripts/finalize_ijcai_pilots.py#L24)): Read a completed result; absence is a failure rather than a fabricated default.
- **Function `sha256`** ([line 29](../scripts/finalize_ijcai_pilots.py#L29)): Hash artifacts without loading large raw sources into memory.
- **Function `main`** ([line 38](../scripts/finalize_ijcai_pilots.py#L38)): No interface docstring; inspect the linked implementation.

## `scripts/finalize_meeting_artifacts.py`

[Source](../scripts/finalize_meeting_artifacts.py)

Collect final reproducibility records and diagnostic checks without training.

- **Function `unified_replay`** ([line 30](../scripts/finalize_meeting_artifacts.py#L30)): Verify all three tasks from the same reloaded unified checkpoint.
- **Function `main`** ([line 61](../scripts/finalize_meeting_artifacts.py#L61)): No interface docstring; inspect the linked implementation.

## `scripts/finalize_reliable_discovery.py`

[Source](../scripts/finalize_reliable_discovery.py)

Consolidate original and stronger-control evidence without rewriting either study.

- **Function `finalize`** ([line 21](../scripts/finalize_reliable_discovery.py#L21)): Keep pilot successes visible while marking stronger claims unsupported.
- **Function `main`** ([line 81](../scripts/finalize_reliable_discovery.py#L81)): Publish the final evidence-linked assessment.

## `scripts/finish_deadline_tests.py`

[Source](../scripts/finish_deadline_tests.py)

Run stronger controls, final exact-checkout tests and the evidence export.

- **Function `main`** ([line 20](../scripts/finish_deadline_tests.py#L20)): Preserve primary results while checking the full final source inventory.

## `scripts/generate_project_handoff.py`

[Source](../scripts/generate_project_handoff.py)

Create one portable Markdown handoff and preserve small verified run receipts.

- **Function `read_json`** ([line 21](../scripts/generate_project_handoff.py#L21)): Read a required saved record rather than infer completion from logs.
- **Function `main`** ([line 26](../scripts/generate_project_handoff.py#L26)): Consolidate current state, recovery instructions and the complete note archive.

## `scripts/generate_resource_report.py`

[Source](../scripts/generate_resource_report.py)

Generate the Phase-E resource deliverables: KG schema spec, statistics tables, relation x evidence-tier cross-tabulation, feature coverage by RNA type and by evidence tier, a release-layout manifest, and a datasheet-style limitations section. This is a reporting script over already-built artifacts (graph, integrated feature bundle); it does not train anything and has no seed dependence. Usage: python scripts/generate_resource_report.py

- **Function `_read_tsv_column`** ([line 48](../scripts/generate_resource_report.py#L48)): No interface docstring; inspect the linked implementation.
- **Function `_node_has_sequence_map`** ([line 55](../scripts/generate_resource_report.py#L55)): No interface docstring; inspect the linked implementation.
- **Function `coverage_by_tier`** ([line 66](../scripts/generate_resource_report.py#L66)): evidence_tier -> {n_edges, both_encoded, exactly_one_encoded, neither_encoded} fractions, joining edges.tsv provenance with per-node sequence coverage.
- **Function `tier_node_overlap`** ([line 103](../scripts/generate_resource_report.py#L103)): Node-set overlap between two evidence tiers (D9 measurement). Reported as the fraction of tier_a's node population that also appears in tier_b, since the tiers differ hugely in size and a symmetric Jaccard would obscure that asymmetry.
- **Function `build_schema_spec`** ([line 137](../scripts/generate_resource_report.py#L137)): No interface docstring; inspect the linked implementation.
- **Function `build_limitations`** ([line 171](../scripts/generate_resource_report.py#L171)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 223](../scripts/generate_resource_report.py#L223)): No interface docstring; inspect the linked implementation.

## `scripts/inspect_rna_pivot_sources.py`

[Source](../scripts/inspect_rna_pivot_sources.py)

Inventory downloaded source objects before any predictive fit.

- **Function `zip_inventory`** ([line 23](../scripts/inspect_rna_pivot_sources.py#L23)): Inspect archive members without filesystem extraction or script execution.
- **Function `main`** ([line 35](../scripts/inspect_rna_pivot_sources.py#L35)): Save structured inventory, bibliographic corrections and source previews.

## `scripts/inventory_leaderboard_variants.py`

[Source](../scripts/inventory_leaderboard_variants.py)

Freeze every leaderboard entry and materialize bounded author source trees.

- **Function `parse_entries`** ([line 26](../scripts/inventory_leaderboard_variants.py#L26)): Retain every table row and its dataset, references and published values.
- **Function `repository_url`** ([line 56](../scripts/inventory_leaderboard_variants.py#L56)): Resolve a GitHub file/tree link to its immutable repository boundary.
- **Function `materialize`** ([line 66](../scripts/inventory_leaderboard_variants.py#L66)): Fetch repository metadata and selected code files without datasets/weights.
- **Function `main`** ([line 91](../scripts/inventory_leaderboard_variants.py#L91)): No interface docstring; inspect the linked implementation.

## `scripts/launch_deadline_tests.py`

[Source](../scripts/launch_deadline_tests.py)

Execute all five authorized project tests with durable evidence and bounded stages.

- **Function `checked`** ([line 23](../scripts/launch_deadline_tests.py#L23)): Preserve both successful and failed stage output.
- **Function `main`** ([line 30](../scripts/launch_deadline_tests.py#L30)): Run actual datasets after correctness checks, then verify and run the full suite.

## `scripts/launch_followup_pilots.py`

[Source](../scripts/launch_followup_pilots.py)

Start independent assay workers with persistent logs on the research server.

- **Function `main`** ([line 19](../scripts/launch_followup_pilots.py#L19)): Launch only configured tasks and leave their output in the run directory.

## `scripts/launch_method_tests.py`

[Source](../scripts/launch_method_tests.py)

Run correctness tests and all five GPU pilots with durable independent logs.

- **Function `checked`** ([line 22](../scripts/launch_method_tests.py#L22)): Run a stage while preserving its complete output on failure.
- **Function `main`** ([line 28](../scripts/launch_method_tests.py#L28)): Execute the frozen workflow, retaining all failed stage receipts.

## `scripts/launch_rna_pivot_diagnostics.py`

[Source](../scripts/launch_rna_pivot_diagnostics.py)

Detach a single bounded diagnostic job and preserve its launch record.

- **Function `main`** ([line 16](../scripts/launch_rna_pivot_diagnostics.py#L16)): Launch only after the CUDA smoke and refuse duplicate output directories.

## `scripts/measure_family_leakage.py`

[Source](../scripts/measure_family_leakage.py)

Measure miRNA seed-family leakage under the existing ``random`` edge split. For each seed, rebuilds exactly the same random split used by ``scripts/train_kg.py`` (same ``split_edges`` call) and reports: 1. how many test edges have >=1 endpoint whose seed-family (see ``src.graph.mirna_families``) also has a *different* member touched by a train edge (the operational definition of "this test edge could be solved by recognizing a near-duplicate seen in train"); 2. the RNA-FM embedding cosine-similarity distribution for within-family vs across-family miRNA node pairs (real-sequence nodes only); 3. the target-set Jaccard overlap distribution for within-family vs across-family miRNA node pairs (neighbors in the full graph). Writes ``results/runs/rna_rna_kg/family_leakage_measurement.json``. Usage: python scripts/measure_family_leakage.py --seeds 0 1 2 3 4

- **Function `_load_family_map`** ([line 43](../scripts/measure_family_leakage.py#L43)): No interface docstring; inspect the linked implementation.
- **Function `_rna_feature_matrix`** ([line 59](../scripts/measure_family_leakage.py#L59)): Full (n_nodes, dim) RNA-FM matrix aligned to global node indices.
- **Function `_has_real_sequence_global`** ([line 70](../scripts/measure_family_leakage.py#L70)): No interface docstring; inspect the linked implementation.
- **Function `_cosine`** ([line 79](../scripts/measure_family_leakage.py#L79)): No interface docstring; inspect the linked implementation.
- **Function `_percentiles`** ([line 86](../scripts/measure_family_leakage.py#L86)): No interface docstring; inspect the linked implementation.
- **Function `measure_split_leakage`** ([line 100](../scripts/measure_family_leakage.py#L100)): No interface docstring; inspect the linked implementation.
- **Function `measure_embedding_and_jaccard`** ([line 145](../scripts/measure_family_leakage.py#L145)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 202](../scripts/measure_family_leakage.py#L202)): No interface docstring; inspect the linked implementation.

## `scripts/measure_tier_pair_overlap.py`

[Source](../scripts/measure_tier_pair_overlap.py)

Measure node-pair-level evidence-tier overlap and identity redundancy. Re-parses the raw NPInter dumps (the shipped graph already collapses each pair to a single "best" evidence tier -- see ``src.graph.build._finalize_evidence`` -- so pair-level tier overlap can only be measured from the pre-collapse per-row tiers) and reports: 1. how many node pairs are recorded under more than one evidence tier across the raw rows, broken down by tier combination; 2. how many ``experimental_direct``/``literature_curated`` pairs would survive removing any pair that also appears under ``clip_anchored_prediction``; 3. reverse-edge duplication (the same ordered pair appearing in both directions across raw rows); 4. NONCODE transcript-vs-gene identifier redundancy in the *shipped* graph (same interaction represented under both a gene and one of its transcript ids). Does NOT modify the shipped graph. Writes ``results/runs/rna_rna_kg/tier_pair_overlap.json``. Usage: python scripts/measure_tier_pair_overlap.py

- **Function `_read_graph_edges`** ([line 52](../scripts/measure_tier_pair_overlap.py#L52)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 62](../scripts/measure_tier_pair_overlap.py#L62)): No interface docstring; inspect the linked implementation.

## `scripts/meeting_preflight.py`

[Source](../scripts/meeting_preflight.py)

Inspect remote experiment prerequisites without launching training.

- **Function `inspect_url`** ([line 16](../scripts/meeting_preflight.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 28](../scripts/meeting_preflight.py#L28)): No interface docstring; inspect the linked implementation.

## `scripts/meeting_sequence_sources.py`

[Source](../scripts/meeting_sequence_sources.py)

Retrieve RNA sequence references for a fresh, auditable RNA-FM bundle.

- **Function `main`** ([line 17](../scripts/meeting_sequence_sources.py#L17)): No interface docstring; inspect the linked implementation.

## `scripts/package_deadline_tests.py`

[Source](../scripts/package_deadline_tests.py)

Export bounded verification evidence without raw sequences or fitted model weights.

- **Function `main`** ([line 18](../scripts/package_deadline_tests.py#L18)): Package only an explicitly verified and fully tested run.

## `scripts/package_final_project.py`

[Source](../scripts/package_final_project.py)

Package the reviewed course deliverables and a compact source snapshot.

- **Function `digest`** ([line 23](../scripts/package_final_project.py#L23)): Fingerprint the bytes included in the submission.
- **Function `package`** ([line 28](../scripts/package_final_project.py#L28)): Create a whitelist-only ZIP and verify every member after writing it.
- **Function `main`** ([line 103](../scripts/package_final_project.py#L103)): Create the final submission archive from YAML-defined locations.

## `scripts/package_followup_evidence.py`

[Source](../scripts/package_followup_evidence.py)

Package compact experiment receipts without copying raw data or model weights.

- **Function `main`** ([line 20](../scripts/package_followup_evidence.py#L20)): Preserve small reports, source versions and hashes for remote large artifacts.

## `scripts/package_method_tests.py`

[Source](../scripts/package_method_tests.py)

Package small method-test evidence without sequences, embeddings or checkpoints.

- **Function `main`** ([line 20](../scripts/package_method_tests.py#L20)): Create an explicitly bounded evidence archive for a completed run.

## `scripts/package_overleaf.py`

[Source](../scripts/package_overleaf.py)

Package the final report's complete self-contained Overleaf source.

- **Function `main`** ([line 17](../scripts/package_overleaf.py#L17)): Bundle all LaTeX dependencies, figures and a compiled reference PDF.

## `scripts/package_reliable_discovery.py`

[Source](../scripts/package_reliable_discovery.py)

Package verified pilot evidence without copying raw tables or feature matrices.

- **Function `package`** ([line 21](../scripts/package_reliable_discovery.py#L21)): Export source-code snapshots, predictions, simulator receipts and audit results.
- **Function `main`** ([line 66](../scripts/package_reliable_discovery.py#L66)): Package the completed configured suite.

## `scripts/plot_kg_overview.py`

[Source](../scripts/plot_kg_overview.py)

Draw a slide-ready overview of the RNA-RNA knowledge graph.

- **Function `_load_graph`** ([line 35](../scripts/plot_kg_overview.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `_community_centers`** ([line 45](../scripts/plot_kg_overview.py#L45)): No interface docstring; inspect the linked implementation.
- **Function `_layout_community`** ([line 69](../scripts/plot_kg_overview.py#L69)): No interface docstring; inspect the linked implementation.
- **Function `_layout`** ([line 86](../scripts/plot_kg_overview.py#L86)): No interface docstring; inspect the linked implementation.
- **Function `draw`** ([line 125](../scripts/plot_kg_overview.py#L125)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 188](../scripts/plot_kg_overview.py#L188)): No interface docstring; inspect the linked implementation.

## `scripts/plot_reliable_discovery_final.py`

[Source](../scripts/plot_reliable_discovery_final.py)

Plot original and stronger-control results together for an honest final figure.

- **Function `rows`** ([line 20](../scripts/plot_reliable_discovery_final.py#L20)): Read exported metrics without recomputing or selecting any model.
- **Function `main`** ([line 26](../scripts/plot_reliable_discovery_final.py#L26)): Plot fixed primary methods and the stronger verification controls.

## `scripts/prepare_followup_pilots.py`

[Source](../scripts/prepare_followup_pilots.py)

Build frozen, measured assay cohorts for compact follow-up pilots.

- **Function `write_json`** ([line 24](../scripts/prepare_followup_pilots.py#L24)): Persist a deterministic, human-readable run receipt.
- **Function `hash_file`** ([line 29](../scripts/prepare_followup_pilots.py#L29)): Hash a source without loading large artifacts into memory.
- **Function `make_splits`** ([line 38](../scripts/prepare_followup_pilots.py#L38)): Keep independent groups and exact duplicate sequences out of different splits.
- **Function `prepare_splicing`** ([line 51](../scripts/prepare_followup_pilots.py#L51)): Join source indices to unsmoothed, sorting-corrected observed bin distributions.
- **Function `prepare_decay`** ([line 127](../scripts/prepare_followup_pilots.py#L127)): Construct early-time training targets with source spike-in normalization.
- **Function `prepare_frameshift`** ([line 182](../scripts/prepare_followup_pilots.py#L182)): Build measured variant/reference pairs while keeping parent events disjoint.
- **Function `main`** ([line 236](../scripts/prepare_followup_pilots.py#L236)): Prepare eligible cohorts and preserve actual input/code hashes.

## `scripts/prepare_integrated_ncrna.py`

[Source](../scripts/prepare_integrated_ncrna.py)

Audit source evidence and freeze disease publication partitions before training.

- **Function `alias_candidates`** ([line 29](../scripts/prepare_integrated_ncrna.py#L29)): Preserve ambiguous aliases; callers must require one compatible RNA identifier.
- **Function `match_rna`** ([line 59](../scripts/prepare_integrated_ncrna.py#L59)): Require one consistent same-type mapping across all supplied identifiers.
- **Function `prepare`** ([line 70](../scripts/prepare_integrated_ncrna.py#L70)): Write immutable source assertions, mapped graph, split receipt and feasibility gate.
- **Function `main`** ([line 224](../scripts/prepare_integrated_ncrna.py#L224)): Run the config-defined source audit; failure leaves an explicit status.

## `scripts/prepare_integrated_study.py`

[Source](../scripts/prepare_integrated_study.py)

Freeze training-only probe supervision and disease candidates before development.

- **Function `load_path_index`** ([line 24](../scripts/prepare_integrated_study.py#L24)): Construct context using only publication witnesses permitted by the frozen split.
- **Function `prepare`** ([line 36](../scripts/prepare_integrated_study.py#L36)): Publish no metrics; target labels are used only for splitting and filtering candidates.
- **Function `cache_paths`** ([line 75](../scripts/prepare_integrated_study.py#L75)): Cache feature-only candidate paths once for all methods and both held-out phases.
- **Function `main`** ([line 94](../scripts/prepare_integrated_study.py#L94)): Prepare deterministic source-controlled study inputs or one path-cache partition.

## `scripts/prepare_meeting.py`

[Source](../scripts/prepare_meeting.py)

Download versioned meeting sources; preserve source failures and hashes.

- **Function `download`** ([line 24](../scripts/prepare_meeting.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 60](../scripts/prepare_meeting.py#L60)): No interface docstring; inspect the linked implementation.

## `scripts/prepare_reliable_discovery.py`

[Source](../scripts/prepare_reliable_discovery.py)

Freeze an alias-aware, publication-separated RNA discovery pilot dataset.

- **Function `resolve_endpoint`** ([line 30](../scripts/prepare_reliable_discovery.py#L30)): Prefer accessions; names cannot override a missing/conflicting accession match.
- **Function `prepare`** ([line 42](../scripts/prepare_reliable_discovery.py#L42)): Create a new dataset and fail explicit gates without rewriting old studies.
- **Function `main`** ([line 219](../scripts/prepare_reliable_discovery.py#L219)): Prepare the configured immutable discovery suite.

## `scripts/prepare_rna_pivot_diagnostics.py`

[Source](../scripts/prepare_rna_pivot_diagnostics.py)

Prepare real-data diagnostics without silently changing their claim scope.

- **Function `partition`** ([line 28](../scripts/prepare_rna_pivot_diagnostics.py#L28)): Assign an entire barcode deterministically, independently of its contents.
- **Function `contact_records`** ([line 34](../scripts/prepare_rna_pivot_diagnostics.py#L34)): Stream full clusters and retain a conservative annotation projection.
- **Function `prepare_contacts`** ([line 47](../scripts/prepare_rna_pivot_diagnostics.py#L47)): Choose vocabulary on training clusters and save exact categorical counts.
- **Function `read_profile`** ([line 75](../scripts/prepare_rna_pivot_diagnostics.py#L75)): Read unsmoothed background-corrected rates with depth-based QC.
- **Function `prepare_folding`** ([line 89](../scripts/prepare_rna_pivot_diagnostics.py#L89)): Build next-length forecasts with disjoint target lengths and replicates.
- **Function `main`** ([line 140](../scripts/prepare_rna_pivot_diagnostics.py#L140)): Save diagnostic arrays, exact input hashes and scope limits.

## `scripts/queue_bounded_smokes.py`

[Source](../scripts/queue_bounded_smokes.py)

Restart heavy smoke attempts with bounded checks while preserving full training.

- **Function `command_line`** ([line 23](../scripts/queue_bounded_smokes.py#L23)): Read actual arguments before signaling a previously recorded process.
- **Function `main`** ([line 28](../scripts/queue_bounded_smokes.py#L28)): No interface docstring; inspect the linked implementation.

## `scripts/queue_checkpoint_repair.py`

[Source](../scripts/queue_checkpoint_repair.py)

Freeze replay-only repairs and preserve all prior verification evidence.

- **Function `main`** ([line 18](../scripts/queue_checkpoint_repair.py#L18)): No interface docstring; inspect the linked implementation.

## `scripts/queue_gpu_pipelines.py`

[Source](../scripts/queue_gpu_pipelines.py)

Migrate batch-wide gates to independent same-GPU smoke/full experiment pipelines.

- **Function `main`** ([line 20](../scripts/queue_gpu_pipelines.py#L20)): No interface docstring; inspect the linked implementation.

## `scripts/queue_graphgpt_width_repair.py`

[Source](../scripts/queue_graphgpt_width_repair.py)

Freeze both tokenizer-width retries and attach final verification to them.

- **Function `main`** ([line 21](../scripts/queue_graphgpt_width_repair.py#L21)): No interface docstring; inspect the linked implementation.

## `scripts/queue_leaderboard_remaining.py`

[Source](../scripts/queue_leaderboard_remaining.py)

Freeze and detach the remaining RNA/PPI experiments and their final verification.

- **Function `main`** ([line 28](../scripts/queue_leaderboard_remaining.py#L28)): No interface docstring; inspect the linked implementation.

## `scripts/queue_parallel_graphgpt.py`

[Source](../scripts/queue_parallel_graphgpt.py)

Replace waiting admission controllers with one queue while keeping their workers.

- **Function `main`** ([line 23](../scripts/queue_parallel_graphgpt.py#L23)): No interface docstring; inspect the linked implementation.

## `scripts/queue_protein_context_transfer.py`

[Source](../scripts/queue_protein_context_transfer.py)

Schedule independent smoke-to-training jobs, then automatically verify all runs.

- **Function `idle_gpus`** ([line 23](../scripts/queue_protein_context_transfer.py#L23)): Inspect GPU occupancy before assigning a new process.
- **Function `dependency_state`** ([line 35](../scripts/queue_protein_context_transfer.py#L35)): A failed teacher blocks only its dependent students.
- **Function `main`** ([line 46](../scripts/queue_protein_context_transfer.py#L46)): Keep jobs detached from SSH and execute final verification after training.

## `scripts/queue_protein_context_transfer_v2.py`

[Source](../scripts/queue_protein_context_transfer_v2.py)

Versioned scheduler using the numerically robust, saved-prediction verifier.

- **Function `idle_gpus`** ([line 23](../scripts/queue_protein_context_transfer_v2.py#L23)): Inspect GPU occupancy before assigning a new process.
- **Function `dependency_state`** ([line 35](../scripts/queue_protein_context_transfer_v2.py#L35)): A failed teacher blocks only its dependent students.
- **Function `main`** ([line 46](../scripts/queue_protein_context_transfer_v2.py#L46)): Keep jobs detached from SSH and execute final verification after training.

## `scripts/queue_protein_residual.py`

[Source](../scripts/queue_protein_residual.py)

Parallel CPU caches, independent per-GPU smoke/full jobs, then final verification.

- **Function `main`** ([line 24](../scripts/queue_protein_residual.py#L24)): Detach safely from SSH; each job starts training after its own smoke.

## `scripts/queue_reliable_discovery.py`

[Source](../scripts/queue_reliable_discovery.py)

Detached multi-GPU controller with fixed execution hashes and exit receipts.

- **Function `controller`** ([line 23](../scripts/queue_reliable_discovery.py#L23)): Wait for GPU processes, recording failures before any claim report is generated.
- **Function `main`** ([line 67](../scripts/queue_reliable_discovery.py#L67)): Launch the complete controller detached from SSH or run its foreground body.

## `scripts/queue_rna_pairing.py`

[Source](../scripts/queue_rna_pairing.py)

Bounded validation-only development, locked selection, then final evaluation.

- **Function `main`** ([line 24](../scripts/queue_rna_pairing.py#L24)): No test is opened when either validation-development gate fails.

## `scripts/repair_leaderboard_queue.py`

[Source](../scripts/repair_leaderboard_queue.py)

Reconnect an OOM-stopped batch without changing completed or active experiments.

- **Function `main`** ([line 22](../scripts/repair_leaderboard_queue.py#L22)): No interface docstring; inspect the linked implementation.

## `scripts/repair_rinalmo_extraction.py`

[Source](../scripts/repair_rinalmo_extraction.py)

Preserve failed attempts and run one repaired RiNALMo shard smoke-to-full.

- **Function `main`** ([line 20](../scripts/repair_rinalmo_extraction.py#L20)): Record each bounded attempt without replacing old failure receipts.

## `scripts/replay_leaderboard_checkpoints.py`

[Source](../scripts/replay_leaderboard_checkpoints.py)

Reload frozen adapters and compare checkpoint scores with saved predictions.

- **Function `score_probe_batches`** ([line 28](../scripts/replay_leaderboard_checkpoints.py#L28)): Replay the original candidate batches, retaining only requested probe scores.
- **Function `replay`** ([line 46](../scripts/replay_leaderboard_checkpoints.py#L46)): Reconstruct the saved inference stages without retraining or selecting tests.
- **Function `main`** ([line 121](../scripts/replay_leaderboard_checkpoints.py#L121)): No interface docstring; inspect the linked implementation.

## `scripts/report_links.py`

[Source](../scripts/report_links.py)

Report the RNA-RNA links found in the knowledge graph. Loads the built graph, computes counts/hubs/components, and writes ``results/runs/<run>/summary.json`` plus a human-readable ``links_report.txt``. If RNA-RNA links are sparse (below ``report.small_sample_threshold``) the report suggests expanding NPInter coverage. When ``fallback_disease.enabled`` is set, optional disease edges can be folded in (disabled by default). Usage: python scripts/report_links.py python scripts/report_links.py --config configs/rna_interaction.yaml

- **Function `_write_report`** ([line 32](../scripts/report_links.py#L32)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 80](../scripts/report_links.py#L80)): No interface docstring; inspect the linked implementation.

## `scripts/report_meeting_results.py`

[Source](../scripts/report_meeting_results.py)

Generate meeting answers, scientific figures and an inline-data review canvas.

- **Function `estimate`** ([line 22](../scripts/report_meeting_results.py#L22)): Format the mean and sample standard deviation across the three seeds.
- **Function `write_table`** ([line 28](../scripts/report_meeting_results.py#L28)): Render an escaped, portable HTML table for the exported report.
- **Function `main`** ([line 33](../scripts/report_meeting_results.py#L33)): No interface docstring; inspect the linked implementation.

## `scripts/report_reliable_discovery.py`

[Source](../scripts/report_reliable_discovery.py)

Audit pilot predictions, contrast locked claims and report all failed gates.

- **Function `interval`** ([line 31](../scripts/report_reliable_discovery.py#L31)): Descriptive run-resampling interval; overlapping partitions are not independent.
- **Function `write_csv`** ([line 43](../scripts/report_reliable_discovery.py#L43)): Save flat machine-readable metrics without dropping any row.
- **Function `duplicate_stress`** ([line 53](../scripts/report_reliable_discovery.py#L53)): Compare saved-event pooling and actual objective gradients under record copying.
- **Function `group_bootstrap`** ([line 78](../scripts/report_reliable_discovery.py#L78)): Bootstrap paired positive/unlabeled blocks by held-out publication component.
- **Function `report`** ([line 96](../scripts/report_reliable_discovery.py#L96)): Recompute metrics from artifacts and classify the three predeclared pilot claims.
- **Function `main`** ([line 282](../scripts/report_reliable_discovery.py#L282)): Generate evidence-linked results and claim decisions.

## `scripts/report_rna_cold_training.py`

[Source](../scripts/report_rna_cold_training.py)

Outcome-neutral audit/report for the fixed label/masking factorial study.

- **Function `audit`** ([line 28](../scripts/report_rna_cold_training.py#L28)): Trace choices and every published metric back to frozen score artifacts.
- **Function `write_csv`** ([line 112](../scripts/report_rna_cold_training.py#L112)): Export finite compact tables of observed outcomes.
- **Function `figure`** ([line 118](../scripts/report_rna_cold_training.py#L118)): Generate an outcome-neutral static figure for the project presentation.
- **Function `text_report`** ([line 145](../scripts/report_rna_cold_training.py#L145)): Preserve failure or success with the fixed primary configuration and scope.
- **Function `main`** ([line 191](../scripts/report_rna_cold_training.py#L191)): Export a report after a completed run or recorded development stop.

## `scripts/report_rna_encoder_comparison.py`

[Source](../scripts/report_rna_encoder_comparison.py)

Audit saved encoder predictions and export the complete comparison report.

- **Function `reference_ap`** ([line 29](../scripts/report_rna_encoder_comparison.py#L29)): Calculate AP at distinct score thresholds, including complete tie groups.
- **Function `audit`** ([line 41](../scripts/report_rna_encoder_comparison.py#L41)): Re-derive metrics and enforce protocol, checkpoint and receipt provenance.
- **Function `report`** ([line 93](../scripts/report_rna_encoder_comparison.py#L93)): Write all outcomes, uncertainty, baseline reproduction and scientific limits.
- **Function `main`** ([line 163](../scripts/report_rna_encoder_comparison.py#L163)): Audit first; write a report only from completed, verified artifacts.

## `scripts/report_rna_pairing.py`

[Source](../scripts/report_rna_pairing.py)

Audit fixed outcomes and export a reproducible semester-project result package.

- **Function `validation_threshold`** ([line 29](../scripts/report_rna_pairing.py#L29)): Choose an F1 threshold exclusively from validation, without test-label input.
- **Function `evidence_masks`** ([line 37](../scripts/report_rna_pairing.py#L37)): Join source evidence to observed positive pairs using stable IDs only.
- **Function `audit`** ([line 51](../scripts/report_rna_pairing.py#L51)): Recompute saved metrics, validate source hashes and check every search trial.
- **Function `write_csv`** ([line 150](../scripts/report_rna_pairing.py#L150)): Export small versionable result tables.
- **Function `figure`** ([line 156](../scripts/report_rna_pairing.py#L156)): Generate a standalone scientific figure suitable for a project presentation.
- **Function `report_text`** ([line 187](../scripts/report_rna_pairing.py#L187)): Describe the frozen winner without switching to a better secondary test variant.
- **Function `main`** ([line 233](../scripts/report_rna_pairing.py#L233)): Export measured outcomes only; perform no further fitting or model selection.

## `scripts/report_rna_pairing_ensemble.py`

[Source](../scripts/report_rna_pairing_ensemble.py)

Recompute fixed ensemble outcomes and package the exploratory follow-up.

- **Function `audit`** ([line 30](../scripts/report_rna_pairing_ensemble.py#L30)): Verify immutable selection, all predictions, model hashes and CPU agreement.
- **Function `write_csv`** ([line 90](../scripts/report_rna_pairing_ensemble.py#L90)): Export compact measured-result tables.
- **Function `figure`** ([line 96](../scripts/report_rna_pairing_ensemble.py#L96)): Plot measured outcomes without hiding an unsuccessful follow-up.
- **Function `report_text`** ([line 128](../scripts/report_rna_pairing_ensemble.py#L128)): Report primary and secondary outcomes with their correct evidence strength.
- **Function `main`** ([line 162](../scripts/report_rna_pairing_ensemble.py#L162)): Export outcome-neutral audit artifacts after the one bounded evaluation.

## `scripts/rna_pairing_families.py`

[Source](../scripts/rna_pairing_families.py)

Strong model-family references selected before final-test feature construction.

- **Function `tree_path`** ([line 32](../scripts/rna_pairing_families.py#L32)): Keep standard tree reference trials separate from the neural trials.
- **Function `classifier_inputs`** ([line 37](../scripts/rna_pairing_families.py#L37)): Use symmetric RNA-FM/unary pair features and the identical pairing channels.
- **Function `tree_train`** ([line 43](../scripts/rna_pairing_families.py#L43)): Fit a fixed strong reference using train labels and validation selection only.
- **Function `select_families`** ([line 76](../scripts/rna_pairing_families.py#L76)): Select strongest controls and genuine candidate, before any test predictions.
- **Function `evaluate_families`** ([line 109](../scripts/rna_pairing_families.py#L109)): Evaluate frozen family choices and replay the actual serialized estimators.
- **Function `bootstrap_intervals`** ([line 188](../scripts/rna_pairing_families.py#L188)): Resample cold query-head clusters with each positive/negative block together.
- **Function `queue`** ([line 212](../scripts/rna_pairing_families.py#L212)): Run the common bounded family search, then lock and evaluate once.
- **Function `main`** ([line 264](../scripts/rna_pairing_families.py#L264)): Use separately hashed family-development decisions without modifying v1 sources.

## `scripts/run_arm_training.py`

[Source](../scripts/run_arm_training.py)

Fit and evaluate query-shared mature-arm stress training with locked controls.

- **Function `digest`** ([line 30](../scripts/run_arm_training.py#L30)): Fingerprint evidence and immutable experiment inputs.
- **Function `write_json`** ([line 38](../scripts/run_arm_training.py#L38)): Write strict, finite experiment receipts.
- **Function `build_query_cohort`** ([line 43](../scripts/run_arm_training.py#L43)): Orient and deterministically cap eligible queries without using scores.
- **Function `prepare`** ([line 80](../scripts/run_arm_training.py#L80)): Audit split isolation and save training-only-normalized features.
- **Function `make_model`** ([line 140](../scripts/run_arm_training.py#L140)): Create each comparator from the same architecture and initial seed.
- **Function `phase_curve`** ([line 145](../scripts/run_arm_training.py#L145)): Use zero evidence in both policies for the no-pairing control.
- **Function `query_objective`** ([line 153](../scripts/run_arm_training.py#L153)): Average per-query losses with one mixture shared by its complete candidate list.
- **Function `evaluate`** ([line 166](../scripts/run_arm_training.py#L166)): Evaluate ordinary and midpoint policies plus the exact shared stress objective.
- **Function `trial_name`** ([line 185](../scripts/run_arm_training.py#L185)): Stable file identifier for one prespecified fit.
- **Function `fit`** ([line 190](../scripts/run_arm_training.py#L190)): Fit one trial, selecting checkpoints with validation data only.
- **Function `select`** ([line 236](../scripts/run_arm_training.py#L236)): Lock every setting and the strongest validation comparator before test scoring.
- **Function `bootstrap_difference`** ([line 263](../scripts/run_arm_training.py#L263)): Resample query relation components, pairing the same blocks across all seeds.
- **Function `finish`** ([line 274](../scripts/run_arm_training.py#L274)): Replay locked checkpoints and report every comparator, including failed gates.
- **Function `main`** ([line 336](../scripts/run_arm_training.py#L336)): Prepare inputs, fit one trial, lock validation selection or evaluate results.

## `scripts/run_deadline_tests.py`

[Source](../scripts/run_deadline_tests.py)

Run five bounded algorithmic and measured-assay project evaluations.

- **Function `digest`** ([line 35](../scripts/run_deadline_tests.py#L35)): Stream SHA256 without loading large assay matrices into memory.
- **Function `write_json`** ([line 44](../scripts/run_deadline_tests.py#L44)): Persist finite human-readable evidence.
- **Function `ordered_ids`** ([line 49](../scripts/run_deadline_tests.py#L49)): Select deterministic RNA cohorts without consulting any outcome.
- **Function `load_bank`** ([line 54](../scripts/run_deadline_tests.py#L54)): Load existing real sequence order and index all mapped canonical motifs.
- **Function `run_edit`** ([line 62](../scripts/run_deadline_tests.py#L62)): Compare exact constrained motif removal with strong restricted/greedy controls.
- **Function `run_ambiguity`** ([line 134](../scripts/run_deadline_tests.py#L134)): Compute exact shared-arm mixture sensitivity using fixed sequence-only scores.
- **Function `equal_mass_cuts`** ([line 183](../scripts/run_deadline_tests.py#L183)): Choose valid contiguous cuts near equal training mass, without duplicate edges.
- **Function `bin_metric`** ([line 193](../scripts/run_deadline_tests.py#L193)): Evaluate raw information loss and corrected ordinal histogram displacement.
- **Function `run_bins`** ([line 203](../scripts/run_deadline_tests.py#L203)): Optimize and evaluate contiguous reporter partitions with train-only templates.
- **Function `delta_hash`** ([line 270](../scripts/run_deadline_tests.py#L270)): Hash ordered variant deltas independently of Python set iteration order.
- **Function `run_incremental`** ([line 275](../scripts/run_deadline_tests.py#L275)): Check every mutation delta and benchmark against two competent scan controls.
- **Function `group_folds`** ([line 341](../scripts/run_deadline_tests.py#L341)): Construct outcome-blind OOF cohorts with complete design groups held out.
- **Function `downstream_model`** ([line 353](../scripts/run_deadline_tests.py#L353)): Create an equally budgeted action-specific endpoint predictor.
- **Function `fit_weighted`** ([line 362](../scripts/run_deadline_tests.py#L362)): Fit sklearn pipelines and regressors with equal total group weight.
- **Function `bootstrap_gain`** ([line 371](../scripts/run_deadline_tests.py#L371)): Conditionally resample design-group MAE differences, averaging seed errors first.
- **Function `run_decay`** ([line 381](../scripts/run_deadline_tests.py#L381)): Learn an action-loss policy from group-disjoint OOF errors and lock on validation.
- **Function `initialize`** ([line 558](../scripts/run_deadline_tests.py#L558)): Freeze code/config hashes and receipts before evaluating any new task.
- **Function `main`** ([line 578](../scripts/run_deadline_tests.py#L578)): Run one configured task, preserving completed outcomes.

## `scripts/run_final_project.py`

[Source](../scripts/run_final_project.py)

Replay selected RNA checkpoints and measure mature-arm ranking sensitivity.

- **Function `digest`** ([line 29](../scripts/run_final_project.py#L29)): Hash an input without loading a large file at once.
- **Function `write_json`** ([line 38](../scripts/run_final_project.py#L38)): Serialize experiment receipts with strict finite numeric values.
- **Function `ordered_nodes`** ([line 43](../scripts/run_final_project.py#L43)): Choose nodes without using labels, model scores or arm composition.
- **Function `run`** ([line 48](../scripts/run_final_project.py#L48)): Run an outcome-free frozen-model sensitivity study with direct replay.
- **Function `main`** ([line 217](../scripts/run_final_project.py#L217)): Run the frozen final-project analysis from YAML.

## `scripts/run_followup_pilots.py`

[Source](../scripts/run_followup_pilots.py)

Fit bounded, source-separated distribution and dynamics pilot comparisons.

- **Function `assay_metrics`** ([line 30](../scripts/run_followup_pilots.py#L30)): Evaluate only observable assay outcomes, averaging independent groups equally.
- **Function `selection_score`** ([line 50](../scripts/run_followup_pilots.py#L50)): Select fits using the frozen validation endpoint only.
- **Function `make_model`** ([line 55](../scripts/run_followup_pilots.py#L55)): Instantiate the declared compact prototype or matched neural control.
- **Function `run_task`** ([line 64](../scripts/run_followup_pilots.py#L64)): Train and retain checkpoints, all hyperparameter fits and final predictions.
- **Function `run_classical`** ([line 190](../scripts/run_followup_pilots.py#L190)): Check elementary controls before investing in expensive published comparisons.
- **Function `main`** ([line 218](../scripts/run_followup_pilots.py#L218)): Run a configured task with three independent initialization seeds.

## `scripts/run_ijcai_pilots.py`

[Source](../scripts/run_ijcai_pilots.py)

Run bounded falsification probes, keeping feasibility distinct from novelty.

- **Function `write_json`** ([line 35](../scripts/run_ijcai_pilots.py#L35)): Reject nonfinite output rather than silently writing invalid JSON.
- **Function `digest`** ([line 40](../scripts/run_ijcai_pilots.py#L40)): Hash source and input artifacts in bounded memory.
- **Function `repair_probe`** ([line 49](../scripts/run_ijcai_pilots.py#L49)): Controlled mapping errors on a real graph with exact convex-model replay.
- **Function `fasta_records`** ([line 125](../scripts/run_ijcai_pilots.py#L125)): Read benchmark FASTA without confusing descriptions with sequence lines.
- **Function `search_probe`** ([line 142](../scripts/run_ijcai_pilots.py#L142)): Test sound pruning and actual runtime on unmodified real RNA sequences.
- **Function `folds_probe`** ([line 189](../scripts/run_ijcai_pilots.py#L189)): Evaluate exact score-level-set feasibility and ambiguity on real references.
- **Function `library_probe`** ([line 232](../scripts/run_ijcai_pilots.py#L232)): Audit actual assay availability and separately stress ordinary joint calibration.
- **Function `chemistry_probe`** ([line 255](../scripts/run_ijcai_pilots.py#L255)): Fit shared edit contrasts with patent-family and exact-scaffold exclusions.
- **Function `main`** ([line 359](../scripts/run_ijcai_pilots.py#L359)): No interface docstring; inspect the linked implementation.

## `scripts/run_integrated_gpu_job.py`

[Source](../scripts/run_integrated_gpu_job.py)

Per-device smoke-to-full transitions with durable locks and exit records.

- **Function `execute`** ([line 19](../scripts/run_integrated_gpu_job.py#L19)): A passed smoke starts its own full run without waiting for other devices.
- **Function `main`** ([line 56](../scripts/run_integrated_gpu_job.py#L56)): Run one reserved GPU job.

## `scripts/run_integrated_pipeline.py`

[Source](../scripts/run_integrated_pipeline.py)

Detached, resumable dependency queue for the approved integrated ncRNA study.

- **Function `merge_embeddings`** ([line 27](../scripts/run_integrated_pipeline.py#L27)): Reassemble interleaved extraction shards into the exact frozen RNA order.
- **Function `select_encoder`** ([line 56](../scripts/run_integrated_pipeline.py#L56)): Choose only from GraphSAGE validation, using the declared practical-tie rule.
- **Function `select_disease`** ([line 74](../scripts/run_integrated_pipeline.py#L74)): Freeze every method width and deployment choice before any disease test scoring.
- **Class `Pipeline`** ([line 93](../scripts/run_integrated_pipeline.py#L93)): Single coordinator; subprocesses and stage receipts survive terminal disconnection.
  - `Pipeline.__init__` ([line 96](../scripts/run_integrated_pipeline.py#L96)): No interface docstring; inspect the linked implementation.
  - `Pipeline.update` ([line 101](../scripts/run_integrated_pipeline.py#L101)): Serialize complete queue snapshots for reliable progress queries.
  - `Pipeline.command` ([line 106](../scripts/run_integrated_pipeline.py#L106)): Record every stage command and exit; never treat a timeout as success.
  - `Pipeline.jobs` ([line 117](../scripts/run_integrated_pipeline.py#L117)): Each GPU claims its next job independently after smoke and full completion.
  - `Pipeline.wait_extraction` ([line 141](../scripts/run_integrated_pipeline.py#L141)): Adopt already launched extraction workers, verifying actual artifact completion.
  - `Pipeline.cache_paths` ([line 159](../scripts/run_integrated_pipeline.py#L159)): Cache all candidate evidence without reading model scores or choosing test winners.
  - `Pipeline.run_all` ([line 170](../scripts/run_integrated_pipeline.py#L170)): Advance only when artifacts meet their declared prerequisites.
- **Function `main`** ([line 198](../scripts/run_integrated_pipeline.py#L198)): Acquire a coordinator lock and write an explicit failure status on any exception.

## `scripts/run_leaderboard_ensembles.py`

[Source](../scripts/run_leaderboard_ensembles.py)

Fit native ensemble objectives using validation evidence only.

- **Function `native_objective`** ([line 33](../scripts/run_leaderboard_ensembles.py#L33)): Extract the author objective; bind its metric to project validation AUROC.
- **Function `empirical_ranks`** ([line 59](../scripts/run_leaderboard_ensembles.py#L59)): Use validation score distributions as fixed, label-free rank references.
- **Function `fit_weights`** ([line 66](../scripts/run_leaderboard_ensembles.py#L66)): Run the native uniform/TPE search without accessing held-out predictions.
- **Function `hyperfusion_weights`** ([line 90](../scripts/run_leaderboard_ensembles.py#L90)): Run native fusion with validation modalities only, removing test-label access.
- **Function `find_bases`** ([line 114](../scripts/run_leaderboard_ensembles.py#L114)): Require one complete, matching protocol per explicitly named expert.
- **Function `run_one`** ([line 129](../scripts/run_leaderboard_ensembles.py#L129)): Save native weight search, expert provenance, scores and actual status.
- **Function `main`** ([line 209](../scripts/run_leaderboard_ensembles.py#L209)): No interface docstring; inspect the linked implementation.

## `scripts/run_leaderboard_eps.py`

[Source](../scripts/run_leaderboard_eps.py)

Evaluate native RA/AA with validation-selected training-only edge proposals.

- **Function `native_heuristic`** ([line 32](../scripts/run_leaderboard_eps.py#L32)): Load the original formula with explicit NumPy indexing for current SciPy.
- **Function `run_one`** ([line 46](../scripts/run_leaderboard_eps.py#L46)): Keep every proposal trial and select the first best validation AUROC.
- **Function `main`** ([line 125](../scripts/run_leaderboard_eps.py#L125)): No interface docstring; inspect the linked implementation.

## `scripts/run_leaderboard_heuristics.py`

[Source](../scripts/run_leaderboard_heuristics.py)

Evaluate native author heuristics with validation-only AA-DC calibration.

- **Function `aa_dc_scorer`** ([line 29](../scripts/run_leaderboard_heuristics.py#L29)): Reuse the author's progressive gate and Hits@50 L3 anchor search.
- **Function `main`** ([line 72](../scripts/run_leaderboard_heuristics.py#L72)): No interface docstring; inspect the linked implementation.

## `scripts/run_leaderboard_native.py`

[Source](../scripts/run_leaderboard_native.py)

Run native HOP-REC/HPE with validation-only budget selection and saved embeddings.

- **Function `read_native_embeddings`** ([line 33](../scripts/run_leaderboard_native.py#L33)): Validate native text output, retaining the declared unseen-node policy.
- **Function `run_one`** ([line 57](../scripts/run_leaderboard_native.py#L57)): Execute genuine binaries; preserve logs, budget candidates, and failures.
- **Function `main`** ([line 157](../scripts/run_leaderboard_native.py#L157)): No interface docstring; inspect the linked implementation.

## `scripts/run_leaderboard_variant.py`

[Source](../scripts/run_leaderboard_variant.py)

Train explicit author-code variants on immutable saved project protocols.

- **Function `variant_slug`** ([line 36](../scripts/run_leaderboard_variant.py#L36)): Preserve case-sensitive variant identities with collision-resistant names.
- **Function `bounded_smoke_protocol`** ([line 41](../scripts/run_leaderboard_variant.py#L41)): Subset saved evaluation candidates without altering graph or training inputs.
- **Function `walk_augmented_pairs`** ([line 73](../scripts/run_leaderboard_variant.py#L73)): Use native PLNLP walk starts, retaining consistent fixed negative labels.
- **Function `run_one`** ([line 99](../scripts/run_leaderboard_variant.py#L99)): Preserve actual completion/failure and all model-selection artifacts.
- **Function `main`** ([line 349](../scripts/run_leaderboard_variant.py#L349)): No interface docstring; inspect the linked implementation.

## `scripts/run_meeting_benchmark.py`

[Source](../scripts/run_meeting_benchmark.py)

Run auditable target-only and joint RNA/PPI link-prediction experiments.

- **Function `digest`** ([line 38](../scripts/run_meeting_benchmark.py#L38)): Hash files used for provenance and cache invalidation.
- **Function `write_json`** ([line 47](../scripts/run_meeting_benchmark.py#L47)): Atomically publish a run record.
- **Function `uniform_candidates`** ([line 54](../scripts/run_meeting_benchmark.py#L54)): Draw one filtered random tail in the same node domain and cold role.
- **Function `prepare_target`** ([line 72](../scripts/run_meeting_benchmark.py#L72)): Persist one target split and candidate protocol shared by every method.
- **Function `training_graph`** ([line 140](../scripts/run_meeting_benchmark.py#L140)): Assemble structure, excluding every evaluation-cold node from auxiliaries.
- **Function `feature_matrix`** ([line 155](../scripts/run_meeting_benchmark.py#L155)): Fit sequence scaling only on encoded RNA nodes in the target training set.
- **Function `metrics`** ([line 194](../scripts/run_meeting_benchmark.py#L194)): Select the classification threshold on validation and average ranking ties.
- **Function `evaluate`** ([line 218](../scripts/run_meeting_benchmark.py#L218)): Save every score used in the reported test metrics.
- **Function `neural`** ([line 231](../scripts/run_meeting_benchmark.py#L231)): Train with fixed validation candidates and restore the selected checkpoint.
- **Function `run_one`** ([line 331](../scripts/run_meeting_benchmark.py#L331)): Execute one immutable, self-contained run or retain its failure record.
- **Function `structural_cache`** ([line 410](../scripts/run_meeting_benchmark.py#L410)): Compute exact heuristics on the full declared training context.
- **Function `load_inputs`** ([line 423](../scripts/run_meeting_benchmark.py#L423)): Check encoder provenance and load exactly aligned RNA/protein features.
- **Function `main`** ([line 449](../scripts/run_meeting_benchmark.py#L449)): No interface docstring; inspect the linked implementation.

## `scripts/run_meeting_multitask.py`

[Source](../scripts/run_meeting_multitask.py)

Train one relation-aware checkpoint with all three link types held out.

- **Function `run`** ([line 29](../scripts/run_meeting_multitask.py#L29)): Select one checkpoint by macro validation AUROC, then evaluate each task.
- **Function `main`** ([line 151](../scripts/run_meeting_multitask.py#L151)): No interface docstring; inspect the linked implementation.

## `scripts/run_method_tests.py`

[Source](../scripts/run_method_tests.py)

Prepare, fit and evaluate five bounded RNA methodology prototypes.

- **Function `digest`** ([line 34](../scripts/run_method_tests.py#L34)): Hash a file without loading it in memory.
- **Function `write_json`** ([line 42](../scripts/run_method_tests.py#L42)): Write finite reproducible JSON records.
- **Function `standardize`** ([line 47](../scripts/run_method_tests.py#L47)): Fit an affine transform on training records only.
- **Function `original_context`** ([line 58](../scripts/run_method_tests.py#L58)): Compress genuine original-RNA features using training RNAs only.
- **Function `witness_list`** ([line 82](../scripts/run_method_tests.py#L82)): Keep complete deduplicated accession-mapped arm/orientation alternatives.
- **Function `prepare_edit`** ([line 90](../scripts/run_method_tests.py#L90)): Prepare local windows and audited synthetic quartets without pseudo-labels.
- **Function `prepare_arm`** ([line 126](../scripts/run_method_tests.py#L126)): Prepare coherent complete records and matched arm-specific references.
- **Function `prepare_family`** ([line 167](../scripts/run_method_tests.py#L167)): Build equal neighborhoods and valid overlapping family constraints.
- **Function `symmetric_base`** ([line 183](../scripts/run_method_tests.py#L183)): Build symmetric original-RNA context and full-sequence seed covariates.
- **Function `orient_mapped`** ([line 190](../scripts/run_method_tests.py#L190)): Orient pairs toward a mapped miRNA without changing pair membership.
- **Function `alternate_candidates`** ([line 201](../scripts/run_method_tests.py#L201)): Create a fixed nuisance-matched evaluation pool without fitting on outcomes.
- **Function `prepare_sampling`** ([line 217](../scripts/run_method_tests.py#L217)): Construct a common cohort and independently audited unreported-pair samples.
- **Function `pack_site_record`** ([line 262](../scripts/run_method_tests.py#L262)): Pack deterministic candidate intervals and coordinate-shuffled controls.
- **Function `prepare_sites`** ([line 289](../scripts/run_method_tests.py#L289)): Prepare shared site records for exclusion and unconstrained pooling controls.
- **Function `prepare`** ([line 322](../scripts/run_method_tests.py#L322)): Verify immutable inputs and build all bounded prototype cohorts.
- **Function `metric`** ([line 363](../scripts/run_method_tests.py#L363)): Evaluate the fixed observed/unreported candidate task.
- **Function `subset_metric`** ([line 368](../scripts/run_method_tests.py#L368)): Report subgroup sizes even when discrimination metrics are undefined.
- **Function `repeated_family_inputs`** ([line 375](../scripts/run_method_tests.py#L375)): Append known-family neighbor copies without removing original neighbors.
- **Function `paired_group_interval`** ([line 391](../scripts/run_method_tests.py#L391)): Conditionally bootstrap head-group blocks with paired initialization scores.
- **Function `make_model`** ([line 404](../scripts/run_method_tests.py#L404)): Instantiate a task's shared-width candidate or comparator.
- **Function `tensor_inputs`** ([line 414](../scripts/run_method_tests.py#L414)): Transfer numeric prepared covariates without rescaling or reshuffling.
- **Function `predict`** ([line 419](../scripts/run_method_tests.py#L419)): Run the declared predictor on an immutable phase.
- **Function `fit`** ([line 429](../scripts/run_method_tests.py#L429)): Fit every declared mode equally, locking validation choices before test scoring.
- **Function `evaluate`** ([line 487](../scripts/run_method_tests.py#L487)): Score selected checkpoints only after all five validation decisions exist.
- **Function `main`** ([line 567](../scripts/run_method_tests.py#L567)): Run one configured, resumable experiment stage.

## `scripts/run_new_directions.py`

[Source](../scripts/run_new_directions.py)

Run configured measured-assay pilots and preserve ineligible-data decisions.

- **Function `write_json`** ([line 36](../scripts/run_new_directions.py#L36)): Write strict JSON for recomputable experimental decisions.
- **Function `sha256`** ([line 41](../scripts/run_new_directions.py#L41)): Hash large source files incrementally.
- **Function `open_task`** ([line 50](../scripts/run_new_directions.py#L50)): Start a task with source receipts and a verified historical coverage receipt.
- **Function `load_translation`** ([line 70](../scripts/run_new_directions.py#L70)): Read the actual variable-length unmodified RNA assay from its archive member.
- **Function `predict`** ([line 91](../scripts/run_new_directions.py#L91)): Predict without exposing outcomes to the fitted model.
- **Function `translation`** ([line 102](../scripts/run_new_directions.py#L102)): Fit matched sequence controls and a learned scanning recursion on frozen shifts.
- **Function `audit_probing`** ([line 219](../scripts/run_new_directions.py#L219)): Audit independently mutated profiles with PDB-supported structural annotations.
- **Function `main`** ([line 261](../scripts/run_new_directions.py#L261)): Dispatch a configured task without overwriting any completed evidence.

## `scripts/run_new_function_pilots.py`

[Source](../scripts/run_new_function_pilots.py)

Measured terminator, riboswitch and mutation-landscape follow-up pilots.

- **Function `open_task`** ([line 33](../scripts/run_new_function_pilots.py#L33)): Extend shared provenance with the code that actually executes functional tasks.
- **Function `zipped_frame`** ([line 43](../scripts/run_new_function_pilots.py#L43)): Read the author's column-oriented JSON without altering construct IDs.
- **Function `scores`** ([line 52](../scripts/run_new_function_pilots.py#L52)): Measure errors, weighting independent source groups equally when provided.
- **Function `fit_assay`** ([line 62](../scripts/run_new_function_pilots.py#L62)): Use identical validation access and tuning budgets for each declared neural condition.
- **Function `terminator`** ([line 163](../scripts/run_new_function_pilots.py#L163)): Join exact annotated modules and test quantitative transfer across contexts/combinations.
- **Function `switch_states`** ([line 245](../scripts/run_new_function_pilots.py#L245)): Compute four constrained ensemble partition functions using source assay settings.
- **Function `switch`** ([line 290](../scripts/run_new_function_pilots.py#L290)): Test learned coupling corrections against archived and fitted thermodynamic controls.
- **Function `paths_audit`** ([line 342](../scripts/run_new_function_pilots.py#L342)): Check measured single-edit connectivity and nontrivial endpoints on explicit alternate assays.
- **Function `paths`** ([line 384](../scripts/run_new_function_pilots.py#L384)): Replay path acquisitions with a shared correlated posterior and a strict label oracle.
- **Function `main`** ([line 482](../scripts/run_new_function_pilots.py#L482)): Run one non-overwriting assay task.

## `scripts/run_one_week_casrx.py`

[Source](../scripts/run_one_week_casrx.py)

Matched-context CasRx difference pilot using baseline expression and gene structure.

- **Function `parse_casrx_tables`** ([line 25](../scripts/run_one_week_casrx.py#L25)): Match quantitative primary-screen rows to validated structure/expression records.
- **Function `difference_design`** ([line 63](../scripts/run_one_week_casrx.py#L63)): Antisymmetric context differences with optional gene-context interactions.
- **Function `context_features`** ([line 75](../scripts/run_one_week_casrx.py#L75)): Pre-outcome features for an RNA in one measured context.
- **Function `casrx_task`** ([line 87](../scripts/run_one_week_casrx.py#L87)): Hold out both genes and cell contexts, comparing absolute and contrast learning.

## `scripts/run_one_week_tests.py`

[Source](../scripts/run_one_week_tests.py)

Run the five deadline-constrained RNA pilots without modifying historical runs.

- **Function `digest`** ([line 37](../scripts/run_one_week_tests.py#L37)): Hash an input without loading it into memory.
- **Function `write_json`** ([line 45](../scripts/run_one_week_tests.py#L45)): Persist readable machine results, rejecting nonfinite JSON numbers.
- **Function `metrics`** ([line 50](../scripts/run_one_week_tests.py#L50)): Recomputable weak-label classification metrics from unscaled logits.
- **Function `task_directory`** ([line 56](../scripts/run_one_week_tests.py#L56)): Create a fresh task record while preserving every completed attempt.
- **Function `load_shared`** ([line 74](../scripts/run_one_week_tests.py#L74)): Read immutable covered-graph and mature-arm inputs, with RNA-FM verification.
- **Function `reduced_features`** ([line 86](../scripts/run_one_week_tests.py#L86)): Fit sequence compression on warm RNAs only.
- **Function `pair_features`** ([line 96](../scripts/run_one_week_tests.py#L96)): Symmetric sequence interaction and mature-arm counts; no entity IDs.
- **Function `normalize`** ([line 103](../scripts/run_one_week_tests.py#L103)): Apply a training-only feature transform to all phases.
- **Function `fit_model`** ([line 109](../scripts/run_one_week_tests.py#L109)): Select epochs using validation only under a fixed optimization budget.
- **Function `select_trials`** ([line 130](../scripts/run_one_week_tests.py#L130)): Select a regularization setting by mean validation, before test scoring.
- **Function `region_task`** ([line 136](../scripts/run_one_week_tests.py#L136)): Compare site-routed and pooled graph messages on the same saved cohort.
- **Function `specificity_task`** ([line 182](../scripts/run_one_week_tests.py#L182)): Train ordinary/conditional linear and neural scorers on fixed swap blocks.
- **Function `episode_cohort`** ([line 239](../scripts/run_one_week_tests.py#L239)): Build head-disjoint few-shot episodes with warm-only support/query partners.
- **Function `fewshot_task`** ([line 271](../scripts/run_one_week_tests.py#L271)): Evaluate same-cohort support budgets and bounded reliability adaptation.
- **Function `leakage_relations`** ([line 350](../scripts/run_one_week_tests.py#L350)): Find explicit identity/processing relations plus approximate alignment candidates.
- **Function `leakage_task`** ([line 398](../scripts/run_one_week_tests.py#L398)): Audit split crossings and refit shared baselines on original/combined groups.
- **Function `main`** ([line 453](../scripts/run_one_week_tests.py#L453)): Execute one independently logged, immutable pilot task.

## `scripts/run_pipeline.py`

[Source](../scripts/run_pipeline.py)

One entrypoint for the full ncRNA knowledge-graph pipeline. Primary path is RNA-RNA. Stages run in order as subprocesses: download -> [build_disease_edges] -> build_graph -> extract_node_features -> [extract_disease_features] -> build_relation_embeddings -> featurize_graph -> report_links -> train_kg Bracketed disease stages are skipped when ``graph.include_disease`` is false (the default). Use ``--from``/``--to`` or ``--only`` to run a subset, and ``--skip-download`` when raw data is already present. On HPC, featurize with ``slurm/pipeline.slurm`` then train with ``slurm/train_array.slurm``. Usage: python scripts/run_pipeline.py python scripts/run_pipeline.py --skip-download --to featurize_graph python scripts/run_pipeline.py --only train_kg -- --model hgt --split cold_rna

- **Function `_run`** ([line 49](../scripts/run_pipeline.py#L49)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 60](../scripts/run_pipeline.py#L60)): No interface docstring; inspect the linked implementation.

## `scripts/run_protein_adaptive.py`

[Source](../scripts/run_protein_adaptive.py)

Frozen-encoder ProteinGym correction screen; no graph or DMS-label fitting.

- **Function `sha256`** ([line 32](../scripts/run_protein_adaptive.py#L32)): Hash one input or result artifact.
- **Function `write_json`** ([line 37](../scripts/run_protein_adaptive.py#L37)): Persist reviewable receipts without NumPy serialization ambiguities.
- **Function `download`** ([line 43](../scripts/run_protein_adaptive.py#L43)): Retrieve a public benchmark source once, atomically.
- **Function `prepare`** ([line 55](../scripts/run_protein_adaptive.py#L55)): Freeze sources/protocol and extract only selected public assay CSVs.
- **Function `build_cache`** ([line 122](../scripts/run_protein_adaptive.py#L122)): Collect full oracle profiles once; replay access is separately metered.
- **Function `train_proxy`** ([line 186](../scripts/run_protein_adaptive.py#L186)): Train a modest OFS-inspired distillation head, with protein-held-out selection.
- **Function `metrics`** ([line 231](../scripts/run_protein_adaptive.py#L231)): Keep model-score approximation and biological association distinct.
- **Function `replay`** ([line 242](../scripts/run_protein_adaptive.py#L242)): Select on validation, write a lock receipt, then evaluate held-out assays.
- **Function `main`** ([line 337](../scripts/run_protein_adaptive.py#L337)): Run a reproducible bounded feasibility investigation.

## `scripts/run_protein_context_transfer.py`

[Source](../scripts/run_protein_context_transfer.py)

Prepare, train, and verify the locked protein-context transfer experiment.

- **Function `digest`** ([line 37](../scripts/run_protein_context_transfer.py#L37)): Hash immutable source or artifact bytes.
- **Function `write_json`** ([line 46](../scripts/run_protein_context_transfer.py#L46)): Atomically publish finite JSON records.
- **Function `run_directory`** ([line 53](../scripts/run_protein_context_transfer.py#L53)): Resolve a model's unique artifact directory.
- **Function `prepare`** ([line 59](../scripts/run_protein_context_transfer.py#L59)): Freeze aligned covered inputs, protocols and the execution manifest once.
- **Function `check_plan`** ([line 145](../scripts/run_protein_context_transfer.py#L145)): Reject changed configs, code and prepared input/protocol artifacts.
- **Function `standardized_features`** ([line 152](../scripts/run_protein_context_transfer.py#L152)): Fit RNA scaling on warm IDs; append RNA subtype and keep domains separate.
- **Function `make_model`** ([line 170](../scripts/run_protein_context_transfer.py#L170)): Construct independent original model implementations for each condition.
- **Function `encode_model`** ([line 181](../scripts/run_protein_context_transfer.py#L181)): Students cannot receive graph inputs through their encoding API.
- **Function `score_pairs`** ([line 186](../scripts/run_protein_context_transfer.py#L186)): Score independent pair batches without changing inference context.
- **Function `train_one`** ([line 196](../scripts/run_protein_context_transfer.py#L196)): Train with validation AP only; no test scores are read or generated here.
- **Function `binary_metrics`** ([line 311](../scripts/run_protein_context_transfer.py#L311)): Compute classification metrics without interpreting nonedges as confirmed negatives.
- **Function `prediction_metrics`** ([line 319](../scripts/run_protein_context_transfer.py#L319)): Select F1 threshold on validation only and use average tie rank.
- **Function `audit_protocol`** ([line 340](../scripts/run_protein_context_transfer.py#L340)): Verify role separation, candidate filtering, group split and shuffle degrees.
- **Function `verify_all`** ([line 371](../scripts/run_protein_context_transfer.py#L371)): Evaluate after all training, replay checkpoints, and report predefined contrasts.
- **Function `main`** ([line 486](../scripts/run_protein_context_transfer.py#L486)): Expose preparation, one per-GPU smoke/training pipeline, and final verification.

## `scripts/run_protein_residual.py`

[Source](../scripts/run_protein_residual.py)

Locked preparation, training and evaluation for null-regularized protein context.

- **Function `suite_path`** ([line 41](../scripts/run_protein_residual.py#L41)): Resolve the isolated suite directory.
- **Function `run_path`** ([line 46](../scripts/run_protein_residual.py#L46)): Use separate immutable model and smoke directories.
- **Function `prepare_common`** ([line 52](../scripts/run_protein_residual.py#L52)): Freeze verified covered inputs and representative sequence clusters.
- **Function `validate_plan`** ([line 103](../scripts/run_protein_residual.py#L103)): Check frozen common config, source files and input artifacts.
- **Function `inference_protocol`** ([line 110](../scripts/run_protein_residual.py#L110)): Allow only the declared query group's protein partners at inference.
- **Function `prepare_seed`** ([line 120](../scripts/run_protein_residual.py#L120)): Cache fixed paired candidates and independent train/val/test null ensembles.
- **Function `load_seed`** ([line 174](../scripts/run_protein_residual.py#L174)): Reject changed protocol/cache artifacts before training or replay.
- **Function `query_pairs`** ([line 184](../scripts/run_protein_residual.py#L184)): Keep the cached classification/ranking order explicit.
- **Function `residual_context`** ([line 191](../scripts/run_protein_residual.py#L191)): Use identical input width for raw/normalized residual ablations.
- **Function `pair_representation`** ([line 203](../scripts/run_protein_residual.py#L203)): Extract detached symmetric baseline pair representations and logits.
- **Function `train`** ([line 216](../scripts/run_protein_residual.py#L216)): Select only by validation AP, without generating test predictions.
- **Function `score_run`** ([line 331](../scripts/run_protein_residual.py#L331)): Reload the actual selected checkpoint and return saved-order decomposed scores.
- **Function `verify`** ([line 384](../scripts/run_protein_residual.py#L384)): Score only after training finishes; replay all checkpoints and classify contrasts.
- **Function `main`** ([line 453](../scripts/run_protein_residual.py#L453)): Expose independently restartable, evidence-preserving experiment phases.

## `scripts/run_reliable_discovery.py`

[Source](../scripts/run_reliable_discovery.py)

Execute matched discovery pilots, selected-checkpoint replays and simulations.

- **Function `suite_path`** ([line 31](../scripts/run_reliable_discovery.py#L31)): Resolve the configured run without touching historical artifacts.
- **Function `variants`** ([line 36](../scripts/run_reliable_discovery.py#L36)): Return locked primary fits and class-prior sensitivity controls.
- **Function `score_pairs`** ([line 45](../scripts/run_reliable_discovery.py#L45)): Score all requested pairs in evaluation mode with fixed training topology.
- **Function `capture_data`** ([line 56](../scripts/run_reliable_discovery.py#L56)): Freeze one simulated observation realization shared across all risk conditions.
- **Function `fit`** ([line 76](../scripts/run_reliable_discovery.py#L76)): Smoke/full fit, save checkpoint and replay independently selected predictions.
- **Function `identity_candidates`** ([line 179](../scripts/run_reliable_discovery.py#L179)): Conceal original identities among same-type neighbors using a synthetic prior.
- **Function `simulate`** ([line 207](../scripts/run_reliable_discovery.py#L207)): Run identity-specificity and verification studies from the fixed full-label reference.
- **Function `run_partition`** ([line 293](../scripts/run_reliable_discovery.py#L293)): Complete every condition and five seeds on one explicitly assigned GPU.
- **Function `main`** ([line 314](../scripts/run_reliable_discovery.py#L314)): Execute one partition or an explicitly requested isolated smoke.

## `scripts/run_rna_cold_training.py`

[Source](../scripts/run_rna_cold_training.py)

Fixed factorial training, validation selection, replication and artifact replay.

- **Function `suite_path`** ([line 36](../scripts/run_rna_cold_training.py#L36)): Resolve the independent study directory.
- **Function `job_path`** ([line 41](../scripts/run_rna_cold_training.py#L41)): Give every partition, condition, factorial cell and seed its own record.
- **Function `development_jobs`** ([line 47](../scripts/run_rna_cold_training.py#L47)): Enumerate the fixed equal-effort 72-fit development matrix.
- **Function `prepare`** ([line 54](../scripts/run_rna_cold_training.py#L54)): Freeze three internal partitions and development features before fitting.
- **Function `load_trial`** ([line 105](../scripts/run_rna_cold_training.py#L105)): Use common graph and legacy-fit channel normalization in both label regimes.
- **Function `train`** ([line 117](../scripts/run_rna_cold_training.py#L117)): Run a fixed per-device smoke/full fit and save canonical selection scores.
- **Function `select`** ([line 168](../scripts/run_rna_cold_training.py#L168)): Freeze factorial settings and all replication jobs using development validation.
- **Function `replay_job`** ([line 197](../scripts/run_rna_cold_training.py#L197)): Reload the selected checkpoint and compare saved validation and CPU scores.
- **Function `bootstrap`** ([line 229](../scripts/run_rna_cold_training.py#L229)): Estimate descriptive paired AP differences while retaining query blocks.
- **Function `evaluate`** ([line 239](../scripts/run_rna_cold_training.py#L239)): Evaluate only frozen cells after development and replication complete.
- **Function `run_batch`** ([line 287](../scripts/run_rna_cold_training.py#L287)): Assign each idle GPU an independent smoke-to-full pipeline.
- **Function `queue`** ([line 307](../scripts/run_rna_cold_training.py#L307)): Complete development, frozen replication and final verification in order.
- **Function `main`** ([line 323](../scripts/run_rna_cold_training.py#L323)): Run only configuration-defined experiments; preserve every failed attempt.

## `scripts/run_rna_encoder_comparison.py`

[Source](../scripts/run_rna_encoder_comparison.py)

Compare frozen RNA encoders using the saved cold-node pairing protocol.

- **Function `suite_path`** ([line 31](../scripts/run_rna_encoder_comparison.py#L31)): Resolve the versioned comparison directory.
- **Function `child_config`** ([line 36](../scripts/run_rna_encoder_comparison.py#L36)): Give every representation its own compatible immutable trial tree.
- **Function `trial_job`** ([line 41](../scripts/run_rna_encoder_comparison.py#L41)): Keep the downstream recipe fixed before inspecting new results.
- **Function `align_rows`** ([line 47](../scripts/run_rna_encoder_comparison.py#L47)): Reject missing, duplicate, out-of-range and nonfinite embedding rows.
- **Function `replace_encoder`** ([line 62](../scripts/run_rna_encoder_comparison.py#L62)): Fit only warm-node statistics and preserve all non-encoder columns.
- **Function `prepare`** ([line 75](../scripts/run_rna_encoder_comparison.py#L75)): Verify extraction receipts and reuse exact saved graph/candidate protocols.
- **Function `train_one`** ([line 184](../scripts/run_rna_encoder_comparison.py#L184)): Use the established smoke/full trainer without changing historical source.
- **Function `evaluate`** ([line 203](../scripts/run_rna_encoder_comparison.py#L203)): Lock every validation-selected checkpoint before replaying test predictions.
- **Function `queue`** ([line 290](../scripts/run_rna_encoder_comparison.py#L290)): Reserve idle devices and finish every independent smoke/full pipeline.
- **Function `main`** ([line 348](../scripts/run_rna_encoder_comparison.py#L348)): Execute only frozen, configuration-defined comparisons.

## `scripts/run_rna_pairing_ensemble.py`

[Source](../scripts/run_rna_pairing_ensemble.py)

One bounded validation-selected ensemble follow-up; never modify source trials.

- **Function `suite_path`** ([line 31](../scripts/run_rna_pairing_ensemble.py#L31)): Resolve a new immutable follow-up directory.
- **Function `probabilities`** ([line 36](../scripts/run_rna_pairing_ensemble.py#L36)): Apply a stable sigmoid, before any averaging across constituent models.
- **Function `ensemble_scores`** ([line 41](../scripts/run_rna_pairing_ensemble.py#L41)): Average probabilities within a seed without mixing different query orders.
- **Function `choose_ensembles`** ([line 51](../scripts/run_rna_pairing_ensemble.py#L51)): Use only validation predictions/labels to rank configurations and choose K.
- **Function `prepare`** ([line 70](../scripts/run_rna_pairing_ensemble.py#L70)): Freeze the follow-up, all old checkpoints and the unchanged source protocol.
- **Function `score_member`** ([line 114](../scripts/run_rna_pairing_ensemble.py#L114)): Reload a frozen estimator and replay its scores on the explicitly named phase.
- **Function `develop`** ([line 150](../scripts/run_rna_pairing_ensemble.py#L150)): Reproduce validation scores and freeze a single equal-effort ensemble search.
- **Function `paired_intervals`** ([line 173](../scripts/run_rna_pairing_ensemble.py#L173)): Resample observed-query clusters with saved positive/negative blocks together.
- **Function `evaluate`** ([line 189](../scripts/run_rna_pairing_ensemble.py#L189)): Score the frozen selection once and retain every paired comparison.
- **Function `main`** ([line 251](../scripts/run_rna_pairing_ensemble.py#L251)): Execute a bounded validation-then-evaluation pipeline with immutable receipts.

## `scripts/run_rna_pairing_ensemble_v2.py`

[Source](../scripts/run_rna_pairing_ensemble_v2.py)

Versioned numerical verification with an additional independent CPU backend.

- **Function `numerical_ap_check`** ([line 31](../scripts/run_rna_pairing_ensemble_v2.py#L31)): Distinguish exact scalar reproduction from score-compatible near-tie drift.
- **Function `probability_ap_envelope`** ([line 50](../scripts/run_rna_pairing_ensemble_v2.py#L50)): Propagate constituent score tolerance into a conservative AP interval.
- **Function `suite_path`** ([line 57](../scripts/run_rna_pairing_ensemble_v2.py#L57)): Resolve a new immutable follow-up directory.
- **Function `probabilities`** ([line 62](../scripts/run_rna_pairing_ensemble_v2.py#L62)): Apply a stable sigmoid, before any averaging across constituent models.
- **Function `ensemble_scores`** ([line 67](../scripts/run_rna_pairing_ensemble_v2.py#L67)): Average probabilities within a seed without mixing different query orders.
- **Function `choose_ensembles`** ([line 77](../scripts/run_rna_pairing_ensemble_v2.py#L77)): Use only validation predictions/labels to rank configurations and choose K.
- **Function `prepare`** ([line 96](../scripts/run_rna_pairing_ensemble_v2.py#L96)): Freeze the follow-up, all old checkpoints and the unchanged source protocol.
- **Function `score_member`** ([line 140](../scripts/run_rna_pairing_ensemble_v2.py#L140)): Reload a frozen estimator and replay its scores on the explicitly named phase.
- **Function `develop`** ([line 184](../scripts/run_rna_pairing_ensemble_v2.py#L184)): Reproduce validation scores and freeze a single equal-effort ensemble search.
- **Function `paired_intervals`** ([line 223](../scripts/run_rna_pairing_ensemble_v2.py#L223)): Resample observed-query clusters with saved positive/negative blocks together.
- **Function `evaluate`** ([line 239](../scripts/run_rna_pairing_ensemble_v2.py#L239)): Score the frozen selection once and retain every paired comparison.
- **Function `main`** ([line 302](../scripts/run_rna_pairing_ensemble_v2.py#L302)): Execute a bounded validation-then-evaluation pipeline with immutable receipts.

## `scripts/run_rna_pivot_controls.py`

[Source](../scripts/run_rna_pivot_controls.py)

Stronger optimization controls for the completed RNA diagnostics.

- **Function `save_json`** ([line 22](../scripts/run_rna_pivot_controls.py#L22)): Write strict result records.
- **Function `main`** ([line 27](../scripts/run_rna_pivot_controls.py#L27)): Smoke, fit deterministic controls on CUDA, and preserve replay evidence.

## `scripts/run_rna_pivot_diagnostics.py`

[Source](../scripts/run_rna_pivot_diagnostics.py)

Run bounded, CUDA-required real-data diagnostics with checkpoint replay.

- **Function `digest`** ([line 25](../scripts/run_rna_pivot_diagnostics.py#L25)): Hash immutable execution inputs.
- **Function `write_json`** ([line 30](../scripts/run_rna_pivot_diagnostics.py#L30)): Persist machine-readable records without NaN extensions.
- **Function `fit_contacts`** ([line 35](../scripts/run_rna_pivot_diagnostics.py#L35)): Compare exactly normalized order-1/2/3 models on fixed count histograms.
- **Function `fit_folding`** ([line 113](../scripts/run_rna_pivot_diagnostics.py#L113)): Compare autoregression and nonlinear forecasts on identical observed history.
- **Function `main`** ([line 181](../scripts/run_rna_pivot_diagnostics.py#L181)): Require CUDA, smoke approval and exact preparation hashes before fits.

## `scripts/run_smoke_then_train.py`

[Source](../scripts/run_smoke_then_train.py)

Keep one GPU assigned from an experiment's smoke test through its full run.

- **Function `run_pipeline`** ([line 17](../scripts/run_smoke_then_train.py#L17)): A failed smoke prevents only its own full run; the GPU assignment is inherited.
- **Function `main`** ([line 38](../scripts/run_smoke_then_train.py#L38)): No interface docstring; inspect the linked implementation.

## `scripts/run_verification_controls.py`

[Source](../scripts/run_verification_controls.py)

Post-pilot stronger-baseline audit without retraining or changing frozen results.

- **Function `run`** ([line 24](../scripts/run_verification_controls.py#L24)): Compare locked policies on the exact saved simulation pools.
- **Function `main`** ([line 86](../scripts/run_verification_controls.py#L86)): Run additional locked policy controls.

## `scripts/setup_integrated_encoders.py`

[Source](../scripts/setup_integrated_encoders.py)

Install isolated pinned adapters and receipt the exact author checkpoints.

- **Function `main`** ([line 23](../scripts/setup_integrated_encoders.py#L23)): Provision without changing the existing experiment environments.

## `scripts/smoke_meeting_features.py`

[Source](../scripts/smoke_meeting_features.py)

Check a real RNA-FM forward on a downloaded reference RNA before extraction.

- **Function `main`** ([line 21](../scripts/smoke_meeting_features.py#L21)): No interface docstring; inspect the linked implementation.

## `scripts/test_five_research_ideas.py`

[Source](../scripts/test_five_research_ideas.py)

Run bounded feasibility, mechanism, and archived-score tests of five ideas.

- **Function `npz_member`** ([line 36](../scripts/test_five_research_ideas.py#L36)): Read an unambiguously identified archive member without extracting code.
- **Function `unpack_source`** ([line 45](../scripts/test_five_research_ideas.py#L45)): Handle NPInter's ZIP-with-gz-suffix convention without trusting member paths.
- **Function `prepare_sources`** ([line 65](../scripts/test_five_research_ideas.py#L65)): Build an explicit accession-based publication ledger from retrieved tables.
- **Function `source_reference`** ([line 138](../scripts/test_five_research_ideas.py#L138)): Check source bounds against exhaustive failures without calling it RNA evidence.
- **Function `matched_unlabeled`** ([line 166](../scripts/test_five_research_ideas.py#L166)): Sample same-tail-type unlabeled pairs, excluding all recorded source pairs.
- **Function `source_pilot`** ([line 185](../scripts/test_five_research_ideas.py#L185)): Stress a structural prototype with entire publication-witness losses.
- **Function `ranking_pilot`** ([line 260](../scripts/test_five_research_ideas.py#L260)): Separate finite-world optimization from unidentified biological probabilities.
- **Function `computation_pilot`** ([line 314](../scripts/test_five_research_ideas.py#L314)): Replay aligned saved models; proxy acquisition costs never become GPU timings.
- **Function `mutation_pilot`** ([line 363](../scripts/test_five_research_ideas.py#L363)): Apply the measured-label feasibility gate to the retrieved primary source.
- **Function `assay_pilot`** ([line 380](../scripts/test_five_research_ideas.py#L380)): Check metadata crossings without treating record absence as an assay outcome.
- **Function `main`** ([line 401](../scripts/test_five_research_ideas.py#L401)): Run every feasible stage while preserving explicit incomplete claim status.

## `scripts/train_integrated_disease.py`

[Source](../scripts/train_integrated_disease.py)

Publication-controlled disease-model development and frozen confirmation.

- **Function `trial_name`** ([line 32](../scripts/train_integrated_disease.py#L32)): Use one stable identity per condition, width and initialization.
- **Function `adjacency`** ([line 37](../scripts/train_integrated_disease.py#L37)): Use precisely the same permitted witness graph as the path extractor.
- **Function `load_features`** ([line 48](../scripts/train_integrated_disease.py#L48)): Fit normalization only on permitted training RNA/protein feature rows.
- **Function `evaluate`** ([line 63](../scripts/train_integrated_disease.py#L63)): Rank all covered RNAs and filter only training associations, never hidden answers.
- **Function `train`** ([line 102](../scripts/train_integrated_disease.py#L102)): Sample fixed matched blocks, excluding identical direct assertions for all methods.
- **Function `confirmation`** ([line 176](../scripts/train_integrated_disease.py#L176)): Open test only for the frozen selected configurations, with checkpoint replay.
- **Function `main`** ([line 201](../scripts/train_integrated_disease.py#L201)): Train or confirm one explicit, device-bound experiment.

## `scripts/train_integrated_encoder_probe.py`

[Source](../scripts/train_integrated_encoder_probe.py)

Validation-only RNA representation comparison with immutable trial records.

- **Class `EncoderProbe`** ([line 28](../scripts/train_integrated_encoder_probe.py#L28)): A symmetric pair decoder with a common hidden representation.
  - `EncoderProbe.__init__` ([line 30](../scripts/train_integrated_encoder_probe.py#L30)): No interface docstring; inspect the linked implementation.
  - `EncoderProbe.forward` ([line 35](../scripts/train_integrated_encoder_probe.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `train`** ([line 41](../scripts/train_integrated_encoder_probe.py#L41)): Fit without loading or evaluating disease test labels.
- **Function `main`** ([line 88](../scripts/train_integrated_encoder_probe.py#L88)): Run one explicitly assigned device trial.

## `scripts/train_kg.py`

[Source](../scripts/train_kg.py)

Train and evaluate link prediction on the featurized ncRNA knowledge graph. Primary target is **RNA-RNA** link prediction on the integrated bundle (RNA-FM node features, BioBERT/BiomedBERT relation embeddings, typed edges). Disease nodes / ``rna_disease`` targets are optional and only valid when the graph was built with ``graph.include_disease: true``. Trains a heterogeneous GNN (R-GCN / GraphSAGE / HGT) with a relation-aware decoder against classical and feature baselines. RNA-only splits: ``random``, ``cold_rna``. Disease cold-start splits require disease nodes in the bundle. Usage: python scripts/train_kg.py python scripts/train_kg.py --model hgt --split cold_rna python scripts/train_kg.py --ablation noRNAFM --run-name ablation_noRNAFM python scripts/train_kg.py --no-baselines # skip slow Adamic-Adar etc.

- **Function `_require_bundle`** ([line 73](../scripts/train_kg.py#L73)): No interface docstring; inspect the linked implementation.
- **Class `Bundle`** ([line 92](../scripts/train_kg.py#L92)): No interface docstring; inspect the linked implementation.
  - `Bundle.__init__` ([line 93](../scripts/train_kg.py#L93)): No interface docstring; inspect the linked implementation.
  - `Bundle.has_disease` ([line 152](../scripts/train_kg.py#L152)): No interface docstring; inspect the linked implementation.
  - `Bundle._load_rna_has_sequence` ([line 156](../scripts/train_kg.py#L156)): No interface docstring; inspect the linked implementation.
- **Function `_typed_matrix`** ([line 179](../scripts/train_kg.py#L179)): No interface docstring; inspect the linked implementation.
- **Function `_standardize_columns`** ([line 188](../scripts/train_kg.py#L188)): Z-score each column, fit only on ``mask``-selected rows (all rows if None). The fitted mean/std is applied to every row, including masked-out ones -- for the RNA case those are about to be overwritten by the learned no-sequence embedding, so their standardized value doesn't matter.
- **Function `_permute_real_rows`** ([line 204](../scripts/train_kg.py#L204)): ``noRNAFM`` ablation: shuffle real (has_sequence=1) rows across nodes. A permutation of the real, already-standardized rows exactly preserves their marginal (and joint) statistics -- including the per-row L2 norm distribution -- while destroying the correspondence between a node's identity and its RNA-FM content. This avoids the old fixed-scale ``N(0, 0.1)`` replacement, which was ~50x smaller in norm than real standardized features and confounded "no content" with "wrong scale". Rows with no sequence are left untouched (still zero; about to be replaced by the learned fallback embedding regardless of ablation).
- **Function `prepare_features`** ([line 224](../scripts/train_kg.py#L224)): Returns (x_by_type, type_index, node_type, type_dims, rna_has_sequence, rna_subtype_id). ``x_by_type["rna"]`` is the raw (standardized) per-node sequence feature, ``rna_dim`` wide; the model's ``SequenceFeatureBlock`` concatenates the has_sequence indicator, so ``type_dims["rna"] == rna_dim + 1``. ``rna_has_sequence``/``rna_subtype_id`` are aligned row-for-row with ``x_by_type["rna"]`` (i.e. with ``bundle.rna_nodes`` order).
- **Function `build_mp_tensors`** ([line 283](../scripts/train_kg.py#L283)): Symmetrized edge_index + edge_type for message passing.
- **Function `_canonical`** ([line 304](../scripts/train_kg.py#L304)): No interface docstring; inspect the linked implementation.
- **Function `binary_metrics`** ([line 308](../scripts/train_kg.py#L308)): No interface docstring; inspect the linked implementation.
- **Function `ranking_metrics`** ([line 321](../scripts/train_kg.py#L321)): Rank each positive's true tail against ``n_neg`` corrupted tails. When ``node_type``/``degrees`` are given the candidate tails are restricted to the true tail's type and/or degree bin, so the ranking cannot be won by preferring hubs or by preferring the majority type-pair.
- **Function `train_gnn`** ([line 404](../scripts/train_kg.py#L404)): No interface docstring; inspect the linked implementation.
- **Function `_target_pools`** ([line 572](../scripts/train_kg.py#L572)): No interface docstring; inspect the linked implementation.
- **Function `_degrees`** ([line 578](../scripts/train_kg.py#L578)): No interface docstring; inspect the linked implementation.
- **Function `_has_sequence_global`** ([line 589](../scripts/train_kg.py#L589)): Per-node (global index) has_sequence flag, 1.0 for non-RNA nodes. Cached on the bundle since it is rebuilt identically on every call otherwise; used only for the coverage-stratified test breakdown (D8).
- **Function `_coverage_strata`** ([line 607](../scripts/train_kg.py#L607)): Partition edge pairs by RNA-FM sequence coverage of their endpoints. D8: any aggregate gain from the GNN over feature-free baselines must be shown to come from the both-endpoints-encoded stratum, not from encoded nodes happening to be easier under some unrelated confound.
- **Function `_stratified_binary_metrics`** ([line 624](../scripts/train_kg.py#L624)): No interface docstring; inspect the linked implementation.
- **Function `_scheme_arrays`** ([line 639](../scripts/train_kg.py#L639)): Which axes a negative-sampling scheme conditions on.
- **Function `_evaluate`** ([line 648](../scripts/train_kg.py#L648)): No interface docstring; inspect the linked implementation.
- **Function `_metric_key`** ([line 699](../scripts/train_kg.py#L699)): No interface docstring; inspect the linked implementation.
- **Function `_pools_for_eval`** ([line 703](../scripts/train_kg.py#L703)): No interface docstring; inspect the linked implementation.
- **Function `baseline_popularity`** ([line 711](../scripts/train_kg.py#L711)): No interface docstring; inspect the linked implementation.
- **Function `baseline_adamic_adar`** ([line 720](../scripts/train_kg.py#L720)): No interface docstring; inspect the linked implementation.
- **Function `baseline_matrix_factorization`** ([line 820](../scripts/train_kg.py#L820)): No interface docstring; inspect the linked implementation.
- **Function `baseline_cosine`** ([line 854](../scripts/train_kg.py#L854)): No interface docstring; inspect the linked implementation.
- **Class `_KGEScorer`** ([line 871](../scripts/train_kg.py#L871)): Standalone (no-GNN) knowledge-graph-embedding scorer: DistMult, ComplEx, or RotatE, trained directly on entity/relation embeddings with no message passing and no RNA-FM features -- a KGE-family baseline under the same train/eval protocol as the GNN, at an equal embedding-dimension budget.
  - `_KGEScorer.__init__` ([line 877](../scripts/train_kg.py#L877)): No interface docstring; inspect the linked implementation.
  - `_KGEScorer.score` ([line 902](../scripts/train_kg.py#L902)): No interface docstring; inspect the linked implementation.
- **Function `baseline_kge`** ([line 924](../scripts/train_kg.py#L924)): No interface docstring; inspect the linked implementation.
- **Function `baseline_node_embeddings`** ([line 963](../scripts/train_kg.py#L963)): Sequence-free node2vec/DeepWalk baseline: biased-random-walk + skip-gram embeddings trained only on TRAIN-split structure edges (no RNA-FM features, no relation info), scored by cosine similarity.
- **Function `_load_family_map`** ([line 984](../scripts/train_kg.py#L984)): Load the miRNA node_id -> family_id map and re-key it by node index. Singleton families (a node mapped to its own id, i.e. unresolved sequence) are dropped -- they carry no disjointness constraint and keeping them in the dict only adds no-op bucket-of-one families.
- **Function `build_split`** ([line 1010](../scripts/train_kg.py#L1010)): No interface docstring; inspect the linked implementation.
- **Function `_apply_overrides`** ([line 1063](../scripts/train_kg.py#L1063)): No interface docstring; inspect the linked implementation.
- **Function `main`** ([line 1076](../scripts/train_kg.py#L1076)): No interface docstring; inspect the linked implementation.
- **Function `_fmt`** ([line 1211](../scripts/train_kg.py#L1211)): No interface docstring; inspect the linked implementation.
- **Function `_plot`** ([line 1215](../scripts/train_kg.py#L1215)): No interface docstring; inspect the linked implementation.

## `scripts/update_leaderboard_coverage.py`

[Source](../scripts/update_leaderboard_coverage.py)

Trace every named variant to completed runs, active attempts or unmet scope.

- **Function `main`** ([line 18](../scripts/update_leaderboard_coverage.py#L18)): No interface docstring; inspect the linked implementation.

## `scripts/verify_arm_training.py`

[Source](../scripts/verify_arm_training.py)

Independently recalculate compact arm-training prediction and selection receipts.

- **Function `verify`** ([line 24](../scripts/verify_arm_training.py#L24)): Replay summary arithmetic without the raw sequence features or weights.
- **Function `main`** ([line 84](../scripts/verify_arm_training.py#L84)): Audit downloaded evidence under the final submission configuration.

## `scripts/verify_deadline_tests.py`

[Source](../scripts/verify_deadline_tests.py)

Replay exact outputs, assay reconstructions, frozen choices and fitted policies.

- **Function `assert_metrics`** ([line 26](../scripts/verify_deadline_tests.py#L26)): Recursively recompute numerical receipts without accepting missing keys.
- **Function `verify_edit`** ([line 41](../scripts/verify_deadline_tests.py#L41)): Check constraints against full independent scans and actual original bank fragments.
- **Function `verify_ambiguity`** ([line 65](../scripts/verify_deadline_tests.py#L65)): Verify every rank bound by per-target crossing enumeration, independently of global cells.
- **Function `verify_bins`** ([line 92](../scripts/verify_deadline_tests.py#L92)): Reconstruct only from merged masses, refit training templates and rescore all arrays.
- **Function `verify_incremental`** ([line 124](../scripts/verify_deadline_tests.py#L124)): Reconstruct every synthetic variant from real source coordinates and rescan independently.
- **Function `verify_decay`** ([line 146](../scripts/verify_deadline_tests.py#L146)): Replay selected and disclosed fitted policies using exactly their allowed observations.
- **Function `main`** ([line 201](../scripts/verify_deadline_tests.py#L201)): Verify all task receipts before emitting a completed aggregate.

## `scripts/verify_five_ideas.py`

[Source](../scripts/verify_five_ideas.py)

Recalculate five-idea results from saved artifacts and exact reference problems.

- **Function `load_member`** ([line 29](../scripts/verify_five_ideas.py#L29)): Load one explicitly matched stored prediction/protocol array.
- **Function `verify_sources`** ([line 38](../scripts/verify_five_ideas.py#L38)): Independently recompute stress scores and pair/publication separation.
- **Function `verify_worlds`** ([line 83](../scripts/verify_five_ideas.py#L83)): Exhaustively verify every MILP result over all size-K candidate subsets.
- **Function `verify_computation`** ([line 119](../scripts/verify_five_ideas.py#L119)): Recompute model AP, checkpoint hashes, acquisition visibility and replay scores.
- **Function `repository_test_counts`** ([line 158](../scripts/verify_five_ideas.py#L158)): Distinguish unavailable optional author environments from passed checks.
- **Function `main`** ([line 179](../scripts/verify_five_ideas.py#L179)): Verify saved outputs without tuning policies or changing claim thresholds.

## `scripts/verify_followup_pilots.py`

[Source](../scripts/verify_followup_pilots.py)

Replay completed checkpoints, recompute metrics, and apply frozen pilot gates.

- **Function `require_close`** ([line 25](../scripts/verify_followup_pilots.py#L25)): Fail verification if recorded numeric results cannot be reproduced.
- **Function `verify_task`** ([line 34](../scripts/verify_followup_pilots.py#L34)): Check disjoint inputs, source labels, all saved metrics, and selected models.
- **Function `main`** ([line 153](../scripts/verify_followup_pilots.py#L153)): Produce verified aggregate results without modifying frozen model decisions.

## `scripts/verify_integrated_study.py`

[Source](../scripts/verify_integrated_study.py)

Verify frozen selections, raw metrics, checkpoints, source hashes and all repo tests.

- **Function `verify`** ([line 24](../scripts/verify_integrated_study.py#L24)): Fail closed; exported results require a complete independent evidence trail.
- **Function `main`** ([line 76](../scripts/verify_integrated_study.py#L76)): Run verification only after all frozen confirmation jobs finish.

## `scripts/verify_method_tests.py`

[Source](../scripts/verify_method_tests.py)

Independently recompute saved scores and replay selected method checkpoints.

- **Function `verify`** ([line 26](../scripts/verify_method_tests.py#L26)): Check source locks, input hashes, metrics, grouping and model replays.
- **Function `main`** ([line 102](../scripts/verify_method_tests.py#L102)): Verify an explicitly configured completed method run.

## `scripts/verify_new_directions.py`

[Source](../scripts/verify_new_directions.py)

Recompute saved experimental results and verify purchased-label path certificates.

- **Function `require_close`** ([line 28](../scripts/verify_new_directions.py#L28)): Reject mismatched saved metrics with a useful location.
- **Function `check_splits`** ([line 37](../scripts/verify_new_directions.py#L37)): Reject overlap, duplication and invalid row references.
- **Function `verify_sources`** ([line 47](../scripts/verify_new_directions.py#L47)): Match executable sources against current files or preserved historical snapshots.
- **Function `main`** ([line 92](../scripts/verify_new_directions.py#L92)): Verify every completed fit and produce a compact auditable run summary.

## `scripts/verify_one_week_tests.py`

[Source](../scripts/verify_one_week_tests.py)

Recompute pilot metrics and run fixed-checkpoint support stress diagnostics.

- **Function `support_signals`** ([line 26](../scripts/verify_one_week_tests.py#L26)): Rebuild adaptation covariates without using query outcomes.
- **Function `stress`** ([line 40](../scripts/verify_one_week_tests.py#L40)): Replay clean predictions before testing foreign/redundant support replacement.
- **Function `verify`** ([line 86](../scripts/verify_one_week_tests.py#L86)): Recalculate all reported metrics from saved prediction arrays and check splits.
- **Function `main`** ([line 129](../scripts/verify_one_week_tests.py#L129)): Run stress diagnostics or final saved-artifact verification.

## `scripts/verify_path_controls.py`

[Source](../scripts/verify_path_controls.py)

Independently recompute path-check summaries and measurement lower-bound diagnostics.

- **Function `main`** ([line 23](../scripts/verify_path_controls.py#L23)): Verify measured certificates and describe the post-run theoretical cost ceiling.

## `scripts/verify_protein_adaptive.py`

[Source](../scripts/verify_protein_adaptive.py)

Recompute saved replay outcomes independently of the experiment runner.

- **Function `verify`** ([line 21](../scripts/verify_protein_adaptive.py#L21)): Check receipts, metered budgets, metrics and protein-level uncertainty.
- **Function `main`** ([line 94](../scripts/verify_protein_adaptive.py#L94)): Verify the collected feasibility artifacts and write an audit receipt.

## `scripts/verify_protein_context_transfer.py`

[Source](../scripts/verify_protein_context_transfer.py)

Versioned evaluation-only repair; training sources/plans/checkpoints stay frozen. The original AP scalar comparison rejected a difference of 8.51e-8 after GPU checkpoint inference. This verifier explicitly permits at most 1e-6 AP drift, and only inside the AP envelope induced by the unchanged 2e-5 score tolerance. Checkpoint score replay tolerances remain unchanged. All discrepancies are saved.

- **Function `validate_validation_ap`** ([line 29](../scripts/verify_protein_context_transfer.py#L29)): Bound metric drift and require compatibility with numerical score ambiguity.
- **Function `verify_all`** ([line 44](../scripts/verify_protein_context_transfer.py#L44)): Evaluate after all training, replay checkpoints, and report predefined contrasts.
- **Function `main`** ([line 159](../scripts/verify_protein_context_transfer.py#L159)): Complete evaluation and preserve evidence of the original failed check.

## `scripts/verify_protein_context_transfer_v3.py`

[Source](../scripts/verify_protein_context_transfer_v3.py)

Versioned evaluation-only repair; training sources/plans/checkpoints stay frozen. The original AP scalar comparison rejected a difference of 8.51e-8 after GPU checkpoint inference. This verifier explicitly permits at most 1e-6 AP drift, and only inside the AP envelope induced by the unchanged 2e-5 score tolerance. Checkpoint score replay tolerances remain unchanged. All discrepancies are saved. Published metrics are recomputed from the preserved prediction file, after its scores have passed tolerance checks against fresh checkpoint inference.

- **Function `validate_validation_ap`** ([line 32](../scripts/verify_protein_context_transfer_v3.py#L32)): Bound metric drift and require compatibility with numerical score ambiguity.
- **Function `verify_all`** ([line 47](../scripts/verify_protein_context_transfer_v3.py#L47)): Evaluate after all training, replay checkpoints, and report predefined contrasts.
- **Function `main`** ([line 163](../scripts/verify_protein_context_transfer_v3.py#L163)): Complete evaluation and preserve evidence of the original failed check.

## `scripts/verify_reliable_discovery.py`

[Source](../scripts/verify_reliable_discovery.py)

Read-only audit of frozen code/data, checkpoints and simulator artifacts.

- **Function `verify`** ([line 25](../scripts/verify_reliable_discovery.py#L25)): Audit immutable inputs, selection records, masked labels and saved outputs.
- **Function `main`** ([line 151](../scripts/verify_reliable_discovery.py#L151)): Verify the completed configured study.

## `scripts/wait_leaderboard_dependency.py`

[Source](../scripts/wait_leaderboard_dependency.py)

Wait for a real dependency result while propagating recorded ancestor failures.

- **Function `main`** ([line 17](../scripts/wait_leaderboard_dependency.py#L17)): No interface docstring; inspect the linked implementation.

## `tests/test_aggregate_seeds.py`

[Source](../tests/test_aggregate_seeds.py)

Tests for multi-seed result aggregation.

- **Function `_summary`** ([line 14](../tests/test_aggregate_seeds.py#L14)): No interface docstring; inspect the linked implementation.
- **Function `test_collect_metric_values_groups_across_seeds`** ([line 30](../tests/test_aggregate_seeds.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `test_mean_std_basic`** ([line 39](../tests/test_aggregate_seeds.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `test_mean_std_single_value_has_zero_std`** ([line 46](../tests/test_aggregate_seeds.py#L46)): No interface docstring; inspect the linked implementation.
- **Function `test_mean_std_empty_returns_none`** ([line 52](../tests/test_aggregate_seeds.py#L52)): No interface docstring; inspect the linked implementation.
- **Function `test_collect_metric_values_handles_missing_ranking_key`** ([line 56](../tests/test_aggregate_seeds.py#L56)): No interface docstring; inspect the linked implementation.

## `tests/test_arm_sensitivity.py`

[Source](../tests/test_arm_sensitivity.py)

Checks of finite-region ranking, including hidden interior failures and ties.

- **Function `test_relu_interior_reversal_defeats_endpoint_blend`** ([line 8](../tests/test_arm_sensitivity.py#L8)): No interface docstring; inspect the linked implementation.
- **Function `test_isolated_crossing_tie_counts_against_every_candidate`** ([line 18](../tests/test_arm_sensitivity.py#L18)): No interface docstring; inspect the linked implementation.
- **Function `test_random_curves_cover_dense_grid_and_attain_witnesses`** ([line 25](../tests/test_arm_sensitivity.py#L25)): No interface docstring; inspect the linked implementation.
- **Function `test_identical_scores_never_break_ties_arbitrarily`** ([line 37](../tests/test_arm_sensitivity.py#L37)): No interface docstring; inspect the linked implementation.
- **Function `test_analytic_regions_equal_direct_relu`** ([line 42](../tests/test_arm_sensitivity.py#L42)): No interface docstring; inspect the linked implementation.
- **Function `test_invalid_requests`** ([line 52](../tests/test_arm_sensitivity.py#L52)): No interface docstring; inspect the linked implementation.

## `tests/test_arm_training.py`

[Source](../tests/test_arm_training.py)

Independent stress-search, gradient and actual-GNN correspondence checks.

- **Function `example`** ([line 12](../tests/test_arm_training.py#L12)): No interface docstring; inspect the linked implementation.
- **Function `test_interior_worst_exceeds_endpoints`** ([line 19](../tests/test_arm_training.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_random_curves_dominate_dense_grid_and_order_bounds`** ([line 27](../tests/test_arm_training.py#L27)): No interface docstring; inspect the linked implementation.
- **Function `test_moving_interior_boundary_gradient`** ([line 40](../tests/test_arm_training.py#L40)): No interface docstring; inspect the linked implementation.
- **Function `test_shared_is_stricter_than_independent_parameter_choice`** ([line 48](../tests/test_arm_training.py#L48)): No interface docstring; inspect the linked implementation.
- **Function `test_arm_swap_and_identical_arm_invariance`** ([line 57](../tests/test_arm_training.py#L57)): No interface docstring; inspect the linked implementation.
- **Function `test_curve_matches_actual_gnn_and_all_parameter_gradients`** ([line 66](../tests/test_arm_training.py#L66)): No interface docstring; inspect the linked implementation.
- **Function `test_invalid_requests_and_dropout_rejected`** ([line 82](../tests/test_arm_training.py#L82)): No interface docstring; inspect the linked implementation.
- **Function `test_cohort_enforces_query_partition_warm_targets_and_caps`** ([line 89](../tests/test_arm_training.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_selection_serializes_numpy_comparisons_and_locks_controls`** ([line 108](../tests/test_arm_training.py#L108)): No interface docstring; inspect the linked implementation.

## `tests/test_author_linkpred.py`

[Source](../tests/test_author_linkpred.py)

No interface docstring; inspect the linked implementation.

- **Function `test_author_adapters_reverse_symmetry_and_gradients`** ([line 15](../tests/test_author_linkpred.py#L15)): No interface docstring; inspect the linked implementation.

## `tests/test_check_coverage_shortcut.py`

[Source](../tests/test_check_coverage_shortcut.py)

Unit tests for the Phase 2 coverage-only shortcut probe.

- **Function `test_coverage_class_counts_encoded_endpoints`** ([line 13](../tests/test_check_coverage_shortcut.py#L13)): No interface docstring; inspect the linked implementation.
- **Function `test_coverage_class_ignores_non_coverage_signal`** ([line 22](../tests/test_check_coverage_shortcut.py#L22)): The class must depend only on has_seq, not on node index magnitude (a stand-in for "no degree/id leakage into the score").
- **Function `test_coverage_contingency_fractions_sum_to_one`** ([line 33](../tests/test_check_coverage_shortcut.py#L33)): No interface docstring; inspect the linked implementation.
- **Function `test_coverage_contingency_handles_empty_class`** ([line 49](../tests/test_check_coverage_shortcut.py#L49)): No interface docstring; inspect the linked implementation.
- **Function `test_matching_quality_near_half_when_balanced`** ([line 57](../tests/test_check_coverage_shortcut.py#L57)): No interface docstring; inspect the linked implementation.
- **Function `test_matching_quality_detects_real_degree_shortcut`** ([line 68](../tests/test_check_coverage_shortcut.py#L68)): No interface docstring; inspect the linked implementation.

## `tests/test_cold_start_splits.py`

[Source](../tests/test_cold_start_splits.py)

Tests for cold-start splits and type-constrained (bipartite) negatives.

- **Function `test_cold_start_holds_out_nodes`** ([line 14](../tests/test_cold_start_splits.py#L14)): No interface docstring; inspect the linked implementation.
- **Function `test_select_cold_nodes_fraction`** ([line 28](../tests/test_cold_start_splits.py#L28)): No interface docstring; inspect the linked implementation.
- **Function `test_typed_negatives_stay_bipartite`** ([line 35](../tests/test_cold_start_splits.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `test_labeled_split_typed_negatives_balanced`** ([line 49](../tests/test_cold_start_splits.py#L49)): No interface docstring; inspect the linked implementation.

## `tests/test_cold_training.py`

[Source](../tests/test_cold_training.py)

No interface docstring; inspect the linked implementation.

- **Function `fixture`** ([line 14](../tests/test_cold_training.py#L14)): No interface docstring; inspect the linked implementation.
- **Function `test_label_expansion_preserves_candidates_and_excludes_all_supervised_message_edges`** ([line 22](../tests/test_cold_training.py#L22)): No interface docstring; inspect the linked implementation.
- **Function `test_head_sampler_preserves_query_blocks_and_masks_only_training_nodes`** ([line 46](../tests/test_cold_training.py#L46)): No interface docstring; inspect the linked implementation.
- **Function `test_training_selection_replication_and_checkpoint_replay_end_to_end`** ([line 60](../tests/test_cold_training.py#L60)): No interface docstring; inspect the linked implementation.

## `tests/test_deadline_controls.py`

[Source](../tests/test_deadline_controls.py)

Small exact checks for the additional project controls.

- **Function `test_bounded_generic_search_agrees_with_complete_dp_when_budget_is_exhaustive`** ([line 11](../tests/test_deadline_controls.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_two_step_control_checks_joint_output_instead_of_intermediate_string`** ([line 19](../tests/test_deadline_controls.py#L19)): No interface docstring; inspect the linked implementation.

## `tests/test_deadline_projects.py`

[Source](../tests/test_deadline_projects.py)

Independent enumeration and invariance checks for the deadline projects.

- **Function `test_dictionary_keeps_all_four_canonical_classes_without_alias_copies`** ([line 16](../tests/test_deadline_projects.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_normalization_rejects_missing_or_ambiguous_bases`** ([line 22](../tests/test_deadline_projects.py#L22)): No interface docstring; inspect the linked implementation.
- **Function `test_automaton_matches_independent_find_for_nested_overlapping_suffixes`** ([line 27](../tests/test_deadline_projects.py#L27)): No interface docstring; inspect the linked implementation.
- **Function `test_edit_shortest_path_matches_full_string_enumeration`** ([line 38](../tests/test_deadline_projects.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_exact_edit_can_cross_two_overlapping_original_sites`** ([line 56](../tests/test_deadline_projects.py#L56)): No interface docstring; inspect the linked implementation.
- **Function `test_edit_constraints_forbid_new_sites_and_protected_changes`** ([line 63](../tests/test_deadline_projects.py#L63)): No interface docstring; inspect the linked implementation.
- **Function `test_greedy_edits_satisfy_complete_constraints_when_feasible`** ([line 71](../tests/test_deadline_projects.py#L71)): No interface docstring; inspect the linked implementation.
- **Function `test_seed_score_has_one_strongest_class_per_anchor`** ([line 78](../tests/test_deadline_projects.py#L78)): No interface docstring; inspect the linked implementation.
- **Function `test_shared_mixture_can_certify_where_independent_intervals_cannot`** ([line 85](../tests/test_deadline_projects.py#L85)): No interface docstring; inspect the linked implementation.
- **Function `test_topk_boundary_ties_are_pessimistic_and_not_arbitrary_id_winners`** ([line 92](../tests/test_deadline_projects.py#L92)): No interface docstring; inspect the linked implementation.
- **Function `test_mixture_maximum_rank_matches_individual_line_crossing_enumeration`** ([line 102](../tests/test_deadline_projects.py#L102)): No interface docstring; inspect the linked implementation.
- **Function `test_group_weighting_and_metrics_do_not_count_large_groups_twice`** ([line 121](../tests/test_deadline_projects.py#L121)): No interface docstring; inspect the linked implementation.
- **Function `test_partition_solver_matches_independent_complete_cut_search`** ([line 131](../tests/test_deadline_projects.py#L131)): No interface docstring; inspect the linked implementation.
- **Function `test_reconstruction_uses_no_hidden_within_segment_counts`** ([line 146](../tests/test_deadline_projects.py#L146)): No interface docstring; inspect the linked implementation.
- **Function `test_segment_template_is_group_balanced_and_has_zero_safe_costs`** ([line 155](../tests/test_deadline_projects.py#L155)): No interface docstring; inspect the linked implementation.
- **Function `test_affected_windows_exactly_cover_intersections`** ([line 163](../tests/test_deadline_projects.py#L163)): No interface docstring; inspect the linked implementation.
- **Function `test_incremental_update_matches_full_independent_scan`** ([line 171](../tests/test_deadline_projects.py#L171)): No interface docstring; inspect the linked implementation.
- **Function `test_action_oof_folds_keep_groups_disjoint_and_cover_each_row_once`** ([line 181](../tests/test_deadline_projects.py#L181)): No interface docstring; inspect the linked implementation.
- **Function `test_invalid_positions_and_partitions_fail_explicitly`** ([line 191](../tests/test_deadline_projects.py#L191)): No interface docstring; inspect the linked implementation.

## `tests/test_dedup.py`

[Source](../tests/test_dedup.py)

Tests for src/graph/dedup.py (evidence-tier and identity dedup utilities).

- **Function `test_canonical_pair_is_order_independent`** ([line 14](../tests/test_dedup.py#L14)): No interface docstring; inspect the linked implementation.
- **Function `test_collect_pair_tiers_groups_by_canonical_pair`** ([line 18](../tests/test_dedup.py#L18)): No interface docstring; inspect the linked implementation.
- **Function `test_tier_overlap_summary_counts_multi_tier_pairs`** ([line 29](../tests/test_dedup.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_surviving_after_removing_clip_overlap`** ([line 42](../tests/test_dedup.py#L42)): No interface docstring; inspect the linked implementation.
- **Function `test_count_reverse_duplicate_rows`** ([line 55](../tests/test_dedup.py#L55)): No interface docstring; inspect the linked implementation.
- **Function `test_find_transcript_gene_redundant_edges_detects_shared_partner`** ([line 63](../tests/test_dedup.py#L63)): No interface docstring; inspect the linked implementation.
- **Function `test_find_transcript_gene_redundant_edges_no_false_positive_without_shared_partner`** ([line 74](../tests/test_dedup.py#L74)): No interface docstring; inspect the linked implementation.

## `tests/test_disease_id_norm.py`

[Source](../tests/test_disease_id_norm.py)

Tests for disease name normalization and grounding to canonical ids.

- **Class `_FakeOntology`** ([line 10](../tests/test_disease_id_norm.py#L10)): No interface docstring; inspect the linked implementation.
  - `_FakeOntology.__init__` ([line 11](../tests/test_disease_id_norm.py#L11)): No interface docstring; inspect the linked implementation.
  - `_FakeOntology.match` ([line 14](../tests/test_disease_id_norm.py#L14)): No interface docstring; inspect the linked implementation.
- **Function `test_normalize_strips_punctuation_and_case`** ([line 18](../tests/test_disease_id_norm.py#L18)): No interface docstring; inspect the linked implementation.
- **Function `test_canonicalize_freetext_without_ontology`** ([line 24](../tests/test_disease_id_norm.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_canonicalize_grounds_to_doid`** ([line 30](../tests/test_disease_id_norm.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `test_canonicalize_empty`** ([line 37](../tests/test_disease_id_norm.py#L37)): No interface docstring; inspect the linked implementation.

## `tests/test_disease_ontology_parser.py`

[Source](../tests/test_disease_ontology_parser.py)

Tests for the Disease Ontology parser and grounding index.

- **Function `_write`** ([line 38](../tests/test_disease_ontology_parser.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_parses_terms_and_fields`** ([line 44](../tests/test_disease_ontology_parser.py#L44)): No interface docstring; inspect the linked implementation.
- **Function `test_match_name_and_synonym`** ([line 53](../tests/test_disease_ontology_parser.py#L53)): No interface docstring; inspect the linked implementation.
- **Function `test_comma_reversed_match`** ([line 60](../tests/test_disease_ontology_parser.py#L60)): No interface docstring; inspect the linked implementation.
- **Function `test_obsolete_excluded_from_index`** ([line 66](../tests/test_disease_ontology_parser.py#L66)): No interface docstring; inspect the linked implementation.

## `tests/test_disease_parsers.py`

[Source](../tests/test_disease_parsers.py)

Tests for HMDD / LncRNADisease parsers and the processed-dataset builder.

- **Function `test_hmdd_parser_fields_and_skips`** ([line 31](../tests/test_disease_parsers.py#L31)): No interface docstring; inspect the linked implementation.
- **Function `test_lncrna_disease_category_and_species_filter`** ([line 41](../tests/test_disease_parsers.py#L41)): No interface docstring; inspect the linked implementation.
- **Function `test_build_processed_dataset_dedup_and_files`** ([line 52](../tests/test_disease_parsers.py#L52)): No interface docstring; inspect the linked implementation.

## `tests/test_encoders_fallback.py`

[Source](../tests/test_encoders_fallback.py)

Tests for the no-sequence / model-unavailable paths of the encoders. These avoid loading the large RNA-FM / BioBERT models by forcing the failure path, so they run fast and offline. A missing or un-embeddable sequence must produce a zero feature row (never a per-id hash vector): a unique fingerprint per no-sequence node would be a trivially separable shortcut for a downstream GNN. See ``src.models.hetero_gnn.SequenceFeatureBlock`` for how those zero rows are actually filled in (a learned per-subtype embedding), which is out of scope for this encoder.

- **Function `test_rnafm_missing_sequence_gives_zero_vector`** ([line 20](../tests/test_encoders_fallback.py#L20)): No interface docstring; inspect the linked implementation.
- **Function `test_rnafm_zero_vector_when_model_unavailable`** ([line 29](../tests/test_encoders_fallback.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_missing_sequence_is_not_cached_over_a_later_sequence`** ([line 38](../tests/test_encoders_fallback.py#L38)): A zero row written while a sequence was missing must not become sticky. Regression guard: the cache was once keyed on the node id alone, so a node encoded before its sequence was available kept its (then hash-based, now zero) vector forever.
- **Function `test_encoded_mask_marks_only_genuine_embeddings`** ([line 64](../tests/test_encoders_fallback.py#L64)): No interface docstring; inspect the linked implementation.
- **Class `_FakeBatchConverter`** ([line 73](../tests/test_encoders_fallback.py#L73)): Mimics ``alphabet.get_batch_converter()`` closely enough for _embed_batch.
  - `_FakeBatchConverter.__call__` ([line 76](../tests/test_encoders_fallback.py#L76)): No interface docstring; inspect the linked implementation.
- **Class `_FakeRNAFMModel`** ([line 83](../tests/test_encoders_fallback.py#L83)): No interface docstring; inspect the linked implementation.
  - `_FakeRNAFMModel.__call__` ([line 84](../tests/test_encoders_fallback.py#L84)): No interface docstring; inspect the linked implementation.
- **Function `test_embed_batch_empty_after_cleaning_stays_zero_and_unencoded`** ([line 89](../tests/test_encoders_fallback.py#L89)): A sequence made only of characters outside the RNA-FM alphabet cleans to empty; it must fall back to a zero row, not skip cleaning and be embedded.
- **Function `test_text_encoder_fallback`** ([line 108](../tests/test_encoders_fallback.py#L108)): No interface docstring; inspect the linked implementation.

## `tests/test_evidence.py`

[Source](../tests/test_evidence.py)

Tests for evidence-field normalization and tier classification.

- **Function `test_canonicalize_data_source_token_strips_gse_suffix`** ([line 15](../tests/test_evidence.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_canonicalize_data_source_token_case_only_duplicates`** ([line 24](../tests/test_evidence.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_normalize_token_set_strips_dedupes_sorts`** ([line 30](../tests/test_evidence.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `test_normalize_case_fold_set_collapses_case_variants`** ([line 35](../tests/test_evidence.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `test_normalize_data_source_set_merges_gse_variants`** ([line 40](../tests/test_evidence.py#L40)): No interface docstring; inspect the linked implementation.
- **Function `test_normalize_display_set_preserves_casing_dedupes_by_fold`** ([line 45](../tests/test_evidence.py#L45)): No interface docstring; inspect the linked implementation.
- **Function `test_classify_evidence_rise_is_experimental_direct`** ([line 54](../tests/test_evidence.py#L54)): No interface docstring; inspect the linked implementation.
- **Function `test_classify_evidence_clip_anchored_prediction`** ([line 59](../tests/test_evidence.py#L59)): No interface docstring; inspect the linked implementation.
- **Function `test_classify_evidence_literature_curated`** ([line 66](../tests/test_evidence.py#L66)): No interface docstring; inspect the linked implementation.
- **Function `test_classify_evidence_coexpression`** ([line 73](../tests/test_evidence.py#L73)): No interface docstring; inspect the linked implementation.
- **Function `test_classify_evidence_unspecified_when_nothing_matches`** ([line 78](../tests/test_evidence.py#L78)): No interface docstring; inspect the linked implementation.
- **Function `test_best_tier_prefers_most_direct`** ([line 82](../tests/test_evidence.py#L82)): No interface docstring; inspect the linked implementation.

## `tests/test_featurize_graph.py`

[Source](../tests/test_featurize_graph.py)

Tests for the has_sequence alignment and feature-contamination guard added to scripts/featurize_graph.py.

- **Function `test_read_has_sequence_aligns_by_idx_position`** ([line 21](../tests/test_featurize_graph.py#L21)): No interface docstring; inspect the linked implementation.
- **Function `test_no_feature_contamination_passes_on_clean_data`** ([line 35](../tests/test_featurize_graph.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `test_no_feature_contamination_flags_all_zero_real_row`** ([line 44](../tests/test_featurize_graph.py#L44)): No interface docstring; inspect the linked implementation.
- **Function `test_no_feature_contamination_flags_duplicate_real_and_fallback_row`** ([line 52](../tests/test_featurize_graph.py#L52)): No interface docstring; inspect the linked implementation.

## `tests/test_five_ideas.py`

[Source](../tests/test_five_ideas.py)

Independent exact references for source failures and observation decisions.

- **Function `test_alternative_witness_survives_source_deletion`** ([line 16](../tests/test_five_ideas.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_source_bounds_against_all_graphs_and_failure_sets`** ([line 25](../tests/test_five_ideas.py#L25)): No interface docstring; inspect the linked implementation.
- **Function `test_common_neighbor_bound_is_duplicate_invariant`** ([line 38](../tests/test_five_ideas.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_maximin_matches_independent_exhaustive_selection`** ([line 46](../tests/test_five_ideas.py#L46)): No interface docstring; inspect the linked implementation.
- **Function `test_rectangular_uncertainty_reduces_to_lower_bound_sorting`** ([line 54](../tests/test_five_ideas.py#L54)): No interface docstring; inspect the linked implementation.
- **Function `test_observationally_equivalent_worlds_reverse_true_ranking`** ([line 61](../tests/test_five_ideas.py#L61)): No interface docstring; inspect the linked implementation.
- **Function `test_acquisition_requires_both_endpoints_and_pays_cache_once`** ([line 69](../tests/test_five_ideas.py#L69)): No interface docstring; inspect the linked implementation.
- **Function `test_assay_rank_distinguishes_confounded_and_crossed_designs`** ([line 79](../tests/test_five_ideas.py#L79)): No interface docstring; inspect the linked implementation.
- **Function `test_mutation_parser_does_not_turn_successful_designs_into_response_truth`** ([line 89](../tests/test_five_ideas.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_ap_matches_independent_library_including_ties`** ([line 98](../tests/test_five_ideas.py#L98)): No interface docstring; inspect the linked implementation.
- **Function `test_npinter_zip_suffix_does_not_trust_member_paths`** ([line 103](../tests/test_five_ideas.py#L103)): No interface docstring; inspect the linked implementation.
- **Function `test_source_preparation_deduplicates_witnesses_and_preserves_known_exclusions`** ([line 114](../tests/test_five_ideas.py#L114)): No interface docstring; inspect the linked implementation.

## `tests/test_followup_pilots.py`

[Source](../tests/test_followup_pilots.py)

Check source count joins, sampling correction and constrained observable models.

- **Function `test_counts_use_declared_technical_primers_and_merge_duplicates`** ([line 11](../tests/test_followup_pilots.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_counts_reject_invalid_source_records`** ([line 22](../tests/test_followup_pilots.py#L22)): No interface docstring; inspect the linked implementation.
- **Function `test_sorting_correction_removes_unequal_sequencing_depth`** ([line 27](../tests/test_followup_pilots.py#L27)): No interface docstring; inspect the linked implementation.
- **Function `test_sorting_correction_rejects_unobserved_bins`** ([line 33](../tests/test_followup_pilots.py#L33)): No interface docstring; inspect the linked implementation.
- **Function `test_group_cohorts_are_disjoint_and_input_order_invariant`** ([line 38](../tests/test_followup_pilots.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_sequence_features_do_not_confuse_rna_alphabet_or_padding`** ([line 48](../tests/test_followup_pilots.py#L48)): No interface docstring; inspect the linked implementation.
- **Function `test_distribution_model_predicts_valid_probabilities_and_gradients`** ([line 58](../tests/test_followup_pilots.py#L58)): No interface docstring; inspect the linked implementation.
- **Function `test_survival_curves_are_positive_monotone_and_initially_one`** ([line 69](../tests/test_followup_pilots.py#L69)): No interface docstring; inspect the linked implementation.
- **Function `test_distribution_error_weights_parent_contexts_equally`** ([line 81](../tests/test_followup_pilots.py#L81)): No interface docstring; inspect the linked implementation.

## `tests/test_generate_resource_report.py`

[Source](../tests/test_generate_resource_report.py)

Tests for the Phase-E resource report's coverage-by-tier joins.

- **Function `_write_node_index`** ([line 16](../tests/test_generate_resource_report.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `_write_edges`** ([line 23](../tests/test_generate_resource_report.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `test_node_has_sequence_map_reads_boolean_flag`** ([line 34](../tests/test_generate_resource_report.py#L34)): No interface docstring; inspect the linked implementation.
- **Function `test_coverage_by_tier_buckets_edges_by_endpoint_coverage`** ([line 41](../tests/test_generate_resource_report.py#L41)): No interface docstring; inspect the linked implementation.
- **Function `test_coverage_by_tier_missing_node_treated_as_not_encoded`** ([line 58](../tests/test_generate_resource_report.py#L58)): No interface docstring; inspect the linked implementation.
- **Function `test_tier_node_overlap_counts_shared_nodes`** ([line 66](../tests/test_generate_resource_report.py#L66)): No interface docstring; inspect the linked implementation.
- **Function `test_tier_node_overlap_empty_tier_a_returns_zero_fraction`** ([line 81](../tests/test_generate_resource_report.py#L81)): No interface docstring; inspect the linked implementation.

## `tests/test_gpu_pipelines.py`

[Source](../tests/test_gpu_pipelines.py)

Smoke-to-training continuation must keep its GPU and honor per-run failure.

- **Function `test_smoke_and_full_training_use_the_same_gpu`** ([line 10](../tests/test_gpu_pipelines.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_failed_smoke_does_not_start_its_full_run`** ([line 19](../tests/test_gpu_pipelines.py#L19)): No interface docstring; inspect the linked implementation.

## `tests/test_graph_build.py`

[Source](../tests/test_graph_build.py)

Tests for RNA-RNA graph construction, filtering, dedup, and stats.

- **Function `_edge`** ([line 17](../tests/test_graph_build.py#L17)): No interface docstring; inspect the linked implementation.
- **Function `_config`** ([line 39](../tests/test_graph_build.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `test_protein_and_dna_edges_dropped`** ([line 51](../tests/test_graph_build.py#L51)): No interface docstring; inspect the linked implementation.
- **Function `test_mrna_inclusion_flag`** ([line 62](../tests/test_graph_build.py#L62)): No interface docstring; inspect the linked implementation.
- **Function `test_organism_filter`** ([line 68](../tests/test_graph_build.py#L68)): No interface docstring; inspect the linked implementation.
- **Function `test_undirected_dedup_counts_sources`** ([line 74](../tests/test_graph_build.py#L74)): No interface docstring; inspect the linked implementation.
- **Function `test_n_sources_counts_distinct_evidence_tuples`** ([line 89](../tests/test_graph_build.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_interaction_class_and_level_tokens_are_normalized`** ([line 100](../tests/test_graph_build.py#L100)): No interface docstring; inspect the linked implementation.
- **Function `test_data_source_gse_and_case_variants_canonicalize`** ([line 113](../tests/test_graph_build.py#L113)): No interface docstring; inspect the linked implementation.
- **Function `test_evidence_tier_assigned_to_edge`** ([line 123](../tests/test_graph_build.py#L123)): No interface docstring; inspect the linked implementation.
- **Function `test_min_degree_pruning`** ([line 129](../tests/test_graph_build.py#L129)): No interface docstring; inspect the linked implementation.
- **Function `test_statistics_and_examples`** ([line 139](../tests/test_graph_build.py#L139)): No interface docstring; inspect the linked implementation.
- **Function `test_save_and_load_roundtrip`** ([line 157](../tests/test_graph_build.py#L157)): No interface docstring; inspect the linked implementation.
- **Function `test_disease_fallback_adds_edges`** ([line 168](../tests/test_graph_build.py#L168)): No interface docstring; inspect the linked implementation.

## `tests/test_graphgpt_author.py`

[Source](../tests/test_graphgpt_author.py)

GraphGPT uses native tokens while excluding queried edges and cold neighbors.

- **Function `tokenizer`** ([line 15](../tests/test_graphgpt_author.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_native_eulerian_query_tokenization_is_reproducible_and_cold_safe`** ([line 24](../tests/test_graphgpt_author.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_native_graphgpt_supervised_and_smtp_gradients`** ([line 39](../tests/test_graphgpt_author.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `test_adapter_pretraining_transfer_padding_and_checkpoint`** ([line 68](../tests/test_graphgpt_author.py#L68)): No interface docstring; inspect the linked implementation.

## `tests/test_hetero_gnn.py`

[Source](../tests/test_hetero_gnn.py)

Tests for the pure-PyTorch heterogeneous GNN encoders and decoders.

- **Function `_toy`** ([line 16](../tests/test_hetero_gnn.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_scatter_mean`** ([line 29](../tests/test_hetero_gnn.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_scatter_softmax_normalizes_per_dst`** ([line 36](../tests/test_hetero_gnn.py#L36)): No interface docstring; inspect the linked implementation.
- **Function `test_all_models_forward_backward`** ([line 44](../tests/test_hetero_gnn.py#L44)): No interface docstring; inspect the linked implementation.
- **Function `test_decoder_modes`** ([line 61](../tests/test_hetero_gnn.py#L61)): No interface docstring; inspect the linked implementation.
- **Function `test_num_layers_zero_is_feature_only`** ([line 70](../tests/test_hetero_gnn.py#L70)): No interface docstring; inspect the linked implementation.
- **Function `test_no_sequence_embedding_shares_vector_per_subtype`** ([line 80](../tests/test_hetero_gnn.py#L80)): No interface docstring; inspect the linked implementation.
- **Function `test_sequence_feature_block_output_width_and_passthrough`** ([line 89](../tests/test_hetero_gnn.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_sequence_feature_block_gradients_flow_to_no_seq_embedding`** ([line 108](../tests/test_hetero_gnn.py#L108)): No interface docstring; inspect the linked implementation.
- **Function `test_hetero_encoder_uses_sequence_feature_block_when_configured`** ([line 125](../tests/test_hetero_gnn.py#L125)): No interface docstring; inspect the linked implementation.
- **Function `test_end_to_end_smoke_no_sequence_embedding_trains`** ([line 155](../tests/test_hetero_gnn.py#L155)): Fast synthetic forward+backward+optimizer-step smoke check. Verifies the whole has_sequence/subtype_id path is wired correctly end to end: loss changes after a few steps and the learned no-sequence embedding receives non-zero gradients.

## `tests/test_id_reconcile.py`

[Source](../tests/test_id_reconcile.py)

Tests for the RNA id crosswalk (disease canonical ids -> graph node keys).

- **Function `_graph`** ([line 12](../tests/test_id_reconcile.py#L12)): No interface docstring; inspect the linked implementation.
- **Function `test_crosswalk_matches_symbol_and_accession`** ([line 23](../tests/test_id_reconcile.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `test_crosswalk_unmatched_returns_none`** ([line 35](../tests/test_id_reconcile.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `test_mirbase_name_to_acc`** ([line 40](../tests/test_id_reconcile.py#L40)): No interface docstring; inspect the linked implementation.

## `tests/test_ijcai_pilots.py`

[Source](../tests/test_ijcai_pilots.py)

Independent small oracles for graph repair, score bounds and folding parsers.

- **Function `test_bpseq_reciprocity_and_grammar_exclusions`** ([line 15](../tests/test_ijcai_pilots.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_fasta_reader_keeps_ids_multiline_and_rejects_headerless_input`** ([line 24](../tests/test_ijcai_pilots.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_fold_inside_outside_matches_enumeration`** ([line 33](../tests/test_ijcai_pilots.py#L33)): No interface docstring; inspect the linked implementation.
- **Function `test_conformal_finite_sample_infinite_quantile`** ([line 46](../tests/test_ijcai_pilots.py#L46)): No interface docstring; inspect the linked implementation.
- **Function `test_repair_exactly_matches_rebuilt_objective`** ([line 52](../tests/test_ijcai_pilots.py#L52)): No interface docstring; inspect the linked implementation.
- **Function `test_identity_merge_changes_neighbors_and_collapses_examples`** ([line 62](../tests/test_ijcai_pilots.py#L62)): No interface docstring; inspect the linked implementation.
- **Function `test_score_bound_and_search_match_exhaustive_adversarial_cases`** ([line 72](../tests/test_ijcai_pilots.py#L72)): No interface docstring; inspect the linked implementation.
- **Function `test_chemical_annotations_preserve_positional_and_terminal_tokens`** ([line 91](../tests/test_ijcai_pilots.py#L91)): No interface docstring; inspect the linked implementation.
- **Function `test_bad_archive_record_is_logged_without_discarding_valid_records`** ([line 99](../tests/test_ijcai_pilots.py#L99)): No interface docstring; inspect the linked implementation.

## `tests/test_integrated_evidence.py`

[Source](../tests/test_integrated_evidence.py)

Source witnesses and publication splits must survive database duplication.

- **Function `test_experimental_parser_filters_species_and_types`** ([line 9](../tests/test_integrated_evidence.py#L9)): No interface docstring; inspect the linked implementation.
- **Function `test_unknown_schema_is_not_silently_empty`** ([line 22](../tests/test_integrated_evidence.py#L22)): No interface docstring; inspect the linked implementation.
- **Function `test_publication_parsing_and_duplicate_ingestion`** ([line 29](../tests/test_integrated_evidence.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_all_answer_publications_stay_in_one_partition`** ([line 37](../tests/test_integrated_evidence.py#L37)): No interface docstring; inspect the linked implementation.
- **Function `test_official_misspelled_species_header`** ([line 48](../tests/test_integrated_evidence.py#L48)): No interface docstring; inspect the linked implementation.

## `tests/test_integrated_metrics.py`

[Source](../tests/test_integrated_metrics.py)

Independent AP agrees at ties, and paired uncertainty preserves disease pairing.

- **Function `test_independent_ap`** ([line 10](../tests/test_integrated_metrics.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_paired_constant_difference`** ([line 15](../tests/test_integrated_metrics.py#L15)): No interface docstring; inspect the linked implementation.

## `tests/test_integrated_protocol.py`

[Source](../tests/test_integrated_protocol.py)

Training contexts and ontology features must not incorporate held-out labels.

- **Function `test_ontology_features_use_only_ancestry`** ([line 10](../tests/test_integrated_protocol.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_sequence_groups_and_message_labels_are_separate`** ([line 17](../tests/test_integrated_protocol.py#L17)): No interface docstring; inspect the linked implementation.
- **Function `test_path_scores_are_batch_independent`** ([line 28](../tests/test_integrated_protocol.py#L28)): No interface docstring; inspect the linked implementation.

## `tests/test_joint_graph.py`

[Source](../tests/test_joint_graph.py)

No interface docstring; inspect the linked implementation.

- **Function `test_aliases_reject_ambiguous_identifiers`** ([line 12](../tests/test_joint_graph.py#L12)): No interface docstring; inspect the linked implementation.
- **Function `test_physical_parser_filters_score_loops_and_reverse_duplicates`** ([line 16](../tests/test_joint_graph.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_partition_rejects_reversed_duplicate`** ([line 23](../tests/test_joint_graph.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `test_cold_groups_are_disjoint_and_cross_edges_counted`** ([line 28](../tests/test_joint_graph.py#L28)): No interface docstring; inspect the linked implementation.
- **Function `test_ties_receive_average_rank_and_permutation_invariant`** ([line 40](../tests/test_joint_graph.py#L40)): No interface docstring; inspect the linked implementation.
- **Function `test_candidates_preserve_cold_anchor_type_and_filter_known_pairs`** ([line 47](../tests/test_joint_graph.py#L47)): No interface docstring; inspect the linked implementation.
- **Function `test_candidates_report_shortfalls_without_relaxing_constraints`** ([line 57](../tests/test_joint_graph.py#L57)): No interface docstring; inspect the linked implementation.

## `tests/test_kg_explorer.py`

[Source](../tests/test_kg_explorer.py)

No interface docstring; inspect the linked implementation.

- **Function `test_evidence_join_keeps_distinct_identifiers_and_combines_relations`** ([line 11](../tests/test_kg_explorer.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_graph_export_preserves_aliases_counts_and_actual_annotations`** ([line 21](../tests/test_kg_explorer.py#L21)): No interface docstring; inspect the linked implementation.
- **Function `test_registry_names_are_organism_matched_and_ambiguity_is_rejected`** ([line 35](../tests/test_kg_explorer.py#L35)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_adapters.py`

[Source](../tests/test_leaderboard_adapters.py)

Verify author adapters keep declared dimensions and undirected score gradients.

- **Function `test_adapter_inheritance_preserves_dimension_and_source`** ([line 15](../tests/test_leaderboard_adapters.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_author_kge_dimension_symmetry_and_gradients`** ([line 24](../tests/test_leaderboard_adapters.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_author_graph_models_forward_backward_and_symmetry`** ([line 41](../tests/test_leaderboard_adapters.py#L41)): No interface docstring; inspect the linked implementation.
- **Function `test_native_kbc_scores_auxiliary_objective_and_gradients`** ([line 66](../tests/test_leaderboard_adapters.py#L66)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_augmentation.py`

[Source](../tests/test_leaderboard_augmentation.py)

Check walk augmentation cannot introduce held-out identities or label conflicts.

- **Function `test_walk_pairs_use_training_nodes_and_exclude_fixed_negatives`** ([line 14](../tests/test_leaderboard_augmentation.py#L14)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_ensembles.py`

[Source](../tests/test_leaderboard_ensembles.py)

Ensemble fitting uses validation inputs and preserves author aggregation.

- **Function `test_rank_reference_is_label_free_and_query_order_independent`** ([line 15](../tests/test_leaderboard_ensembles.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_native_ensemble_objective_and_seeded_validation_selection`** ([line 24](../tests/test_leaderboard_ensembles.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_hyperfusion_uses_only_validation_modalities`** ([line 50](../tests/test_leaderboard_ensembles.py#L50)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_inventory.py`

[Source](../tests/test_leaderboard_inventory.py)

Leaderboard coverage must retain repeated rows and distinguish source links.

- **Function `test_rows_preserve_duplicate_variants_and_normalize_markdown`** ([line 5](../tests/test_leaderboard_inventory.py#L5)): No interface docstring; inspect the linked implementation.
- **Function `test_repository_boundaries_and_non_github_references`** ([line 18](../tests/test_leaderboard_inventory.py#L18)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_native.py`

[Source](../tests/test_leaderboard_native.py)

Native embedding files must preserve IDs, dimensions, and cold fallback.

- **Function `test_native_embedding_order_and_unseen_fallback`** ([line 10](../tests/test_leaderboard_native.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_native_embedding_rejects_invalid_artifacts`** ([line 22](../tests/test_leaderboard_native.py#L22)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_pair_features.py`

[Source](../tests/test_leaderboard_pair_features.py)

Verify exact native shortest-path and heuristic preprocessing semantics.

- **Function `test_path_count_matches_explicit_networkx_enumeration`** ([line 15](../tests/test_leaderboard_pair_features.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_native_pair_features_use_query_deleted_topology`** ([line 23](../tests/test_leaderboard_pair_features.py#L23)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_proposals.py`

[Source](../tests/test_leaderboard_proposals.py)

Native EPS guesses preserve training-only candidate structure and augmentation.

- **Function `test_two_hop_proposals_exclude_observed_edges_self_pairs_and_cold_nodes`** ([line 16](../tests/test_leaderboard_proposals.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_eps_native_graph_construction_scores_and_gradients`** ([line 24](../tests/test_leaderboard_proposals.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_eps_native_heuristics_match_definition_with_isolated_nodes`** ([line 48](../tests/test_leaderboard_proposals.py#L48)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_queue.py`

[Source](../tests/test_leaderboard_queue.py)

Verification must distinguish pending work, dependency failure, and completion.

- **Function `test_dependency_failure_is_terminal_without_fabricating_child_results`** ([line 10](../tests/test_leaderboard_queue.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_verification_rejects_dependency_cycle`** ([line 22](../tests/test_leaderboard_queue.py#L22)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_remaining.py`

[Source](../tests/test_leaderboard_remaining.py)

Sampling and structural distance adapters retain gradients on cold-safe graphs.

- **Function `test_native_remaining_training_and_cold_inference`** ([line 16](../tests/test_leaderboard_remaining.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_cold_node_features_cannot_change_native_training_loss`** ([line 47](../tests/test_leaderboard_remaining.py#L47)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_subgraphs.py`

[Source](../tests/test_leaderboard_subgraphs.py)

Native enclosing subgraphs must never retain a queried training edge.

- **Function `test_cache_compression_preserves_graph_arrays`** ([line 19](../tests/test_leaderboard_subgraphs.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_native_seal_query_removal_labels_and_undirected_identity`** ([line 31](../tests/test_leaderboard_subgraphs.py#L31)): No interface docstring; inspect the linked implementation.
- **Function `test_native_seal_cached_forward_symmetry_and_gradients`** ([line 49](../tests/test_leaderboard_subgraphs.py#L49)): No interface docstring; inspect the linked implementation.
- **Function `test_structural_author_models_keep_scores_and_gradients`** ([line 77](../tests/test_leaderboard_subgraphs.py#L77)): No interface docstring; inspect the linked implementation.
- **Function `test_posplus_block_diffusion_matches_native_preprocessing_and_scores`** ([line 133](../tests/test_leaderboard_subgraphs.py#L133)): No interface docstring; inspect the linked implementation.

## `tests/test_leaderboard_topology.py`

[Source](../tests/test_leaderboard_topology.py)

Audit native factorization, cold identities, and training-only anchor inputs.

- **Function `example`** ([line 16](../tests/test_leaderboard_topology.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_nodepiece_anchors_and_coarse_relations_exclude_heldout_ids`** ([line 30](../tests/test_leaderboard_topology.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `test_factored_gnnhe_matches_entire_native_forward`** ([line 41](../tests/test_leaderboard_topology.py#L41)): No interface docstring; inspect the linked implementation.
- **Function `test_distance_attributes_match_author_formula_and_cold_gradients`** ([line 55](../tests/test_leaderboard_topology.py#L55)): No interface docstring; inspect the linked implementation.
- **Function `test_mad_random_supports_do_not_train_cold_identity_parameters`** ([line 74](../tests/test_leaderboard_topology.py#L74)): No interface docstring; inspect the linked implementation.
- **Function `test_dea_sparse_features_match_dense_native_formulas`** ([line 90](../tests/test_leaderboard_topology.py#L90)): No interface docstring; inspect the linked implementation.
- **Function `test_factored_dea_matches_native_forward_and_cold_gradients`** ([line 113](../tests/test_leaderboard_topology.py#L113)): No interface docstring; inspect the linked implementation.
- **Function `test_augmented_lrga_matches_released_column_and_embedding_policy`** ([line 124](../tests/test_leaderboard_topology.py#L124)): No interface docstring; inspect the linked implementation.
- **Function `test_native_walk_encodings_keep_cold_nodes_absorbing_and_reproducible`** ([line 138](../tests/test_leaderboard_topology.py#L138)): No interface docstring; inspect the linked implementation.
- **Function `test_published_autoblm_blocks_match_native_scoring`** ([line 161](../tests/test_leaderboard_topology.py#L161)): No interface docstring; inspect the linked implementation.
- **Function `test_stargraph_cold_ids_have_only_padding_anchors`** ([line 177](../tests/test_leaderboard_topology.py#L177)): No interface docstring; inspect the linked implementation.
- **Function `test_astar_native_frontier_cold_nodes_and_gradients`** ([line 190](../tests/test_leaderboard_topology.py#L190)): No interface docstring; inspect the linked implementation.

## `tests/test_link_predictor.py`

[Source](../tests/test_link_predictor.py)

Tests for the link predictor module.

- **Function `test_forward_shapes`** ([line 9](../tests/test_link_predictor.py#L9)): No interface docstring; inspect the linked implementation.
- **Function `test_feature_only_differs_from_relation_aware`** ([line 21](../tests/test_link_predictor.py#L21)): No interface docstring; inspect the linked implementation.

## `tests/test_meeting_models.py`

[Source](../tests/test_meeting_models.py)

No interface docstring; inspect the linked implementation.

- **Function `test_predictor_is_symmetric_and_has_finite_gradients`** ([line 12](../tests/test_meeting_models.py#L12)): No interface docstring; inspect the linked implementation.
- **Function `test_exact_structural_scores_on_triangle_and_isolate`** ([line 27](../tests/test_meeting_models.py#L27)): No interface docstring; inspect the linked implementation.

## `tests/test_meeting_protocol.py`

[Source](../tests/test_meeting_protocol.py)

No interface docstring; inspect the linked implementation.

- **Function `ring`** ([line 10](../tests/test_meeting_protocol.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_saved_protocol_cold_training_and_auxiliary_structure_exclude_held_nodes`** ([line 15](../tests/test_meeting_protocol.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_scaler_does_not_fit_held_out_rna_features`** ([line 39](../tests/test_meeting_protocol.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `test_scaler_does_not_fit_held_out_protein_features`** ([line 48](../tests/test_meeting_protocol.py#L48)): No interface docstring; inspect the linked implementation.

## `tests/test_meeting_sources.py`

[Source](../tests/test_meeting_sources.py)

No interface docstring; inspect the linked implementation.

- **Function `test_compressed_rnacentral_fasta_preserves_sequence_and_urs`** ([line 10](../tests/test_meeting_sources.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_npinter_bridges_filter_species_reject_conflicts_and_deduplicate`** ([line 17](../tests/test_meeting_sources.py#L17)): No interface docstring; inspect the linked implementation.

## `tests/test_method_tests.py`

[Source](../tests/test_method_tests.py)

Independent checks for edit correspondence, graph constraints and interval sums.

- **Function `test_local_padding_preserves_unknown_bases`** ([line 19](../tests/test_method_tests.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_nested_seed_classes_are_one_physical_candidate`** ([line 26](../tests/test_method_tests.py#L26)): No interface docstring; inspect the linked implementation.
- **Function `test_seed_sites_retain_distinct_overlapping_anchors`** ([line 33](../tests/test_method_tests.py#L33)): No interface docstring; inspect the linked implementation.
- **Function `test_predecessors_use_touching_compatible_intervals`** ([line 39](../tests/test_method_tests.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `test_interval_partition_matches_independent_subset_enumeration`** ([line 44](../tests/test_method_tests.py#L44)): No interface docstring; inspect the linked implementation.
- **Function `test_interval_partition_gradients_and_empty_mask`** ([line 55](../tests/test_method_tests.py#L55)): No interface docstring; inspect the linked implementation.
- **Function `test_quartet_contrast_cancels_additive_sequence_terms`** ([line 62](../tests/test_method_tests.py#L62)): No interface docstring; inspect the linked implementation.
- **Function `test_paired_and_sham_edits_have_verified_full_sequence_motif_counts`** ([line 69](../tests/test_method_tests.py#L69)): No interface docstring; inspect the linked implementation.
- **Function `test_nonisolated_site_does_not_generate_rescue_examples`** ([line 89](../tests/test_method_tests.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_overlapping_family_caps_conserve_mass_and_have_finite_gradients`** ([line 94](../tests/test_method_tests.py#L94)): No interface docstring; inspect the linked implementation.
- **Function `test_family_neighborhoods_deduplicate_edges_keep_overlapping_seeds_and_no_cold_neighbors`** ([line 106](../tests/test_method_tests.py#L106)): No interface docstring; inspect the linked implementation.
- **Function `test_sampling_excludes_known_edges_and_honors_capacity_and_marginals`** ([line 116](../tests/test_method_tests.py#L116)): No interface docstring; inspect the linked implementation.
- **Function `test_assignment_rejects_an_infeasible_distinct_target_pool`** ([line 129](../tests/test_method_tests.py#L129)): No interface docstring; inspect the linked implementation.
- **Function `test_alternate_evaluation_candidates_preserve_target_cold_status`** ([line 135](../tests/test_method_tests.py#L135)): No interface docstring; inspect the linked implementation.
- **Function `test_arm_pooling_is_record_order_invariant_and_has_zero_missing_evidence`** ([line 146](../tests/test_method_tests.py#L146)): No interface docstring; inspect the linked implementation.
- **Function `test_family_predictor_is_pair_symmetric`** ([line 160](../tests/test_method_tests.py#L160)): No interface docstring; inspect the linked implementation.
- **Function `test_empty_site_bags_return_exact_context_prediction`** ([line 172](../tests/test_method_tests.py#L172)): No interface docstring; inspect the linked implementation.
- **Function `test_all_preparers_and_training_objectives_on_explicit_synthetic_fixtures`** ([line 180](../tests/test_method_tests.py#L180)): No interface docstring; inspect the linked implementation.

## `tests/test_mirna_families.py`

[Source](../tests/test_mirna_families.py)

Tests for miRNA seed-family clustering (src/graph/mirna_families.py).

- **Function `test_seed_region_is_nt2_to_8`** ([line 15](../tests/test_mirna_families.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_seed_region_shorter_than_length_is_truncated`** ([line 19](../tests/test_mirna_families.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_cluster_by_seed_groups_identical_seeds`** ([line 23](../tests/test_mirna_families.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `test_cluster_by_seed_merges_single_mismatch_when_tolerated`** ([line 30](../tests/test_mirna_families.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `test_cluster_by_seed_never_merges_across_prefix_buckets`** ([line 38](../tests/test_mirna_families.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_cluster_by_seed_unresolved_nodes_are_singletons`** ([line 44](../tests/test_mirna_families.py#L44)): No interface docstring; inspect the linked implementation.
- **Function `test_resolve_mirna_sequence_prefers_mature_over_precursor`** ([line 52](../tests/test_mirna_families.py#L52)): No interface docstring; inspect the linked implementation.
- **Function `test_resolve_mirna_sequence_falls_back_to_precursor`** ([line 62](../tests/test_mirna_families.py#L62)): No interface docstring; inspect the linked implementation.
- **Function `test_resolve_mirna_sequence_unresolved`** ([line 71](../tests/test_mirna_families.py#L71)): No interface docstring; inspect the linked implementation.
- **Function `test_build_mirna_families_end_to_end`** ([line 79](../tests/test_mirna_families.py#L79)): No interface docstring; inspect the linked implementation.

## `tests/test_new_directions.py`

[Source](../tests/test_new_directions.py)

Guard assay parsing, graph invariants and scanning probability flow.

- **Function `test_sequence_validation_and_real_stop_frame`** ([line 11](../tests/test_new_directions.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_measured_graph_excludes_missing_intermediates`** ([line 20](../tests/test_new_directions.py#L20)): No interface docstring; inspect the linked implementation.
- **Function `test_rdat_multiple_constructs_annotations_and_offsets`** ([line 28](../tests/test_new_directions.py#L28)): No interface docstring; inspect the linked implementation.
- **Function `test_translation_gradients_and_probability_bounds`** ([line 58](../tests/test_new_directions.py#L58)): No interface docstring; inspect the linked implementation.
- **Function `test_event_graph_has_only_forward_destinations`** ([line 76](../tests/test_new_directions.py#L76)): No interface docstring; inspect the linked implementation.

## `tests/test_new_function_pilots.py`

[Source](../tests/test_new_function_pilots.py)

Validate custom source coordinates, hidden-label isolation and shared energies.

- **Function `test_author_json_archive_with_misleading_member_suffix`** ([line 11](../tests/test_new_function_pilots.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_valve_module_inclusive_coordinates_and_aliases`** ([line 20](../tests/test_new_function_pilots.py#L20)): No interface docstring; inspect the linked implementation.
- **Function `test_widest_path_observed_induced_subgraph_and_no_path`** ([line 29](../tests/test_new_function_pilots.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_shared_energy_no_coupling_preserves_physical_ratio`** ([line 38](../tests/test_new_function_pilots.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_path_acquisition_uses_only_purchased_labels`** ([line 50](../tests/test_new_function_pilots.py#L50)): No interface docstring; inspect the linked implementation.

## `tests/test_node_embeddings.py`

[Source](../tests/test_node_embeddings.py)

Tests for the torch node2vec/DeepWalk baseline embeddings.

- **Function `_ring_edges`** ([line 16](../tests/test_node_embeddings.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_build_adjacency_is_undirected_and_deduped`** ([line 20](../tests/test_node_embeddings.py#L20)): No interface docstring; inspect the linked implementation.
- **Function `test_generate_walks_deepwalk_stays_on_graph`** ([line 27](../tests/test_node_embeddings.py#L27)): No interface docstring; inspect the linked implementation.
- **Function `test_generate_walks_deterministic_given_seed`** ([line 38](../tests/test_node_embeddings.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_generate_walks_node2vec_biased_stays_on_graph`** ([line 47](../tests/test_node_embeddings.py#L47)): No interface docstring; inspect the linked implementation.
- **Function `test_walks_to_skipgram_pairs_respects_window`** ([line 56](../tests/test_node_embeddings.py#L56)): No interface docstring; inspect the linked implementation.
- **Function `test_train_node_embeddings_shapes_and_finite`** ([line 66](../tests/test_node_embeddings.py#L66)): No interface docstring; inspect the linked implementation.
- **Function `test_train_node_embeddings_connected_nodes_more_similar_than_distant`** ([line 77](../tests/test_node_embeddings.py#L77)): No interface docstring; inspect the linked implementation.

## `tests/test_npinter_parser.py`

[Source](../tests/test_npinter_parser.py)

Tests for NPInter parsing and RNA id/type normalization.

- **Function `_write`** ([line 34](../tests/test_npinter_parser.py#L34)): No interface docstring; inspect the linked implementation.
- **Function `test_normalize_rna_type_aliases`** ([line 40](../tests/test_npinter_parser.py#L40)): No interface docstring; inspect the linked implementation.
- **Function `test_is_noncoding_rna_type`** ([line 49](../tests/test_npinter_parser.py#L49)): No interface docstring; inspect the linked implementation.
- **Function `test_canonicalize_rna_id_variants`** ([line 56](../tests/test_npinter_parser.py#L56)): No interface docstring; inspect the linked implementation.
- **Function `test_iter_npinter_rows_parses_and_normalizes`** ([line 64](../tests/test_npinter_parser.py#L64)): No interface docstring; inspect the linked implementation.
- **Function `test_node_key_prefers_id_then_name`** ([line 81](../tests/test_npinter_parser.py#L81)): No interface docstring; inspect the linked implementation.
- **Function `test_malformed_rows_are_skipped`** ([line 90](../tests/test_npinter_parser.py#L90)): No interface docstring; inspect the linked implementation.

## `tests/test_one_week.py`

[Source](../tests/test_one_week.py)

Independent parsing, graph, split and prediction invariance tests for deadline pilots.

- **Function `test_binding_intervals_keep_overlaps_and_remove_duplicates`** ([line 13](../tests/test_one_week.py#L13)): No interface docstring; inspect the linked implementation.
- **Function `test_interval_overlap_independent_calculation`** ([line 19](../tests/test_one_week.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_swaps_exclude_known_edges_and_preserve_endpoint_types`** ([line 24](../tests/test_one_week.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_endpoint_additive_scores_cancel_for_every_block`** ([line 35](../tests/test_one_week.py#L35)): No interface docstring; inspect the linked implementation.
- **Function `test_components_are_transitive_and_do_not_merge_unrelated_nodes`** ([line 42](../tests/test_one_week.py#L42)): No interface docstring; inspect the linked implementation.
- **Function `test_structure_requires_consistent_exon_annotations`** ([line 48](../tests/test_one_week.py#L48)): No interface docstring; inspect the linked implementation.
- **Function `test_accession_parser_avoids_locus_substring_matches`** ([line 54](../tests/test_one_week.py#L54)): No interface docstring; inspect the linked implementation.
- **Function `test_region_neighborhood_uses_only_given_graph_and_masks_padding`** ([line 59](../tests/test_one_week.py#L59)): No interface docstring; inspect the linked implementation.
- **Function `test_no_support_returns_exact_prior`** ([line 68](../tests/test_one_week.py#L68)): No interface docstring; inspect the linked implementation.
- **Function `test_region_model_is_pair_orientation_invariant`** ([line 73](../tests/test_one_week.py#L73)): No interface docstring; inspect the linked implementation.
- **Function `test_context_difference_design_is_antisymmetric`** ([line 82](../tests/test_one_week.py#L82)): No interface docstring; inspect the linked implementation.
- **Function `test_casrx_parser_uses_primary_library_and_no_outcome_features`** ([line 90](../tests/test_one_week.py#L90)): No interface docstring; inspect the linked implementation.

## `tests/test_parallel_graphgpt.py`

[Source](../tests/test_parallel_graphgpt.py)

GPU admission must honor each model's own real smoke outcomes.

- **Function `test_smoke_gates_are_independent_and_failures_block_full_training`** ([line 5](../tests/test_parallel_graphgpt.py#L5)): No interface docstring; inspect the linked implementation.

## `tests/test_path_controls.py`

[Source](../tests/test_path_controls.py)

Check lazy selectors, purchased-label certificates and posterior-free baselines.

- **Function `test_paths_distinguish_unknown_and_observed_safe_nodes`** ([line 13](../tests/test_path_controls.py#L13)): No interface docstring; inspect the linked implementation.
- **Function `test_weighted_route_prefers_more_likely_viable_path`** ([line 24](../tests/test_path_controls.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_lazy_selectors_on_one_path`** ([line 31](../tests/test_path_controls.py#L31)): No interface docstring; inspect the linked implementation.
- **Function `test_model_free_selectors_ignore_posterior_inputs`** ([line 39](../tests/test_path_controls.py#L39)): No interface docstring; inspect the linked implementation.
- **Function `test_failfast_uses_lowest_viability_and_does_not_requery`** ([line 47](../tests/test_path_controls.py#L47)): No interface docstring; inspect the linked implementation.
- **Function `test_predictive_viability_overrides_purchased_labels`** ([line 55](../tests/test_path_controls.py#L55)): No interface docstring; inspect the linked implementation.
- **Function `test_activity_parquet_handles_duplicate_unused_columns`** ([line 61](../tests/test_path_controls.py#L61)): No interface docstring; inspect the linked implementation.
- **Function `test_endpoint_selection_uses_only_sequence_and_topology`** ([line 73](../tests/test_path_controls.py#L73)): No interface docstring; inspect the linked implementation.

## `tests/test_pivot_diagnostics.py`

[Source](../tests/test_pivot_diagnostics.py)

No interface docstring; inspect the linked implementation.

- **Function `test_exact_normalization_conditions_on_cardinality`** ([line 7](../tests/test_pivot_diagnostics.py#L7)): No interface docstring; inspect the linked implementation.
- **Function `test_cluster_partitions_ignore_contents_and_are_stable`** ([line 17](../tests/test_pivot_diagnostics.py#L17)): No interface docstring; inspect the linked implementation.
- **Function `test_profile_qc_excludes_low_depth_and_nonfinite`** ([line 22](../tests/test_pivot_diagnostics.py#L22)): No interface docstring; inspect the linked implementation.

## `tests/test_pivot_sources.py`

[Source](../tests/test_pivot_sources.py)

No interface docstring; inspect the linked implementation.

- **Function `test_geo_repeated_characteristics_and_table_are_separate`** ([line 5](../tests/test_pivot_sources.py#L5)): No interface docstring; inspect the linked implementation.
- **Function `test_jats_media_deduplicates_and_keeps_official_path`** ([line 13](../tests/test_pivot_sources.py#L13)): No interface docstring; inspect the linked implementation.
- **Function `test_cluster_members_stay_together_and_deduplicate`** ([line 18](../tests/test_pivot_sources.py#L18)): No interface docstring; inspect the linked implementation.
- **Function `test_ambiguous_rna_annotations_are_excluded`** ([line 24](../tests/test_pivot_sources.py#L24)): No interface docstring; inspect the linked implementation.

## `tests/test_protein_adaptive.py`

[Source](../tests/test_protein_adaptive.py)

Finite-population, query-accounting and substitution parsing checks.

- **Function `test_validate_variant`** ([line 11](../tests/test_protein_adaptive.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_reject_inconsistent_variant`** ([line 19](../tests/test_protein_adaptive.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_strata_partition`** ([line 24](../tests/test_protein_adaptive.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_two_stage_conditional_unbiasedness`** ([line 30](../tests/test_protein_adaptive.py#L30)): No interface docstring; inspect the linked implementation.
- **Function `test_exact_at_full_budget_and_charges`** ([line 47](../tests/test_protein_adaptive.py#L47)): No interface docstring; inspect the linked implementation.
- **Function `test_equal_budget_and_reproducibility`** ([line 60](../tests/test_protein_adaptive.py#L60)): No interface docstring; inspect the linked implementation.
- **Function `test_insufficient_budget_rejected`** ([line 73](../tests/test_protein_adaptive.py#L73)): No interface docstring; inspect the linked implementation.
- **Function `test_identical_proxy_is_exact`** ([line 80](../tests/test_protein_adaptive.py#L80)): No interface docstring; inspect the linked implementation.

## `tests/test_protein_context_transfer.py`

[Source](../tests/test_protein_context_transfer.py)

No interface docstring; inspect the linked implementation.

- **Function `fixture_data`** ([line 15](../tests/test_protein_context_transfer.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `experimental_config`** ([line 23](../tests/test_protein_context_transfer.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `test_covered_induced_graph_remaps_domains_and_retains_isolates`** ([line 29](../tests/test_protein_context_transfer.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_induced_graph_rejects_invalid_input`** ([line 42](../tests/test_protein_context_transfer.py#L42)): No interface docstring; inspect the linked implementation.
- **Function `test_sequence_normalization_groups_duplicates_and_rejects_missing`** ([line 57](../tests/test_protein_context_transfer.py#L57)): No interface docstring; inspect the linked implementation.
- **Function `test_identical_sequence_groups_never_cross_cold_partitions`** ([line 67](../tests/test_protein_context_transfer.py#L67)): No interface docstring; inspect the linked implementation.
- **Function `test_bridge_shuffle_changes_assignment_preserving_both_degree_sequences`** ([line 78](../tests/test_protein_context_transfer.py#L78)): No interface docstring; inspect the linked implementation.
- **Function `test_full_protocol_disjointness_and_cold_auxiliary_exclusion`** ([line 89](../tests/test_protein_context_transfer.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_mean_adjacency_direction_and_isolates`** ([line 101](../tests/test_protein_context_transfer.py#L101)): No interface docstring; inspect the linked implementation.
- **Function `test_gate_masks_absent_views_and_cold_nodes_get_only_sequence`** ([line 108](../tests/test_protein_context_transfer.py#L108)): No interface docstring; inspect the linked implementation.
- **Function `test_sequence_student_is_graph_free_symmetric_and_batch_independent`** ([line 125](../tests/test_protein_context_transfer.py#L125)): No interface docstring; inspect the linked implementation.
- **Function `test_distillation_kl_matches_reference_and_detaches_teacher`** ([line 136](../tests/test_protein_context_transfer.py#L136)): No interface docstring; inspect the linked implementation.
- **Function `test_protein_context_branch_receives_supervised_gradients`** ([line 150](../tests/test_protein_context_transfer.py#L150)): No interface docstring; inspect the linked implementation.
- **Function `test_rna_scaling_does_not_fit_held_out_features`** ([line 162](../tests/test_protein_context_transfer.py#L162)): No interface docstring; inspect the linked implementation.
- **Function `test_validation_threshold_and_average_rank_metrics`** ([line 172](../tests/test_protein_context_transfer.py#L172)): No interface docstring; inspect the linked implementation.
- **Function `test_tiny_training_checkpoint_replay_includes_distilled_student`** ([line 183](../tests/test_protein_context_transfer.py#L183)): No interface docstring; inspect the linked implementation.
- **Function `test_final_verification_recomputes_all_metrics_and_predeclared_contrasts`** ([line 208](../tests/test_protein_context_transfer.py#L208)): No interface docstring; inspect the linked implementation.

## `tests/test_protein_context_verification.py`

[Source](../tests/test_protein_context_verification.py)

No interface docstring; inspect the linked implementation.

- **Function `test_validation_ap_check_accepts_exact_metric`** ([line 12](../tests/test_protein_context_verification.py#L12)): No interface docstring; inspect the linked implementation.
- **Function `test_validation_ap_check_rejects_material_metric_difference`** ([line 19](../tests/test_protein_context_verification.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_validation_ap_check_rejects_unexplained_even_tiny_difference`** ([line 26](../tests/test_protein_context_verification.py#L26)): No interface docstring; inspect the linked implementation.
- **Function `test_validation_ap_check_accepts_bounded_near_tie_rank_drift`** ([line 34](../tests/test_protein_context_verification.py#L34)): No interface docstring; inspect the linked implementation.
- **Function `test_versioned_verifier_replays_preserved_prediction_files`** ([line 45](../tests/test_protein_context_verification.py#L45)): No interface docstring; inspect the linked implementation.

## `tests/test_protein_residual.py`

[Source](../tests/test_protein_residual.py)

No interface docstring; inspect the linked implementation.

- **Function `test_cdhit_parser_and_exact_input_union`** ([line 14](../tests/test_protein_residual.py#L14)): No interface docstring; inspect the linked implementation.
- **Function `test_fast_shuffle_preserves_degrees_and_is_reproducible`** ([line 23](../tests/test_protein_residual.py#L23)): No interface docstring; inspect the linked implementation.
- **Function `test_protein_path_features_match_hand_calculation_and_are_symmetric`** ([line 33](../tests/test_protein_residual.py#L33)): No interface docstring; inspect the linked implementation.
- **Function `test_missing_protein_neighbors_have_no_path_mass`** ([line 46](../tests/test_protein_residual.py#L46)): No interface docstring; inspect the linked implementation.
- **Function `test_null_normalization_and_reused_moments`** ([line 53](../tests/test_protein_residual.py#L53)): No interface docstring; inspect the linked implementation.
- **Function `test_residual_zero_initialization_and_exact_availability_fallback`** ([line 64](../tests/test_protein_residual.py#L64)): No interface docstring; inspect the linked implementation.
- **Function `test_null_penalty_has_finite_parameter_gradients`** ([line 80](../tests/test_protein_residual.py#L80)): No interface docstring; inspect the linked implementation.
- **Function `test_known_partner_inference_never_imports_other_cold_group`** ([line 89](../tests/test_protein_residual.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_tiny_complete_residual_matrix`** ([line 101](../tests/test_protein_residual.py#L101)): No interface docstring; inspect the linked implementation.

## `tests/test_publication_paths.py`

[Source](../tests/test_publication_paths.py)

Publication constraints, direct-answer exclusion and envelope gradients.

- **Function `test_shared_publication_has_one_budget`** ([line 10](../tests/test_publication_paths.py#L10)): No interface docstring; inspect the linked implementation.
- **Function `test_query_removes_answer_and_preserves_independent_witness`** ([line 20](../tests/test_publication_paths.py#L20)): No interface docstring; inspect the linked implementation.
- **Function `test_budget_envelope_gradient_and_no_path`** ([line 37](../tests/test_publication_paths.py#L37)): No interface docstring; inspect the linked implementation.
- **Function `test_publication_missing_is_an_error`** ([line 53](../tests/test_publication_paths.py#L53)): No interface docstring; inspect the linked implementation.

## `tests/test_reference_sequences.py`

[Source](../tests/test_reference_sequences.py)

No interface docstring; inspect the linked implementation.

- **Function `test_reference_headers`** ([line 11](../tests/test_reference_sequences.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_reference_resolution_longest_transcript_ambiguity_and_circular_exclusion`** ([line 18](../tests/test_reference_sequences.py#L18)): No interface docstring; inspect the linked implementation.

## `tests/test_relations.py`

[Source](../tests/test_relations.py)

Tests for the link-type (relation) vocabulary.

- **Function `test_classify_token_known_and_unknown`** ([line 19](../tests/test_relations.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_primary_relation_picks_most_specific`** ([line 29](../tests/test_relations.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_all_relations_have_descriptions`** ([line 37](../tests/test_relations.py#L37)): No interface docstring; inspect the linked implementation.
- **Function `test_categorize_link_types_counts`** ([line 43](../tests/test_relations.py#L43)): No interface docstring; inspect the linked implementation.
- **Function `test_relation_for_edge_composes_mechanism_and_tier`** ([line 54](../tests/test_relations.py#L54)): No interface docstring; inspect the linked implementation.
- **Function `test_relation_for_edge_unknown_tier_falls_back_to_unspecified`** ([line 64](../tests/test_relations.py#L64)): No interface docstring; inspect the linked implementation.
- **Function `test_relation_for_edge_disease_kinds_ignore_tier`** ([line 69](../tests/test_relations.py#L69)): No interface docstring; inspect the linked implementation.
- **Function `test_build_composed_relation_types_one_per_observed_pair_plus_disease`** ([line 74](../tests/test_relations.py#L74)): No interface docstring; inspect the linked implementation.
- **Function `test_build_composed_relation_types_is_deterministically_ordered`** ([line 94](../tests/test_relations.py#L94)): No interface docstring; inspect the linked implementation.
- **Function `test_compose_canonical_id_format`** ([line 101](../tests/test_relations.py#L101)): No interface docstring; inspect the linked implementation.
- **Function `test_observed_mechanism_tier_pairs_and_crosstab`** ([line 107](../tests/test_relations.py#L107)): No interface docstring; inspect the linked implementation.

## `tests/test_reliable_discovery.py`

[Source](../tests/test_reliable_discovery.py)

Leakage, evidence invariance, PU risk and sequential-oracle regression tests.

- **Function `test_accessions_do_not_fall_back_to_conflicting_names`** ([line 16](../tests/test_reliable_discovery.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_ambiguous_accessions_and_wrong_types_rejected`** ([line 24](../tests/test_reliable_discovery.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_source_components_are_transitively_disjoint`** ([line 31](../tests/test_reliable_discovery.py#L31)): No interface docstring; inspect the linked implementation.
- **Function `test_source_splits_change_with_seed_and_reproduce`** ([line 42](../tests/test_reliable_discovery.py#L42)): No interface docstring; inspect the linked implementation.
- **Function `test_unlabeled_sampling_excludes_known_and_previously_used_pairs`** ([line 51](../tests/test_reliable_discovery.py#L51)): No interface docstring; inspect the linked implementation.
- **Function `test_deduplicating_witnesses_is_exactly_copy_invariant`** ([line 63](../tests/test_reliable_discovery.py#L63)): No interface docstring; inspect the linked implementation.
- **Function `test_capture_estimator_uses_overlap_not_hidden_class_labels`** ([line 71](../tests/test_reliable_discovery.py#L71)): No interface docstring; inspect the linked implementation.
- **Function `test_capture_probabilities_increase_with_observation_covariate`** ([line 83](../tests/test_reliable_discovery.py#L83)): No interface docstring; inspect the linked implementation.
- **Function `test_bce_and_pu_match_hand_calculation_and_have_finite_gradients`** ([line 89](../tests/test_reliable_discovery.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_pu_class_prior_and_empty_capture_rejected`** ([line 104](../tests/test_reliable_discovery.py#L104)): No interface docstring; inspect the linked implementation.
- **Function `test_predictor_is_symmetric_and_independent_of_scoring_batch`** ([line 111](../tests/test_reliable_discovery.py#L111)): No interface docstring; inspect the linked implementation.
- **Function `test_claim_specificity_penalizes_wrong_identity_only_for_fine_claims`** ([line 122](../tests/test_reliable_discovery.py#L122)): No interface docstring; inspect the linked implementation.
- **Function `test_robust_policy_respects_low_scoring_alternative_and_prior_normalization`** ([line 130](../tests/test_reliable_discovery.py#L130)): No interface docstring; inspect the linked implementation.
- **Function `test_validation_can_select_abstention_without_fabricating_utility`** ([line 138](../tests/test_reliable_discovery.py#L138)): No interface docstring; inspect the linked implementation.
- **Function `test_acquisition_signature_has_no_hidden_truth_and_obeys_budget`** ([line 146](../tests/test_reliable_discovery.py#L146)): No interface docstring; inspect the linked implementation.
- **Function `test_oracle_replay_requires_both_paid_labels_and_identity`** ([line 154](../tests/test_reliable_discovery.py#L154)): No interface docstring; inspect the linked implementation.

## `tests/test_reliable_discovery_execution.py`

[Source](../tests/test_reliable_discovery_execution.py)

Execution-level checks independent of favorable model outcomes.

- **Function `test_identity_candidates_share_mapping_and_use_same_type_only`** ([line 12](../tests/test_reliable_discovery_execution.py#L12)): No interface docstring; inspect the linked implementation.
- **Function `test_capture_realization_is_shared_and_never_labels_benchmark_nonedge_positive`** ([line 28](../tests/test_reliable_discovery_execution.py#L28)): No interface docstring; inspect the linked implementation.
- **Function `test_paid_identity_updates_only_unqueried_record_probabilities`** ([line 42](../tests/test_reliable_discovery_execution.py#L42)): No interface docstring; inspect the linked implementation.
- **Function `test_verification_changes_only_after_paid_outcomes`** ([line 56](../tests/test_reliable_discovery_execution.py#L56)): No interface docstring; inspect the linked implementation.
- **Function `test_duplicate_gradient_stress_and_pairwise_group_bootstrap`** ([line 65](../tests/test_reliable_discovery_execution.py#L65)): No interface docstring; inspect the linked implementation.

## `tests/test_replay_batches.py`

[Source](../tests/test_replay_batches.py)

Checkpoint probes must preserve the batches used for recorded predictions.

- **Function `test_probes_keep_full_original_batch_context`** ([line 7](../tests/test_replay_batches.py#L7)): No interface docstring; inspect the linked implementation.
- **Function `test_probes_span_multiple_original_batches_and_handle_empty`** ([line 21](../tests/test_replay_batches.py#L21)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_candidate_pilot.py`

[Source](../tests/test_rna_candidate_pilot.py)

Candidate hypotheses must exclude known associations and preserve provenance.

- **Function `test_known_edges_and_same_name_aliases_are_excluded`** ([line 7](../tests/test_rna_candidate_pilot.py#L7)): No interface docstring; inspect the linked implementation.
- **Function `test_shortlist_deduplicates_pairs_and_limits_hub_dominance`** ([line 19](../tests/test_rna_candidate_pilot.py#L19)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_candidate_source_audit.py`

[Source](../tests/test_rna_candidate_source_audit.py)

Raw-source novelty checks must catch accession versions without corrupting names.

- **Function `test_identifier_versions_do_not_strip_clone_name_suffixes`** ([line 5](../tests/test_rna_candidate_source_audit.py#L5)): No interface docstring; inspect the linked implementation.
- **Function `test_raw_unversioned_identifier_matches_versioned_candidate`** ([line 12](../tests/test_rna_candidate_source_audit.py#L12)): No interface docstring; inspect the linked implementation.
- **Function `test_alias_ambiguity_is_retained_for_conservative_screening`** ([line 22](../tests/test_rna_candidate_source_audit.py#L22)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_encoder_comparison.py`

[Source](../tests/test_rna_encoder_comparison.py)

Encoder swaps must preserve row identity, training-only scaling and replay.

- **Function `test_shards_recover_node_order`** ([line 13](../tests/test_rna_encoder_comparison.py#L13)): No interface docstring; inspect the linked implementation.
- **Function `test_invalid_embedding_coverage_fails`** ([line 21](../tests/test_rna_encoder_comparison.py#L21)): No interface docstring; inspect the linked implementation.
- **Function `test_nonfinite_embeddings_fail`** ([line 26](../tests/test_rna_encoder_comparison.py#L26)): No interface docstring; inspect the linked implementation.
- **Function `test_scaling_ignores_heldout_values_and_preserves_unary_columns`** ([line 31](../tests/test_rna_encoder_comparison.py#L31)): No interface docstring; inspect the linked implementation.
- **Function `test_reference_ap_handles_tied_thresholds`** ([line 45](../tests/test_rna_encoder_comparison.py#L45)): No interface docstring; inspect the linked implementation.
- **Function `test_matched_training_selection_and_replay`** ([line 52](../tests/test_rna_encoder_comparison.py#L52)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_pairing.py`

[Source](../tests/test_rna_pairing.py)

No interface docstring; inspect the linked implementation.

- **Function `test_official_html_wrappers_decode_to_fasta_and_gff`** ([line 15](../tests/test_rna_pairing.py#L15)): No interface docstring; inspect the linked implementation.
- **Function `test_mature_accession_mapping_requires_real_gff_parent_relationship`** ([line 24](../tests/test_rna_pairing.py#L24)): No interface docstring; inspect the linked implementation.
- **Function `test_dinucleotide_shuffles_preserve_all_counts_and_endpoints`** ([line 34](../tests/test_rna_pairing.py#L34)): No interface docstring; inspect the linked implementation.
- **Function `test_seed_scans_use_both_directions_and_find_beyond_prefix`** ([line 44](../tests/test_rna_pairing.py#L44)): No interface docstring; inspect the linked implementation.
- **Function `test_pairing_ablations_have_matched_shapes_and_independent_decoy`** ([line 55](../tests/test_rna_pairing.py#L55)): No interface docstring; inspect the linked implementation.
- **Function `test_unary_composition_exposes_length_and_mapping_to_every_condition`** ([line 66](../tests/test_rna_pairing.py#L66)): No interface docstring; inspect the linked implementation.
- **Function `test_gated_pairing_predictor_is_symmetric_and_has_finite_gradients`** ([line 73](../tests/test_rna_pairing.py#L73)): No interface docstring; inspect the linked implementation.
- **Function `test_primary_filter_keeps_original_negative_alignment`** ([line 84](../tests/test_rna_pairing.py#L84)): No interface docstring; inspect the linked implementation.
- **Function `test_development_selection_precedes_test_and_replays_selected_models`** ([line 95](../tests/test_rna_pairing.py#L95)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_pairing_ensemble.py`

[Source](../tests/test_rna_pairing_ensemble.py)

No interface docstring; inspect the linked implementation.

- **Function `candidates`** ([line 16](../tests/test_rna_pairing_ensemble.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_average_probabilities_is_not_sigmoid_of_average_logit`** ([line 29](../tests/test_rna_pairing_ensemble.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_validation_search_finds_complementary_members_and_equal_control_search`** ([line 38](../tests/test_rna_pairing_ensemble.py#L38)): No interface docstring; inspect the linked implementation.
- **Function `test_checkpoint_score_smoke_and_replay`** ([line 49](../tests/test_rna_pairing_ensemble.py#L49)): No interface docstring; inspect the linked implementation.
- **Function `test_development_needs_no_test_arrays_and_locks_decision`** ([line 73](../tests/test_rna_pairing_ensemble.py#L73)): No interface docstring; inspect the linked implementation.
- **Function `test_grouped_bootstrap_preserves_paired_blocks_and_is_repeatable`** ([line 96](../tests/test_rna_pairing_ensemble.py#L96)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_pairing_ensemble_v2.py`

[Source](../tests/test_rna_pairing_ensemble_v2.py)

No interface docstring; inspect the linked implementation.

- **Function `test_numerical_guard_records_scalar_failure_without_claiming_it_passed`** ([line 8](../tests/test_rna_pairing_ensemble_v2.py#L8)): No interface docstring; inspect the linked implementation.
- **Function `test_probability_envelope_bounds_all_score_perturbations`** ([line 19](../tests/test_rna_pairing_ensemble_v2.py#L19)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_pairing_families.py`

[Source](../tests/test_rna_pairing_families.py)

No interface docstring; inspect the linked implementation.

- **Function `test_tree_pair_inputs_are_symmetric`** ([line 11](../tests/test_rna_pairing_families.py#L11)): No interface docstring; inspect the linked implementation.
- **Function `test_family_search_locks_before_test_and_replays_both_estimators`** ([line 21](../tests/test_rna_pairing_families.py#L21)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_pairing_report.py`

[Source](../tests/test_rna_pairing_report.py)

No interface docstring; inspect the linked implementation.

- **Function `test_threshold_selection_uses_validation_scores_and_rejects_one_class`** ([line 9](../tests/test_rna_pairing_report.py#L9)): No interface docstring; inspect the linked implementation.
- **Function `test_evidence_join_uses_stable_ids_handles_reversed_pairs_and_excludes_proteins`** ([line 15](../tests/test_rna_pairing_report.py#L15)): No interface docstring; inspect the linked implementation.

## `tests/test_rna_representations.py`

[Source](../tests/test_rna_representations.py)

Window treatment must preserve nucleotide mass independently of overlap.

- **Function `test_complete_window_coverage`** ([line 9](../tests/test_rna_representations.py#L9)): No interface docstring; inspect the linked implementation.
- **Function `test_overlap_does_not_duplicate_mass`** ([line 19](../tests/test_rna_representations.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_wrong_token_alignment_fails`** ([line 28](../tests/test_rna_representations.py#L28)): No interface docstring; inspect the linked implementation.

## `tests/test_sequence_coverage.py`

[Source](../tests/test_sequence_coverage.py)

Unit tests for RNAcentral xref helpers and circBase id variants.

- **Function `test_xref_tokens_strip_version`** ([line 13](../tests/test_sequence_coverage.py#L13)): No interface docstring; inspect the linked implementation.
- **Function `test_load_rnacentral_xrefs`** ([line 19](../tests/test_sequence_coverage.py#L19)): No interface docstring; inspect the linked implementation.
- **Function `test_circbase_zero_pad_lookup`** ([line 31](../tests/test_sequence_coverage.py#L31)): No interface docstring; inspect the linked implementation.

## `tests/test_sequence_retrieval.py`

[Source](../tests/test_sequence_retrieval.py)

Tests for miRBase FASTA indexing and sequence retrieval.

- **Function `_write_fasta`** ([line 22](../tests/test_sequence_retrieval.py#L22)): No interface docstring; inspect the linked implementation.
- **Function `test_iter_fasta`** ([line 28](../tests/test_sequence_retrieval.py#L28)): No interface docstring; inspect the linked implementation.
- **Function `test_load_mirbase_species_filter`** ([line 36](../tests/test_sequence_retrieval.py#L36)): No interface docstring; inspect the linked implementation.
- **Function `test_fetch_uses_mirbase_and_caches`** ([line 48](../tests/test_sequence_retrieval.py#L48)): No interface docstring; inspect the linked implementation.
- **Function `test_load_noncode_gene_mapping`** ([line 63](../tests/test_sequence_retrieval.py#L63)): No interface docstring; inspect the linked implementation.
- **Function `test_load_circbase_and_fetch`** ([line 77](../tests/test_sequence_retrieval.py#L77)): No interface docstring; inspect the linked implementation.

## `tests/test_smoke_protocol.py`

[Source](../tests/test_smoke_protocol.py)

Quick smoke candidates preserve label alignment and immutable training inputs.

- **Function `test_bounded_smoke_preserves_training_and_matched_uniform_labels`** ([line 8](../tests/test_smoke_protocol.py#L8)): No interface docstring; inspect the linked implementation.
- **Function `test_smoke_rejects_empty_class_in_validation`** ([line 32](../tests/test_smoke_protocol.py#L32)): No interface docstring; inspect the linked implementation.

## `tests/test_splits.py`

[Source](../tests/test_splits.py)

Tests for edge splits and negative sampling.

- **Function `test_split_no_overlap`** ([line 17](../tests/test_splits.py#L17)): No interface docstring; inspect the linked implementation.
- **Function `test_negatives_are_non_edges`** ([line 29](../tests/test_splits.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_labeled_split_balanced`** ([line 40](../tests/test_splits.py#L40)): No interface docstring; inspect the linked implementation.
- **Function `test_degree_bins_separate_hubs_from_tail`** ([line 49](../tests/test_splits.py#L49)): No interface docstring; inspect the linked implementation.
- **Function `test_degree_bins_quantile_strategy_balances_bin_counts`** ([line 56](../tests/test_splits.py#L56)): No interface docstring; inspect the linked implementation.
- **Function `test_degree_bins_quantile_orders_low_before_high`** ([line 67](../tests/test_splits.py#L67)): No interface docstring; inspect the linked implementation.
- **Function `test_degree_bins_unknown_strategy_raises`** ([line 74](../tests/test_splits.py#L74)): No interface docstring; inspect the linked implementation.
- **Function `test_matched_negatives_preserve_type_pair`** ([line 81](../tests/test_splits.py#L81)): No interface docstring; inspect the linked implementation.
- **Function `test_matched_negatives_preserve_degree_band`** ([line 95](../tests/test_splits.py#L95)): No interface docstring; inspect the linked implementation.
- **Function `test_matched_negatives_never_return_known_positives`** ([line 111](../tests/test_splits.py#L111)): No interface docstring; inspect the linked implementation.
- **Function `test_build_labeled_split_matched_mode`** ([line 122](../tests/test_splits.py#L122)): No interface docstring; inspect the linked implementation.
- **Function `test_assign_family_partitions_hits_targets_approximately`** ([line 137](../tests/test_splits.py#L137)): No interface docstring; inspect the linked implementation.
- **Function `test_family_disjoint_split_keeps_families_out_of_multiple_partitions`** ([line 150](../tests/test_splits.py#L150)): No interface docstring; inspect the linked implementation.
- **Function `test_family_disjoint_split_handles_edges_with_no_family_info`** ([line 173](../tests/test_splits.py#L173)): No interface docstring; inspect the linked implementation.

## `tests/test_train_kg_features.py`

[Source](../tests/test_train_kg_features.py)

Tests for prepare_features: per-column standardization, has_sequence / subtype wiring, and the norm-matched noRNAFM / structureOnly ablations.

- **Function `test_standardize_columns_fits_only_on_masked_rows`** ([line 26](../tests/test_train_kg_features.py#L26)): No interface docstring; inspect the linked implementation.
- **Function `test_standardize_columns_guards_zero_variance_columns`** ([line 45](../tests/test_train_kg_features.py#L45)): No interface docstring; inspect the linked implementation.
- **Function `test_permute_real_rows_preserves_norm_distribution_exactly`** ([line 51](../tests/test_train_kg_features.py#L51)): No interface docstring; inspect the linked implementation.
- **Function `_bundle_with_sequences`** ([line 65](../tests/test_train_kg_features.py#L65)): No interface docstring; inspect the linked implementation.
- **Function `test_prepare_features_wires_has_sequence_and_subtype`** ([line 89](../tests/test_train_kg_features.py#L89)): No interface docstring; inspect the linked implementation.
- **Function `test_prepare_features_structure_only_zeroes_has_sequence`** ([line 109](../tests/test_train_kg_features.py#L109)): No interface docstring; inspect the linked implementation.
- **Function `test_prepare_features_no_rnafm_is_norm_matched`** ([line 119](../tests/test_train_kg_features.py#L119)): No interface docstring; inspect the linked implementation.
- **Function `test_has_sequence_global_maps_feat_rows_to_global_node_ids`** ([line 136](../tests/test_train_kg_features.py#L136)): No interface docstring; inspect the linked implementation.
- **Function `test_coverage_strata_partitions_edges_by_endpoint_coverage`** ([line 145](../tests/test_train_kg_features.py#L145)): No interface docstring; inspect the linked implementation.
- **Function `test_stratified_binary_metrics_reports_n_and_handles_empty_stratum`** ([line 158](../tests/test_train_kg_features.py#L158)): No interface docstring; inspect the linked implementation.

## `tests/test_train_kg_guards.py`

[Source](../tests/test_train_kg_guards.py)

Guards for RNA-RNA training entrypoints (missing bundle / invalid cold splits).

- **Function `test_require_bundle_missing_dir`** ([line 16](../tests/test_train_kg_guards.py#L16)): No interface docstring; inspect the linked implementation.
- **Function `test_require_bundle_incomplete`** ([line 21](../tests/test_train_kg_guards.py#L21)): No interface docstring; inspect the linked implementation.
- **Function `_mini_rna_bundle`** ([line 29](../tests/test_train_kg_guards.py#L29)): No interface docstring; inspect the linked implementation.
- **Function `test_cold_disease_rejected_on_rna_only_bundle`** ([line 48](../tests/test_train_kg_guards.py#L48)): No interface docstring; inspect the linked implementation.
- **Function `test_random_split_ok_on_rna_only_bundle`** ([line 54](../tests/test_train_kg_guards.py#L54)): No interface docstring; inspect the linked implementation.

## `tests/test_verification_controls.py`

[Source](../tests/test_verification_controls.py)

Checks for the cost-aware stronger baseline and its paid oracle.

- **Function `test_myopic_policy_prefers_resolved_targets_with_better_expected_yield`** ([line 8](../tests/test_verification_controls.py#L8)): No interface docstring; inspect the linked implementation.
- **Function `test_myopic_replay_has_no_unpaid_discoveries_or_overspend`** ([line 14](../tests/test_verification_controls.py#L14)): No interface docstring; inspect the linked implementation.
