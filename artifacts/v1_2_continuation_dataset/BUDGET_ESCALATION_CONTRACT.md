# V1-2 budget escalation contract

The representative Pilot freezes `30000` expansions as the smallest passing budget.

The base formal dataset was generated at `3000` expansions. Rows labelled `A` are
successful Anchor continuations and are monotone under a larger expansion cap
because the continuation planner has no wall-clock cutoff and preserves the same
graph, ordering, dynamics, constraints, and goal contract. Rows labelled `D` are
recomputed at the selected `30000` budget. Rows labelled `E` are not budget
censored: they require an exhausted valid OPEN set and therefore remain valid
without escalation. The final manifest records this policy and the exact number of
upgraded rows.

No upgraded row is copied across source methods or splits. Its source provenance,
effective-state hash, and physical state remain unchanged; only continuation
outcome fields and the certification budget are replaced.
