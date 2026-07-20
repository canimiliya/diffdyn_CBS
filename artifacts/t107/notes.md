# T107 notes

- T107 implements complete non-learning motion-primitive A*.
- Every expanded node considers the complete fixed primitive library.
- Dynamics propagation uses `DifferentiableDoubleIntegrator`.
- Static validity uses independent continuous geometric collision checks.
- Intermediate search edges use incremental space-time checks without endpoint waiting.
- Final candidate trajectories use complete space-time checks with endpoint waiting.
- The search objective is elapsed trajectory time.
- No APG, PPO, learned ranking, top-k, or action deletion is present.
- No CBS, multi-robot conflict detection, or T108 implementation was added.
