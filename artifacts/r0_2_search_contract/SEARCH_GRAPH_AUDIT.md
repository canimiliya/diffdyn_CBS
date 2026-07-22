# R0-2 Search Graph Audit

The finite low-level graph is the existing `MotionPrimitiveAStar` graph.

- Search state: physical `State2D` plus discrete integer time.
- Path/debug fields: parent id, node id, incoming primitive, segment states and controls.
- Labels: `g`, `C_path`, and generation are managed separately from the physical state key.
- The public state key is `make_state_key(state, time_index, quantization_config)`.
- Parent, node id, incoming primitive, heuristic, resource budgets, and network scores are not key fields.
- Current library contains exactly five fixed primitives; each has `primitive_steps=2` and the same duration.
- Existing hard constraints are closed circular space-time constraints and static continuous geometric checks. No CBS constraint type was assumed.
- Existing dynamic collision validation waits at the final position after a trajectory endpoint. R0-2 exposes this through `state_at_time` and reuses it in the dynamic checker and `C_path`.

The repository started at `215138cd0aeb477d46db2a20fc680f0ac7c436d9`. Tracked files were clean. The pre-existing untracked user files were preserved and were not staged.
