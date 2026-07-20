#!/usr/bin/env python3
"""Run the T108 scenario suite three times and persist auditable results."""

from __future__ import annotations

import json
import statistics
from dataclasses import asdict
from pathlib import Path

from diffguide_cbs.scenarios.single_agent_suite import (
    ACCELERATION_LEVELS,
    AMAX,
    BLOCKED_GAP_WIDTH,
    DT,
    NARROW_GAP_WIDTH,
    PRIMITIVE_STEPS,
    REPETITIONS,
    VMAX,
    SingleAgentScenario,
    build_t108_scenarios,
    make_planner,
    run_scenario,
    validate_repetitions,
    validate_successful_result,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = ROOT / "artifacts" / "t108" / "scenarios"


def _write_json(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _scenario_payload(scenario: SingleAgentScenario) -> dict[str, object]:
    occupied = [
        {"row": int(row), "col": int(col)}
        for row, col in scenario.occupancy.nonzero(as_tuple=False).tolist()
    ]
    return {
        "name": scenario.name,
        "expected_success": scenario.expected_success,
        "map": {
            "height": int(scenario.occupancy.shape[0]),
            "width": int(scenario.occupancy.shape[1]),
            "resolution": scenario.resolution,
            "origin_x": scenario.origin_x,
            "origin_y": scenario.origin_y,
            "occupied_cells": occupied,
        },
        "start": asdict(scenario.start),
        "goal": asdict(scenario.goal),
        "robot_radius": scenario.robot_radius,
        "safety_margin": scenario.safety_margin,
        "constraints": [asdict(item) for item in scenario.constraints],
        "dynamics": {"dt": DT, "vmax": VMAX, "amax": AMAX},
        "primitive_library": {
            "acceleration_levels": ACCELERATION_LEVELS,
            "primitive_steps": PRIMITIVE_STEPS,
        },
        "search_config": asdict(scenario.planner_config),
    }


def _trajectory_payload(result: object) -> dict[str, object]:
    if result.trajectory is None:
        return {"trajectory": None}
    return {
        "trajectory": {
            "cost": result.trajectory.cost,
            "states": [asdict(state) for state in result.trajectory.states],
            "controls": [asdict(control) for control in result.trajectory.controls],
        }
    }


def _result_payload(result: object) -> dict[str, object]:
    return {
        "success": result.success,
        "termination_reason": result.termination_reason,
        "pruned_time": result.pruned_time,
        "pruned_static": result.pruned_static,
        "pruned_constraints": result.pruned_constraints,
        "pruned_closed": result.pruned_closed,
        "solution_cost": result.solution_cost,
    }


def _metrics_payload(result: object) -> dict[str, object]:
    return {
        "planning_time_seconds": result.planning_time_seconds,
        "expansions": result.expansions,
        "generated": result.generated,
        "accepted": result.accepted,
        "reopened": result.reopened,
        "closed_size": result.closed_size,
        "solution_cost": result.solution_cost,
        "number_of_states": len(result.trajectory.states) if result.trajectory else 0,
        "number_of_controls": len(result.trajectory.controls) if result.trajectory else 0,
        "termination_reason": result.termination_reason,
    }


def main() -> int:
    scenarios = {item.name: item for item in build_t108_scenarios()}
    all_results: dict[str, list[object]] = {}
    all_validations: dict[str, list[dict[str, object]]] = {}

    for scenario in scenarios.values():
        scenario_dir = OUTPUT_ROOT / scenario.name
        scenario_dir.mkdir(parents=True, exist_ok=True)
        _write_json(scenario_dir / "scenario.json", _scenario_payload(scenario))
        results = []
        validations = []
        for run_index in range(1, REPETITIONS + 1):
            result, dynamics, library, sdf, static_checker, space_time_checker = run_scenario(
                scenario
            )
            results.append(result)
            if result.success:
                validation = validate_successful_result(
                    scenario,
                    result,
                    dynamics=dynamics,
                    library=library,
                    sdf=sdf,
                    static_checker=static_checker,
                    space_time_checker=space_time_checker,
                )
            else:
                validation = {
                    "expected_failure": not scenario.expected_success,
                    "finite_termination": (
                        result.expansions <= scenario.planner_config.max_expansions
                    ),
                    "dynamics_replay_valid": None,
                    "static_valid": None,
                    "space_time_valid": None,
                    "minimum_sampled_clearance": None,
                }
            validations.append(validation)
            run_dir = scenario_dir / f"run_{run_index:02d}"
            run_dir.mkdir(parents=True, exist_ok=True)
            _write_json(run_dir / "result.json", _result_payload(result))
            _write_json(run_dir / "trajectory.json", _trajectory_payload(result))
            _write_json(run_dir / "metrics.json", _metrics_payload(result))
            _write_json(run_dir / "validation.json", validation)
            line = (
                f"{scenario.name} run={run_index:02d} success={result.success} "
                f"reason={result.termination_reason} expansions={result.expansions} "
                f"generated={result.generated} accepted={result.accepted} "
                f"cost={result.solution_cost} time={result.planning_time_seconds:.6f}s"
            )
            (run_dir / "stdout.log").write_text(line + "\n", encoding="utf-8")
            print(line)
        deterministic = validate_repetitions(results)
        _write_json(
            scenario_dir / "determinism.json",
            {"repeat_count": REPETITIONS, "deterministic": deterministic},
        )
        all_results[scenario.name] = results
        all_validations[scenario.name] = validations

    single = scenarios["single_obstacle"]
    single_planner, *_ = make_planner(single)
    direct_path_static_valid = single_planner.static_collision_checker.segment_static_valid(
        single.start,
        single.goal,
        radius=single.robot_radius,
        safety_margin=single.safety_margin,
    )
    baseline_result = all_results["time_forbidden_baseline"][0]
    time_scenario = scenarios["time_forbidden"]
    time_planner, *_ = make_planner(time_scenario)
    baseline_violates_added_constraint = not (
        time_planner.space_time_collision_checker.trajectory_constraints_valid(
            baseline_result.trajectory, time_scenario.constraints
        )
    )
    constrained_result = all_results["time_forbidden"][0]
    temporal_delay = (
        constrained_result.solution_cost > baseline_result.solution_cost
        and all(
            abs(state.py - time_scenario.start.py) <= 1e-12
            for state in constrained_result.trajectory.states
        )
    )

    summary = []
    for name, scenario in scenarios.items():
        results = all_results[name]
        result = results[0]
        validations = all_validations[name]
        times = [item.planning_time_seconds for item in results]
        validation = validations[0]
        summary.append({
            "scenario": name,
            "expected_success": scenario.expected_success,
            "actual_success": result.success,
            "termination_reason": result.termination_reason,
            "repeat_count": REPETITIONS,
            "deterministic": validate_repetitions(results),
            "expansions": result.expansions,
            "generated": result.generated,
            "accepted": result.accepted,
            "reopened": result.reopened,
            "closed_size": result.closed_size,
            "pruned_time": result.pruned_time,
            "pruned_static": result.pruned_static,
            "pruned_constraints": result.pruned_constraints,
            "pruned_closed": result.pruned_closed,
            "solution_cost": result.solution_cost,
            "number_of_states": len(result.trajectory.states) if result.trajectory else 0,
            "number_of_controls": len(result.trajectory.controls) if result.trajectory else 0,
            "planning_time_min": min(times),
            "planning_time_mean": statistics.fmean(times),
            "planning_time_max": max(times),
            "static_valid": validation["static_valid"],
            "space_time_valid": validation["space_time_valid"],
            "dynamics_replay_valid": validation["dynamics_replay_valid"],
            "minimum_sampled_clearance": validation["minimum_sampled_clearance"],
            "direct_path_static_valid": (
                direct_path_static_valid if name == "single_obstacle" else None
            ),
            "gap_width": (
                NARROW_GAP_WIDTH if name == "narrow_passage"
                else BLOCKED_GAP_WIDTH
                if name == "narrow_passage_blocked_control" else None
            ),
            "effective_robot_diameter": 2 * (
                scenario.robot_radius + scenario.safety_margin
            ) if name.startswith("narrow_passage") else None,
            "baseline_violates_added_constraint": (
                baseline_violates_added_constraint
                if name == "time_forbidden" else None
            ),
            "avoidance_mode": (
                "temporal_delay" if name == "time_forbidden" and temporal_delay
                else None
            ),
        })
    _write_json(OUTPUT_ROOT / "summary.json", summary)
    rows = [
        "# T108 scenario summary",
        "",
        "| scenario | expected | actual | expansions | generated | cost | mean time (s) | deterministic | reason |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for item in summary:
        rows.append(
            f"| {item['scenario']} | {item['expected_success']} | "
            f"{item['actual_success']} | {item['expansions']} | "
            f"{item['generated']} | {item['solution_cost']} | "
            f"{item['planning_time_mean']:.6f} | {item['deterministic']} | "
            f"{item['termination_reason']} |"
        )
    (OUTPUT_ROOT / "summary.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
