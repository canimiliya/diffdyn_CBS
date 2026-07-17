# T003 EECBS reproduction notes

Status: success. The locked EECBS commit solved the first four MovingAI scenarios in `random-32-32-20-random-1.scen` on `random-32-32-20.map`.

The official README command was used with the required map, scenario, output, path, agent-count, timeout, and suboptimality parameters. The only intentional difference from its example is `-k 4` rather than `-k 50`, to make this a fast deterministic small-instance reproduction. EECBS uses the first `k` scenario rows, so no scenario file was edited.

No third-party source, CMake file, map, scenario, or dependency was modified. The executable was reused from T002's external build directory. No new dependency was installed.

The official CSV directly reports runtime, solution cost, high-level expanded/generated, and low-level expanded/generated. It does not report makespan for this run, so `reproduction_status.json` uses `null` for that field.

This result is an external discrete MAPF reference only. It does not reproduce a continuous kinodynamic planner and does not establish any claim about DiffGuide-CBS, APG, PPO, or the core research hypothesis.
