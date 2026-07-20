# T108 scenario summary

| scenario | expected | actual | expansions | generated | cost | mean time (s) | deterministic | reason |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| open_map | True | True | 9 | 40 | 3.0 | 0.008851 | True | goal_reached |
| single_obstacle | True | True | 203 | 1010 | 7.0 | 0.240851 | True | goal_reached |
| narrow_passage | True | True | 42 | 205 | 5.0 | 0.067403 | True | goal_reached |
| narrow_passage_blocked_control | False | False | 3000 | 14995 | None | 3.149546 | True | expansion_limit |
| time_forbidden_baseline | True | True | 9 | 40 | 3.0 | 0.008118 | True | goal_reached |
| time_forbidden | True | True | 24 | 115 | 4.0 | 0.021695 | True | goal_reached |
