"""Independent finite-graph audit of the frozen five-primitive anchor."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import SpaceTimeConstraint, State2D, Trajectory
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import MotionPrimitiveAStar, MotionPrimitiveAStarConfig


ROOT = Path(__file__).resolve().parents[1]
ORACLE_TOLERANCE = 1e-9
POSITION_RESOLUTION = 0.125
VELOCITY_RESOLUTION = 0.25
STRATA = (
    "position_only",
    "velocity_only",
    "both_active",
    "nonzero_goal_velocity",
    "near_position_tolerance_boundary",
    "near_velocity_tolerance_boundary",
    "near_speed_limit",
    "opposite_velocity_direction",
    "requires_accelerate_then_decelerate",
    "near_horizon_but_feasible",
)
POSITION_NEAR_BAND = 0.75
VELOCITY_NEAR_BAND = 1.25


@dataclass(frozen=True, slots=True)
class OracleScenario:
    name: str
    start: State2D
    goal: State2D
    occupancy: torch.Tensor
    constraints: tuple[SpaceTimeConstraint, ...]
    max_time_steps: int
    goal_position_tolerance: float = 0.13
    goal_velocity_tolerance: float = 0.13
    vmax: float | None = 1.5
    amax: float | None = 1.0
    radius: float = 0.1
    safety_margin: float = 0.0
    requires_accelerate_then_decelerate: bool = False


def _state_key(state: State2D) -> tuple[int, int, int, int, int]:
    def quantize(value: float, resolution: float) -> int:
        scaled = value / resolution
        return math.floor(scaled + 0.5) if scaled >= 0 else math.ceil(scaled - 0.5)

    return (
        quantize(state.px, POSITION_RESOLUTION),
        quantize(state.py, POSITION_RESOLUTION),
        quantize(state.vx, VELOCITY_RESOLUTION),
        quantize(state.vy, VELOCITY_RESOLUTION),
        state.t,
    )


def _state_payload(state: State2D) -> dict[str, float | int]:
    return {
        "px": state.px, "py": state.py, "vx": state.vx, "vy": state.vy,
        "t": state.t,
    }


def _constraint_payload(constraint: SpaceTimeConstraint) -> dict[str, float | int]:
    return {
        "agent_id": constraint.agent_id,
        "center_x": constraint.center_x,
        "center_y": constraint.center_y,
        "radius": constraint.radius,
        "start_step": constraint.start_step,
        "end_step": constraint.end_step,
    }


def _goal_reached(scenario: OracleScenario, state: State2D) -> bool:
    return (
        math.hypot(state.px - scenario.goal.px, state.py - scenario.goal.py)
        <= scenario.goal_position_tolerance
        and math.hypot(state.vx - scenario.goal.vx, state.vy - scenario.goal.vy)
        <= scenario.goal_velocity_tolerance
    )


def _edge_rollouts(
    dynamics: DifferentiableDoubleIntegrator,
    state: State2D,
    library: FixedMotionPrimitiveLibrary,
) -> tuple[tuple[State2D, ...], ...]:
    initial = torch.tensor(
        [[state.px, state.py, state.vx, state.vy]], dtype=torch.float64
    ).expand(len(library), 4)
    rollouts = dynamics.rollout(
        initial, library.to_action_tensor(dtype=torch.float64)
    )
    return tuple(
        tuple(
            State2D(
                float(values[0].item()), float(values[1].item()),
                float(values[2].item()), float(values[3].item()),
                state.t + step,
            )
            for step, values in enumerate(rollout)
        )
        for rollout in rollouts
    )


def _build_graph(
    scenario: OracleScenario,
    dynamics: DifferentiableDoubleIntegrator,
    library: FixedMotionPrimitiveLibrary,
    static_checker: StaticCollisionChecker,
    space_time_checker: SpaceTimeCollisionChecker,
) -> tuple[
    dict[tuple[int, int, int, int, int], State2D],
    dict[tuple[int, int, int, int, int], list[tuple[int, int, int, int, int]]],
]:
    states = {_state_key(scenario.start): scenario.start}
    transitions: dict[
        tuple[int, int, int, int, int], list[tuple[int, int, int, int, int]]
    ] = {}
    frontier = deque([scenario.start])
    while frontier:
        state = frontier.popleft()
        state_key = _state_key(state)
        children = transitions.setdefault(state_key, [])
        for primitive, local_states in zip(
            library.primitives, _edge_rollouts(dynamics, state, library)
        ):
            if local_states[-1].t - scenario.start.t > scenario.max_time_steps:
                continue
            local = Trajectory(
                list(local_states), list(primitive.controls),
                primitive.horizon * dynamics.dt,
            )
            if not static_checker.trajectory_static_valid(
                local, radius=scenario.radius, safety_margin=scenario.safety_margin
            ):
                continue
            if not all(
                space_time_checker.segment_constraints_valid(
                    first, second, scenario.constraints
                )
                for first, second in zip(local_states, local_states[1:])
            ):
                continue
            child_key = _state_key(local_states[-1])
            children.append(child_key)
            if child_key not in states:
                states[child_key] = local_states[-1]
                frontier.append(local_states[-1])
    return states, transitions


def _exact_costs(
    scenario: OracleScenario,
    states: dict[tuple[int, int, int, int, int], State2D],
    transitions: dict[tuple[int, int, int, int, int], list[tuple[int, int, int, int, int]]],
    edge_cost: float,
) -> dict[tuple[int, int, int, int, int], float]:
    costs: dict[tuple[int, int, int, int, int], float] = {}
    for key in sorted(states, key=lambda item: item[-1], reverse=True):
        if _goal_reached(scenario, states[key]):
            costs[key] = 0.0
            continue
        costs[key] = min(
            (edge_cost + costs[child] for child in transitions.get(key, ()) if child in costs),
            default=math.inf,
        )
    return costs


def _strata_for(
    scenario: OracleScenario,
    state: State2D,
    *,
    finite: bool,
    goal: bool,
) -> tuple[str, ...]:
    if not finite or goal:
        return ()
    position_error = math.hypot(state.px - scenario.goal.px, state.py - scenario.goal.py)
    velocity_error = math.hypot(state.vx - scenario.goal.vx, state.vy - scenario.goal.vy)
    position_active = position_error > scenario.goal_position_tolerance + ORACLE_TOLERANCE
    velocity_active = velocity_error > scenario.goal_velocity_tolerance + ORACLE_TOLERANCE
    result: list[str] = []
    if position_active and not velocity_active:
        result.append("position_only")
    if velocity_active and not position_active:
        result.append("velocity_only")
    if position_active and velocity_active:
        result.append("both_active")
    if math.hypot(scenario.goal.vx, scenario.goal.vy) > ORACLE_TOLERANCE:
        result.append("nonzero_goal_velocity")
    if (
        scenario.goal_position_tolerance
        < position_error
        <= scenario.goal_position_tolerance + POSITION_NEAR_BAND
    ):
        result.append("near_position_tolerance_boundary")
    if (
        scenario.goal_velocity_tolerance
        < velocity_error
        <= scenario.goal_velocity_tolerance + VELOCITY_NEAR_BAND
    ):
        result.append("near_velocity_tolerance_boundary")
    if scenario.vmax is not None and math.hypot(state.vx, state.vy) >= scenario.vmax - 0.25:
        result.append("near_speed_limit")
    to_goal_x = scenario.goal.px - state.px
    to_goal_y = scenario.goal.py - state.py
    if (
        math.hypot(to_goal_x, to_goal_y) > scenario.goal_position_tolerance
        and state.vx * to_goal_x + state.vy * to_goal_y < -ORACLE_TOLERANCE
    ):
        result.append("opposite_velocity_direction")
    if scenario.requires_accelerate_then_decelerate:
        result.append("requires_accelerate_then_decelerate")
    if state.t >= scenario.start.t + scenario.max_time_steps - 4:
        result.append("near_horizon_but_feasible")
    return tuple(result)


def _config_payload(scenario: OracleScenario) -> dict[str, object]:
    return {
        "name": scenario.name,
        "start": _state_payload(scenario.start),
        "goal": _state_payload(scenario.goal),
        "goal_position_tolerance": scenario.goal_position_tolerance,
        "goal_velocity_tolerance": scenario.goal_velocity_tolerance,
        "vmax": scenario.vmax,
        "amax": scenario.amax,
        "max_time_steps": scenario.max_time_steps,
        "radius": scenario.radius,
        "safety_margin": scenario.safety_margin,
        "requires_accelerate_then_decelerate": scenario.requires_accelerate_then_decelerate,
        "occupancy": scenario.occupancy.to(dtype=torch.int8).tolist(),
        "constraints": [_constraint_payload(item) for item in scenario.constraints],
    }


def _config_document() -> dict[str, object]:
    return {
        "primitive_count": 5,
        "primitive_steps": 2,
        "dt": 0.5,
        "edge_cost": 1.0,
        "position_resolution": POSITION_RESOLUTION,
        "velocity_resolution": VELOCITY_RESOLUTION,
        "time_key": "exact discrete integer step",
        "goal_test": "Euclidean position and velocity errors are each <= their tolerance",
        "oracle_method": "forward complete graph generation plus reverse dynamic programming; no h_A use",
        "scenarios": [_config_payload(scenario) for scenario in build_scenarios()],
    }


def build_scenarios() -> tuple[OracleScenario, ...]:
    free = torch.zeros((16, 16), dtype=torch.bool)
    wall = free.clone()
    wall[4:12, 7] = True
    return (
        OracleScenario(
            "open_positive_stationary_h16", State2D(1.5, 2, 0, 0, 0),
            State2D(3.5, 2, 0, 0, 0), free, (), 16,
            requires_accelerate_then_decelerate=True,
        ),
        OracleScenario(
            "open_negative_stationary_h16", State2D(3.5, 2, 0, 0, 0),
            State2D(1.5, 2, 0, 0, 0), free, (), 16,
            goal_position_tolerance=0.2, goal_velocity_tolerance=0.2,
            requires_accelerate_then_decelerate=True,
        ),
        OracleScenario(
            "open_diagonal_stationary_h16", State2D(1.5, 1.5, 0, 0, 0),
            State2D(3.5, 3.5, 0, 0, 0), free, (), 16,
            goal_velocity_tolerance=0.2,
            requires_accelerate_then_decelerate=True,
        ),
        OracleScenario(
            "nonzero_goal_velocity_h16", State2D(1.5, 2, 0, 0, 0),
            State2D(2.0, 2, 1.0, 0, 0), free, (), 16,
            goal_position_tolerance=0.2, goal_velocity_tolerance=0.2,
        ),
        OracleScenario(
            "near_speed_limit_h12", State2D(2, 2, 1.4, 0, 0),
            State2D(3.7, 2, 1.5, 0, 0), free, (), 16,
        ),
        OracleScenario(
            "opposite_velocity_h12", State2D(2.5, 2, -1, 0, 0),
            State2D(3.5, 2, 0, 0, 0), free, (), 12,
        ),
        OracleScenario(
            "near_position_tolerance_h12", State2D(1.5, 2, 0, 0, 0),
            State2D(3.5, 2, 0, 0, 0), free, (), 12,
            goal_position_tolerance=0.25,
        ),
        OracleScenario(
            "near_velocity_tolerance_h12", State2D(1.5, 2, 0, 0, 0),
            State2D(3.5, 2, 0, 0, 0), free, (), 12,
            goal_velocity_tolerance=0.25,
        ),
        OracleScenario(
            "velocity_only_goal_h12", State2D(1.5, 2, 0, 0, 0),
            State2D(2.0, 2, 1.0, 0, 0), free, (), 12,
            goal_position_tolerance=0.5,
        ),
        OracleScenario(
            "velocity_only_goal_alt_h12", State2D(1.5, 2, 0, 0, 0),
            State2D(2.5, 2, 1.0, 0, 0), free, (), 12,
            goal_position_tolerance=0.5,
        ),
        OracleScenario(
            "velocity_only_goal_far_h12", State2D(1.5, 2, 0, 0, 0),
            State2D(3.5, 2, 1.0, 0, 0), free, (), 12,
            goal_position_tolerance=0.5,
        ),
        OracleScenario(
            "static_obstacle_h12", State2D(1.5, 1, 0, 0, 0),
            State2D(5.5, 1, 0, 0, 0), wall, (), 12,
            requires_accelerate_then_decelerate=True,
        ),
        OracleScenario(
            "space_time_waiting_h12", State2D(1.5, 2, 0, 0, 0),
            State2D(3.5, 2, 0, 0, 0), free,
            (SpaceTimeConstraint(0, 2.5, 2, 0.2, 2, 3),), 12,
            requires_accelerate_then_decelerate=True,
        ),
        OracleScenario(
            "near_horizon_h12", State2D(1.5, 2, 0, 0, 0),
            State2D(3.5, 2, 0, 0, 0), free, (), 12,
            goal_position_tolerance=0.2, goal_velocity_tolerance=0.2,
        ),
        OracleScenario(
            "open_diagonal_alt_h12", State2D(2.5, 2.5, 0, 0, 0),
            State2D(3.5, 3.5, 0, 0, 0), free, (), 12,
            goal_position_tolerance=0.2, goal_velocity_tolerance=0.2,
        ),
    )


def analyze_scenario(scenario: OracleScenario) -> dict[str, object]:
    dynamics = DifferentiableDoubleIntegrator(
        0.5, vmax=scenario.vmax, amax=scenario.amax
    )
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=1, primitive_steps=2
    )
    static_checker = StaticCollisionChecker(OccupancyGridSDF(scenario.occupancy, 0.5))
    space_time_checker = SpaceTimeCollisionChecker()
    planner = MotionPrimitiveAStar(
        dynamics=dynamics,
        primitive_library=library,
        static_collision_checker=static_checker,
        space_time_collision_checker=space_time_checker,
        config=MotionPrimitiveAStarConfig(
            POSITION_RESOLUTION, VELOCITY_RESOLUTION,
            scenario.goal_position_tolerance, scenario.goal_velocity_tolerance,
            10_000, scenario.max_time_steps,
        ),
    )
    states, transitions = _build_graph(
        scenario, dynamics, library, static_checker, space_time_checker
    )
    costs = _exact_costs(
        scenario, states, transitions, library.primitive_steps * dynamics.dt
    )
    coverage = {name: 0 for name in STRATA}
    failures: list[dict[str, object]] = []
    finite_count = finite_non_goal = infeasible_count = goal_count = 0
    max_overestimate = -math.inf
    min_slack = math.inf
    worst_case: dict[str, object] | None = None
    for key, state in states.items():
        h_anchor = planner._heuristic(state, scenario.goal)
        j_star = costs[key]
        is_goal = _goal_reached(scenario, state)
        if is_goal:
            goal_count += 1
        if math.isfinite(j_star):
            finite_count += 1
            if not is_goal:
                finite_non_goal += 1
            slack = j_star - h_anchor
            overestimate = -slack
            if slack < min_slack:
                min_slack = slack
                worst_case = {
                    "scenario": scenario.name,
                    "state_key": key,
                    "state": _state_payload(state),
                    "h": h_anchor,
                    "j_star": j_star,
                    "slack": slack,
                }
            max_overestimate = max(max_overestimate, overestimate)
            for stratum in _strata_for(
                scenario, state, finite=True, goal=is_goal
            ):
                coverage[stratum] += 1
            if not math.isfinite(h_anchor) or h_anchor < -ORACLE_TOLERANCE:
                failures.append({"kind": "invalid_heuristic", "state_key": key, "h": h_anchor})
            if overestimate > ORACLE_TOLERANCE:
                failures.append({
                    "kind": "overestimate", "state_key": key,
                    "h": h_anchor, "j_star": j_star, "overestimate": overestimate,
                })
        else:
            infeasible_count += 1
    if max_overestimate == -math.inf:
        max_overestimate = 0.0
    elif abs(max_overestimate) <= ORACLE_TOLERANCE:
        max_overestimate = 0.0
    if min_slack == math.inf:
        min_slack = 0.0
    return {
        "name": scenario.name,
        "checked_states": len(states),
        "finite_cost_states": finite_count,
        "finite_non_goal_states": finite_non_goal,
        "infeasible_states": infeasible_count,
        "goal_states": goal_count,
        "violations": len(failures),
        "max_overestimate": max_overestimate,
        "min_slack": min_slack,
        "worst_case_state": worst_case,
        "coverage_by_stratum": coverage,
        "failures": failures,
    }


@lru_cache(maxsize=1)
def run_oracle() -> tuple[dict[str, object], list[dict[str, object]]]:
    scenarios = build_scenarios()
    config_document = _config_document()
    config_hash = hashlib.sha256(
        json.dumps(config_document, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    scenario_results = [analyze_scenario(scenario) for scenario in scenarios]
    failures = [
        {"scenario": result["name"], **failure}
        for result in scenario_results
        for failure in result["failures"]
    ]
    coverage = {name: 0 for name in STRATA}
    for result in scenario_results:
        for name in STRATA:
            coverage[name] += result["coverage_by_stratum"][name]
    finite_results = [
        result["max_overestimate"] for result in scenario_results
        if result["finite_cost_states"]
    ]
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
            capture_output=True, text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"
    summary = {
        "commit": commit,
        "config_hash": config_hash,
        "primitive_count": 5,
        "checked_states": sum(result["checked_states"] for result in scenario_results),
        "finite_cost_states": sum(result["finite_cost_states"] for result in scenario_results),
        "finite_non_goal_states": sum(result["finite_non_goal_states"] for result in scenario_results),
        "infeasible_states": sum(result["infeasible_states"] for result in scenario_results),
        "goal_states": sum(result["goal_states"] for result in scenario_results),
        "violations": len(failures),
        "max_overestimate": max(finite_results, default=0.0),
        "min_slack": min((result["min_slack"] for result in scenario_results), default=0.0),
        "worst_case_state": min(
            (result["worst_case_state"] for result in scenario_results if result["worst_case_state"]),
            key=lambda value: value["slack"], default=None,
        ),
        "coverage_by_stratum": coverage,
        "tolerance": ORACLE_TOLERANCE,
        "scenarios": scenario_results,
    }
    return summary, failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path,
        default=ROOT / "artifacts/r0_1_anchor_admissibility",
    )
    args = parser.parse_args()
    summary, failures = run_oracle()
    args.output.mkdir(parents=True, exist_ok=True)
    config_document = _config_document()
    (args.output / "ORACLE_CONFIG_EXPANDED.json").write_text(
        json.dumps(config_document, indent=2), encoding="utf-8"
    )
    (args.output / "ORACLE_RESULTS_EXPANDED.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    (args.output / "ORACLE_COVERAGE.json").write_text(
        json.dumps({
            "finite_cost_states": summary["finite_cost_states"],
            "finite_non_goal_states": summary["finite_non_goal_states"],
            "coverage_by_stratum": summary["coverage_by_stratum"],
        }, indent=2), encoding="utf-8"
    )
    (args.output / "ORACLE_WORST_CASES.json").write_text(
        json.dumps({
            "min_slack": summary["min_slack"],
            "worst_case_state": summary["worst_case_state"],
            "per_config": [
                {
                    "name": result["name"],
                    "min_slack": result["min_slack"],
                    "worst_case_state": result["worst_case_state"],
                }
                for result in summary["scenarios"]
            ],
        }, indent=2), encoding="utf-8"
    )
    (args.output / "ORACLE_FAILURES_EXPANDED.json").write_text(
        json.dumps(failures, indent=2), encoding="utf-8"
    )
    print(json.dumps({key: summary[key] for key in (
        "commit", "config_hash", "primitive_count", "checked_states",
        "finite_cost_states", "finite_non_goal_states", "infeasible_states",
        "goal_states", "violations", "max_overestimate", "min_slack",
        "coverage_by_stratum",
    )}, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
