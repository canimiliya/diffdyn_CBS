import math

import pytest
import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker
from diffguide_cbs.scenarios.single_agent_suite import (
    AMAX,
    BLOCKED_GAP_WIDTH,
    DT,
    NARROW_GAP_WIDTH,
    REPETITIONS,
    VMAX,
    SingleAgentScenario,
    build_t108_scenarios,
    deterministic_signature,
    make_planner,
    run_scenario,
    validate_repetitions,
    validate_successful_result,
)


@pytest.fixture(scope="module")
def scenarios() -> dict[str, SingleAgentScenario]:
    return {scenario.name: scenario for scenario in build_t108_scenarios()}


@pytest.fixture(scope="module")
def repeated_runs(
    scenarios: dict[str, SingleAgentScenario],
) -> dict[str, list[tuple[object, ...]]]:
    return {
        name: [run_scenario(scenario) for _ in range(REPETITIONS)]
        for name, scenario in scenarios.items()
    }


def test_scenario_construction_and_defensive_occupancy_copy(
    scenarios: dict[str, SingleAgentScenario],
) -> None:
    required = {
        "open_map", "single_obstacle", "narrow_passage",
        "narrow_passage_blocked_control",
        "time_forbidden_baseline", "time_forbidden",
    }
    assert set(scenarios) == required
    assert len(scenarios) == len(required)
    for scenario in scenarios.values():
        assert scenario.occupancy.ndim == 2
        assert scenario.occupancy.dtype == torch.bool
        assert scenario.robot_radius > 0
        assert scenario.safety_margin >= 0
        assert isinstance(scenario.constraints, tuple)
        assert scenario.planner_config.heuristic_weight == 1
        assert scenario.planner_config.max_expansions <= 50_000
    source = torch.zeros((2, 2), dtype=torch.bool)
    scenario = SingleAgentScenario(
        "copy", source, 1, 0, 0, scenarios["open_map"].start,
        scenarios["open_map"].goal, 0.1, 0, (), scenarios["open_map"].planner_config,
        True,
    )
    source[:] = True
    assert not scenario.occupancy.any()


def validated(
    scenario: SingleAgentScenario,
    run: tuple[object, ...],
) -> dict[str, object]:
    result, dynamics, library, sdf, static_checker, space_time_checker = run
    return validate_successful_result(
        scenario,
        result,
        dynamics=dynamics,
        library=library,
        sdf=sdf,
        static_checker=static_checker,
        space_time_checker=space_time_checker,
    )


def test_open_map_success_and_complete_validation(
    scenarios: dict[str, SingleAgentScenario],
    repeated_runs: dict[str, list[tuple[object, ...]]],
) -> None:
    scenario = scenarios["open_map"]
    result = repeated_runs["open_map"][0][0]
    checks = validated(scenario, repeated_runs["open_map"][0])
    assert result.success and result.termination_reason == "goal_reached"
    assert result.expansions > 0 and result.generated > 0 and result.accepted > 0
    assert len(result.trajectory.controls) > 1
    assert all(value for key, value in checks.items() if key != "minimum_sampled_clearance")


def test_single_obstacle_blocks_direct_line_and_planner_detours(
    scenarios: dict[str, SingleAgentScenario],
    repeated_runs: dict[str, list[tuple[object, ...]]],
) -> None:
    scenario = scenarios["single_obstacle"]
    planner, *_ = make_planner(scenario)
    assert not planner.static_collision_checker.segment_static_valid(
        scenario.start,
        scenario.goal,
        radius=scenario.robot_radius,
        safety_margin=scenario.safety_margin,
    )
    result = repeated_runs["single_obstacle"][0][0]
    validated(scenario, repeated_runs["single_obstacle"][0])
    assert result.success
    assert any(abs(state.py - scenario.start.py) >= 0.5 for state in result.trajectory.states)


def test_narrow_passage_geometry_success_and_blocked_control(
    scenarios: dict[str, SingleAgentScenario],
    repeated_runs: dict[str, list[tuple[object, ...]]],
) -> None:
    scenario = scenarios["narrow_passage"]
    effective_diameter = 2 * (scenario.robot_radius + scenario.safety_margin)
    assert NARROW_GAP_WIDTH > effective_diameter
    assert NARROW_GAP_WIDTH <= effective_diameter + scenario.resolution
    result = repeated_runs["narrow_passage"][0][0]
    checks = validated(scenario, repeated_runs["narrow_passage"][0])
    assert result.success
    assert checks["minimum_sampled_clearance"] > 0
    assert any(2.75 <= state.px <= 3.25 for state in result.trajectory.states)

    blocked_scenario = scenarios["narrow_passage_blocked_control"]
    assert BLOCKED_GAP_WIDTH <= 2 * (
        blocked_scenario.robot_radius + blocked_scenario.safety_margin
    )
    blocked = repeated_runs["narrow_passage_blocked_control"][0][0]
    assert not blocked.success
    assert blocked.trajectory is None
    assert blocked.termination_reason in {"open_exhausted", "CENSORED_MAX_EXPANSIONS"}
    assert blocked.expansions <= blocked_scenario.planner_config.max_expansions


def test_time_forbidden_baseline_violates_constraint_and_replan_succeeds(
    scenarios: dict[str, SingleAgentScenario],
    repeated_runs: dict[str, list[tuple[object, ...]]],
) -> None:
    baseline_scenario = scenarios["time_forbidden_baseline"]
    constrained_scenario = scenarios["time_forbidden"]
    baseline = repeated_runs["time_forbidden_baseline"][0][0]
    constrained = repeated_runs["time_forbidden"][0][0]
    assert baseline.success and constrained.success
    checker = SpaceTimeCollisionChecker()
    assert not checker.trajectory_constraints_valid(
        baseline.trajectory, constrained_scenario.constraints
    )
    validated(constrained_scenario, repeated_runs["time_forbidden"][0])
    assert deterministic_signature(baseline) != deterministic_signature(constrained)
    assert constrained.solution_cost > baseline.solution_cost


def test_all_scenarios_repeat_deterministically_and_expand_complete_library(
    scenarios: dict[str, SingleAgentScenario],
    repeated_runs: dict[str, list[tuple[object, ...]]],
) -> None:
    for name, runs in repeated_runs.items():
        results = [run[0] for run in runs]
        assert len(results) == REPETITIONS
        assert validate_repetitions(results)
        planner, *_ = make_planner(scenarios[name])
        primitive_count = len(planner.primitive_library)
        for result in results:
            assert result.generated % primitive_count == 0
            assert result.expansions <= scenarios[name].planner_config.max_expansions
            assert math.isfinite(result.planning_time_seconds)
            assert (
                result.accepted + result.pruned_time + result.pruned_static
                + result.pruned_constraints + result.pruned_closed
                == result.generated
            )
        assert not any(
            hasattr(planner, field)
            for field in ("top_k", "rank_primitives", "apg", "ppo")
        )


def test_all_successful_scenarios_pass_independent_validation(
    scenarios: dict[str, SingleAgentScenario],
    repeated_runs: dict[str, list[tuple[object, ...]]],
) -> None:
    for name in ("open_map", "single_obstacle", "narrow_passage", "time_forbidden"):
        for run in repeated_runs[name]:
            checks = validated(scenarios[name], run)
            assert checks["dynamics_replay_valid"]
            assert checks["static_valid"]
            assert checks["space_time_valid"]
            result = run[0]
            assert result.trajectory.cost == pytest.approx(
                len(result.trajectory.controls) * DT
            )
            assert all(
                math.hypot(control.ax, control.ay) <= AMAX + 1e-12
                for control in result.trajectory.controls
            )
            assert all(
                math.hypot(state.vx, state.vy) <= VMAX + 1e-12
                for state in result.trajectory.states
            )
