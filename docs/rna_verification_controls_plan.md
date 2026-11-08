# Additional verification controls

This post-pilot stress test was specified after observing the original positive
joint-lookahead result. It does not replace or retune the frozen original study.
No new model training, test threshold selection or acquisition-parameter tuning
is permitted. Reuse all fifteen saved feature-score realizations, concealed
identities, benchmark labels, action costs and budgets.

Compare the original joint policy with (1) cost-aware myopic selection and
(2) the same joint algorithm using uniform 0.5 scores for every candidate and
record, while allowing paid outcomes to update visible state. The latter uses
group membership and revealed labels but no RNA feature information. It tests
whether cost sharing alone explains the policy's benefit.

Myopic edge value is p / (edge_cost + p * identity_cost) for unresolved targets
and p / edge_cost for resolved targets. A paid identity query with n already
confirmed positives has value n / identity_cost. Resolve identities only when
they have confirmed positives; do not anticipate future group queries. Allow
identical paid oracle answers and identity-conditioned score updates.

The joint superiority claim survives only if it improves mean positive-count-
normalized discovery-curve area by at least 0.01 over both added controls, is
positive in at least 80% of paired runs and has a descriptive interval excluding
zero. Report all costs/budgets. Overlapping seeds/partitions are not independent
biological replications. Controls and original results remain simulations.
