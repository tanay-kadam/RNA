# RNA course project submission

**Mature-Arm Evidence and Ranking Sensitivity for Cold-Start ncRNA Interaction Prediction**

Tanay Kadam · North Carolina State University · ECE 592 / CSC 591

## Deliverables

- `final_report.pdf`: final report in the official NeurIPS 2024 style.
- `presentation.pptx`: 15 editable slides with speaker notes, native charts
  and native tables.
- `demo.html`: offline interactive demonstration. Open it directly in a
  browser, select a query/checkpoint, move the arm-mixture slider and inspect
  current versus worst ranks. Witness buttons use saved full-precision values.
- The three CSV files: unrounded predictive and sensitivity results.
- `code/`: the current source snapshot, configurations, tests, report source,
  research notes and compact evidence. This directory is inside the ZIP.
- `MANIFEST.json`: SHA256 for every payload file. This file is inside the ZIP.

## Supported contribution

The project implements accession-linked mature-miRNA pairing for an RNA-FM
and graph predictor, controlled cold/grouped comparisons, and finite-region
sensitivity analysis of a frozen learned ReLU pairing head. The analysis
checks all activation and candidate-crossing regions along a specified arm
feature-mixture path.

Selected cold-training AP is 0.77535 versus 0.74838 without pairing. In a
separate stronger grouped architecture comparison, AP is 0.64756 versus
0.55840. The new sensitivity analysis returns 144 full-range top-five
memberships versus 113 from a pairwise bound across 32 queries and three
saved checkpoints; endpoint-only checking falsely accepts nine memberships.
All 637 repository tests passed in the restored experiment environment.

The sensitivity policy changes the original arm pooling. Its certificates
do not inherit the original predictor's AP. They concern model ranking
sensitivity on 64 candidates, not biological correctness or measured arm
expression. Global algorithmic novelty, SOTA and IJCAI-level novelty remain
unestablished. The report credits close prior work and states the limits.

## Reproduction and code ownership

Inside the ZIP, read `code/docs/FINAL_PROJECT_REPRODUCTION.md` and
`code/docs/FINAL_PROJECT_CLAIMS.md`. The guide identifies implemented code,
reused foundation models, environment requirements, commands and missing
large historical artifacts. AI assistance supported implementation,
orchestration, analysis and writing; review and explanation remain the
student's responsibility.

The compact evidence build needs no raw RNA data or GPU. A full historical
refit additionally needs the separately stored source snapshots, embeddings,
splits, optional dependencies and checkpoints. Those assets are deliberately
excluded from this ZIP. The eight focused sensitivity tests and evidence
rebuild are the lightweight reproduction path.

## Presentation flow

Allow about 10-15 minutes for the slides. Explain the interaction-ranking
task, show the predictive controls, describe the stronger grouping, then
demonstrate why a learned ReLU head can change rankings inside an arm-mixture
interval. End by distinguishing model stability from biological validation.
Speaker notes provide details and citations. The report contains the full
method equations, numerical results and limitations.

The existing repository is https://github.com/tanay-kadam/RNA. The ZIP contains
the submitted working source snapshot. Preparing this package did not push
changes to GitHub or submit anything to the course website.
