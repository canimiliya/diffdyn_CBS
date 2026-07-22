# V1-2 audit summary

## Frozen dataset

- Tasks: train `180`, validation `60`, frozen test `120`; samples: `1611/537/1074`, total `3222`.
- Map-family reuse from the frozen APG v1 task set: Open `1602`, Narrow Passage `810`, Random Clutter `810`.
- Sources: Anchor `648`, FOCAL-FIFO `648`, FOCAL-Random `648`, FOCAL-Geometry `648`, FOCAL-ConstraintRisk `630`.

## Label and quality gates

- A `2484` (`77.094%`), B `0`, C `0`, D `522` (`16.201%`), E `216` (`6.704%`). Therefore A+B is above `70%`, A is above `25%`, and D is below `30%`.
- A labels have zero classification errors in the audited subset; lower-bound interval errors are zero; A residual negative count is zero.
- E labels are retained as infeasibility proofs after valid OPEN exhaustion. D rows were upgraded from `3000` to the selected `30000` expansion budget in eight shards; all `846` original D rows were covered, with no shard errors.

## Leakage, duplication, and reproducibility

- Effective-state intersections across train/validation/test: all `0`.
- Within-split duplicate effective-state counts: all `0`.
- Fixed-subset byte-stability and parallel-order independence: pass.
- Dataset SHA-256: `44ff77d68f94c902946bde995f5cca4b89ef21c700e9f3e983b6e58a0d5275f9`.

## Scope boundary

This freezes a continuation-label MVP only. It does not train a Value-only model, verify the core learning Idea, implement CBS, or start V1-3. ConstraintRisk remains limited to the current circular space-time constraint semantics.
