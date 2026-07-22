# R0-2 Search Graph Contract

The key is

```text
k(n) = (round_half_away_from_zero(px / rp),
        round_half_away_from_zero(py / rp),
        round_half_away_from_zero(vx / rv),
        round_half_away_from_zero(vy / rv),
        time_index)
```

with `rp=0.125`, `rv=0.25`, and the discrete time index retained exactly.

The fixed edge cost is `c_edge = primitive_steps * dt = 2 * 0.5 = 1.0` seconds. Every current primitive has this cost. Waiting has no implicit extra cost because no waiting edge is generated in R0-2.

The label contract is `best[key] = (g, C_path, generation)`. Lower `g` reopens in the relaxed synthetic contract; equal `g` keeps lower `C_path`; equal labels use one deterministic generation; higher `g` is a contract error. The fixed-edge A* uses strict same-key cost validation.

The A* termination reasons for resource censoring are exactly `CENSORED_MAX_EXPANSIONS` and `CENSORED_WALL_CLOCK`. They are not reported as infeasibility.
