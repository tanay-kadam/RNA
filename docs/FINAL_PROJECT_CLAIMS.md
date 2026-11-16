# Claims to use in the course submission

## Project contribution

The added method trains the RNA-FM/GraphSAGE predictor with one worst-case
arm-feature mixture shared across all targets of each precursor. It combines
ordinary prediction BCE with the query-mean worst hinge-ranking loss, found
by enumerating the pairing head's activation boundaries. A selected interior
root remains differentiable. This is an RNA-specific training formulation and
implementation, built on established robust training, adversarial ranking
and ExactLine-style activation partitioning.

**The 30-fit experiment did not pass its declared success gate.** Boundary
search reduces test loss 9.59% versus ordinary training, but grid training
has 0.299% lower loss. Boundary test AP is 0.65397 versus ordinary 0.65962,
a 0.565-percentage-point decline beyond the 0.5-point tolerance. Validation
loss improves only 0.265% over the strongest eligible grid control, below 10%.
Do not present this as a demonstrated improvement over grid training or
confirmed research novelty. A working implementation alone does not guarantee
course acceptance. The full suite now has **646 passing tests**.

We implemented accession-linked mature-miRNA pairing evidence for an RNA-FM
and graph interaction predictor, compared it against matched controls under
cold and relation-grouped partitions, and added a finite-region sensitivity
analysis of its frozen learned pairing head under a shared arm-feature
mixture. The project supplies working code, controlled experiments, rank
witnesses and an offline demo.

This is a problem-specific implementation and methodological adaptation.
Global algorithmic novelty is not established. RNA-FM + GNN interaction
prediction, canonical seed features, uncertain top-k ranking and ReLU
verification have close prior work.

## Quantitative wording

- **Original predictive policy:** selected cold-training AP 0.77535 versus
  0.74838 without pairing on partition 20261117. These are balanced observed
  versus unreported candidates, not biological accuracy or all-pairs precision.
- **Separate grouped architecture comparison:** AP 0.64756 versus 0.55840 for
  graph + pairing versus graph without pairing. This does not isolate the
  causal effect of leakage because cohorts differ.
- **New sensitivity policy:** 144 robust top-five memberships across 96
  query/checkpoint evaluations, versus 113 with a pairwise bound. The same
  32 biological queries recur across three initialization seeds.
- **Endpoint limitation:** nine endpoint-only false acceptances in the full
  interval. The 401-point grid made none in this experiment; do not claim an
  observed advantage over that grid or transfer a historical affine-grid
  failure from another scoring model.
- **Verification:** 637 tests passed; three validation checkpoint replays,
  122,880 direct neural probe scores and 12,288 neural rank witnesses passed.

## Statements to avoid

- “A new general ranking algorithm,” “first RNA-FM + GNN interaction model,”
  “IJCAI-level novelty,” or “state of the art.”
- “The certified targets are experimentally validated interactions.”
- “Arm mixture is measured expression,” “the original predictor is certified
  unchanged,” or “the mixture policy has AP 0.77535.”
- “Homology leakage is eliminated” or “the old/new AP difference measures
  leakage inflation.”
- “Three seeds are three independent biological datasets.”
- “The project uses a chat LLM or autonomous scientific agent.”
- “Every RNA subtype/direct experimental source benefits from pairing.”

## Likely presentation questions

**What did you implement?** The accession mapping and pairing integration,
matched experimental controls, relation grouping and frozen learned-head
sensitivity analysis. The code-ownership table identifies exact files.

**What is new?** New work in this project is the implemented RNA-specific
query-shared training objective, its moving-boundary implementation and the
matched evaluation, in addition to the earlier integration and analysis.
Literature-first novelty remains unestablished. The new training comparison
does not demonstrate an advantage over a 17-point grid.

**Why inspect activation regions?** A ReLU pairing head can change its slope
inside the arm-mixture interval. A target can rank in the top five at both
endpoints yet fall outside it between them. Activation and score crossings
partition the path into finitely many constant-ranking cells.

**Does certification improve prediction?** It gives a sensitivity statement
under an assumed input path. We did not demonstrate improved biological
accuracy from selecting certified targets.

**Why not just sample a grid?** A grid is convenient and made no false
acceptances here. Finite enumeration covers the defined mathematical cells,
including isolated ties that arbitrary sampling can miss. It has established
verification/ranking antecedents.

**What would improve the study next?** External verified interaction data,
matched author-code comparisons, measured arm usage and analysis beyond one
fixed input path. These are limitations and future work, not completed results.
