# Completed method extension: null-regularized protein-context correction

All **48 full runs**, **48 checkpoint replays**, and **357 repository tests** passed. No proposal was created or edited. This is a follow-up to the completed 60-run distillation study; the original negative result remains intact.

## Implemented contribution

The model freezes an RNA-only GraphSAGE predictor, extracts symmetric RNA-protein-RNA and RNA-protein-protein-RNA path evidence, and learns a pair-specific additive correction. Eight degree-preserving null graphs provide reference feature moments. A training penalty drives the correction toward zero on shuffled protein contexts. When either RNA lacks protein context, the correction is exactly zero by construction.

This is a concrete problem-specific extension of established techniques. Its distinction from ordinary fusion is the **fixed RNA baseline plus an explicit null-context correction penalty**, rather than simply adding protein edges or inspecting a shuffled graph after training. Its distinction from the earlier student is direct use of declared available query-side protein context. Gating, graph distillation, null-model normalization and counterfactual graph learning have prior work. [The novelty brief](protein_context_novelty_brief.md) documents the overlaps; no global priority or instructor-acceptance claim is made.

```mermaid
flowchart LR
    R[RNA features and training RNA graph] --> B[Frozen RNA-only predictor]
    P[Observed protein context] --> F[Symmetric path features]
    N[Degree-preserving shuffled contexts] --> M[Null feature moments]
    M --> F
    F --> C[Learned pair-specific correction]
    N --> Z[Penalty toward zero correction]
    Z --> C
    B --> S[Final interaction score]
    C --> A[Availability mask]
    A --> S
```

## Protocol

The same sequence-covered reference KG contains 20,581 nodes and 299,277 pairs. CD-HIT-EST v4.8.1 groups 9,835 RNA encoder-input prefixes into **9,276 representative clusters** at 90% identity and 80% shorter/longer coverage. These operational clusters are not guaranteed pairwise homology-disjoint families. Three new seeds are 101, 211 and 307.

Training supervision is separated from message passing. All evaluation RNA IDs are excluded from training labels, negatives and auxiliary edges. The primary `known_partners` setting adds only the validation group's protein partners at validation inference and only the test group's partners at test inference. The separate `isolated` setting never adds held-out auxiliary edges. RRI test edges remain hidden in both settings. Every method receives the same permitted information in its regime.

Eight model/control conditions were run in both regimes with three seeds. The residual's baseline checkpoint is shared across its ablations within each regime/seed. Standard models are independently trained and validation-selected in each regime; numerical training variation and different checkpoint selections mean their cross-regime score differences should not be interpreted as an isolated protein-context effect.

## Measured result

Known-partner test AP, mean +/- sample SD across three seeds:

- Frozen RNA-only GraphSAGE: **0.54356 +/- 0.00789**.
- Ordinary joint GraphSAGE: **0.53532 +/- 0.02185**.
- Ordinary gated fusion: **0.55929 +/- 0.01109**.
- Null-feature correction without penalty: **0.54350 +/- 0.00839**.
- Proposed null-regularized correction: **0.54353 +/- 0.00861**.
- Shuffled-context control: **0.54473 +/- 0.00817**.

The proposed penalty changes AP by **+0.0000348 +/- 0.0002245** relative to the identical no-penalty model. It changes AP by **-0.0011934 +/- 0.0010716** relative to the shuffled-context control, with zero positive seeds against that control. The predeclared hypothesis is therefore **not supported**. The proposed model is not the best baseline and is not a state-of-the-art result. About 48.2% of matched test pairs have protein partners at both endpoints; the availability condition is material to the application.

In the isolated setting, the residual is exactly zero and its score reduces to the frozen baseline. Scalar AP values can differ in the final few floating-point digits across checkpoint inference; the saved correction arrays are exactly zero. This is a verified fallback property, not an improvement learned from unavailable information.

The result does not prove protein context is useless in other data, tissues, relation categories or training designs. It shows that this fixed-budget correction objective did not establish protein-specific benefit under these declared controls. Three seeds are descriptive uncertainty, not significance evidence. No post-test tuning was performed to change this conclusion.

## Artifacts and reproduction

- [Source method](../src/models/protein_residual.py).
- [Training, cached path features and verification](../scripts/run_protein_residual.py).
- [Scheduler](../scripts/queue_protein_residual.py).
- [Frozen design](protein_residual_experiment_plan.md) and [configuration](../configs/protein_residual.yaml).
- [All 48 per-seed rows](completed_experiments/protein_residual/per_seed_results.csv), [aggregates/paired contrasts](completed_experiments/protein_residual/verified_results.json), and [evidence receipt](completed_experiments/protein_residual/evidence_summary.json).
- [Verified source/evidence bundle](completed_experiments/protein_residual/verified_evidence.zip): 335 files with hashes checked after download. Large features, graphs and checkpoints remain on seeklab.

On seeklab, with the verified prior source bundle and CD-HIT-EST available:

```bash
python -m pytest tests/ -q
python scripts/run_protein_residual.py --config configs/protein_residual.yaml --action prepare
python scripts/queue_protein_residual.py --config configs/protein_residual.yaml
```

The queue performs parallel CPU preparation and an independent smoke then full run on each GPU, followed by verification after all training. Checkpoints are validation-AP selected. Replays retain score atol/rtol 2e-5, bounded scalar validation AP drift, saved prediction hashes and full metric recomputation. This is an implementing-agent audit, not independent external review.

Original code was developed with AI assistance. Standard components and prior papers must be credited. NPInter label positives include heterogeneous evidence categories, including predicted associations; benchmark AP is not experimental validation or deployment precision. The integrated export lacks per-edge PubMed identifiers, and no tissue-, temporal- or study-disjoint validation is claimed.
