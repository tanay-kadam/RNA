# Frozen RNA encoder comparison

All 54 full fits, 54 smoke tests, and 54 CPU/GPU checkpoint replays completed.
Independent tie-aware AP recalculation, AUROC, seed aggregation and frozen artifact checks passed.

Same 9,835 RNAs, saved candidate pairs and graph partitions, pairing features, expanded labels, masked-neighborhood training, hidden width 64 and validation-only checkpoint selection.

## Held-out average precision

Values are mean ± sample SD across initialization seeds 11, 23 and 37.

### Partition 20261117

- prefix: RNA-FM **0.77733 ± 0.01010**; RNAErnie **0.74934 ± 0.02856**; RiNALMo **0.76539 ± 0.00396**.
- windows: RNA-FM **0.75158 ± 0.00605**; RNAErnie **0.74029 ± 0.01259**; RiNALMo **0.74835 ± 0.01389**.

### Partition 20261119

- prefix: RNA-FM **0.80643 ± 0.00584**; RNAErnie **0.78542 ± 0.00765**; RiNALMo **0.81007 ± 0.00556**.
- windows: RNA-FM **0.81745 ± 0.00494**; RNAErnie **0.79017 ± 0.02264**; RiNALMo **0.79994 ± 0.00150**.

### Partition 20261120

- prefix: RNA-FM **0.64026 ± 0.00977**; RNAErnie **0.63753 ± 0.00780**; RiNALMo **0.64089 ± 0.00979**.
- windows: RNA-FM **0.63926 ± 0.00183**; RNAErnie **0.63140 ± 0.00574**; RiNALMo **0.63807 ± 0.00709**.

## Paired comparisons against RNA-FM

Changes and descriptive 95% query-cluster bootstrap intervals are in AP percentage points. Each comparison uses the same treatment, partition and initialization seed.

- 20261117 / prefix / RNAErnie: -2.80 points [-3.78, -1.65]; 0/3 seeds positive. UNSUPPORTED.
- 20261117 / prefix / RiNALMo: -1.19 points [-2.11, -0.16]; 1/3 seeds positive. UNSUPPORTED.
- 20261117 / windows / RNAErnie: -1.13 points [-2.11, -0.20]; 1/3 seeds positive. UNSUPPORTED.
- 20261117 / windows / RiNALMo: -0.32 points [-1.25, +0.60]; 2/3 seeds positive. UNSUPPORTED.
- 20261119 / prefix / RNAErnie: -2.10 points [-3.03, -1.12]; 0/3 seeds positive. UNSUPPORTED.
- 20261119 / prefix / RiNALMo: +0.36 points [-0.72, +1.44]; 3/3 seeds positive. SUPPORTED WITH CAVEAT: inconclusive positive estimate.
- 20261119 / windows / RNAErnie: -2.73 points [-3.83, -1.75]; 0/3 seeds positive. UNSUPPORTED.
- 20261119 / windows / RiNALMo: -1.75 points [-2.69, -0.92]; 0/3 seeds positive. UNSUPPORTED.
- 20261120 / prefix / RNAErnie: -0.27 points [-1.19, +1.76]; 0/3 seeds positive. UNSUPPORTED.
- 20261120 / prefix / RiNALMo: +0.06 points [-0.93, +2.71]; 2/3 seeds positive. SUPPORTED WITH CAVEAT: inconclusive positive estimate.
- 20261120 / windows / RNAErnie: -0.79 points [-1.51, +0.47]; 0/3 seeds positive. UNSUPPORTED.
- 20261120 / windows / RiNALMo: -0.12 points [-2.39, +1.21]; 1/3 seeds positive. UNSUPPORTED.

## Full-sequence windows versus prefix

- 20261117 / RNA-FM: -2.58 points [-3.63, -1.35]; 0/3 seeds positive.
- 20261117 / RNAErnie: -0.90 points [-1.79, -0.15]; 1/3 seeds positive.
- 20261117 / RiNALMo: -1.70 points [-2.61, -0.74]; 0/3 seeds positive.
- 20261119 / RNA-FM: +1.10 points [+0.17, +2.13]; 3/3 seeds positive.
- 20261119 / RNAErnie: +0.47 points [-0.38, +1.37]; 2/3 seeds positive.
- 20261119 / RiNALMo: -1.01 points [-1.83, -0.16]; 0/3 seeds positive.
- 20261120 / RNA-FM: -0.10 points [-0.82, +1.68]; 1/3 seeds positive.
- 20261120 / RNAErnie: -0.61 points [-1.40, +0.30]; 1/3 seeds positive.
- 20261120 / RiNALMo: -0.28 points [-2.15, +0.49]; 1/3 seeds positive.

## Baseline reproduction and limitations

Largest absolute RNA-FM prefix AP change from the historical matched checkpoint result: 0.01458655.

- exploratory internal comparison on previously inspected corpus.
- sampled unlabeled candidates are not established biological negatives.
- prefix sequence clusters do not establish full-sequence homology separation.
- different pretrained model sizes, corpora and projection parameter counts.
- Input projection parameter counts differ because pretrained embedding dimensions differ; see per_seed.csv.
- No hyperparameters or encoders were filtered using test results. All frozen conditions are reported.
- Prefix is the primary encoder comparison; windows are a secondary pooling analysis. Positive windows results require the full-sequence homology caveat.

## Evidence

- `verified_results.json`: all metrics, paired effects and bootstrap intervals.
- `audit.json`: independent metric calculations and per-checkpoint receipts.
- `per_seed.csv`: all seed metrics and downstream parameter counts.
- `selection.json` and `plan.json`: frozen checkpoint selection, configuration and source/input hashes.
- `encoder_comparison.png` / `.pdf`: all partitions and treatments, with seed variation.
