"""Exhaustively audit the frozen five-primitive anchor on small finite graphs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from dataclasses import dataclass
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


def _state_key(state: State2D) -> tuple[int, int, int, int, int]:
    def quantize(value: float, resolution: float) -> int:
        scaled = value / resolution
        return math.floor(scaled + 0.5) if scaled >= 0 else math.ceil(scaled - 0.5)

    return (
        quantize(state.px, 0.125),
        quantize(state.py, 0.125),
        quantize(state.vx, 0.25),
        quantize(state.vy, 0.25),
        state.t,
    )


def _goal_reached(scenario: OracleScenario, state: State2D) -> bool:
    return (
        math.hypot(state.px - scenario.goal.px, state.py - scenario.goal.py)
        <= scenario.goal_position_tolerance
        and math.hypot(state.vx - scenario.goal.vx, state.vy - scenario.goal.vy)
        <= scenario.goal_velocity_tolerance
    )


def _edge_states(
    dynamics: DifferentiableDoubleIntegrator,
    state: State2D,
    primitive: object,
) -> tuple[State2D, ...]:
    controls = primitive.controls
    state0 = torch.tensor(
        [[state.px, state.py, state.vx, state.vy]], dtype=torch.float64
    )
    actions = torch.tensor(
        [[[control.ax, control.ay] for control in controls]], dtype=torch.float64
    )
    values = dynamics.rollout(state0, actions)[0]
    return tuple(
        State2D(
            float(value[0].item()), float(value[1].item()),
            float(value[2].item()), float(value[3].item()), state.t + step,
        )
        for step, value in enumerate(values)
    )


def _build_graph(
    scenario: OracleScenario,
    dynamics: DifferentiableDoubleIntegrator,
    library: FixedMotionPrimitiveLibrary,
    static_checker: StaticCollisionChecker,
    space_time_checker: SpaceTimeCollisionChecker,
) -> tuple[dict[tuple[int, int, int, int, int], State2D], dict[tuple[int, int, int, int, int], list[tuple[int, int, int, int, int]]]]:
    states = {_state_key(scenario.start): scenario.start}
    transitions: dict[tuple[int, int, int, int, int], list[tuple[int, int, int, int, int]]] = {}
    frontier = [scenario.start]

    while frontier:
        state = frontier.pop(0)
        state_key = _state_key(state)
        children = transitions.setdefault(state_key, [])
        for primitive in library.primitives:
            local_states = _edge_states(dynamics, state, primitive)
            if local_states[-1].t - scenario.start.t > scenario.max_time_steps:
                continue
            local = Trajectory(list(local_states), list(primitive.controls),
                               primitive.horizon * dynamics.dt)
            if not static_checker.trajectory_static_valid(
                local, radius=scenario.radius, safety_margin=scenario.safety_margin
            ):
                continue
            if not all(
                space_time_checker.segment_constraints_valid(first, second, scenario.constraints)
                for first, second in zip(local_states, local_states[1:])
            ):
                continue
            child = local_states[-1]
            child_key = _state_key(child)
            children.append(child_key)
            if child_key not in states:
                states[child_key] = child
                frontier.append(child)
    return states, transitions


def _scenario_payload(scenario: OracleScenario) -> dict[str, object]:
    return {
        "name": scenario.name,
        "start": scenario.start.__dict__ if hasattr(scenario.start, "__dict__") else {
            "px": scenario.start.px, "py": scenario.start.py,
            "vx": scenario.start.vx, "vy": scenario.start.vy, "t": scenario.start.t,
        },
        "goal": {
            "px": scenario.goal.px, "py": scenario.goal.py,
            "vx": scenario.goal.vx, "vy": scenario.goal.vy, "t": scenario.goal.t,
        },
        "goal_position_tolerance": scenario.goal_position_tolerance,
        "goal_velocity_tolerance": scenario.goal_velocity_tolerance,
        "vmax": scenario.vmax,
        "amax": scenario.amax,
        "max_time_steps": scenario.max_time_steps,
        "radius": scenario.radius,
        "safety_margin": scenario.safety_margin,
        "occupancy": scenario.occupancy.to(dtype=torch.int8).tolist(),
        "constraints": [constraint.__dict__ if hasattr(constraint, "__dict__") else {
            "agent_id": constraint.agent_id, "center_x": constraint.center_x,
            "center_y": constraint.center_y, "radius": constraint.radius,
            "start_step": constraint.start_step, "end_step": constraint.end_step,
        } for constraint in scenario.constraints],
    }


def _config_document() -> dict[str, object]:
    return {
        "primitive_count": 5,
        "primitive_steps": 2,
        "dt": 0.5,
        "edge_cost": 1.0,
        "position_resolution": 0.125,
        "velocity_resolution": 0.25,
        "time_key": "exact discrete integer step",
        "goal_test": "Euclidean position and velocity errors are each <= their tolerance",
        "static_collision": "continuous piecewise-linear segment check",
        "space_time_collision": "closed interval continuous segment check with terminal wait",
        "scenarios": [_scenario_payload(scenario) for scenario in build_scenarios()],
    }


def build_scenarios() -> tuple[OracleScenario, ...]:
    free = torch.zeros((16, 16), dtype=torch.bool)
    wall = free.clone()
    wall[4:12, 7] = True
    closed_wall = free.clone()
    closed_wall[:, 7] = True
    common = dict(occupancy=free, constraints=(), max_time_steps=6)
    return (
        OracleScenario("open_space", State2D(1.5, 2, 0, 0, 0), State2D(3.5, 2, 0, 0, 0), **common),
        OracleScenario("static_obstacle", State2D(1.5, 1, 0, 0, 0), State2D(5.5, 1, 0, 0, 0), wall, (), 12),
        OracleScenario(
            "waiting_demand", State2D(1.5, 2, 0, 0, 0), State2D(3.5, 2, 0, 0, 0),
            free, (SpaceTimeConstraint(0, 2.5, 2, 0.2, 2, 3),), 12,
        ),
        OracleScenario("nonzero_velocity_goal", State2D(1.5, 2, 0, 0, 0), State2D(2.0, 2, 1.0, 0, 0), **common),
        OracleScenario("position_satisfied_velocity_unsatisfied", State2D(2, 2, 0.5, 0, 0), State2D(2, 2, 0, 0, 0), **common),
        OracleScenario("velocity_satisfied_position_unsatisfied", State2D(1.5, 2, 0, 0, 0), State2D(3.5, 2, 0, 0, 0), **common),
        OracleScenario("both_satisfied", State2D(2.05, 2, 0.05, 0, 0), State2D(2, 2, 0, 0, 0), **common),
        OracleScenario("tolerance_inside", State2D(2.09, 2.09, 0.09, 0.09, 0), State2D(2, 2, 0, 0, 0), **common),
        OracleScenario("tolerance_boundary", State2D(2.13, 2, 0.13, 0, 0), State2D(2, 2, 0, 0, 0), **common),
        OracleScenario("tolerance_outside", State2D(2.2, 2, 0.2, 0, 0), State2D(2, 2, 0, 0, 0), **common),
        OracleScenario("horizon_boundary", State2D(1.5, 2, 0, 0, 0), State2D(2.0, 2, 1.0, 0, 0), free, (), 2),
        OracleScenario("finite_infeasible", State2D(1.5, 2, 0, 0, 0), State2D(6.5, 2, 0, 0, 0), closed_wall, (), 6),
        OracleScenario("positive_direction", State2D(2.5, 2, 0, 0, 0), State2D(3.5, 2, 0, 0, 0), **common),
        OracleScenario("negative_direction", State2D(3.5, 2, 0, 0, 0), State2D(2.5, 2, 0, 0, 0), **common),
        OracleScenario("vmax_near", State2D(2, 2, 1.4, 0, 0), State2D(3.7, 2, 1.5, 0, 0), **common),
        OracleScenario("amax_near", State2D(2, 2, -1, 0, 0), State2D(1.75, 2, 0, 0, 0), **common),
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
            0.125, 0.25, scenario.goal_position_tolerance,
            scenario.goal_velocity_tolerance, 10_000, scenario.max_time_steps,
        ),
    )
    states, transitions = _build_graph(
        scenario, dynamics, library, static_checker, space_time_checker
    )
    edge_cost = library.primitive_steps * dynamics.dt
    optimal_cost: dict[tuple[int, int, int, int, int], float] = {}
    for key in sorted(states, key=lambda value: value[-1], reverse=True):
        if _goal_reached(scenario, states[key]):
            optimal_cost[key] = 0.0
            continue
        candidates = [
            edge_cost + optimal_cost[child]
            for child in transitions.get(key, ())
            if child in optimal_cost and math.isfinite(optimal_cost[child])
        ]
        optimal_cost[key] = min(candidates, default=math.inf)

    failures: list[dict[str, object]] = []
    max_overestimate = -math.inf
    worst_case: dict[str, object] | None = None
    finite_count = infeasible_count = 0
    for key, state in states.items():
        value = planner._heuristic(state, scenario.goal)
        cost = optimal_cost[key]
        if not math.isfinite(value) or value < -ORACLE_TOLERANCE:
            failures.append({"kind": "invalid_heuristic", "state_key": key, "h": value})
        if _goal_reached(scenario, state) and abs(value) > ORACLE_TOLERANCE:
            failures.append({"kind": "nonzero_goal_heuristic", "state_key": key, "h": value})
        if math.isfinite(cost):
            finite_count += 1
            overestimate = value - cost
            if overestimate > max_overestimate:
                max_overestimate = overestimate
                worst_case = {"state_key": key, "state": {
                    "px": state.px, "py": state.py, "vx": state.vx,
                    "vy": state.vy, "t": state.t,
                }, "h": value, "j_star": cost, "overestimate": overestimate}
            if overestimate > ORACLE_TOLERANCE:
                failures.append({
                    "kind": "overestimate", "state_key": key, "h": value,
                    "j_star": cost, "overestimate": overestimate,
                })
        else:
            infeasible_count += 1
    if max_overestimate == -math.inf:
        max_overestimate = 0.0
    return {
        "name": scenario.name,
        "checked_states": len(states),
        "finite_cost_states": finite_count,
        "infeasible_states": infeasible_count,
        "max_overestimate": max_overestimate,
        "worst_case_state": worst_case,
        "violations": len(failures),
        "failures": failures,
    }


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
        "checked_states": sum(int(result["checked_states"]) for result in scenario_results),
        "finite_cost_states": sum(int(result["finite_cost_states"]) for result in scenario_results),
        "infeasible_states": sum(int(result["infeasible_states"]) for result in scenario_results),
        "violations": len(failures),
        "max_overestimate": max(finite_results, default=0.0),
        "tolerance": ORACLE_TOLERANCE,
        "worst_case_state": max(
            (result["worst_case_state"] for result in scenario_results if result["worst_case_state"]),
            key=lambda value: value["overestimate"], default=None,
        ),
        "scenarios": scenario_results,
    }
    return summary, failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/r0_1_anchor_admissibility")
    args = parser.parse_args()
    summary, failures = run_oracle()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "ORACLE_CONFIG.json").write_text(
        json.dumps(_config_document(), indent=2),
        encoding="utf-8",
    )
    (args.output / "ORACLE_RESULTS.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    (args.output / "ORACLE_FAILURES.json").write_text(
        json.dumps(failures, indent=2), encoding="utf-8"
    )
    print(json.dumps({key: summary[key] for key in (
        "commit", "config_hash", "primitive_count", "checked_states",
        "finite_cost_states", "infeasible_states", "violations",
        "max_overestimate", "tolerance",
    )}, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
