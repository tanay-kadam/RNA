# ncRNA pairing: bounded ensemble follow-up

The validation-selected **raw_seed** ensemble reached mean held-out AP **0.75705**, compared with **0.75179** for the previous single-configuration pairing model. Across-initialization sample SD decreased from **0.01363** to **0.00695**. Finding: **observed_gain_not_robust**. The point estimate increased, but the predeclared seed/interval checks do not establish robust additional improvement.

**This is exploratory reuse of a previously inspected test split, not independent confirmation.** Ensemble size and genuine-pairing variant were selected using validation only and locked before their new test scores were computed.

## Measured outcomes

- **Shuffled pairing ensemble**: mean AP 0.71948 +/- 0.00666; AUROC 0.70959; 4 models per initialization group.
- **Decoy-referenced ensemble**: mean AP 0.75868 +/- 0.00482; AUROC 0.74547; 4 models per initialization group.
- **Genuine pairing ensemble**: mean AP 0.75705 +/- 0.00695; AUROC 0.74589; 4 models per initialization group.
- **RNA baseline ensemble**: mean AP 0.73711 +/- 0.00461; AUROC 0.72500; 4 models per initialization group.

- Versus **RNA baseline ensemble**: +1.99 AP percentage points; 3/3 positive initialization groups; descriptive 95% interval [0.54, 3.51] pp.
- Versus **Shuffled pairing ensemble**: +3.76 AP percentage points; 3/3 positive initialization groups; descriptive 95% interval [2.35, 5.18] pp.
- Versus **Previous raw-pairing model**: +0.53 AP percentage points; 2/3 positive initialization groups; descriptive 95% interval [-0.05, 1.07] pp.

![Result figure](completed_experiments/rna_pairing_ensemble/ensemble_result.png)

AP is average precision, not accuracy. The metric is measured on 977 observed pairs and 977 saved unlabeled nonedges, so it is not precision across all possible KG pairs. The reported SD is across three correlated initialization groups on one split. Bootstrap intervals resample 403 query-head clusters; shared tails, source studies and corpus reuse remain dependencies.

## What changed

No new training or feature changes were made. The existing four width/dropout configurations per condition are ranked by their original mean validation AP. Within each initialization seed, average their sigmoid probabilities for K=1,2,4. Select K per condition by mean validation AP, with identical search for unary, shuffled, raw and decoy-referenced conditions. Select the genuine raw/excess variant using validation only. All K candidates remain in the exported search. The old source trials and the first positive report are unchanged.

The selected ensembles use decoy_seed: K=4, excess_seed: K=4, raw_seed: K=4, unary: K=4. Averaging four networks entails more inference work than one; no claim of equal inference cost is made. The benefit is a predictive engineering refinement, while the small biological project contribution remains the accession-linked mature-miRNA pairing branch. Ensembling itself is established [prior work](https://proceedings.neurips.cc/paper/2017/hash/9ef2ed4b7fd2c810847ffa5fa85bce38-Abstract.html).

## Fixed secondary deployment predictor

- Shuffled pairing ensemble: AP 0.72209, AUROC 0.71101, 12 constituent models.
- Decoy-referenced ensemble: AP 0.76274, AUROC 0.74841, 12 constituent models.
- Genuine pairing ensemble: AP 0.76040, AUROC 0.74854, 12 constituent models.
- RNA baseline ensemble: AP 0.74157, AUROC 0.72834, 12 constituent models.

Each number above is AP of one predictor pooling all three initialization groups. It is a different aggregation from mean per-group AP, has no independent-seed SD, and does not select a replacement primary model. Controls receive the same pooling. More models do not constitute a new biological method.

## Verification and numerical boundary

All 48 source checkpoints were hashed; 48 validation and 48 selected test constituent score vectors were replayed. Every primary-device vector also agreed with an additional CPU backend at atol=rtol=2e-5. Maximum CPU/device score difference: 2.3841858e-06. The 12 final ensemble vectors and their metrics were independently recomputed using SciPy sigmoid. **378 repository tests passed**.

The preserved first attempt stopped on a historical scalar AP drift of 1.3156e-6. All 48 historical validation AP scalars matched their source values exactly in the completed run. The earlier failed-attempt receipt remains separately recorded as failed. Historical AP is required to be inside the bounded score-tolerance envelope, CPU/backend vector checks must pass, and the new validation gate uses conservative AP lower/upper bounds. See the [numerical addendum](rna_pairing_ensemble_numerical_v2.md). No additional model search or test-driven switch was introduced.

## Artifacts and scope

- [Audited results](completed_experiments/rna_pairing_ensemble/audited_results.json), [per-group scores](completed_experiments/rna_pairing_ensemble/per_seed.csv), [validation search](completed_experiments/rna_pairing_ensemble/validation_search.csv), [locked selection](completed_experiments/rna_pairing_ensemble/selection.json).
- [Evidence manifest](completed_experiments/rna_pairing_ensemble/evidence_manifest.json) and [source/prediction archive](completed_experiments/rna_pairing_ensemble/verified_evidence.zip). Source checkpoints and large inputs remain on seeklab; no training weights were changed.
- [Original positive pairing result](rna_pairing_results.md) and [experiment plan](rna_pairing_ensemble_plan.md). Preserve the earlier negative protein-context studies. The original mapped-arm/literature-curated scope and lack of experimental-direct subset improvement remain relevant; this refinement does not establish wider biological generalization.

No external, wet-lab, calibrated-probability or global-novelty claim is made. An independently locked new cohort would be needed to strengthen the next project claim. The proposal was left unchanged.
