# Time, Horizon, and Resource Contract

`H_plan` is a positive physical-time task field in seconds. If omitted for backward compatibility, the planner derives it once as `max_time_steps * dt`; the search then converts it with

```text
floor(H_plan / dt + 8 * machine_epsilon * max(1, abs(H_plan / dt)))
```

`max_expansions` and `wall_clock_timeout` are resource budgets only. They are absent from the task-definition hash, state key, goal test, primitive legality, and heuristic. Budget termination is censored with the two exact reasons above.

The task hash contains dynamics parameters, the five primitive contents, map geometry, start/goal, tolerances, `H_plan`, constraints, `dt`, `primitive_steps`, and quantization. It excludes expansion budget, timeout, log path, machine, thread count, random log id, and Git dirty state.
