# V1-2R Continuation termination state machine

Continuation labels are derived from explicit search facts, not legacy strings.

| Search fact | Controlled reason | Allowed label |
|---|---|---|
| Anchor goal safely popped with OPEN lower-bound condition | `OPTIMAL_PROVEN` | A |
| Valid OPEN fully exhausted without censoring or incumbent | `INFEASIBLE_PROVEN` | E |
| Expansion budget stops before proof | `CENSORED_MAX_EXPANSIONS` | B/C/D |
| Wall-clock budget stops before proof | `CENSORED_WALL_CLOCK` | B/C/D |
| Invalid query | `FAILED_INVALID_CONFIG` | no numeric label |
| Other unproven failure | `FAILED_INTERNAL_ERROR` | no numeric label |

Legacy planner strings remain only for R0 compatibility and are never persisted as V1-2R reasons.
