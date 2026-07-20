#!/usr/bin/env python3
"""Acceptance validation for T107 deterministic motion-primitive A*."""

import torch

from run_t107_single_agent_demo import build_scenarios, run_scenario


def validate() -> None:
    results = {}
    for scenario in build_scenarios():
        planner, result = run_scenario(scenario)
        results[scenario.name] = result
        assert result.generated % len(planner.primitive_library) == 0
        if result.success:
            assert result.trajectory is not None
            trajectory = result.trajectory
            assert planner.static_collision_checker.trajectory_static_valid(
                trajectory, radius=0.1
            )
            assert planner.space_time_collision_checker.trajectory_constraints_valid(
                trajectory, scenario.constraints
            )
            state0 = torch.tensor(
                [[trajectory.start.px, trajectory.start.py,
                  trajectory.start.vx, trajectory.start.vy]],
                dtype=torch.float64,
            )
            actions = torch.tensor(
                [[control.ax, control.ay] for control in trajectory.controls],
                dtype=torch.float64,
            ).reshape(1, -1, 2)
            replay = planner.dynamics.rollout(state0, actions)[0]
            saved = torch.tensor(
                [[state.px, state.py, state.vx, state.vy]
                 for state in trajectory.states],
                dtype=torch.float64,
            )
            torch.testing.assert_close(replay, saved)

    assert results["open_map"].success
    assert results["wall_with_gap"].success
    assert not results["blocked_map"].success
    assert results["space_time_detour"].success
    scenario = build_scenarios()[0]
    _, repeat = run_scenario(scenario)
    first = results["open_map"]
    assert (
        first.trajectory.states, first.trajectory.controls, first.expansions,
        first.generated, first.accepted, first.solution_cost,
    ) == (
        repeat.trajectory.states, repeat.trajectory.controls, repeat.expansions,
        repeat.generated, repeat.accepted, repeat.solution_cost,
    )
    planner, _ = run_scenario(scenario)
    assert not any(
        hasattr(planner, name)
        for name in ("apg", "ppo", "rank_primitives", "top_k")
    )


def main() -> int:
    validate()
    print("T107 motion-primitive A* validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
