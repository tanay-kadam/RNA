# ncRNA knowledge graph project: demo and contribution guide

The latest [training refinement](rna_cold_training_results.md) improves original-cohort AP to **0.775**, versus **0.757** for the previous ensemble and **0.748** for each newly tuned control. It uses additional eligible warm-node evidence labels and training-query neighborhood masks. The **+1.83 AP percentage-point gain** is positive on all three initialization seeds, with a descriptive interval **[+0.49, +3.38] points**. The selected predictor needs one width64 network per seed, rather than the previous four-network ensemble. All **108 fits**, **54 final checkpoint replays**, and **381 tests** completed. See the [three-partition/ablation figure](completed_experiments/rna_cold_training/study_result.png).

Two additional partitions were fixed before this study's development and evaluated with frozen settings: pairing AP is **0.808** versus baseline **0.789**, and **0.640** versus baseline **0.622**. Mean gains against both controls are positive, but the harder partition has one negative seed and an interval crossing zero against shuffled pairing. Absolute performance varies substantially. These partitions reuse the corpus and source studies; they are internal robustness checks, not external confirmation. Preserve this scope when presenting the improvement.

The original method study has a **positive internal result**: adding mature-miRNA sequence-pairing evidence to RNA-FM/GraphSAGE improves held-out average precision from **0.728 to 0.752**, versus **0.710** for shuffled pairing. Gains are positive on all three initialization seeds; the descriptive query-group interval against the baseline is **+0.58 to +4.19 AP percentage points**. See the [completed sequence-pairing report](rna_pairing_results.md) and [presentation-ready figure](completed_experiments/rna_pairing/positive_result.png). This uses a new internal evidence-labeled cohort; its scores should not be compared directly with the older all-edge experiments.

A subsequent [ensemble refinement](rna_pairing_ensemble_results.md) reached mean AP **0.757** and reduced initialization SD from **0.0136 to 0.0070**. Its equally selected RNA-only and shuffled ensembles score **0.737** and **0.719**. The additional gain over the previous pairing model is **+0.53 AP percentage points**, with a descriptive interval **[-0.05, +1.07]** and two of three initialization groups improved, so it is an observed exploratory gain rather than a confirmed additional advance. It averages four existing configurations per seed and requires more inference work; it adds no new biological-method novelty. The original positive study remains the main contribution claim.

## Start the demo

Open [the offline KG explorer](ncRNA_kg_explorer.html) in a browser. It is self-contained and needs neither SSH nor a web server after download. The generated HTML embeds graph data and is intentionally Git-ignored; its template, builder and config are versionable source files.

The graph contains **9,835 ncRNA nodes, 10,746 protein nodes and 299,277 unique undirected pairs**: 82,160 RNA-RNA, 130,598 RNA-protein and 86,519 protein-protein. All retained nodes have verified sequence embeddings. The RNA-only subgraph remains the project's primary object; proteins provide optional context. The new predictor scores candidate RNA links; it does not insert predictions into this observed graph as confirmed interactions.

Search by name or stable ID, select a case study, filter relation types, adjust the displayed neighborhood, and click a neighboring node to inspect it. The visible neighborhood is capped for readability; counts refer to the full graph. The Research Results tab preserves the protein-context studies and both information regimes, including negative findings. Use the separate pairing and training-refinement reports above for the latest positive experiments.

## What to present as the project

**Project title:** Construction and controlled learning of an evidence-annotated ncRNA interaction knowledge graph.

Explain the biological motivation and graph construction first, demonstrate the RNA neighborhoods, then introduce the method question: *does accession-linked mature-miRNA pairing provide useful information beyond pooled sequence embeddings and RNA structure for unseen RNA nodes?* Show the pairing branch, equal-effort baseline search and shuffled-sequence control. Present the original positive pairing result, followed by the new training refinement: **0.775 AP versus 0.748 for equally trained controls**, and **+1.83 points over the prior ensemble**. Show the two added partitions and four-cell label/masking ablation, including the harder partition. Keep the earlier leaderboard sweep and unsuccessful protein-context methods as supporting comparisons.

The small contribution is the task-specific integration of full-sequence pairing evidence with RNA-FM/GraphSAGE and its controlled evaluation, using genuine mature-arm mappings and composition-preserving decoys. Seed matching and the model components have prior work. The positive gain concentrates in mapped-arm and literature-curated pairs; the experimental-direct subset does not outperform the shuffled control. The study uses one internal cluster-held-out split and does not establish external generalization or independently confirmed binding. All 60 development fits completed, 12 selected checkpoints replayed, and 370 repository tests passed. Your proposal remains unchanged.

The earlier [pair-specific protein-context correction](protein_residual_results.md), supported by a [comparison with prior work](protein_context_novelty_brief.md), remains an implemented negative study. It should not be presented as a successful protein-specific performance advance. Its frozen source/results are preserved alongside the new positive RNA-specific study.

## Three real RNA case studies

Counts and neighbor identifiers below come from [the exported case-study data](completed_experiments/protein_residual/case_studies.json). Literature provides biological context; it is not asserted to be the exact publication provenance of each exported edge.

### MALAT1: RNA interaction neighborhood and splicing context

Select **MALAT1**, identifier `NONHSAG008675`: **389 RNA-RNA** and **790 RNA-protein** neighbors. Its protein neighborhood includes SRSF1 (`9606.ENSP00000258962`), SRSF2 (`9606.ENSP00000376276`) and SRSF3 (`9606.ENSP00000362820`). Tripathi et al. experimentally studied MALAT1's interactions with SR proteins and its effects on alternative splicing. [Primary paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC4158944/)

In the demo, hide RNA-protein edges to inspect the 389 RNA associations, then restore them to show protein context. Select an RNA-RNA connection and read its actual evidence category. Some categories are CLIP-anchored predictions, so these are database associations rather than uniformly confirmed direct binding events. Degree alone does not measure biological importance.

### NEAT1: protein partners associated with paraspeckles

Select **NEAT1**, identifier `NONHSAG008670`: **312 RNA-RNA** and **1,517 RNA-protein** neighbors. Its observed protein neighbors include NONO (`9606.ENSP00000276079`), SFPQ (`9606.ENSP00000349748`) and PSPC1 (`9606.ENSP00000343966`). These proteins give a biologically interpretable neighborhood; experimental work established a role for NEAT1 in paraspeckle structure. [Primary paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696186/)

Click NONO to inspect its other RNA and protein associations. A path through NONO is a way to explore shared context, not proof that two RNAs directly interact. Gene/transcript mapping and prefix embeddings do not resolve every NEAT1 isoform-specific mechanism.

### HOTAIR: a smaller neighborhood with chromatin-related context

Select **HOTAIR**, identifier `NONHSAG011264`: **34 RNA-RNA** and **41 RNA-protein** neighbors. Its protein neighbors include EZH2 (`9606.ENSP00000320147`), SUZ12 (`9606.ENSP00000316578`), EED (`9606.ENSP00000338186`) and KDM1A (`9606.ENSP00000383042`). Tsai et al. investigated HOTAIR as a scaffold for histone-modification complexes. [Primary paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC2967777/)

This case is compact enough to inspect most of the neighborhood without a large visual sample. The KG stores source associations; it does not reproduce the paper's experiments or prove that all edges coexist in one tissue or cell state.

## Identifier and evidence hygiene

Names are not unique identifiers. The explorer preserves distinct accessions and original aliases, and uses same-organism unambiguous RNAcentral/miRBase registry matches to update **1,187 display names**. For example, stable accession `MI0000268` is labeled `hsa-mir-34a` by the saved registry although the legacy graph alias was `mmu-mir-34a`. Similarly, a precursor accession is displayed as a precursor name rather than silently retaining a mature-arm alias. This is a display/provenance correction; no nodes were merged, no edges were rewritten and no benchmark score was changed.

STRING preferred names are shown alongside stable protein IDs. RNA-RNA relation/evidence strings are joined from the integrated export for all 82,160 retained pairs. The source categories are preserved as annotations, not independently certified. RNA-protein and PPI edges have source-level descriptions; per-edge publication IDs are absent from the integrated export. Do not invent them. STRING physical associations can include shared complexes and are not all direct binary binding.

## Rebuild and test the explorer

On seeklab:

```bash
python scripts/build_kg_explorer.py --config configs/kg_explorer.yaml
```

The generated file is at `results/runs/protein_residual_20261102_v1/explorer/index.html`. Copy it locally as `docs/ncRNA_kg_explorer.html`. The editable template is [here](templates/ncRNA_kg_explorer.html); the [builder](../scripts/build_kg_explorer.py) and [configuration](../configs/kg_explorer.yaml) preserve source joins and naming rules.

The project passed 357 repository tests. Headless Edge checked stable-ID search, case navigation, relation filtering, both result regimes, desktop/mobile layout and absence of JavaScript errors; [browser QA receipt](completed_experiments/protein_residual/browser_qa.json). Source and result evidence are linked from [the completed method report](protein_residual_results.md). The proposal was left outside this work at your request.
