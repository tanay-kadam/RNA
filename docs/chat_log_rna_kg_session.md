# Full chat log: RNA–RNA knowledge graph (IJCAI project)

**Repository:** `C:\Users\tkadam\RNA`  
**Span:** Monday 14 Sep 2026 ~10:22 AM – Sunday 20 Sep 2026 ~12:37 PM (America/New_York, UTC−4)  
**Machine:** Windows 10, local venv, NVIDIA RTX 6000 Ada; SSH/GPU machine discussed but training also ran locally  
**Purpose of this file:** exhaustive reconstruction of the conversation (user questions + assistant answers, measured numbers, bugs, fixes, paper advice). System “briefly inform” / subagent-completion pings are noted only when they changed the work.

This is **not** a verbatim dump of every tool call. It **is** a complete record of every scientific and engineering question asked, what was answered, what was later found to be wrong, and the state at the end of the chat.

---

## 0. Project context (before / at the start of this chat)

The repo had already pivoted from an **RNA–disease / RNAKGNet** IJCAI charter (`research_paper.md`, `paper/main.tex`) to an **RNA–RNA knowledge graph** from **NPInter**, with disease optional (`graph.include_disease: false`). Rfam is for **node family labels only**, never as an edge source.

Configs drive runs (`configs/rna_interaction.yaml`). Artifacts go under `results/runs/<run_name>/`. Raw/processed data are not meant to be committed.

**Graph that already existed when sequence/coverage discussion began:**

| Quantity | Value |
|---|---|
| RNA nodes | 15,427 |
| RNA–RNA edges | 127,248 |
| Connected components | 658 |
| Largest component | 13,814 nodes (~89.5%) |
| Human ncRNA–ncRNA (NPInter) | yes |

**Early sequence coverage (first full RNA-FM extract, before miRBase/NONCODE were wired correctly):**

| Quantity | Value |
|---|---|
| Real sequences → RNA-FM (as then reported) | 5,657 (36.7%) |
| Deterministic hash fallback | 9,770 |
| Sources that actually worked | Ensembl ~5,206; circBase ~451 |

Pipeline scripts: `download_data.py`, `build_graph.py`, `extract_node_features.py`, `build_relation_embeddings.py`, `featurize_graph.py`, `train_kg.py`, `check_ready.py`.

---

## 1. Monday 14 Sep 2026 — SSH readiness, CUDA, RNA-FM, coverage

### 10:22 — “I have access to a PC which has SSH login required, tell me if the code is ready to make the knowledge graph”

**Ask:** Is the codebase ready to build the KG on an SSH machine?

**Answer (substance of that stretch of work):** The RNA–RNA pipeline exists (NPInter → graph → features → train). Disease is off. Readiness depended on: data downloaded, graph built, RNA-FM weights local, CUDA torch, feature bundle present. The chat then spent the morning making the **local** machine SSH-ready without necessarily training yet.

### 10:29 — Critical analysis vs PPT / experimentation

**Ask:** Can I actually run the experiments described (including the PPT)?

**Answer:** Code and PPT/paper were **not aligned**. The paper/PPT still talked RNA–disease, UTR-LM, k-mers, knowledge editing. The runnable pipeline is RNA–RNA link prediction on NPInter. Experimentation is possible for **that** pipeline, not for every unimplemented slide item.

### 10:34 — Pivot to RNA–RNA; check everything before SSH training

**Ask:** Project pivoted to RNA–RNA KG; disease later. Check everything, then training goes on SSH.

**Work done in that vein (across the morning):**

- Config/docs/SLURM consistency for RNA-only (invalid `cold_disease` when no disease nodes).
- Guards if integrated bundle missing.
- `RELATION_TYPES` vs `KG_RELATION_TYPES` bug in `build_relation_embeddings.py`.
- RNA-FM `max_len` set to **1022** (1024 crashed CUDA because of CLS/EOS slots).
- Adamic-Adar auto-skip on huge graphs.
- Train guards for missing bundle / disease cold splits.
- SLURM RNA-only array.
- Docs pivoted toward RNA–RNA.

### 10:42 — Why only miRBase? Can you run the steps in Cursor?

**Ask:** Why miRBase-only, and run the pipeline in the Cursor terminal.

**Answer:** miRBase is for **miRNA sequences** (and name↔accession), not the only source. Ensembl, circBase, NONCODE, RNAcentral also exist in config. Assistant started running local pipeline steps.

### 10:43 — CUDA in `requirements.txt`

**Ask:** This machine and SSH have strong GPUs; don’t use CPU torch.

**Done:** `requirements.txt` pins `torch==2.14.0+cu130` from the PyTorch CUDA index. Verified: CUDA true, **NVIDIA RTX 6000 Ada**. On SSH, same install; if drivers are CUDA 12.x, swap to cu126 as noted in requirements.

### 10:54 — Don’t train; make everything work for SSH

**Ask:** Don’t train. Make the pipeline work so SSH can start a run directly.

**Done / verified around this:**

- Local RNA-FM weights: `data/models/RNA-FM_pretrained.pth` (HuggingFace `cuhkaih/rnafm`; CUHK hub often 403).
- Torch 2.14 `weights_only` needs `argparse.Namespace` in `safe_globals` to load the RNA-FM pickle.
- Featurize path completed once with real RNA-FM; `check_ready.py` reported READY (with sequence-coverage warnings).
- **Confirm:** encoder loads **local** checkpoint; **no HuggingFace download** for RNA-FM at encode time if the `.pth` is present.

### 11:42 — Confirm model imported and running locally

**Ask:** Confirm we imported the model and run locally.

**Answer:** Yes. RNA-FM from local `.pth` on this GPU.

### 11:43 — “so we are making no requests to HF”

**Answer:** Correct for RNA-FM **if** `RNA-FM_pretrained.pth` is on disk. Other optional APIs (Ensembl, RNAcentral REST) can still hit the network if enabled and sequences are missing.

### 11:44 — When creating edges, are we defining the edges?

**Answer:** Yes. Edges come from NPInter interaction rows, filtered to in-scope RNA–RNA, merged into undirected pairs, with attributes from NPInter columns (class, level, organism, pubmed, etc.).

### 11:46 — Only ncRNAs? Are interaction types defined on edges?

**Answer:** Default graph is **ncRNA–ncRNA** (NPInter; mRNA not in the primary graph). Interaction type is taken from NPInter `interaction_class` / `level` and mapped to a canonical relation (`mirna_target`, `binding`, …). At this date the mapping **priority-collapsed** most edges to `mirna_target` (~96%).

### 11:48 — Unknown interaction types? What info is on edges?

**Answer:** Unknown/unmapped class tokens fall through to a generic relation (`other` / similar). Edge file then included fields such as `node_a`, `node_b`, `edge_kind`, `pair_category`, `interaction_class`, `level`, `organism`, `pubmed` (later: `data_source`, `n_sources`; still later: `methods`, `tissue_or_cell`, `evidence_tier`).

### 11:49 — Give an example

**Answer:** Example pair of two RNA IDs with `interaction_class` like `miRNA target interaction;RNA-RNA interaction`, organism Homo sapiens, pubmed or `-`.

### 11:51 — Does RNA-FM understand that raw interaction-class text?

**Answer:** **No.** RNA-FM embeds **nucleotide sequences** of **nodes**. Edge text is (later) embedded by a **text encoder** (BioBERT/BiomedBERT) into **relation** vectors. Mixing those two is a common confusion and was explained repeatedly.

### 11:54 — Complete steps left after CUDA switch (user stopped a mid-run)

**Ask:** Finish leftover pipeline after CUDA pin; still **don’t train**; SSH should be able to start.

Work continued: RNA-FM load fix, featurize, coverage. Sequence coverage still low without local miRBase/NONCODE.

### 12:02 — How many RNA sequences in the run? How long will train take?

**Answer (then):** 15,427 nodes in the graph. Only a minority had real sequences (later stated as 5,657). Training time: tens of minutes on RTX 6000 Ada for 30 full-batch epochs (later runs were longer: ~30 min for 30 epochs; 150 epochs + baselines much longer).

### 12:04 — Are we covering all ncRNA sequences?

**Answer:** **No.** NPInter does not ship sequences. Lookup against Ensembl/circBase/miRBase/NONCODE/RNAcentral. Missing IDs → fallback.

### 12:05 — Fix: all nodes without fallback

**Ask:** Investigate and solve so every node has a real sequence.

**Work:** circBase ID normalization; RNAcentral xref TSVs; API fill. **Blocked by HTTP 429.** Parallel RNAcentral API is the wrong approach; need bulk FASTA. miRBase/NONCODE auto-download failed (timeouts/403/404). User moved to **manual download**.

### 12:20–12:21 — Stop the terminal; what issues?

**Answer:** RNAcentral rate limit (429). Missing local miRBase FASTAs and NONCODE FASTA. Extract job stopped by user.

### 12:22 — Links to download them

**Answer:**

- miRBase: https://www.mirbase.org/download/ (`mature.fa`, `hairpin.fa`)
- NONCODE: v7/v6 human FASTA + hg38 BED (config named `NONCODEv6_human.fa` / `NONCODEv6_hg38.lncAndGene.bed`)
- RNAcentral mappings: EBI FTP `database_mappings` (`mirbase.tsv`, `noncode.tsv`)

### 12:28–12:29 — User pasted NONCODE v5 species download table

**Guidance:** For this **human** graph, only **Human** FASTA (+ hg38 BED). Not mouse/cow/etc. Config still said v6; v5 usable if renamed or config retargeted.

---

## 2. Monday 14 Sep 2026 — Giant component, real vs fallback, databases

### 12:50 — How many nodes make one huge KG?

**User pasted:** 15,427 nodes; 5,657 real; 9,770 fallback; 127,248 edges.

**Answer:**

| | |
|---|---|
| Largest connected component | **13,814 / 15,427 (89.5%)** |
| Remaining | **1,613** nodes in **657** smaller components |
| Same graph file? | Yes — one graph object, not all path-connected |

Almost all edges sit in the giant component.

### 12:52 — How many of those are RNA-FM not fallback?

**Measured on the giant component (then):**

| | Count | Share of LCC |
|---|---:|---:|
| RNA-FM (real sequence) | **5,116** | **37.0%** |
| Fallback | 8,698 | 63.0% |

Sources in LCC: Ensembl 4,686; circBase 430; miRNA real **4 / 1,296**. Whole graph: 5,657 real / 9,770 fallback. Most real nodes sit inside the giant component.

### 12:54 — Explain real vs fallback and 4/1296 in simple language

**Real:** we have A/U/G/C → RNA-FM → biological features.  
**Fallback:** no sequence → **deterministic fake vector from node ID** so training doesn’t crash.  
**4/1296:** in the giant component, **1,296 miRNAs**, only **4** with a real sequence; **1,292** fallback. Worst coverage type because miRBase FASTAs were missing.

### 12:57 — Why use fallbacks if they are not real?

**Answer:** The GNN needs a vector **per node**. Without fallback, missing-sequence nodes drop out or training crashes. Fallbacks are a **safety net**, not a scientific claim. Tradeoff: weaker features; structure/edges still real.

### 13:02 — Why no sequence? Will miRBase remove fallbacks?

**Why missing:** NPInter has IDs/names, not sequences. Lookup failed for many IDs.

**Then coverage by type (saved extract):**

| Type | Total | Real |
|---|---:|---:|
| lncRNA | 12,013 | 4,238 |
| miRNA | 1,382 | 4 |
| circRNA | 861 | 462 |
| ncRNA | 853 | 652 |
| snRNA | 220 | 216 |
| snoRNA | 98 | 85 |

**miRBase:** mostly yes for **miRNAs** (~1,382). **Not** for the whole graph: most fallbacks are **lncRNAs** (~7,775), which need **NONCODE** (or Ensembl/RNAcentral), not miRBase.

### 13:10 — I downloaded both; where to extract?

```
data/raw/mirbase/mature.fa
data/raw/mirbase/hairpin.fa
data/raw/noncode/NONCODEv6_human.fa
data/raw/noncode/NONCODEv6_hg38.lncAndGene.bed
```

(Unzip `.gz` first.) v5 filenames need rename or config change.

### 13:13 — Do extracted files look complete / full dataset?

**miRBase (then still R22-era files):**

| File | Size | Entries | Human `hsa-` |
|---|---:|---:|---:|
| `mature.fa` | ~3.9 MB | 48,885 | 2,656 |
| `hairpin.fa` | ~6.1 MB | 38,589 | 1,917 |

Full multi-species dump; pipeline uses `species_prefix: hsa`. Dates ~2018 → **release 22**. Headers valid (`MIMAT…` / `MI…`).

**NONCODE v5 (first extract):**

| File | Size | Content |
|---|---:|---|
| `NONCODEv5_human.fa` | ~292 MB | 172,216 `NONHSAT` transcripts |
| `NONCODEv5_hg38.lncAndGene.bed` | ~24 MB | 268,524 BED rows |
| `NONCODEv5_Transcript2Gene` | ~27 MB | 841,911 tx→gene (many species) |

Complete **for v5 human**. Config expected **v6 names** → loader would **skip NONCODE** until rename/config.

### 13:17 — Latest miRBase expected?

**Answer:** Config does **not** pin a version. Latest on the site then: **Release 23** (Aug 2026). User had **R22** (38,589 hairpins). R22 is enough for almost all human miRNAs in this graph.

### 13:18–13:19 — NONCODE v6; no Transcript2Gene

**Answer:** v6 does **not** need Transcript2Gene. Pipeline uses FASTA + BED:

```
NONCODEv6_human.fa.gz
NONCODEv6_hg38.lncAndGene.bed.gz
```

BED mixes `NONHSAT` and `NONHSAG` rows.

### 13:20 — Difference between miRBase v26 and v22

**Answer:** **There is no miRBase v26.** Sequence is … → 22 → 22.1 → 22.2 → **23**. User meant 23 vs 22.

| | R22 (old files) | R23 (latest) |
|---|---|---|
| Date | Mar 2018 | Aug 2026 |
| Species | 271 | 318 |
| Hairpins | 38,589 | 47,192 |
| Mature | ~48,885 | 69,020 |
| Human mature (user files) | ~2,656 | 2,789 |

R23: new miRNAs, name fixes (`-5p`/`-3p`), end adjustments from deep sequencing, some deletions.

### 13:30 — New miRBase v23 look?

Clean R23:

| File | Size | Entries | Human |
|---|---:|---:|---:|
| `mature.fa` | 5.7 MB | **69,020** | **2,789** |
| `hairpin.fa` | 7.8 MB | **47,192** | **1,862** |

User kept R22 under `v22_backup/`.

### 13:46 — Check NONCODE + miRBase vs config

**miRBase:** PASS R23 at expected paths.

**NONCODE:** BED `NONCODEv6_hg38.lncAndGene.bed` present (~269k rows). FASTA **missing** at `NONCODEv6_human.fa`. File on disk: **`outLncRNA.fa`** (~293 MB, **173,112** `NONHSAT` sequences) — human FASTA, wrong name. Pipeline would skip NONCODE.

### 13:49 — Rename `outLncRNA.fa` (that is human.fa)

**Done:** `outLncRNA.fa` → `NONCODEv6_human.fa`. Config unchanged.

### 13:50 — How many samples? Still fallbacks? How many RNA sequences?

**Clarification:** “Samples” here = **graph nodes**, not experimental GEO samples.

**Local DBs (full dumps, not graph hits):**

| Source | Indexed sequences |
|---|---:|
| miRBase R23 (human names/accs used) | 4,651 |
| NONCODE v6 human | 173,112 |
| circBase | 281,464 |

**Last saved extract (before re-run):** 5,657 real / 9,770 fallback.

**Offline probe with new FASTAs + Ensembl cache (no new network):**

| | Count |
|---|---:|
| Would get real sequence | **~6,915 (44.8%)** |
| Still fallback | **~8,512 (55.2%)** |
| miRNA | ~1,227 / 1,382 (88.8%) |
| NONCODE hits on graph IDs | **~2** |

NONCODE barely matched **graph IDs** (NPInter uses `NONHSAG` genes; FASTA is `NONHSAT` transcripts; BED gene/tx on **separate lines** → mapping loop required both IDs on one line → **zero** such lines).

### 13:55 — “explain simply cant understand”

Phone-book analogy: graph has 15,427 people; we have phone books (miRBase, NONCODE); lookup only works if **names match**. miRNAs mostly match; lncRNA IDs often don’t match NONCODE transcript IDs → still fake numbers (fallbacks). ~55% fallbacks in that probe.

### 13:56 — Fallbacks create fake nodes? How many real embeddings?

**Fallbacks do not create fake nodes.** Nodes and edges are real NPInter biology. Only the **feature vector** can be fake.

On disk then: **5,657 real embeddings** / 9,770 fallback. Probe after re-extract: **~6,915**.

### 14:00 — Are fake vectors bad? Can all 15,427 be real?

**Fake vectors:** bad for **feature quality**, not for **edge truth**. Usually better than dropping thousands of real edges.

**100% real embeddings:** only if every ID gets a sequence. Possible in theory; not guaranteed (bad IDs, withdrawn entries). Plan: re-extract; RNAcentral bulk; accept a small leftover.

### 14:03 — Re-run feature embeddings

**Ran:** `extract_node_features.py` then `featurize_graph.py` then `check_ready.py`.

**Reported after this run (later shown to be partly wrong — see sticky cache):**

| | Before | After (claimed) |
|---|---:|---:|
| Real | 5,657 (36.7%) | **7,098 (46.0%)** |
| Fallback | 9,770 | **8,329** |
| miRNA | 4 | **1,230 / 1,382** |

Sources claimed: Ensembl 5,205; miRBase 1,228; circBase 480; RNAcentral 183; NONCODE 2.  
`rna_fm_used: true`. Truncated >1022: 4,233. READY to train.

### 14:35 — Train; how do edges have info if embeddings are fake? Safe to include?

**Training (then):** `train_kg.py`, R-GCN + DistMult, **random** split, 30 epochs, CUDA.

**Split:** train 108,160 / val 6,362 / test 12,726.

**Test (uniform negatives — later shown to be the wrong protocol):**

| Model | AUROC | AUPRC | F1 | MRR | Hits@10 |
|---|---:|---:|---:|---:|---:|
| rgcn_distmult | **0.975** | 0.950 | 0.952 | 0.143 | 0.288 |
| popularity | 0.966 | 0.964 | 0.667 | **0.224** | **0.562** |
| matrix factorization | 0.521 | 0.531 | 0.522 | 0.053 | 0.094 |
| cosine (features) | 0.451 | 0.442 | 0.502 | 0.049 | 0.090 |

Adamic-Adar skipped (>20k train edges). Summary: `results/runs/rna_rna_kg/train_kg_summary.json`.

**Edges vs fake embeddings:** edges = real interactions. Fallback = missing sequence description. GNN still uses links, neighbors, relation types. **Safe to keep nodes.** Cosine ~0.45 vs GNN 0.97 → **structure >> sequence** under this split. Popularity almost matches AUROC and **beats ranking** → degree bias.

### 14:57 — Done with the knowledge graph?

**Answer:** **Core pipeline yes** (build, featurize, one train). Optional: more coverage, cold-start, other models, disease, paper-ready ablations.

### 14:58 — How does it look for IJCAI?

**Answer (paper + results):** **Not submission-ready.** Paper still RNA–disease. Random-split AUROC misleading (popularity 0.966). RNA-FM story weak (46% claimed real; cosine chance). Missing cold-start, ablations, multi-seed, ranking honesty. Novelty of “R-GCN + DistMult + pretrained embeddings” is incremental unless a sharp claim (e.g. confounds / cold-start). Roughly **40–50%** of an IJCAI paper.

### 14:59 — Don’t look at the paper; only results

**Verdict on results alone:** Promising engineering, **weak scientific result**. One split, one model, one seed. Does **not** show beating topology or that RNA-FM helps.

---

## 3. Saturday 19 Sep 2026 — Publishability, bugs, rebuild

### 13:33 — How to make it IJCAI-publishable: edges, fewer fake embeddings

**User:** Not publishable now. How to create edges better and reduce fake embeddings.

**Immediate measured diagnosis:**

1. **Eval negatives are uniform** (`hard_frac=0.0` at test) while train uses 50% degree-matched. Random RNA pairs are low-degree same-type; positives are hub-attached miRNA–lncRNA. Popularity AUROC 0.966 is expected.

2. **NONCODE mapping bug:** 7,121 of 8,329 fallbacks were `NONHSAG*` genes. 173,112 transcripts on disk unused. BED gene vs transcript on **separate lines**.

**Offline rescue estimate (A = RNAcentral xref, B = BED interval join):** A+B could rescue ~5,715 fallbacks → projected **~83%** real sequences (before sticky-cache discovery).

**Architect review (methodology plan)** added, and later **verified**, much stronger defects:

**Defect A — metric is a degree/type detector**

Recomputed on the same uniform protocol:

| Scorer | Test AUROC |
|---|---|
| Reported R-GCN | 0.9748 |
| Popularity (reported) | 0.9664 |
| Raw degree-sum | **0.9705** |
| Binary “is miRNA–lncRNA pair?” | **0.9118** |

Mean degree true-edge endpoint **246.2** vs uniform pair **16.2**. Positives **96.9%** lncRNA–miRNA; uniform negatives **60.8%** lncRNA–lncRNA. Cosine **0.451 below chance** is type-composition **inverted** (cross-type positives vs same-type negatives), **not** proof RNA-FM is useless.

**Defect B — sticky RNA-FM cache (this contradicted the 14:03 “miRNA 1,230 real” story)**

Cache keyed on **node id only**, consulted **before** sequence availability. Fallback vectors from the pre-miRBase run were **permanent**.

Independent check of `node_features.npy` vs `_fallback_vector`:

| | Claimed | True |
|---|---:|---:|
| Genuine RNA-FM | 7,098 (46.0%) | **5,657 (36.7%)** |
| Claimed-real but bitwise hash | | **1,441** |
| of which miRNA | 1,230 | **4 / 1,382 genuine** |

Hash L2 **0.23–0.28**; genuine RNA-FM **11.5–13.0**; **no overlap**. First linear layer can read “has sequence / RNA type” from **norm**. **miRNAs carry ~97% of edges and almost none had real RNA-FM.** The foundation-model claim had **not been tested**.

**Defect C — “heterogeneous” graph is one relation + unused fields**

122,611 / 127,248 edges (`96.4%`) `mirna_target` because `primary_relation` **max-priority** (`mirna_target` 60 vs `binding` 50). `methods` (NPInter col 8) parsed but **not stored**. `level` whitespace bug: 116,187 edges `'binding;binding;regulatory;regulatory'`. `n_sources` almost all **2** because the same pair appears in two per-type dumps.

**~93% of edges are TargetScan/miRanda ∩ AGO-CLIP predictions**, not direct pairing assays. ~10k experimental/literature. PubMed-datable ~11,104 (8.7%).

**Defect D — 30 full-batch Adam steps, no early stopping.** Unfair to the GNN as well.

**Defect E — ranking:** 100 negatives, **max 500 pairs**; tail-only; Adamic-Adar skipped; one seed.

**Recommended paper shape:** audit + evidence-provenance; **not** “our model wins.” Candidate claims: (C1) computational→experimental transfer; (C2) degree/type dominate reported numbers; (C3) RNA-FM helps — **untested**, likely only in cold-start if at all; (C4) relation-aware text embeddings — **very weak** as headline.

**Fixes implemented that day (cache + NONCODE):**

- Cache key includes **sequence hash** + `noseq`; fallbacks **not** cached.
- `encode()` provenance mask; `feature_coverage.json` reports `rna_fm_encoded` separately.
- NONCODE gene→transcript via **BED containment** + RNAcentral xref; longest transcript per gene.
- Join validated: xref transcript set ⊂ coordinate set **97%**; same longest transcript **90.6%**.
- Tests: 63 then later 68+; regression test for sticky cache.

**Re-extract after fixes (verified bitwise):**

| Type | Genuine RNA-FM before | After |
|---|---:|---:|
| miRNA | 4 / 1,382 | **1,232 / 1,382 (89.1%)** |
| lncRNA | 4,238 / 12,013 | **9,034 / 12,013 (75.2%)** |
| circRNA | 462 / 861 | 491 / 861 |
| **Total** | **5,657 (36.7%)** | **11,711 (75.9%)** |
| Claimed-real but hash | 1,441 | **0** |
| NONCODE as source | 2 | **6,288** |
| Truncated >1022 nt | 4,233 | **7,119 (60.8% of encoded)** |

**Did not retrain yet** on the old uniform protocol (would still be degree-dominated).

### User chose: build degree-and-type-matched evaluation first, then retrain

**Implemented:**

- `sample_matched_negatives`, `degree_bins` in `src/graph/splits.py`
- `eval_neg_schemes`: `degree_and_type_matched`, `type_matched`, `degree_matched`, `uniform`
- Ranking: Hits@1/3/10, `max_rank_pairs` 5000, matched candidate pools
- Tests for samplers

**Shortcut sanity (before train):**

| Negatives | Degree-sum AUROC | Type-indicator AUROC |
|---|---:|---:|
| uniform | 0.9664 | 0.9145 |
| degree_matched | 0.5109 | 0.5584 |
| type_matched | 0.7271 | 0.5000 |
| **degree_and_type_matched** | **0.5131** | **0.5000** |

**Retrain:** 150 epochs, run `rna_rna_matched_eval`, still **one seed**, still hash features in that **older** matrix? Wait: this retrain was **after** the 11,711 re-extract but **before** replacing hash with zeros/learned type embedding. So this table used **75.9% genuine RNA-FM + remaining hash fallbacks**.

Results (`results/runs/rna_rna_matched_eval/`):

| Negatives | R-GCN AUROC | Popularity AUROC |
|---|---:|---:|
| uniform | 0.986 | 0.967 |
| degree_matched | 0.622 | 0.512 |
| type_matched | 0.782 | 0.723 |
| **degree_and_type_matched** | **0.573** | **0.514** |

Ranking: popularity still wins MRR **0.178 vs 0.099**. Cosine ~**0.503** even with 75.9% real FM. **GNN only method clearly above chance on matched AUROC**, but **not a ranking win**. Paper reframed as audit.

**Caveats stated:** one seed; no val model selection in that run (150 full-batch steps); Adamic-Adar skipped; coarse log degree bins.

### 14:54 — “I am planning to present the knowledge graph not the model”

**Answer:** Right pitch. Product = **resource**. Experiments = **diagnostics** (naive eval inflates; task hard under fair negatives). Stop selling R-GCN SOTA and 0.97 AUROC. Need evidence-aware edges, schema figure, coverage/bias tables, release story.

### 14:59 — Is experimentation IJCAI-ready? Flaws? Fix, rerun, complete KG. First: do we have everything? How many fallbacks? Keep or remove?

**Then (post 75.9% extract, pre full provenance rebuild):**

**Have for a KG?** Almost: nodes, edges, FM features, relation embeddings, scripts. **Missing/broken for a resource paper:**

- `methods` and `tissue_or_cell` documented in parser docstring but **not on `InteractionEdge`**
- `level` / `data_source` not normalized (whitespace, Literature mining vs Mining, GSE suffixes)
- No **evidence tier**
- Relation taxonomy priority artifact
- Single source, human only, Rfam on 257 nodes

**Fallbacks then:** **3,716 / 15,427 (24.1%)**  
By type: lncRNA 2,979; circRNA 370; ncRNA 200; miRNA 150; snoRNA 13; snRNA 4.  
By ID: NONCODE 2,512; symbol/other 917; Ensembl 219; miRBase 66.  
**Structural weight:** fallback nodes = **6.6%** of edge endpoints; median degree 1 vs 4.

**Keep nodes, delete hash vectors.** Hash is a **memorization leak** (unique ID signature + separable norms). Replace with `has_sequence` + **learned per-RNA-type** embedding.

**Experiment flaws listed:** 1 seed; no early stopping; Adamic-Adar skipped; coarse bins; no feature std; missing node2vec/KGE/MLP/structure-only; no coverage-stratified; 60.8% truncation; `cold_rna` not run.

**Orchestrator launched** overnight: provenance rebuild, leak removal, experiment matrix. Session later hit a **usage limit** before the final written report.

---

## 4. Overnight rebuild (completed in repo; wrap-up Sunday)

What landed in code and artifacts (verified Sunday 20 Sep):

### Graph / provenance (`src/graph/evidence.py`, parser, builder)

Edge header now:

`node_a, node_b, edge_kind, pair_category, interaction_class, level, organism, pubmed, methods, tissue_or_cell, data_source, n_sources, evidence_tier`

- `n_sources`: **126,655 × 1** (was almost all 2)
- `level` normalized (top: `binding;regulatory` 117,881; `binding` 6,969; `regulatory` 2,394)
- `data_source` canonical (Literature Mining once; GSE suffixes stripped)
- Tiers: **clip_anchored_prediction 118,121**; **literature_curated 6,492**; **experimental_direct 2,635**
- Relations: **mechanism × evidence_tier**, schema `mechanism_x_tier.v1`, **10** relation embeddings aligned with vocab (8 RNA–RNA + unused `associated_with` / `is_a` for disease)

### Features / leak

- Hash fallback **removed from feature path**; missing sequence → **zeros** in `rna_features.npy`
- `NoSequenceEmbedding`: `nn.Embedding` by RNA subtype + `has_sequence` column (`SequenceFeatureBlock`)
- Coverage file: **11,782 real (76.4%)**, **3,645 fallback (23.6%)**, truncated **7,149**
- Real L2 11.4–13.1; fallback all-zero

### Training stack

- Early stopping + best checkpoint (`model_selection_scheme: degree_and_type_matched`)
- Degree bins: quantile 200 (after a sweep; log/20 was coarse)
- Baselines: popularity, MF, cosine, Adamic-Adar (**subsampled** 20k edges, degree cap 200, disclosed), node2vec, DeepWalk, KGE DistMult/ComplEx/RotatE
- Ablations: `noRNAFM` (norm-matched), `noGraph`, `structureOnly`, `noRelText`, `singleRelation`
- `scripts/check_shortcuts.py`, `aggregate_seeds.py`, `generate_resource_report.py`
- Resource report: `results/runs/rna_rna_kg/resource_report.md`

### Main 3-seed random-split AUROC (mean ± std)

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| rgcn_distmult | 0.9879 ± 0.0004 | 0.7784 ± 0.0054 | 0.5920 ± 0.0124 | **0.5518 ± 0.0117** |
| popularity | 0.9679 ± 0.0006 | 0.7287 ± 0.0013 | 0.5083 ± 0.0004 | 0.5104 ± 0.0005 |
| node2vec | 0.8019 ± 0.0111 | 0.7845 ± 0.0063 | 0.6768 ± 0.0036 | **0.6750 ± 0.0061** |
| kge_complex | 0.9900 ± 0.0027 | 0.8745 ± 0.0007 | 0.6639 ± 0.0078 | 0.6317 ± 0.0056 |
| cosine | 0.4405 ± 0.0036 | 0.5022 ± 0.0011 | 0.4685 ± 0.0024 | 0.4975 ± 0.0026 |
| adamic_adar | ~0.50 | ~0.50 | ~0.49 | ~0.50 |

**GNN ranking (matched):** MRR 0.127 ± 0.007; H@1 0.051; H@10 0.255 (n_ranked=5000).

**cold_rna (1 seed):** GNN matched AUROC **0.5576**; structure methods (node2vec/DeepWalk/AA) ~0.50; popularity 0.502. Uniform still 0.93 for GNN (confound).

**Ablations (1 seed, matched AUROC):** full 0.5498; noRNAFM 0.5160; noGraph 0.5471; structureOnly 0.5206; noRelText 0.5524; singleRelation 0.5473.  
**Interpretation stated:** RNA-FM content helps a little; **message passing and relation text barely matter**; node2vec **beats** the GNN under fair negatives → resource/audit paper, not SOTA GNN.

**Coverage-stratified (seed0, matched):** both-encoded 0.5511 (n=22147 pair-slots); exactly-one 0.5613; neither 0.5749 (n=121, tiny).

**D9 cross-tier transfer: not run.** experimental_direct nodes 2,747 vs CLIP-anchored 9,683; **overlap 20 (0.73%)** — would be cold-node shift, not provenance transfer.

**Chunked RNA-FM:** resource report **overclaimed** it was implemented. Encoder still **truncates** at 1,022 nt. Overclaim **corrected** Sunday in `generate_resource_report.py` and report regenerated.

**Shortcut re-check Sunday:** matched degree-sum **0.5102**, type **0.5002**; uniform degree-sum **0.9685**. Uniform type-indicator **0.1915** (same-type indicator, inverted vs earlier “is miRNA–lncRNA” 0.91).

**Tests:** 132 passing.

**Seed 3** extra random-split run started Sunday 11:17 (`rna_rna_random_seed3`) toward a 5-seed table; GNN early-stopped epoch 27 (best val 0.5172 @ epoch 12); baselines (AA subsample, node2vec) still running at 11:38.

Independent verifier subagent **failed** (usage limit); parent re-verified KG, leak, and 3-seed mean **0.5518** matching `random_split_3seeds.json`.

---

## 5. Sunday 20 Sep 2026 — Continue, explain the KG, paper gaps

### 11:13 — Continue where we left off

**Answer:** Overnight rebuild succeeded; wrap-up had died. Verified artifacts; fixed truncation overclaim; started seed 3; listed remaining reviewer gaps (3 vs 5 seeds, 1-seed ablations, truncation, sampled ranking).

### 11:22 — What are we training/testing? One big graph?

**Train/test:** **RNA–RNA link prediction** on **one** KG. Random **edge** split (85/5/10): 108,160 / 6,362 / 12,726. Message passing uses **train edges only** (no test-link leakage through GNN hops). All **nodes** remain visible (transductive). Test: held-out real links vs **degree- and type-matched non-edges**.

**Graph shape:** one graph object; **658 components**; **one giant 13,814 nodes (89.5%)**; 1,613 nodes in small islands.

**Cold-RNA:** hold out **nodes** so their incident edges are eval-only.

### 11:23 — Naming and describing interaction type?

**Yes.** Canonical **label + paragraph description** per `mechanism × evidence_tier`, embedded by BiomedBERT. Dominant: `mirna_target__clip_anchored_prediction` (118,121). Plus raw NPInter fields on the TSV.

### 11:23 — What info does an edge contain?

Fields listed (who, mechanism tokens, level, organism, pubmed, methods, tissue, data_source, n_sources, evidence_tier). **Not** on the edge: sequences, RNA-FM vectors, a true confidence score.

### 11:25 — Types of `interaction_class`

**53 distinct full strings**; semicolon-joined bags. Token counts e.g. `mirna target interaction` 121,647; `mirna` 117,616; `regulatory` 116,806; `rna-rna interaction` 10,985; plus rare coexpression/genetic/noise tags (`tag16`, `16`, `6`). **116,179** edges are exactly `mirna;mirna target interaction;regulatory`. Collapsed into few canonical mechanisms for the model.

### 11:32 — Example of edge info

**Experimental example:** `MI0000060` (hsa-let-7a-1) — `ENSG00000203993`; `rna-rna interaction`; level `binding`; methods `clash`; RISE; pubmed 23622248; HEK293; tier `experimental_direct`; relation **Physical RNA–RNA binding (direct experimental capture)**.

**Typical example:** miRNA `MI0000095` → `NONHSAG016639`; TargetScan/miRanda ∩ AGO-CLIP; tier `clip_anchored_prediction`.

### 11:36 — Why didn’t we use NONCODE?

**We did**, for **sequences**, not as an interaction edge database. After the mapping fix NONCODE is the **largest** sequence source (**6,288** nodes). Early “2 nodes” was the gene/transcript bug. Still ~2,500 `NONHSAG` nodes unmatched. NONCODE is not an extra **edge** source (that remains NPInter).

### 11:37 — What’s pending for a publishable paper?

**KG is built; paper is not.** `paper/main.tex` still RNA–disease.

**Must:** rewrite claim (resource + eval audit); 5-seed main table; multi-seed cold/ablations or label single-seed; matched negatives as primary; schema + evidence tables; limitations (93% computational, truncation, 24% no sequence, disjoint tiers); IJCAI template; reproducible release.

**Should:** chunked RNA-FM or demote FM headline; fuller ranking; one external dataset/method.

**Don’t:** chase GNN SOTA; add disease unless that’s a new paper; scoped cross-tier transfer (20 overlapping nodes).

### 11:38 — Make an MD file of the entire chat in absolute detail

**This file** (`docs/chat_log_rna_kg_session.md`). Chronological reconstruction of every scientific/engineering question, measured numbers, bugs, later corrections, and paper advice. Not a verbatim dump of tool calls.

### ~11:38 — System ping: seed 3 finished; seed 4 started

**Seed 3** (`rna_rna_random_seed3`) succeeded in ~23 min.

- GNN early-stopped at epoch **27/150** (best val AUROC **0.5172 @ epoch 12**, scheme `degree_and_type_matched`).
- **Test matched:** GNN AUROC **0.501**, AUPRC 0.501, F1 0.660, MRR 0.106, H@1 0.041, H@10 0.208 — **chance**.
- **node2vec matched:** AUROC **0.677** (same as seeds 0–2).
- **Uniform GNN:** AUROC **0.961** vs popularity **0.969**.
- Saved at `results/runs/rna_rna_random_seed3/`.

This is a **real negative result**, not a logging glitch: with early stopping this GNN can fail to learn the hard (matched) task while still looking strong under uniform negatives.

**Seed 4** launched immediately: `scripts/train_kg.py --seed 4 --run-name rna_rna_random_seed4`.

### 11:41 — User: what is pending, and what is needed to make this paper publishable?

User restated the agreed frame (quoted in full in substance):

> The KG is built. The paper is not. IJCAI will judge a claim + evidence + writing, not the TSV files. Frame it as a **resource + evaluation audit**, not “our GNN wins.”

**Already in place (do not redo):**

- One human ncRNA–ncRNA KG: 15,427 nodes, 127,248 edges, provenance, evidence tiers, named relations.
- Sequences: ~76% real RNA-FM; no-sequence nodes kept; hash leak removed.
- Honest diagnostic: uniform AUROC ~0.99 is a degree artifact; matched negatives ~0.55 for the GNN (then 3-seed); node2vec stronger on that protocol.
- Resource report on disk; 132 tests passing.
- At the time of that message, seed 3 of extra random-split runs was still training (baselines); it finished seconds later (above).

**Must do for a publishable IJCAI submission:**

1. **Lock the paper claim (writing, first).** `paper/main.tex` still describes RNA–disease / RNAKGNet. Rewrite title, abstract, intro, figures around: a provenance-aware ncRNA interaction KG, and why standard link-prediction numbers overstate the task. Without that, nothing else counts as a paper.
2. **Finish a small, honest experiment table.** Minimum that survives review:
   - ≥5 seeds mean±std on the main random split (then: 3 done; 4–5 running/pending).
   - `cold_rna` with ≥3 seeds (then: 1).
   - Ablations (`noRNAFM`, `noGraph`, `structureOnly`) with more than 1 seed, or label them as single-seed.
   - Keep matched negatives as the **primary** number; uniform only to show inflation.
   - Schema figure + tables: size, types, evidence mix (~93% CLIP-anchored prediction), coverage, giant component.
3. **Be explicit about what this KG is not.** Datasheet already has the right points — they must be in the paper: single source (NPInter), human only, ~93% computational edges, 24% nodes without sequence, 61% of sequences truncated at 1,022 nt, Rfam on 257 nodes, experimental vs CLIP node sets almost disjoint.
4. **Release + reproducibility.** Code + config + how to rebuild; do not dump raw NPInter into git. A schema figure and a “how to load the graph” paragraph matter more than another model.

**Should do (reviewers will ask):**

| Item | Why |
|---|---|
| Chunked RNA-FM (or clearly drop the FM-as-main-story) | 7,149 sequences are prefix-truncated; cosine is ~chance |
| Stronger ranking protocol (or disclose 100-neg / 5k-pair cap) | Ranking is where popularity/node2vec look better; Adamic-Adar H@1 ~0.99 under matched looks pathological (tiny pools / subsample) |
| One external check (RISE-only subset, or non-human NPInter, or a published method) | One-dataset resource papers get “too thin” |
| IJCAI `ijcai.sty`, page limit, related-work vs NPInter/RISE/RNA-FM | Format and positioning |

**Do not need for this paper:** disease layer; NONCODE as an extra edge source; chasing GNN SOTA (current numbers argue against that); cross-tier transfer as scoped (only 20 overlapping nodes).

**Suggested order:** rewrite paper around resource + confound claim → finish seeds 3–4, aggregate 5-seed table → schema figure + evidence/coverage tables from `resource_report.md` → optional truncation ablation or demote RNA-FM to “features we ship” → related work, limitations, IJCAI checklist.

**Bottom line (as stated then):** publishability is now **writing + a tight diagnostic table**, not more graph construction. The KG is the product; the experiments exist to show it is documented, biased, and hard under fair negatives — not that link prediction is solved.

### 11:41 — Follow-up: so what are the things pending in experimentation?

Inventory from disk at that moment (seed 4 still running):

**On disk**

| Run | Status | Matched AUROC (GNN) |
|---|---|---|
| random seeds 0, 1, 2 | done, in `random_split_3seeds` | 0.5498 / 0.5386 / 0.5669 |
| random seed 3 | done, **not** yet in the 3-seed table | **0.5010** (chance; early-stop epoch 12) |
| random seed 4 | **running** | — |
| `cold_rna` | seed 0 only | 0.5576 |
| ablations (`noRNAFM`, `noGraph`, `structureOnly`, `noRelText`, `singleRelation`) | seed 0 only | 0.5160 / 0.5471 / 0.5206 / 0.5524 / 0.5473 |
| shortcut check | done | matched degree-sum **0.5102**; type-indicator **0.5002**; uniform degree-sum **0.9685** |

The published 3-seed GNN number **0.5518 ± 0.0117** would drop once seed 3 was included. node2vec stayed **~0.67–0.68** on every seed, including the one where the GNN collapsed.

**Must finish (minimum table that survives review):**

1. Wait for seed 4, then re-aggregate seeds **0–4**. That is the 5-seed mean±std. Do **not** ship the 3-seed table after seed 3 exists; seed 3 is a real negative result, not an outlier to drop.
2. **`cold_rna` seeds 1 and 2** (3 seeds total). Seed 0 alone cannot support a cold-start claim. On seed 0 the GNN was 0.56 matched and node2vec was **chance**, which is the **opposite** of the random-split ranking — that needs to replicate.
3. Repeat the three ablations the paper would discuss, on ≥2 more seeds — `noRNAFM`, `noGraph`, `structureOnly`. Single-seed “noGraph ≈ full” is not a result. If not rerun, the paper must label them **single-seed** and not interpret them.

**Should do (reviewers will ask; not blocking a first draft):**

4. Truncation check, or demote RNA-FM. 7,149 sequences are prefix-truncated at 1,022 nt; cosine is already ~chance. Either a prefix-vs-random / short-vs-long split, or stop treating RNA-FM as a headline feature. Chunked pooling is **not** implemented.
5. Ranking protocol. Current Hits/MRR use 100 negatives and a 5k-pair cap. Adamic-Adar is worse: 20k-edge subsample, degree cap 200, 500 pairs, and H@1 ≈ 0.99 under matched negatives. Either fix the candidate pool or disclose it and do not rank methods by Hits@1.
6. One external check — RISE-only / `experimental_direct` subset, non-human NPInter, or a published method on this graph.

**Do not run:** disease layer, NONCODE as an extra edge source, more GNN variants, cross-tier transfer (20 overlapping nodes).

**Order:** seed 4 → 5-seed aggregate (include seed 3) → `cold_rna` ×2 → ablation repeats ×2. Writing can start in parallel; the paper is still the blocker, not the KG.

### 12:21 — Seed 4 finished; 5-seed table aggregated

**Seed 4** (`rna_rna_random_seed4`) succeeded in ~40 min.

- GNN early-stopped at epoch **116/150** (best val AUROC **0.5641 @ epoch 101**).
- **Test matched:** GNN AUROC **0.554**, AUPRC 0.549, F1 0.667, MRR 0.127, H@1 0.052, H@10 0.260 — in line with seeds 0–2, **not** the seed-3 collapse.
- **node2vec matched:** AUROC **0.675**.
- **Uniform GNN:** AUROC **0.988**.
- Saved at `results/runs/rna_rna_random_seed4/`.

**Per-seed GNN matched AUROC (random split, `degree_and_type_matched`):**

| seed | GNN | node2vec | GNN uniform |
|---|---|---|---|
| 0 | 0.5498 | 0.6831 | 0.9875 |
| 1 | 0.5386 | 0.6736 | 0.9880 |
| 2 | 0.5669 | 0.6683 | 0.9884 |
| 3 | **0.5010** | 0.6770 | 0.9609 |
| 4 | 0.554 | 0.675 | 0.988 |

Immediate follow-up: `scripts/aggregate_seeds.py` over `rna_rna_random_seed{0,1,2,3,4}` → `results/tables/random_split_5seeds.{json,md}`; Tables 1–2 of `results/tables/final_summary_tables.md` rewritten from 3-seed to **5-seed**.

**5-seed mean ± std (test AUROC):**

| model | uniform | type_matched | degree_matched | degree_and_type_matched |
|---|---|---|---|---|
| adamic_adar | 0.4976 ± 0.0002 | 0.5004 ± 0.0002 | 0.4856 ± 0.0007 | 0.5001 ± 0.0002 |
| cosine | 0.4424 ± 0.0038 | 0.5012 ± 0.0018 | 0.4694 ± 0.0023 | 0.4984 ± 0.0024 |
| deepwalk | 0.8260 ± 0.0068 | 0.7845 ± 0.0027 | 0.6533 ± 0.0045 | 0.6494 ± 0.0040 |
| kge_complex | 0.9900 ± 0.0025 | 0.8728 ± 0.0036 | 0.6604 ± 0.0105 | 0.6285 ± 0.0117 |
| kge_distmult | 0.9864 ± 0.0028 | 0.8618 ± 0.0057 | 0.6098 ± 0.0095 | 0.5722 ± 0.0116 |
| kge_rotate | 0.9322 ± 0.0015 | 0.8204 ± 0.0020 | 0.5562 ± 0.0014 | 0.5337 ± 0.0014 |
| matrix_factorization | 0.5253 ± 0.0055 | 0.5210 ± 0.0053 | 0.5094 ± 0.0033 | 0.5083 ± 0.0038 |
| node2vec | 0.7976 ± 0.0149 | 0.7821 ± 0.0084 | 0.6777 ± 0.0030 | **0.6755 ± 0.0048** |
| popularity | 0.9677 ± 0.0010 | 0.7284 ± 0.0017 | 0.5081 ± 0.0005 | 0.5103 ± 0.0004 |
| rgcn_distmult | **0.9825 ± 0.0108** | 0.7581 ± 0.0431 | 0.5805 ± 0.0227 | **0.5421 ± 0.0225** |

**5-seed GNN ranking (rgcn_distmult):**

| scheme | MRR | Hits@1 | Hits@3 | Hits@10 | n_ranked |
|---|---|---|---|---|---|
| uniform | 0.1639 ± 0.0265 | 0.0747 ± 0.0160 | 0.1650 ± 0.0289 | 0.3172 ± 0.0517 | 5000 |
| type_matched | 0.0958 ± 0.0138 | 0.0250 ± 0.0052 | 0.0748 ± 0.0149 | 0.2218 ± 0.0399 | 5000 |
| degree_matched | 0.1223 ± 0.0155 | 0.0492 ± 0.0103 | 0.1049 ± 0.0188 | 0.2469 ± 0.0288 | 5000 |
| degree_and_type_matched | 0.1229 ± 0.0100 | 0.0491 ± 0.0060 | 0.1063 ± 0.0120 | 0.2468 ± 0.0213 | 5000 |

**Model selection across 5 seeds (GNN):** best_epoch **75.2 ± 38.9**, best_val_auroc **0.555 ± 0.021**, stopped_epoch **90.2 ± 38.9**. High epoch variance is the seed-3 early collapse (epoch 12) vs seed 4 stopping at 116.

Cite **0.542 ± 0.023 matched GNN** and **0.676 ± 0.005 node2vec** as the random-split primary numbers — not the old 3-seed 0.552 ± 0.012.

**Still pending in experimentation after this aggregation:** `cold_rna` seeds 1–2; ablation repeats (`noRNAFM`, `noGraph`, `structureOnly`) if those are to be more than single-seed; optional truncation / ranking / external check. Writing `paper/main.tex` remains the main product.

### 12:23 — User: add this in the MD file

This continuation (publishability checklist, experimentation inventory, seed 3/4 results, 5-seed table) appended here.

### 12:26 — Is the complete KG built? Did we miss a dataset? How does the KG look exactly?

**Ask:** Check whether a dataset was left out, and describe the built graph exactly.

**Answer:** The KG is **complete for the stated paper**: one human ncRNA–ncRNA graph from NPInter. Nothing required for that scope was forgotten. Other databases were **not merged by design**.

**Exact shape (measured on disk):** one **undirected** graph. Nodes = RNA molecules. Edges = ncRNA–ncRNA interactions. No proteins, no DNA, no mRNA, no diseases.

| | Count |
|---|---|
| RNA nodes | 15,427 |
| RNA–RNA edges | 127,248 |
| Components | 658 |
| Giant component | 13,814 nodes (89.5%) |
| Degree | mean 16.5, median 3, max 1,995 (miRNA hub) |
| Organism | Homo sapiens only |
| Interaction source | NPInter v5 only |

On disk: `data/processed/rna_interactions/{nodes.tsv, edges.tsv, graph.graphml}`; features in `data/embeddings/rna_interactions/integrated/` (640-d RNA-FM, 768-d BiomedBERT relation vectors, `has_sequence` mask). Relation schema `mechanism_x_tier.v1`: 10 types in the bundle, 8 observed; **93%** of edges are `mirna_target__clip_anchored_prediction`.

**Node is:** id, display name, RNA type, optional Rfam, degree.  
**Edge is:** two ids, raw NPInter class/level/methods/tissue/pubmed/`data_source`, `n_sources`, `evidence_tier`, composed `relation_id`.

Example (literature-curated): `circRNF13` — `MI0000095` (hsa-mir-93-3p), RIP, pubmed 29704631, `binding__literature_curated`.  
Typical edge: miRNA → lncRNA, TargetScan or miRanda ∩ AGO-CLIP, no pubmed, `mirna_target__clip_anchored_prediction`.

**Nodes by type:** lncRNA 12,013; miRNA 1,382; circRNA 861; ncRNA 853; snRNA 220; snoRNA 98. Config also lists piRNA, tRNA, rRNA — **zero nodes** (NPInter v5 has no per-type files for those).

**Edges by type pair:** lncRNA–miRNA **123,389 (97%)**; circRNA–miRNA 1,164; lncRNA–ncRNA 964; lncRNA–lncRNA 707; snRNA–snRNA 471; everything else <200.

**Evidence / source:** CLIP-anchored prediction 118,121; literature 6,492; experimental direct 2,635; PubMed on 11,105 edges (**8.7%**). Data sources: TargetScan+Ago CLIP 82,736; miRanda+Ago CLIP 35,441; Literature Mining 7,115; RISE 2,633; both predictors 1.

**Features:** 11,782 real RNA-FM (76.4%); 3,645 no sequence; 7,149 truncated at 1,022 nt. Sequence sources: NONCODE 6,288; Ensembl 3,600; miRBase 1,228; circBase 480; RNAcentral 186. Rfam on **257** nodes.

**Used as intended:** NPInter v5 five tables (lncRNA/miRNA/circRNA/snoRNA/snRNA); Rfam labels; miRBase/NONCODE/circBase/Ensembl/RNAcentral sequences; RNA-FM + BiomedBERT.

**On NPInter’s download page, not ingested — on purpose:** `interaction_NPInterv5.txt.gz` (ALL, `include_all: false`); `.expr` / `.comp` slices; RNA–DNA and GWAS DNA files; binding-site files; NPInter v3/v4.

**Configured but off, not on disk:** HMDD, LncRNADisease, Disease Ontology.

**Never part of this KG:** standalone RISE, RAID, RNAInter, starBase/ENCORI, miRTarBase, circAtlas as extra edge sources. RISE already appears *inside* NPInter. The five per-type tables still contain RNA–protein and RNA–mRNA rows; those are parsed then **dropped** because both endpoints must be in-scope ncRNAs.

**One-sentence description:** a human, undirected, **miRNA-hub-dominated lncRNA–miRNA target graph**, with a thin shell of literature/experimental RNA–RNA binding, shipped with provenance and (mostly truncated) sequence features.

Honest limitation (datasheet, not unfinished download): single source, human only, 93% CLIP-anchored prediction, no piRNA/tRNA/rRNA, no independent interaction DB.

### 12:28 — What databases did I miss for a non-coding RNA KG?

**Ask:** Explicit list of databases not ingested that belong in an ncRNA KG discussion.

**Answer:** Nothing required for *this* NPInter human RNA–RNA resource was missed. Reviewers will still name every other public ncRNA interaction resource that was not merged.

**Already in (do not add again as new edges):** NPInter v5; RISE-via-NPInter (~2,633); TargetScan/miRanda+AGO-CLIP (~93% of edges); Rfam; miRBase, NONCODE, circBase, Ensembl, RNAcentral. NPInter v5’s own paper compares against starBase, LncTarD, miRTarBase, RNAInter, and notes **RNAInter ingested NPInter v4** — large overlap, not empty holes.

**Missed RNA–RNA interaction sources (the real list):**

Broad interactomes (highest reviewer expectation):

| Database | What it is | vs this KG |
|---|---|---|
| **RNAInter v4** (successor of **RAID**) | RNA–RNA / protein / DNA / compound, many species, confidence scores | Largest competing all-RNA resource. Merge = extra edges + scores, not a second independent graph. |
| **ENCORI / starBase** | CLIP-seq miRNA–ncRNA, RBP–RNA, predicted RNA–RNA, ceRNA | Different CLIP→pair pipeline; would add many miRNA–lncRNA/circRNA edges and computational duplicates. |
| **RISE (standalone)** | PARIS, SPLASH, LIGR-seq, MARIO, CLASH, RAP-RNA | Gold-standard direct duplex set. NPInter has RISE-tagged rows; not RISE’s full transcript-resolved interactome or mouse/yeast. Best **external check**. |

Type-specific targeting:

| Database | What you’d get | Fit |
|---|---|---|
| **miRTarBase** | experimentally supported miRNA targets | Mostly miRNA–**mRNA**; we drop mRNA. |
| **TarBase / DIANA-LncBase** | miRNA–lncRNA (+ mRNA), CLIP/degradome | Closest competitor to the 97% lncRNA–miRNA mass. |
| **miRDB, TargetScan, miRanda (raw)** | predicted sites | Raw predictions would explode the graph; NPInter already CLIP-filters those predictors. |
| **LncRNA2Target, LncTarD, LncACTdb** | lncRNA → gene/disease | Often lncRNA–mRNA or disease. |
| **CircInteractome, circAtlas, CSCD** | circRNA–miRNA / RBP | Would grow circRNA (we have only 1,164 circ–miRNA edges), mostly predictions. |

Class-specific catalogs (graph has 0 piRNA / tRNA / rRNA nodes): **piRBase / piRNAdb / piRTarBase**; **snoDB**; **GtRNAdb**, SILVA/RNAcentral rRNA.

**If the KG were “all ncRNA biology,” not RNA–RNA:** RNA–protein (POSTAR, starBase RBP, NPInter RBP, RNAct); RNA–DNA (NPInter DNA, LnChrom, RADAR, ChIPBase); RNA–disease (HMDD, LncRNADisease, MNDR, LncTarD, OncomiRDB); expression (GTEx, TANRIC, MiTranscriptome); modifications (RMBase, m6A-Atlas). These change the **claim**.

**Three scientifically real gaps for related work / optional extra work:**

1. No second interaction database — RNAInter or ENCORI is the standard merge; value is discordance and extra experimental pairs, not node count.
2. No independent duplex set — standalone RISE (or NPInter `experimental_direct` / `.expr` held out) as an external check.
3. Almost no non-miRNA RNA–RNA biology — RISE/ENCORI RNA–RNA, snoDB, piRBase. This graph is a **miRNA–lncRNA target network**, not a general ncRNA interactome.

Do **not** add HMDD, RNA–protein, or raw TargetScan for this paper.

### 12:37 — User: add this in the MD file as well

This KG-completeness audit and missed-database inventory appended here.

---

## 6. Snapshot of numbers at the end of the chat (20 Sep 2026, ~12:37 PM)

### Knowledge graph

| | |
|---|---|
| Nodes | 15,427 |
| Edges | 127,248 |
| Components | 658 (largest 13,814, 89.5%) |
| Node types | lncRNA 12,013; miRNA 1,382; circRNA 861; ncRNA 853; snRNA 220; snoRNA 98 |
| Evidence | CLIP-anchored pred. 118,121; literature 6,492; experimental 2,635 |
| n_sources=1 | 126,655 |
| Rfam-annotated nodes | 257 |
| Organism | Homo sapiens |
| Interaction source | NPInter only |

### Node features

| | |
|---|---|
| RNA-FM dim | 640 |
| Genuine encoded | 11,782 (76.4%) |
| No sequence (zeros + learned type embedding) | 3,645 (23.6%) |
| Truncated at 1,022 nt | 7,149 |
| by_source | noncode 6,288; ensembl 3,600; mirbase 1,228; circbase 480; rnacentral 186; fallback 3,645 |

### Link-prediction protocol (current)

- Target: `rna_rna`
- Split: random edges 0.85 / 0.05 / 0.10 (5 seeds done); `cold_rna` once (seed 0 only)
- Primary negatives: `degree_and_type_matched`
- Model: 2-layer R-GCN, DistMult, hidden 256, early stopping on matched val AUROC
- **Primary random-split result (5 seeds):** GNN matched AUROC **0.5421 ± 0.0225**; node2vec **0.6755 ± 0.0048**; GNN uniform **0.9825 ± 0.0108** (degree artifact)
- Seed 3 GNN matched **0.501** (chance); do not drop it from the mean
- **Do not cite uniform ~0.99 as the scientific result**

### Paper files still stale

- `paper/main.tex` — RNA–disease / RNAKGNet abstract
- `research_paper.md` — historical RNA–disease charter
- Need `ijcai.sty` at submission

### Runs on disk

`rna_rna_kg`, `rna_rna_matched_eval`, `rna_rna_random_seed{0,1,2,3,4}` (all finished), `rna_rna_cold_rna_seed0`, ablations `noGraph`, `noRNAFM`, `noRelText`, `singleRelation`, `structureOnly`.

Tables: `results/tables/final_summary_tables.md` (Tables 1–2 now 5-seed), `random_split_5seeds.{json,md}`, `random_split_3seeds.{json,md}` (superseded for the main claim).  
Resource: `results/runs/rna_rna_kg/resource_report.md`.

---

## 7. Explicit corrections (things said in chat that were later shown false)

1. **“miRBase raised miRNA real embeddings from 4 to ~1,230”** after the first post-miRBase extract — **false** until the cache key included the sequence. 1,226 miRNAs were still **hash** vectors. After cache fix: **1,232 genuine**.
2. **“46% real RNA-FM”** after that extract — **sequences resolved**, not encoded. Genuine was **36.7%** until re-encode.
3. **“NONCODE unused / we didn’t use NONCODE”** — unused **until** gene–transcript join; then **6,288** nodes.
4. **AUROC 0.975 as model quality** — **degree/type protocol artifact**.
5. **Cosine 0.45 = RNA-FM useless** — **not licensed** under uniform negatives (type inversion). Under matched negatives cosine ~0.50; still weak, but that’s a different statement.
6. **“Chunked pooling is implemented as an opt-in ablation”** in an early resource-report draft — **false**; encoder truncates. Text corrected.
7. **`n_sources` as independent evidence strength** — was dump double-counting; now a deduped tuple count, still **not** a quality score.
8. **3-seed GNN matched 0.5518 ± 0.0117 as the final random-split number** — superseded. After seeds 3–4: **0.5421 ± 0.0225** over 5 seeds. Seed 3 is chance (0.501) and must stay in the mean.

---

## 8. Simple through-line of the scientific story (as agreed by the end)

NPInter gives a **large human ncRNA–ncRNA interaction graph**. Most links are **miRNA–lncRNA** with **CLIP-anchored TargetScan/miRanda** evidence, not duplex capture. Sequences were filled from miRBase, NONCODE, Ensembl, circBase, RNAcentral; ~24% of nodes still have no sequence and must stay as **nodes** with a **shared type embedding**, not ID-hash fakes. Naive link prediction looks “solved” (AUROC ~0.99) because of **degree and RNA type**. Under matched negatives the task is **near-unsolved**: 5-seed GNN **0.542 ± 0.023**, and one seed at **chance (0.501)**; **node2vec 0.676 ± 0.005** is stronger and stable. Construction is complete for that scope: no required dataset was forgotten. Related work should name **RNAInter, ENCORI/starBase, and standalone RISE** as unmerged interaction sources (plus LncBase / CircInteractome / piRBase / snoDB); ingesting them is optional extra work, not a construction bug. That is the honest IJCAI **resource + evaluation** paper, not a GNN leaderboard paper. Experimentation still missing for the minimum table: **`cold_rna` ×2 more seeds** and **ablation repeats** (or label them single-seed). Writing the actual `paper/main.tex` is the main remaining product.
)
