# RNA course project submission

**Updated presentation, November 18:** use `presentation_knowledge_graph.pptx`
and `KG_PRESENTATION_GUIDE.md` for the KG-centered talk (14 main slides plus
four appendix slides). It explains the actual RNA-only learning projection,
established model components, positive pairing comparisons and unsuccessful
arm-training extension. The `presentation.pptx` and submission ZIP listed
below preserve the earlier arm-centered version.

**Learning under Mature-Arm Uncertainty for ncRNA Interaction Prediction**

Tanay Kadam - North Carolina State University - ECE 592 / CSC 591

## Deliverables

- `final_report.pdf`: report in the official NeurIPS 2024 style.
- `presentation.pptx`: 18 editable slides with notes, native charts and tables.
- `demo.html`: offline comparison of six newly trained models, plus the earlier
  frozen-model rank analysis. Open it directly in a browser.
- Four CSV files: unrounded prediction, grouping, sensitivity and training results.
- `code/` in the ZIP: methods, YAML configurations, tests, report source,
  reproduction guide and compact experiment evidence.
- `MANIFEST.json` in the ZIP: SHA256 for every payload file.

## Contribution and actual outcome

The new method trains an RNA-FM/GraphSAGE interaction predictor with one
arm-feature mixture shared across all targets of a precursor. It adds the
worst joint ranking loss to ordinary prediction loss, using activation
boundaries to search the learned head. This is a problem-specific training
formulation and implementation built on established robust training/ranking.

**The new extension does not pass its declared performance gate.** Thirty
fits compare ordinary, random, independent, 17-point-grid, boundary-search and
no-pairing training. Boundary search has test stress loss 0.72901 versus grid
0.72684. Its original-policy AP is 0.65397 versus ordinary training 0.65962,
a 0.565-percentage-point decline beyond the allowed 0.5 points. The method
works computationally, but these results do not establish an advantage over
grid training, global research novelty or guaranteed course acceptance.

The earlier positive pairing study remains separate: selected cold-training
AP 0.77535 versus 0.74838 without pairing; a different grouped architecture
comparison obtains 0.64756 versus 0.55840. Do not transfer those numbers to
the new training recipe or its feature-mixture policy.

The latest full repository suite passed **646 tests**. The new experiment
replayed 18 selected validations and 1,800 actual-head mixture witnesses.
The preceding sensitivity study retains its 122,880 neural probe checks and
12,288 worst-rank witnesses. These are internal checks, not external biological
validation. Arm-feature mixtures are assumed stress inputs, not measured
expression; unreported candidates are uncertain negatives.

## Reproduction and presentation

Inside the ZIP, read `code/docs/FINAL_PROJECT_REPRODUCTION.md`,
`code/docs/FINAL_PROJECT_CLAIMS.md`, and `code/docs/arm_training_results.md`.
The compact build and 17 focused tests require no raw data or GPU. Full refits
need separately stored historical embeddings, graph/split inputs and sequences;
these large assets and checkpoints are excluded from the archive.

For the presentation, explain the RNA interaction task and positive pairing
controls, then introduce the query-shared training loss. Show the grid and
no-pairing comparisons and acknowledge the failed gate. Use the demo to
illustrate one shared mixture across all targets. The earlier frozen-head
analysis is a separate diagnostic contribution. Speaker notes carry sources.

AI assistance supported implementation, analysis, writing and orchestration.
The student remains responsible for reviewing and explaining the submission.
The existing repository is https://github.com/tanay-kadam/RNA; this package
contains the working source snapshot. No GitHub push or course-site submission
is implied. The pre-extension submission remains preserved separately.
