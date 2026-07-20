# T105 notes

- Space-time constraint intervals are closed: contact at either time endpoint is a violation.
- Each trajectory segment is checked only on its actual time overlap with the constraint.
- A trajectory is interpreted as piecewise-linear in saved-state positions.
- Constraint interior, circular boundary contact, and tangency are violations.
- After the final state time, the robot waits indefinitely at the final position.
- `SpaceTimeConstraint.radius` is already the complete forbidden radius; no robot radius is added.
- The caller is responsible for filtering by agent; the checker evaluates every supplied constraint regardless of `agent_id`.
- The implementation does not add pair-trajectory conflicts, a public `Conflict` type, T106, or T401.
