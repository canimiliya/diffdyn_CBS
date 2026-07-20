# T108 notes

T108 validates the non-learning Motion-Primitive A* on four representative
single-agent scenario classes.

- The open map validates basic kinodynamic reachability.
- The single-obstacle map validates static detouring.
- The narrow passage validates disc radius and continuous geometry constraints.
- The time-forbidden case validates time-dependent constraint avoidance.
- Every successful trajectory is independently checked by dynamics replay, T104
  static continuous collision, and T105 complete space-time constraints.
- SDF clearance is an auxiliary metric only, not final collision truth.
- T107 result metrics gained time/static/constraint/closed pruning counters for
  auditable failure diagnosis; search behavior was not changed.
- No APG, PPO, learned ranking, top-k, action deletion, CBS, or multi-robot
  planning was used.
