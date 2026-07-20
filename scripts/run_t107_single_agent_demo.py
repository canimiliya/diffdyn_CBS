#!/usr/bin/env python3
"""Run and persist deterministic T107 single-agent planning demonstrations."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import (
    MotionPrimitiveAStar,
    MotionPrimitiveAStarConfig,
    MotionPrimitiveAStarResult,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = ROOT / "artifacts" / "t107" / "demo"


@dataclass(frozen=True)
class DemoScenario:
    name: str
    occupancy: torch.Tensor
    start: State2D
    goal: State2D
    constraints: tuple[SpaceTimeConstraint, ...]
    max_expansions: int


def build_scenarios() -> tuple[DemoScenario, ...]:
    free = torch.zeros((12, 20), dtype=torch.bool)
    gap = free.clone()
    gap[3:9, 6] = True
    blocked = free.clone()
    blocked[:, 6] = True
    return (
        DemoScenario("open_map", free.clone(), State2D(1, 3, 0, 0, 0),
                     State2D(3, 3, 0, 0, 0), (), 5000),
        DemoScenario("wall_with_gap", gap, State2D(1, 3, 0, 0, 0),
                     State2D(5, 3, 0, 0, 0), (), 5000),
        DemoScenario("blocked_map", blocked, State2D(1, 3, 0, 0, 0),
                     State2D(5, 3, 0, 0, 0), (), 1000),
        DemoScenario(
            "space_time_detour", free.clone(), State2D(1, 3, 0, 0, 0),
            State2D(3, 3, 0, 0, 0),
            (SpaceTimeConstraint(0, 2, 3, 0.2, 3, 3),), 5000,
        ),
    )


def make_planner(scenario: DemoScenario) -> MotionPrimitiveAStar:
    return MotionPrimitiveAStar(
        dynamics=DifferentiableDoubleIntegrator(dt=0.5, vmax=1.5, amax=1),
        primitive_library=FixedMotionPrimitiveLibrary(
            amax=1, acceleration_levels=1, primitive_steps=2
        ),
        static_collision_checker=StaticCollisionChecker(
            OccupancyGridSDF(scenario.occupancy, 0.5)
        ),
        space_time_collision_checker=SpaceTimeCollisionChecker(),
        config=MotionPrimitiveAStarConfig(
            position_resolution=0.125,
            velocity_resolution=0.25,
            goal_position_tolerance=0.13,
            goal_velocity_tolerance=0.13,
            max_expansions=scenario.max_expansions,
            max_time_steps=24,
        ),
    )


def trajectory_payload(result: MotionPrimitiveAStarResult) -> dict[str, object] | None:
    if result.trajectory is None:
        return None
    return {
        "cost": result.trajectory.cost,
        "states": [asdict(state) for state in result.trajectory.states],
        "controls": [asdict(control) for control in result.trajectory.controls],
    }


def metrics_payload(
    scenario: DemoScenario, result: MotionPrimitiveAStarResult
) -> dict[str, object]:
    return {
        "scenario": scenario.name,
        "success": result.success,
        "planning_time_seconds": result.planning_time_seconds,
        "expansions": result.expansions,
        "generated": result.generated,
        "accepted": result.accepted,
        "reopened": result.reopened,
        "solution_cost": result.solution_cost,
        "number_of_states": len(result.trajectory.states) if result.trajectory else 0,
        "number_of_controls": len(result.trajectory.controls) if result.trajectory else 0,
        "termination_reason": result.termination_reason,
    }


def run_scenario(
    scenario: DemoScenario,
) -> tuple[MotionPrimitiveAStar, MotionPrimitiveAStarResult]:
    planner = make_planner(scenario)
    result = planner.plan(
        scenario.start,
        scenario.goal,
        constraints=scenario.constraints,
        radius=0.1,
    )
    return planner, result


def save_scenario(
    scenario: DemoScenario, result: MotionPrimitiveAStarResult
) -> dict[str, object]:
    output = OUTPUT_ROOT / scenario.name
    output.mkdir(parents=True, exist_ok=True)
    occupied = [
        {"row": int(row), "col": int(col)}
        for row, col in scenario.occupancy.nonzero(as_tuple=False).tolist()
    ]
    input_payload = {
        "scenario": scenario.name,
        "map": {
            "height": int(scenario.occupancy.shape[0]),
            "width": int(scenario.occupancy.shape[1]),
            "resolution": 0.5,
            "occupied_cells": occupied,
        },
        "start": asdict(scenario.start),
        "goal": asdict(scenario.goal),
        "constraints": [asdict(item) for item in scenario.constraints],
        "robot_radius": 0.1,
        "dynamics": {"dt": 0.5, "vmax": 1.5, "amax": 1.0},
        "primitives": {"acceleration_levels": 1, "primitive_steps": 2},
        "search": {
            "position_resolution": 0.125,
            "velocity_resolution": 0.25,
            "goal_position_tolerance": 0.13,
            "goal_velocity_tolerance": 0.13,
            "max_expansions": scenario.max_expansions,
            "max_time_steps": 24,
            "heuristic_weight": 1.0,
        },
    }
    trajectory = trajectory_payload(result)
    metrics = metrics_payload(scenario, result)
    result_payload = {
        "success": result.success,
        "termination_reason": result.termination_reason,
        "trajectory_file": "trajectory.json",
        "metrics_file": "metrics.json",
    }
    for name, payload in (
        ("input.json", input_payload),
        ("result.json", result_payload),
        ("trajectory.json", trajectory),
        ("metrics.json", metrics),
    ):
        (output / name).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    line = (
        f"{scenario.name}: success={result.success} "
        f"reason={result.termination_reason} expansions={result.expansions} "
        f"generated={result.generated} accepted={result.accepted} "
        f"cost={result.solution_cost} time={result.planning_time_seconds:.6f}s"
    )
    (output / "stdout.log").write_text(line + "\n", encoding="utf-8")
    print(line)
    return metrics


def main() -> int:
    summaries = []
    for scenario in build_scenarios():
        _, result = run_scenario(scenario)
        summaries.append(save_scenario(scenario, result))
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUTPUT_ROOT / "summary.json").write_text(
        json.dumps(summaries, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    rows = [
        "# T107 single-agent demo summary",
        "",
        "| scenario | success | expansions | generated | accepted | time (s) | cost | reason |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for item in summaries:
        rows.append(
            f"| {item['scenario']} | {item['success']} | {item['expansions']} | "
            f"{item['generated']} | {item['accepted']} | "
            f"{item['planning_time_seconds']:.6f} | {item['solution_cost']} | "
            f"{item['termination_reason']} |"
        )
    (OUTPUT_ROOT / "summary.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
