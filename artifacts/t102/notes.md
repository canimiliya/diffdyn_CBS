# T102 notes

- T102 uses two-dimensional L2 norm constraints, not per-axis clipping.
- Acceleration is projected before applying the analytic double-integrator update.
- Candidate successor velocity is projected onto the configured `vmax` L2 ball.
- Unbounded mode preserves the original T101 behavior.
- The projection methods preserve PyTorch dtype, device, and autograd.
- No position bounds, SDF, grid map, collision detection, motion primitive, or search was implemented.
- T103 was not started.
