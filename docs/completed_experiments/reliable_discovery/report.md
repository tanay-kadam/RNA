# Reliable discovery pilots: completed

150 full fits and checkpoint replays; 15 identity/verification simulation runs.

Real RNA features and publication-separated evidence. Synthetic identity, capture, and verification truth; benchmark unlabeled pairs are not verified noninteractions.

## identity_specificity: UNSUPPORTED

{
  "classification": "UNSUPPORTED",
  "pilot_gate_passed": false,
  "contrast": {
    "mean": -0.00014245014245014241,
    "sd": 0.0005517070293742758,
    "lower": -0.00042735042735042724,
    "upper": 0.0,
    "positive_runs": 0,
    "runs": 15,
    "positive_fraction": 0.0,
    "interval_scope": "descriptive resampling of overlapping partition/initialization runs",
    "max_test_risk": 0.5
  },
  "scope": "synthetic identities with calibrated generated priors; natural identity truth absent"
}

## provenance_pu_gain: UNSUPPORTED

{
  "classification": "UNSUPPORTED",
  "pilot_gate_passed": false,
  "contrasts": {
    "deduplicated_bce": {
      "mean": 0.0020330476999457967,
      "sd": 0.047634472145891234,
      "lower": -0.01618874628146397,
      "upper": 0.028585876958859998,
      "positive_runs": 4,
      "runs": 15,
      "positive_fraction": 0.26666666666666666,
      "interval_scope": "descriptive resampling of overlapping partition/initialization runs",
      "partition_source_bootstraps": {
        "20261130": {
          "lower": -0.028040558671816887,
          "upper": 0.004234035488652398,
          "groups": 228,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261201": {
          "lower": -0.027792182825065036,
          "upper": 0.031149429589315117,
          "groups": 195,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261202": {
          "lower": -0.015560395321801526,
          "upper": 0.03493999315275481,
          "groups": 204,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        }
      }
    },
    "nnpu": {
      "mean": -0.006095403352330897,
      "sd": 0.007498067610832574,
      "lower": -0.009801526218338371,
      "upper": -0.0028445150188471727,
      "positive_runs": 3,
      "runs": 15,
      "positive_fraction": 0.2,
      "interval_scope": "descriptive resampling of overlapping partition/initialization runs",
      "partition_source_bootstraps": {
        "20261130": {
          "lower": -0.014687161617433272,
          "upper": 0.011302423841305644,
          "groups": 228,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261201": {
          "lower": -0.030359505853756186,
          "upper": 0.02746995872513764,
          "groups": 195,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        },
        "20261202": {
          "lower": -0.012807598255198133,
          "upper": 0.017597174520651848,
          "groups": 204,
          "replicates": 1000,
          "scope": "paired source-component bootstrap of seed-averaged scores within one partition"
        }
      }
    }
  },
  "scope": "simulated conditionally independent capture channels; supplied class prior"
}

## joint_verification_efficiency: SUPPORTED WITH CAVEAT

{
  "classification": "SUPPORTED WITH CAVEAT",
  "pilot_gate_passed": true,
  "contrast": {
    "mean": 0.010324846233724741,
    "sd": 0.004286335721232314,
    "lower": 0.008326867483647082,
    "upper": 0.012393058377562402,
    "positive_runs": 15,
    "runs": 15,
    "positive_fraction": 1.0,
    "interval_scope": "descriptive resampling of overlapping partition/initialization runs"
  },
  "strongest_fixed_baseline_by_mean": "score_first",
  "per_identity_cost_gain": {
    "0.5": 0.006391355184563907,
    "2.0": 0.01217610485395531,
    "5.0": 0.012407078662654981
  },
  "scope": "retrospective benchmark oracle with assumed action costs"
}

## natural_biological_discovery: UNVERIFIED

{
  "classification": "UNVERIFIED",
  "reason": "no new experiment or naturally adjudicated identity cohort"
}

## ijcai_ready: UNSUPPORTED

{
  "classification": "UNSUPPORTED",
  "reason": "pilots do not establish methodological novelty, external generalization or superiority to published competitors"
}

## Limitations

Shared RNA entities/families across source partitions; partitions overlap. No claim of independent fifteen-dataset replication.
Thresholds and Platt calibrator use validation only; empirical risk targets have no finite-sample biological guarantee.
Generated identity priors are calibrated by construction; natural mapping truth was not available.
Observation and class-prior assumptions are simulated and cannot identify biological truth from the source ledger alone.
Source-adjudicated natural identities, independent assay truth, published baselines and broader datasets remain required for a paper claim.
