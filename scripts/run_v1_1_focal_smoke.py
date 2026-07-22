#!/usr/bin/env python3
"""Run the frozen V1-1 non-learning FOCAL control-group smoke set."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, replace
from pathlib import Path

import torch

from diffguide_cbs.search import FocalStrategy, SearchMode
from diffguide_cbs.scenarios.single_agent_suite import (
    SingleAgentScenario,
    build_t108_scenarios,
    make_planner,
    validate_successful_result,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts" / "v1_1_focal_controls"
SMOKE_SEEDS = (11, 17, 23)


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def config_payload(config: object) -> dict[str, object]:
    payload = asdict(config)
    for key in ("search_mode", "focal_strategy"):
        value = payload[key]
        payload[key] = value.value if hasattr(value, "value") else value
    return payload


def scenario_payload(scenario: SingleAgentScenario) -> dict[str, object]:
    return {
        "name": scenario.name,
        "family": scenario.name.split("_")[2],
        "difficulty": scenario.name.split("_")[-1],
        "occupancy": scenario.occupancy.tolist(),
        "resolution": scenario.resolution,
        "origin_x": scenario.origin_x,
        "origin_y": scenario.origin_y,
        "start": asdict(scenario.start),
        "goal": asdict(scenario.goal),
        "robot_radius": scenario.robot_radius,
        "safety_margin": scenario.safety_margin,
        "constraints": [asdict(item) for item in scenario.constraints],
        "planner_config": config_payload(scenario.planner_config),
    }


def build_smoke_tasks() -> tuple[SingleAgentScenario, ...]:
    base = {item.name: item for item in build_t108_scenarios()}

    def bounded(config: object) -> object:
        return replace(
            config,
            max_expansions=500,
            max_time_steps=16,
            wall_clock_timeout=None,
        )

    tasks: list[SingleAgentScenario] = []
    for index, goal_x in enumerate((2.0, 3.0, 4.0, 5.0, 6.0), start=1):
        tasks.append(
            replace(
                base["open_map"],
                name=f"v1_1_open_simple_{index}",
                goal=replace(base["open_map"].goal, px=goal_x),
                planner_config=bounded(base["open_map"].planner_config),
            )
        )
        tasks.append(
            replace(
                base["narrow_passage"],
                name=f"v1_1_narrow_medium_{index}",
                goal=replace(base["narrow_passage"].goal, px=goal_x),
                planner_config=bounded(base["narrow_passage"].planner_config),
            )
        )
        tasks.append(
            replace(
                base["time_forbidden"],
                name=f"v1_1_constraint_hard_{index}",
                goal=replace(base["time_forbidden"].goal, px=goal_x),
                planner_config=bounded(base["time_forbidden"].planner_config),
            )
        )
        clutter = torch.zeros((24, 40), dtype=torch.bool)
        for offset in range(index):
            row = 5 + offset * 2
            col = 8 + offset * 4
            clutter[row : row + 2, col : col + 2] = True
        tasks.append(
            replace(
                base["open_map"],
                name=f"v1_1_random_clutter_hard_{index}",
                occupancy=clutter,
                goal=replace(base["open_map"].goal, px=goal_x),
                planner_config=bounded(base["open_map"].planner_config),
            )
        )
    return tuple(tasks)


def method_configs(base_config: object) -> tuple[tuple[str, object], ...]:
    return (
        ("Anchor-AStar", base_config),
        (
            "FOCAL-FIFO",
            replace(base_config, search_mode=SearchMode.FOCAL, focal_weight=1.2, focal_strategy=FocalStrategy.FIFO),
        ),
        (
            "FOCAL-Geometry",
            replace(base_config, search_mode=SearchMode.FOCAL, focal_weight=1.2, focal_strategy=FocalStrategy.GEOMETRY),
        ),
        (
            "FOCAL-ConstraintRisk",
            replace(base_config, search_mode=SearchMode.FOCAL, focal_weight=1.2, focal_strategy=FocalStrategy.CONSTRAINT_RISK),
        ),
        ("FOCAL-Random", base_config),
    )


def run_one(scenario: SingleAgentScenario, method: str, config: object, seed: int | None) -> dict[str, object]:
    if method == "FOCAL-Random":
        config = replace(
            config,
            search_mode=SearchMode.FOCAL,
            focal_weight=1.2,
            focal_strategy=FocalStrategy.RANDOM,
            focal_random_seed=seed,
        )
    planner, dynamics, library, sdf, static_checker, space_time_checker = make_planner(
        replace(scenario, planner_config=config)
    )
    started = time.perf_counter()
    result = planner.plan(
        scenario.start,
        scenario.goal,
        constraints=scenario.constraints,
        radius=scenario.robot_radius,
        safety_margin=scenario.safety_margin,
    )
    elapsed = time.perf_counter() - started
    independent = None
    unexplained_collision = 0
    unexplained_constraint = 0
    if result.success:
        try:
            independent = validate_successful_result(
                scenario,
                result,
                dynamics=dynamics,
                library=library,
                sdf=sdf,
                static_checker=static_checker,
                space_time_checker=space_time_checker,
            )
        except AssertionError:
            unexplained_collision = 1
            unexplained_constraint = 1
    return {
        "method": method,
        "seed": seed,
        "success": result.success,
        "termination_reason": result.termination_reason,
        "solution_cost": result.solution_cost,
        "path_duration": result.trajectory.duration_steps * dynamics.dt if result.trajectory else None,
        "expansions": result.expansions,
        "generated": result.generated,
        "collision_checks": result.collision_checks,
        "hard_constraint_checks": result.hard_constraint_checks,
        "reopened": result.reopened,
        "stale_pops": result.stale_nodes_detected,
        "runtime_seconds": elapsed,
        "focal_rebuilds": result.focal_rebuilds,
        "focal_membership_violations": result.focal_membership_violations,
        "network_calls": result.network_calls,
        "task_definition_hash": result.task_definition_hash,
        "run_configuration_hash": result.run_configuration_hash,
        "pop_sequence": list(result.pop_sequence),
        "focal_trace": list(result.focal_trace),
        "independent_validation": independent,
        "unexplained_collision_failures": unexplained_collision,
        "unexplained_constraint_failures": unexplained_constraint,
    }


def main() -> int:
    tasks = build_smoke_tasks()
    task_payload = [scenario_payload(task) for task in tasks]
    task_bytes = json.dumps(task_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    task_set_hash = hashlib.sha256(task_bytes).hexdigest()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "FOCAL_SMOKE_TASKS.json", {"task_set_hash": task_set_hash, "tasks": task_payload})

    methods: dict[str, list[dict[str, object]]] = {}
    all_runs: list[dict[str, object]] = []
    for task in tasks:
        for method, config in method_configs(task.planner_config):
            seeds = SMOKE_SEEDS if method == "FOCAL-Random" else (None,)
            if method == "Anchor-AStar":
                seeds = (None,)
            for seed in seeds:
                record = run_one(task, method, config, seed)
                record["task_id"] = task.name
                record["task_set_hash"] = task_set_hash
                methods.setdefault(method, []).append(record)
                all_runs.append(record)
                print(
                    f"{task.name} {method} seed={seed} success={record['success']} "
                    f"expansions={record['expansions']} cost={record['solution_cost']}"
                )

    results_payload = {
        "commit": "",
        "task_set_hash": task_set_hash,
        "methods": {
            name: {
                "runs": len(records),
                "successes": sum(bool(item["success"]) for item in records),
                "failures": sum(not bool(item["success"]) for item in records),
                "expansions": [item["expansions"] for item in records],
                "collision_checks": [item["collision_checks"] for item in records],
                "runtime_seconds": [item["runtime_seconds"] for item in records],
                "solution_costs": [item["solution_cost"] for item in records if item["solution_cost"] is not None],
                "focal_rebuilds": sum(int(item["focal_rebuilds"]) for item in records),
                "membership_violations": sum(int(item["focal_membership_violations"]) for item in records),
                "network_calls": sum(int(item["network_calls"]) for item in records),
            }
            for name, records in methods.items()
        },
        "total_runs": len(all_runs),
        "membership_violations": sum(int(item["focal_membership_violations"]) for item in all_runs),
        "network_calls": sum(int(item["network_calls"]) for item in all_runs),
        "unexplained_collision_failures": sum(int(item["unexplained_collision_failures"]) for item in all_runs),
        "unexplained_constraint_failures": sum(int(item["unexplained_constraint_failures"]) for item in all_runs),
    }
    write_json(OUTPUT / "FOCAL_SMOKE_RESULTS.json", results_payload)
    repeat_records = {
        task.name: run_one(
            task,
            "FOCAL-Random",
            replace(task.planner_config, wall_clock_timeout=None),
            17,
        )
        for task in tasks
    }
    write_json(
        OUTPUT / "FOCAL_REPRODUCIBILITY.json",
        {
            "random_seeds": list(SMOKE_SEEDS),
            "same_seed_sequences_equal": all(
                repeat_records[task.name]["pop_sequence"]
                == methods["FOCAL-Random"][index * len(SMOKE_SEEDS) + 1]["pop_sequence"]
                for index, task in enumerate(tasks)
            ),
        },
    )
    sequence_dir = OUTPUT / "FOCAL_POP_SEQUENCES"
    for index, item in enumerate(all_runs):
        write_json(sequence_dir / f"{index:04d}_{item['task_id']}_{item['method']}.json", item["pop_sequence"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
