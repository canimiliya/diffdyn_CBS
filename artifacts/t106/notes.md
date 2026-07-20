# T106 notes

- T106 generates deterministic fixed-acceleration motion primitives.
- Candidate accelerations lie in a two-dimensional L2 ball, not a square per-axis set.
- Every primitive uses one constant acceleration throughout its horizon.
- A primitive stores only its control sequence, not a state-dependent absolute trajectory.
- The zero-control primitive means constant-velocity coasting, not waiting.
- Primitive propagation reuses `DifferentiableDoubleIntegrator`.
- No KinoA*, node expansion, collision filtering, learning-based ranking, or later task was implemented.
