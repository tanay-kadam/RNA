# RNA knowledge graph presentation

Use `presentation_knowledge_graph.pptx` for the revised presentation.
Slides 1–14 are the main talk; slides 15–18 are supporting material.
The earlier arm-centered presentation and submission ZIP remain unchanged.

## Main message

We built an evidence-attributed RNA knowledge graph and used an RNA-only
learning projection with RNA-FM, graph aggregation and mature-miRNA pairing
evidence. Pairing improved the internal prediction benchmarks. The proposed
arm-uncertainty training extension did not outperform grid training.

## Speaking outline (roughly 10–12 minutes)

1. **Title:** explain the project as KG construction plus interaction prediction.
2. **Task:** known interactions form a graph; the model ranks missing candidates.
3. **Schema:** RNA entities, recorded associations, family annotations and evidence.
4. **Construction:** collect, normalize, deduplicate, retain provenance and export.
5. **Learning projection:** distinguish the model's RNA subgraph from the broader
   pipeline. Explain cold-node evaluation and uncertain unreported negatives.
6. **Architecture:** sequences feed RNA-FM; RNA-FM features and KG adjacency
   feed GraphSAGE; a decoder scores candidate pairs.
7. **Pairing:** official mature-arm mapping, complementary seed scanning and a
   learned gated contribution to the score.
8. **Controls:** no pairing, genuine pairing, shuffled pairing and grouped splits.
9. **Primary results:** AP 0.74838 without pairing and 0.77535 with pairing.
10. **Grouped results:** explain all four ablations. Graph context helped modestly;
    pairing accounted for the larger improvement. Do not compare AP directly
    across the primary and grouped studies, which use different architectures/cohorts.
11. **Extension:** one shared arm-mixture stress assumption across a query's
    targets. Thirty fits; no demonstrated advantage over grid training.
12. **Demo:** open `demo.html`, choose one saved query/model, move the mixture
    slider and inspect a worst-rank witness. Allow about 45 seconds.
13. **Ownership:** distinguish implemented data/integration/evaluation work from
    established models and methods.
14. **Takeaways:** a working RNA KG prediction pipeline, positive internal
    pairing results and a clearly reported unsuccessful extension.

For a shorter talk, move slide 11 after the conclusion and summarize slide 13
in one sentence. Keep all detailed audit/training/sensitivity tables as backup.

## Questions to prepare

**What is the knowledge graph?**
An attributed graph of RNA entities and recorded RNA-RNA associations, with
identifiers, biotypes, available family annotations and normalized source evidence.

**Are diseases or proteins part of these reported predictions?**
No. The reported RNA task uses an RNA-only projection. Other optional pipeline
layers must not be represented as inputs to these results.

**Does the model consume every KG relation and evidence attribute?**
No. The selected GraphSAGE model consumes filtered RNA adjacency and node
features; retained provenance also supports auditing. We do not claim a
relation-specific KG embedding model for this experiment.

**Did you invent GraphSAGE or RNA-FM?**
No. They are established models. The project implemented the KG/evidence
pipeline, RNA-specific integration, matched comparisons, grouping audit,
arm-uncertainty analysis/training extension and demo.

**What improved?**
Pairing improved the internal AP comparisons. Grouped ablations also show
modest graph-context gains, with the largest observed gain coming from pairing.
AP measures candidate ranking here; it is not biological interaction accuracy.

**What did not work?**
The arm-uncertainty training extension did not beat the finite-grid control.
Mathematical implementation and software tests do not establish better biology.

**Is this globally novel or state of the art?**
Those claims are not established. Present the implemented problem-specific
system and controlled results, and credit the existing architectures/methods.

## Demo boundaries

The browser demo replays saved score curves. It is not a live NPInter query,
new RNA-FM inference or a biological validation. The sensitivity feature-mixture
policy differs from the original predictor's arm pooling.

Sources and additional explanation are embedded in each slide's speaker notes.
