# Final course project: reproduction and code contribution

The completed project is **Learning under Mature-Arm Uncertainty for ncRNA
Interaction Prediction**. Start with the final report, editable
presentation and offline demo in `output/final_project/`. Historical research
notes remain available but do not supersede these final claims.

## Supported results

- The new query-shared arm training extension completed **30 fits** with
  ordinary, random, independent, 17-point-grid, activation-boundary and
  no-pairing controls. It uses a trainable two-layer GraphSAGE encoder with
  full RNA-FM features, distinct from the earlier small grouped comparison.
- It **does not pass** its frozen success gate. Boundary test loss is 0.72901
  versus grid 0.72684 and ordinary 0.80635. Original-policy AP is 0.65397 versus
  ordinary 0.65962. The new contribution is a tested problem-specific training
  method and controlled negative result; no research-priority claim follows.
- The latest full checkout passes **646 tests** with zero failures/errors/skips;
  18 newly selected validation checkpoints, 1,800 actual-head mixture witnesses,
  and 216 dense-grid comparisons pass. Local evidence checks replay 144 metrics
  and five bootstrap intervals over 40 held-out query relation components.

- The selected cold-training predictor achieves AP 0.77535 versus 0.74838 for
  the equally selected RNA baseline on partition 20261117. Two overlapping
  internal partitions have positive mean pairing gains and substantial split
  variability.
- A separate small architecture comparison on the stronger grouped cohort
  achieves AP 0.64756 for sequence + graph + pairing versus 0.55840 for
  sequence + graph. This is a different architecture and cohort from the
  historical GraphSAGE study.
- The frozen learned-head sensitivity analysis checks 32 of 80 eligible cold
  queries, 64 common warm targets, three saved checkpoints and two declared
  intervals. Full-range finite-region checking returns 144 robust top-five
  memberships, versus 113 for a pairwise bound and 65 for independent score
  intervals. Endpoint-only checks falsely accept nine memberships. A 401-point
  grid has zero false acceptances observed in this study.
- The experiment checkout passed **637 tests**, zero failures/errors/skips.
  Saved checkpoint validation predictions replayed; 122,880 direct neural
  scores and 12,288 worst-rank witnesses matched. Local coefficient replay
  reproduces all 12,288 witness ranks.

The sensitivity calculation interpolates per-arm input features before the
ReLU head. The original predictor instead pools arm features by maximum.
Original AP therefore does not establish the interpolation policy's accuracy.
Certificates concern rankings within the declared finite candidate list and
counterfactual input path. They are not biological validation or calibrated
confidence. Float64 checking is not a formal interval-arithmetic proof.

## 1. Review without training

Unzip the submission and open `demo.html`. It needs no server, API key, network,
GPU or database. All curve calculations use saved coefficients. Its examples
are explicitly selected for illustration after the aggregate analysis.

The package's `code/` directory is the source snapshot. From that directory,
create a Python 3.10 or 3.12 environment. The following minimal dependencies suffice
for rebuilding tables, scientific figures and the demo; PyTorch is required
because the shared repository utility imports its seed helper.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install numpy==2.2.6 scipy==1.15.3 scikit-learn==1.7.2 \
  PyYAML==6.0.2 matplotlib==3.10.7 pytest==8.4.2
python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
python scripts/build_final_project.py --config configs/final_submission.yaml
python scripts/verify_arm_training.py --config configs/final_submission.yaml
python -m pytest tests/test_arm_sensitivity.py tests/test_arm_training.py -q
```

Windows activation: `.venv\Scripts\Activate.ps1`. The 17 focused tests
and compact evidence build were executed on this laptop. The compact build
verifies source hashes (allowing only documented Windows CRLF-to-LF
equivalence), archive curve hash, final test receipt and all saved witness
ranks. It does not recompute historical embeddings or refit models.

The generated report figures and `paper/generated_results.tex` feed the
NeurIPS 2024 report. Build the PDF from the source root with:

```bash
cd paper
pdflatex -interaction=nonstopmode -halt-on-error course_project.tex
pdflatex -interaction=nonstopmode -halt-on-error course_project.tex
```

The editable deck is already included. Regenerating it requires the bundled
Artifact Tool runtime used by this workspace; it is not a Python dependency.
With that runtime and the presentation skill available, use a new destination:

```bash
node scripts/build_final_deck.mjs output/final_project/presentation_rebuilt.pptx
node scripts/check_final_demo.mjs
```

The builder reads `project_results.json`, creates native charts/tables and
speaker notes, validates their structure and exports slide previews. It
refuses to overwrite an existing final deck. Environment variables
`RUNTIME_NODE_MODULES`, `RUNTIME_PYTHON` and `PRESENTATION_SKILL_DIR` can specify
the supplied authoring runtime on another workstation. The browser check
uses the supplied Playwright package and an installed Microsoft Edge.

The style file is the official 2024 distribution, with download URL and
fingerprints in `paper/style_source.json`. The report overrides only the
conference notice to identify the class project. `paper/archive/` preserves
the superseded disease-era draft. The submitted report has no invented
author email, missing result placeholders or disease-prediction claims.

## 2. Recompute the learned-head analysis

### New training extension

Restore the five inputs listed in `configs/rna_arm_training.yaml`. They include
the combined grouped protocol and relation components, original RNA-FM feature
bundle, sequence bank and coverage receipt. Use a new YAML run name to preserve
the completed experiment. This run used CPU PyTorch, four threads per process,
up to four concurrent fits and three initialization seeds.

```bash
python scripts/run_arm_training.py prepare
for seed in 11 23 37; do
  python scripts/run_arm_training.py fit --mode ordinary --seed "$seed"
done
for mode in random independent grid exact; do
  for weight in 0.03 0.1; do
    for seed in 11 23 37; do
      python scripts/run_arm_training.py fit --mode "$mode" --weight "$weight" --seed "$seed"
    done
  done
done
for seed in 11 23 37; do
  python scripts/run_arm_training.py fit --mode no_pairing --seed "$seed"
done
python scripts/run_arm_training.py select
python scripts/run_arm_training.py finish
python scripts/export_arm_training_demo.py
```

These loops use Bash syntax; invoke the individual commands in PowerShell.
The runner preserves existing completed fits and selection receipts. The
preparation audit writes the fixed cohorts and checks graph/partition isolation.
Validation/test query identities never enter the message graph. The original
attempt's JSON serialization failure occurred after all fits and before test
scoring. `execution_correction.json` and `source_snapshot/run_arm_training.py`
preserve its source; AST verification confirms all fitted/evaluation functions
are unchanged by the two explicit boolean casts in selection.

### Earlier frozen-head sensitivity

This requires historical inputs and checkpoints, which are intentionally not
bundled. Their available original location is `/home/tkadam/rna_remote` on the
authorized Seeklab account. Access credentials are not included in code or
the submission. Restore these paths into the source checkout:

| Required path | Purpose |
|---|---|
| `data/embeddings/meeting_20261022/feature_coverage.json` | Genuine RNA-FM receipt; `rna_fm_used` must be true |
| `results/runs/rna_pairing_20261102_v1/sequence_bank.json` | Resolved sequences and accession-linked arms |
| `results/runs/rna_cold_training_20261102_v1/selection.json` | Locked validation choices and checkpoint hashes |
| `results/runs/rna_cold_training_20261102_v1/partitions/20261117/{protocol,inputs,development_features}.npz` | Frozen split, training-normalized features and graph inputs |
| `results/runs/rna_cold_training_20261102_v1/trials/p20261117_raw_seed_expanded_masked_h64_s{11,23,37}/checkpoint.pt` | Three selected learned models |
| Same trial folders: `validation_predictions.npz` | Canonical checkpoint replay references |

The runner's source imports also use existing experiment helpers and their
dependencies. The verified Seeklab environment used Python 3.10.12,
NumPy 2.2.6, SciPy 1.15.3, scikit-learn 1.7.2 and PyTorch 2.5.1+cu121.
Its optional dependency paths were:

```bash
export PYTHONPATH=.oneweek_deps:.leaderboard_envs/graphgpt_deps:.meeting_deps:.integrated_deps:.pivot_deps
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
python scripts/run_final_project.py --config configs/rna_final_project.yaml
```

This analysis itself runs on CPU, uses saved weights and performs no model
fitting. The default configuration refuses to overwrite an existing summary.
For a rerun, copy the YAML and change `run_name`; preserve the original run.
Point `configs/final_submission.yaml` at the chosen downloaded evidence folder
when rebuilding materials. Every analysis run writes `summary.json`,
`links_report.txt`, logs, the resolved YAML and `curves.npz` under its run
directory.

## 3. Refit the historical predictor and grouping comparison

Refitting is a larger recovery workflow, not part of the lightweight demo.
Restore the full historical input suites and provenance plans identified in
`configs/rna_pairing.yaml`, `configs/rna_cold_training.yaml` and
`configs/rna_one_week_tests_20261110_leakage.yaml`. In addition to the paths
above, these include the sequence-covered graph bundle under
`results/runs/protein_residual_20261102_v1/`, original node/edge metadata,
miRBase FASTA/GFF and the pairing suite's frozen protocol/feature files.
The plans contain required source/input hashes and refuse mismatches.

The full historical test suite also requires the optional author repositories
and isolated dependencies listed in `configs/leaderboard_variants.yaml` and
the corresponding README setup. Those third-party repositories are not
redistributed in this compact package. Some unrelated leaderboard tests may
skip or fail to collect in a minimal environment; the 637-pass receipt belongs
to the restored Seeklab checkout. The eight focused sensitivity tests and
compact evidence rebuild have no such author-repository requirement.

The original entry points are:

```bash
python scripts/develop_rna_pairing.py --config configs/rna_pairing.yaml --action prepare
python scripts/queue_rna_pairing.py --config configs/rna_pairing.yaml
python scripts/run_rna_cold_training.py --config configs/rna_cold_training.yaml --action prepare
python scripts/run_rna_cold_training.py --config configs/rna_cold_training.yaml --action queue
python scripts/run_one_week_tests.py --config configs/rna_one_week_tests_20261110_leakage.yaml --task leakage
```

Use separate YAML run names and update dependent paths consistently for fresh
runs. Do not run `prepare` over an archived completed suite. These commands
assume restored prerequisites; they are not a one-command reconstruction of
every historical source receipt. Original GPU runs used NVIDIA L40S hardware.
Their existing evidence has 108 cold-training fits and 48 grouping-audit fits.

To construct a new database snapshot from public sources instead:

```bash
python scripts/download_data.py
python scripts/build_graph.py
python scripts/report_links.py
```

The downloader recognizes NPInter ZIP data despite its `.gz` suffix. Rfam
categorizes nodes and is not an edge source. Download real sequences and run
the README's feature-extraction pipeline before any new predictor training.
Check `feature_coverage.json`; a false `rna_fm_used` value invalidates an
RNA-FM-based result. A newly downloaded graph is a new experiment and will not
automatically reproduce the fixed 2026 historical cohort.

## Code ownership and implemented methods

“Repository-authored” identifies code implemented in this project rather than
an unmodified author repository. It does not claim sole manual authorship.
AI assistance supported code, orchestration, analysis and writing. The student
must review and be able to explain the submitted implementation.

| File and principal function/class | Role | Reused foundation |
|---|---|---|
| `src/datasets/`, `src/preprocessing/` and `src/graph/` | Database parsing, graph construction and split routines | Public database records; NetworkX/numerical libraries |
| `src/models/rna_pairing.py`: `mature_references`, `SeedEvidence`, `PairingPredictor` | Accession mapping, full-target seed channels, availability-gated learned evidence | Established seed classes and GraphSAGE-style aggregation |
| `src/models/protein_context.py`: `MeanSAGE`, `mean_adjacency` | RNA-only encoder reused by final predictor | GraphSAGE principle, PyTorch primitives |
| `src/graph/cold_training.py` | Supervision expansion and simulated cold-head graph masking | Established inductive/dropout ideas |
| `scripts/run_rna_cold_training.py` | Equal-effort factorial fits, validation lock and checkpoint replay | PyTorch optimizers and sklearn metrics |
| `scripts/run_one_week_tests.py`: `leakage_relations`, `leakage_task` | Relation grouping and four-architecture controlled refit | Alignment/PCA/metrics libraries |
| `src/models/arm_sensitivity.py`: `ArmCurve`, `certify_curve` | Frozen learned-head curves, activation regions, crossing enumeration and worst-rank witnesses | Established uncertain-ranking and ReLU verification principles |
| `scripts/run_final_project.py` | Outcome-free query selection, checkpoint replay and neural verification | Saved historical checkpoints |
| `tests/test_arm_sensitivity.py` | Eight focused mathematical/behavioral cases | NumPy, pytest |
| `src/models/arm_training.py` | Query-shared hinge objective, exact activation-boundary search and moving-root gradients | Established robust training/ranking and piecewise-linear analysis |
| `scripts/run_arm_training.py` | Frozen cohort, matched fits, validation lock, test evaluation | Existing RNA-FM inputs, GraphSAGE, PyTorch/sklearn |
| `tests/test_arm_training.py` | Nine cases for search, gradients, invariance, graph correspondence, cohort and selection | NumPy, PyTorch, pytest |
| `scripts/verify_arm_training.py`, `scripts/export_arm_training_demo.py` | Independent compact metric audit and deterministic example export | Saved checkpoint outputs and numerical libraries |
| `scripts/build_final_project.py`, `src/web/final_project_demo.html` | Source-linked results, plots, coefficients and interactive offline ranking | Matplotlib and browser JavaScript |
| `paper/course_project.tex`, `scripts/build_final_deck.mjs` | Final report and editable presentation | Official NeurIPS style; Artifact Tool presentation API |

RNA-FM is a reused biological sequence language model, not a general chat LLM.
The predictor has no agent planner, LLM API call or tool-using agent loop.
The supplied assignment permits the GNN application track.

## Evidence map

| Evidence directory | Result |
|---|---|
| `docs/completed_experiments/rna_pairing/` | Initial selected pairing comparison and fixed source breakdowns |
| `docs/completed_experiments/rna_cold_training/` | 108-fit study, selection, per-seed metrics and factorial controls |
| `docs/completed_experiments/one_week_tests_20261110/` | Grouping audit, controlled refits and historical pilot negatives |
| `docs/completed_experiments/final_project_20261114/` | New plan/config/source hashes, sensitivity metrics, curve coefficients and 637-test receipt |
| `docs/completed_experiments/arm_training_20261114/` | 30-fit study, validation lock, score receipts, negative outcome, source correction and latest 646-test receipt |

The submission package excludes raw sequences, raw/processed databases,
graphs, embeddings, environment directories, credentials and checkpoints.
It includes small derived curve coefficients for the offline analysis.
The ZIP manifest records every packaged file's SHA256. The existing GitHub
URL is included in the report; local preparation does not imply a Git push
or an LMS upload occurred.
