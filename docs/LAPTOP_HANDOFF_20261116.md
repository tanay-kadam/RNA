# Recovering this project after returning the laptop

**Presentation update, November 18:** the revised KG-centered deck is
`output/final_project/presentation_knowledge_graph.pptx`; its speaking guide is
`output/final_project/KG_PRESENTATION_GUIDE.md`. It supersedes the earlier
nine-slide planning recommendation below. The old deck and ZIP are preserved.

The professor has approved presenting the existing RNA results. Lead the
presentation with sequence/graph/pairing prediction and its controls. The
arm-uncertainty training extension failed its declared performance gate;
the protein-correction pilot also failed. Neither is a confirmed novelty claim.

## Recover the working files

```bash
git clone https://github.com/tanay-kadam/RNA.git
cd RNA
```

- `output/final_project/presentation.pptx`: existing 18-slide editable deck.
- `output/final_project/final_report.pdf`: completed RNA report.
- `output/final_project/demo.html`: offline demo; open directly in a browser.
- `output/final_project/RNA_Course_Project_Submission.zip`: complete packaged submission.
- `output/final_project_backup_before_arm_training/`: earlier submission backup.
- `docs/FINAL_PROJECT_REPRODUCTION.md`: dependencies, commands and experiment details.
- `docs/completed_experiments/`: compact experiment results and verification receipts,
  including the derived prediction/curve arrays needed for local review.
- `backup/laptop_auxiliary_20261116.zip`: auxiliary diagnostic scripts and selected
  actual-run logs/receipts that were previously ignored; see its manifest.

The deck has not yet been shortened to the recommended nine-slide predictive
results presentation. The latest discussion proposed this outline:
problem, mature-miRNA biology, data/evaluation, model, controls, main cold-node
result, grouped comparison, arm-training outcome, demo/takeaways.

Primary cold-node AP: 0.77535 with pairing versus 0.74838 without pairing.
Separate grouped architecture comparison: 0.64756 versus 0.55840.
These are different experiments, not accuracy measurements or external biological
validation. Original method provenance, limitations and negative results remain
in the report and evidence documents.

## Data, checkpoints and access

Raw data, downloaded model weights, generated graphs, third-party dependencies
and virtual environments are intentionally excluded from Git. This follows
`AGENTS.md`; the local data directories contain only empty markers. The existing
Seeklab project workspace is `/home/tkadam/rna_remote`, accessed with:

```bash
ssh tkadam@seeklab-01.ece.ncsu.edu
```

Use the NC State network/VPN where required. Credentials are not in the repository.
The old laptop's repository-specific private SSH key is intentionally not backed
up to GitHub. On a replacement machine, authenticate with your account and register
a new SSH key using the server's usual account-access procedure. Do not expect the
old laptop's key to appear after cloning.

The final ZIP contains a portable source snapshot, not every large training input.
See the reproduction guide for which tasks work offline and which require Seeklab.
GitHub preserves the project files; it is not an independent backup of the entire
Seeklab disk.

## Verification available

The completed dependency environment on Seeklab passed 672 tests with zero failures
or skips, recorded in
`docs/completed_experiments/protein_adaptive_20261114/pytest.xml`.
Local environments without DGL and the optional author repositories cannot run
every graph test. The Python code was not changed solely to bypass those tests.

This handoff does not submit anything to the course site or certify the report's
GitHub source snapshot as a publication-ready research contribution.
