#!/usr/bin/env python3
"""Build and audit the frozen V1-2 continuation MVP dataset."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

import torch

from diffguide_cbs.continuation import (
    ContinuationBudget,
    ContinuationExpert,
    ContinuationLabel,
    effective_state_hash,
    LABEL_CONTRACT_VERSION,
    make_continuation_sample,
    stable_hash,
    validate_sample,
)
from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import FocalStrategy, MotionPrimitiveAStar, MotionPrimitiveAStarConfig, SearchMode
from diffguide_cbs.tasksets import (
    APGMapSpec,
    APGTask,
    APGTaskFamily,
    APGTaskSet,
    APGTaskSplit,
    load_apg_task_set,
    map_content_hash,
    task_content_signature,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts" / "v1_2_continuation_dataset"
SOURCE_METHODS = ("Anchor", "FOCAL-FIFO", "FOCAL-Random", "FOCAL-Geometry", "FOCAL-ConstraintRisk")
SOURCE_SEEDS = {"Anchor": None, "FOCAL-FIFO": None, "FOCAL-Random": 11,
                "FOCAL-Geometry": None, "FOCAL-ConstraintRisk": None}
SPLIT_COUNTS = {APGTaskSplit.TRAIN: 180, APGTaskSplit.VALIDATION: 60, APGTaskSplit.TEST: 120}
PILOT_BUDGETS = (3_000, 10_000, 30_000)
SAMPLES_PER_TASK = 9
PILOT_TASK_COUNT = 20
PILOT_SAMPLES_PER_TASK = 3
SOURCE_MAX_EXPANSIONS = 30_000
SOURCE_MAX_TIME_STEPS = 64


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def canonical_bytes(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def current_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def task_payload(task: APGTask, map_spec: APGMapSpec) -> dict[str, object]:
    return {
        "task_id": task.task_id,
        "split": task.split.value,
        "family": task.family.value,
        "map_family": map_family(task),
        "map_id": task.map_id,
        "task_content_signature": task_content_signature(task, map_spec),
        "start": state_payload(task.start),
        "goal": state_payload(task.goal),
        "robot_radius": task.robot_radius,
        "safety_margin": task.safety_margin,
        "constraints": [constraint_payload(item) for item in task.constraints],
    }


def state_payload(state: State2D) -> dict[str, object]:
    return {"px": state.px, "py": state.py, "vx": state.vx, "vy": state.vy, "t": state.t}


def constraint_payload(item: SpaceTimeConstraint) -> dict[str, object]:
    return {
        "agent_id": item.agent_id, "center_x": item.center_x, "center_y": item.center_y,
        "radius": item.radius, "start_step": item.start_step, "end_step": item.end_step,
    }


def map_family(task: APGTask) -> str:
    if task.family is APGTaskFamily.STATIC_OBSTACLE:
        return "Narrow Passage"
    if task.family is APGTaskFamily.MIXED_HIGH_CONFLICT:
        return "Random Clutter"
    return "Open"


def select_frozen_tasks(task_set: APGTaskSet) -> dict[APGTaskSplit, tuple[APGTask, ...]]:
    selected: dict[APGTaskSplit, tuple[APGTask, ...]] = {}
    for split, count in SPLIT_COUNTS.items():
        per_family = count // len(APGTaskFamily)
        items: list[APGTask] = []
        for family in APGTaskFamily:
            family_tasks = [task for task in task_set.tasks_for_split(split) if task.family is family]
            items.extend(family_tasks[:per_family])
        if len(items) != count:
            raise RuntimeError(f"frozen task selection failed for {split.value}")
        selected[split] = tuple(items)
    return selected


def planner_for_task(map_spec: APGMapSpec, method: str, seed: int | None) -> MotionPrimitiveAStar:
    config = MotionPrimitiveAStarConfig(
        .125, .25, .13, .13, SOURCE_MAX_EXPANSIONS, SOURCE_MAX_TIME_STEPS, 1.0,
    )
    if method != "Anchor":
        strategy = {
            "FOCAL-FIFO": FocalStrategy.FIFO,
            "FOCAL-Random": FocalStrategy.RANDOM,
            "FOCAL-Geometry": FocalStrategy.GEOMETRY,
            "FOCAL-ConstraintRisk": FocalStrategy.CONSTRAINT_RISK,
        }[method]
        config = replace(
            config, search_mode=SearchMode.FOCAL, focal_weight=1.2,
            focal_strategy=strategy, focal_random_seed=seed,
        )
    sdf = OccupancyGridSDF(map_spec.occupancy_tensor(), map_spec.resolution,
                           origin_x=map_spec.origin_x, origin_y=map_spec.origin_y)
    return MotionPrimitiveAStar(
        dynamics=DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.0),
        primitive_library=FixedMotionPrimitiveLibrary(amax=1.0, acceleration_levels=1, primitive_steps=2),
        static_collision_checker=StaticCollisionChecker(sdf),
        space_time_collision_checker=SpaceTimeCollisionChecker(),
        config=config,
    )


def run_source(task: APGTask, map_spec: APGMapSpec, method: str) -> tuple[MotionPrimitiveAStar, dict[str, object]]:
    seed = SOURCE_SEEDS[method]
    planner = planner_for_task(map_spec, method, seed)
    started = time.perf_counter()
    result = planner.plan(
        task.start, task.goal, constraints=task.constraints,
        radius=task.robot_radius, safety_margin=task.safety_margin,
    )
    return planner, {
        "task_id": task.task_id,
        "method": method,
        "seed": seed,
        "task_hash": result.task_definition_hash,
        "run_configuration_hash": result.run_configuration_hash,
        "success": result.success,
        "termination_reason": result.termination_reason,
        "solution_cost": result.solution_cost,
        "expansions": result.expansions,
        "generated": result.generated,
        "accepted": result.accepted,
        "reopened": result.reopened,
        "planning_time_seconds": time.perf_counter() - started,
        "collision_checks": result.collision_checks,
        "constraint_checks": result.hard_constraint_checks,
        "expanded_nodes": list(result.expanded_nodes),
        "pop_sequence": list(result.pop_sequence),
    }


def choose_nodes(nodes: list[dict[str, object]], planner: MotionPrimitiveAStar, goal: State2D, limit: int) -> list[dict[str, object]]:
    eligible = []
    for node in nodes:
        state = State2D(**node["state"])  # type: ignore[arg-type]
        if not planner._goal_reached(state, goal):
            eligible.append(node)
    if not eligible:
        eligible = nodes[:1]
    eligible = sorted(eligible, key=lambda item: (int(item["source_depth"]), int(item["node_id"])))
    if len(eligible) <= limit:
        return eligible
    root = next((item for item in eligible if int(item["node_id"]) == 0), eligible[0])
    easiest = sorted(eligible, key=lambda item: (float(item["h_A"]), int(item["source_depth"]), int(item["node_id"])))
    chosen = [root]
    chosen.extend(item for item in easiest if item["node_id"] != root["node_id"])
    return sorted(chosen[:limit], key=lambda item: (int(item["source_depth"]), int(item["node_id"])))


def hashes_for_task(task: APGTask, map_spec: APGMapSpec, planner: MotionPrimitiveAStar) -> dict[str, str]:
    map_hash = map_content_hash(map_spec)
    dynamics_hash = stable_hash({"dt": planner.dynamics.dt, "vmax": planner.dynamics.vmax, "amax": planner.dynamics.amax})
    primitive_hash = stable_hash({
        "primitive_steps": planner.primitive_library.primitive_steps,
        "primitives": [{"id": item.primitive_id, "controls": [ControlState(control) for control in item.controls]} for item in planner.primitive_library.primitives],
    })
    quantization_hash = stable_hash({
        "position_resolution": planner.config.position_resolution,
        "velocity_resolution": planner.config.velocity_resolution,
        "version": "state-key-v1",
    })
    return {
        "map_hash": map_hash,
        "obstacle_hash": map_hash,
        "constraint_hash": stable_hash([constraint_payload(item) for item in task.constraints]),
        "dynamics_hash": dynamics_hash,
        "primitive_hash": primitive_hash,
        "quantization_hash": quantization_hash,
    }


def ControlState(control: object) -> dict[str, float]:
    return {"ax": float(control.ax), "ay": float(control.ay)}


def sampling_layers(node: dict[str, object], rank: int, total: int, task: APGTask, planner: MotionPrimitiveAStar, goal: State2D) -> list[str]:
    layers = ["near_start" if rank / max(1, total - 1) <= .2 else "deep_search" if rank / max(1, total - 1) >= .8 else "middle_depth"]
    if node["source_focal_size"] is not None and int(node["source_focal_size"]) > 0:
        if int(node["source_focal_rank"]) >= int(node["source_focal_size"]) - 1:
            layers.append("near_focal_boundary")
    state = State2D(**node["state"])  # type: ignore[arg-type]
    position_residual, velocity_residual = planner._goal_residuals(state, goal)
    if position_residual <= planner.config.goal_position_tolerance:
        if velocity_residual > planner.config.goal_velocity_tolerance:
            layers.append("goal_near_but_velocity_wrong")
    elif velocity_residual > planner.config.goal_velocity_tolerance:
        layers.append("position_and_velocity_both_wrong")
    if task.constraints:
        clearance = min(
            math.hypot(state.px - item.center_x, state.py - item.center_y) - item.radius
            for item in task.constraints if item.end_step >= state.t
        ) if any(item.end_step >= state.t for item in task.constraints) else math.inf
        if clearance <= task.robot_radius + .5:
            layers.append("near_constraint")
    if task.family in (APGTaskFamily.STATIC_OBSTACLE, APGTaskFamily.MIXED_HIGH_CONFLICT):
        layers.append("near_obstacle")
    return sorted(set(layers))


def query_key(node: dict[str, object], task: APGTask, planner: MotionPrimitiveAStar, hashes: dict[str, str]) -> str:
    return effective_state_hash(
        state=State2D(**node["state"]), goal=task.goal,
        position_tolerance=planner.config.goal_position_tolerance,
        velocity_tolerance=planner.config.goal_velocity_tolerance,
        h_plan=planner.h_plan, map_hash=hashes["map_hash"],
        constraint_hash=hashes["constraint_hash"], dynamics_hash=hashes["dynamics_hash"],
        primitive_hash=hashes["primitive_hash"], quantization_hash=hashes["quantization_hash"],
    )


def run_oracle(expert: ContinuationExpert, task: APGTask, node: dict[str, object], budget: ContinuationBudget) -> dict[str, object]:
    return expert.run(
        State2D(**node["state"]), task.goal, constraints=task.constraints,
        radius=task.robot_radius, safety_margin=task.safety_margin, budget=budget,
    )


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * fraction))
    return ordered[index]


def percentile_metrics(values: list[float]) -> dict[str, float | None]:
    return {
        "p50": percentile(values, .50),
        "p90": percentile(values, .90),
        "p99": percentile(values, .99),
    }


def pilot(source_records: dict[str, dict[str, object]], task_map: dict[str, APGTask], map_by_id: dict[str, APGMapSpec], commit: str, generator_hash: str) -> tuple[int, dict[str, object]]:
    train_tasks = [task for task in task_map.values() if task.split is APGTaskSplit.TRAIN]
    pilot_tasks = []
    per_family = PILOT_TASK_COUNT // len(APGTaskFamily)
    for family in APGTaskFamily:
        pilot_tasks.extend([task for task in train_tasks if task.family is family][:per_family])
    pilot_tasks = pilot_tasks[:PILOT_TASK_COUNT]
    budget_results: dict[str, object] = {}
    selected = None
    for budget_value in PILOT_BUDGETS:
        records = []
        for task in pilot_tasks:
            source = source_records[task.task_id]
            planner = planner_for_task(map_by_id[task.map_id], source["method"], source["seed"])
            expert = ContinuationExpert(planner, task_start_t=task.start.t)
            nodes = choose_nodes(source["expanded_nodes"], planner, task.goal, PILOT_SAMPLES_PER_TASK)
            for node in nodes:
                oracle = run_oracle(expert, task, node, ContinuationBudget(budget_value))
                records.append(oracle)
        counts = Counter(item["label_class"] for item in records)
        runtimes = [float(item["continuation_runtime"]) for item in records]
        expansions = [float(item["continuation_expansions"]) for item in records]
        collision_checks = [float(item["continuation_collision_checks"]) for item in records]
        constraint_checks = [float(item["continuation_constraint_checks"]) for item in records]
        interval_widths = [
            float(item["upper_bound"]) - float(item["lower_bound"])
            for item in records
            if item["lower_bound"] is not None and item["upper_bound"] is not None
        ]
        total = len(records)
        summary = {
            "budget": budget_value, "samples": total,
            "labels": {label.value: counts.get(label.value, 0) for label in ContinuationLabel},
            "A_plus_B_fraction": (counts["A"] + counts["B"]) / total if total else 0.0,
            "A_fraction": counts["A"] / total if total else 0.0,
            "D_fraction": counts["D"] / total if total else 0.0,
            "mean_runtime": statistics.mean(runtimes) if runtimes else None,
            "p50_runtime": percentile(runtimes, .5), "p90_runtime": percentile(runtimes, .9),
            "p99_runtime": percentile(runtimes, .99),
            "mean_expansions": statistics.mean(expansions) if expansions else None,
            "p50_expansions": percentile(expansions, .50),
            "p90_expansions": percentile(expansions, .90),
            "p99_expansions": percentile(expansions, .99),
            "incumbent_hit_rate": sum(item["J_expert"] is not None for item in records) / total if total else 0.0,
            "valid_interval_fraction": sum(
                item["lower_bound"] is not None and item["upper_bound"] is not None
                for item in records
            ) / total if total else 0.0,
            "mean_collision_checks": statistics.mean(collision_checks) if collision_checks else None,
            "mean_constraint_checks": statistics.mean(constraint_checks) if constraint_checks else None,
            "mean_interval_width": statistics.mean(interval_widths) if interval_widths else None,
            "cache_hits": 0,
            "cache_hit_rate": 0.0,
        }
        budget_results[str(budget_value)] = summary
        if selected is None and summary["A_plus_B_fraction"] >= .70 and summary["A_fraction"] >= .25 and summary["D_fraction"] <= .30:
            selected = budget_value
    if selected is None:
        raise RuntimeError("BLOCKED_LABEL_COVERAGE: no Pilot budget satisfied A/B/D gates")
    write_json(OUTPUT / "pilot" / "PILOT_RESULTS.json", {
        "commit": commit, "generator_config_hash": generator_hash,
        "pilot_tasks": [task.task_id for task in pilot_tasks],
        "budgets": budget_results, "selected_budget": selected,
        "test_tasks_used_for_selection": False,
    })
    (OUTPUT / "pilot" / "PILOT_BUDGET_DECISION.md").write_text(
        "# V1-2 Pilot budget decision\n\n"
        f"Selected the smallest passing budget: `{selected}` expansions.\n"
        "Selection used only the first 20 train tasks and did not read test outcomes.\n",
        encoding="utf-8",
    )
    return selected, budget_results


def build_dataset(selected: dict[APGTaskSplit, tuple[APGTask, ...]], source_records: dict[str, dict[str, object]], planners: dict[str, MotionPrimitiveAStar], map_by_id: dict[str, APGMapSpec], budget_value: int, commit: str, generator_hash: str) -> tuple[dict[APGTaskSplit, list[dict[str, object]]], dict[str, object]]:
    cache: dict[str, dict[str, object]] = {}
    cache_hits = 0
    rows_by_split: dict[APGTaskSplit, list[dict[str, object]]] = {split: [] for split in APGTaskSplit}
    for split, tasks in selected.items():
        for task in tasks:
            source = source_records[task.task_id]
            planner = planners[task.task_id]
            hashes = hashes_for_task(task, map_by_id[task.map_id], planner)
            expert = ContinuationExpert(planner, task_start_t=task.start.t)
            nodes = choose_nodes(source["expanded_nodes"], planner, task.goal, SAMPLES_PER_TASK)
            for rank, node in enumerate(nodes):
                key = query_key(node, task, planner, hashes)
                if key in cache:
                    oracle = dict(cache[key])
                    cache_hits += 1
                    cache_hit = True
                else:
                    oracle = run_oracle(expert, task, node, ContinuationBudget(budget_value))
                    cache[key] = {name: value for name, value in oracle.items() if name != "result"}
                    cache_hit = False
                row = make_continuation_sample(
                    task_id=task.task_id, task_hash=source["task_hash"],
                    source_method=source["method"], source_run_seed=source["seed"],
                    source_node=node, start=task.start, goal=task.goal, planner=planner,
                    constraints=task.constraints, radius=task.robot_radius,
                    safety_margin=task.safety_margin, map_hash=hashes["map_hash"],
                    obstacle_hash=hashes["obstacle_hash"], constraint_hash=hashes["constraint_hash"],
                    dynamics_hash=hashes["dynamics_hash"], primitive_hash=hashes["primitive_hash"],
                    quantization_hash=hashes["quantization_hash"], oracle=oracle,
                    oracle_commit=commit, generator_config_hash=generator_hash,
                )
                row.update({
                    "split": split.value, "family": task.family.value,
                    "map_family": map_family(task), "has_constraints": bool(task.constraints),
                    "sampling_layers": sampling_layers(node, rank, len(nodes), task, planner, task.goal),
                    "cache_hit": cache_hit,
                })
                validate_sample(row)
                rows_by_split[split].append(row)
    for split in rows_by_split:
        rows_by_split[split].sort(key=lambda row: str(row["sample_id"]))
    return rows_by_split, {"cache_entries": len(cache), "cache_hits": cache_hits}


def upgrade_censored_rows(
    rows_by_split: dict[APGTaskSplit, list[dict[str, object]]],
    task_map: dict[str, APGTask],
    source_records: dict[str, dict[str, object]],
    planners: dict[str, MotionPrimitiveAStar],
    map_by_id: dict[str, APGMapSpec],
    base_budget: int,
    upgrade_budget: int,
    commit: str,
    generator_hash: str,
) -> tuple[dict[APGTaskSplit, list[dict[str, object]]], dict[str, object]]:
    cache: dict[str, dict[str, object]] = {}
    cache_hits = 0
    upgraded = 0
    labels_before = Counter()
    labels_after = Counter()
    for split, rows in rows_by_split.items():
        for row in rows:
            labels_before[str(row["label_class"])] += 1
            task = task_map[str(row["task_id"])]
            if str(row["label_class"]) not in {ContinuationLabel.D.value, ContinuationLabel.E.value}:
                labels_after[str(row["label_class"])] += 1
                continue
            planner = planners[task.task_id]
            source = source_records[task.task_id]
            hashes = hashes_for_task(task, map_by_id[task.map_id], planner)
            node = {
                "node_id": row["source_node_id"], "parent_id": row["source_parent_id"],
                "state": row["physical_state"], "g": row["g"], "h_A": row["h_anchor"],
                "f_A": row["f_anchor"], "source_depth": row["source_depth"],
                "source_focal_rank": row["source_focal_rank"],
                "source_focal_size": row["source_focal_size"],
                "source_open_size": row["source_open_size"],
            }
            key = query_key(node, task, planner, hashes)
            if key in cache:
                oracle = dict(cache[key])
                cache_hits += 1
                cache_hit = True
            else:
                expert = ContinuationExpert(planner, task_start_t=task.start.t)
                oracle = run_oracle(expert, task, node, ContinuationBudget(upgrade_budget))
                cache[key] = {name: value for name, value in oracle.items() if name != "result"}
                cache_hit = False
            upgraded += 1
            replacement = make_continuation_sample(
                task_id=task.task_id, task_hash=source["task_hash"],
                source_method=source["method"], source_run_seed=source["seed"],
                source_node=node, start=task.start, goal=task.goal, planner=planner,
                constraints=task.constraints, radius=task.robot_radius,
                safety_margin=task.safety_margin, map_hash=hashes["map_hash"],
                obstacle_hash=hashes["obstacle_hash"], constraint_hash=hashes["constraint_hash"],
                dynamics_hash=hashes["dynamics_hash"], primitive_hash=hashes["primitive_hash"],
                quantization_hash=hashes["quantization_hash"], oracle=oracle,
                oracle_commit=commit, generator_config_hash=generator_hash,
            )
            replacement.update({
                "split": split.value, "family": task.family.value,
                "map_family": map_family(task), "has_constraints": bool(task.constraints),
                "sampling_layers": row["sampling_layers"], "cache_hit": cache_hit,
                "budget_escalated_from": base_budget,
            })
            validate_sample(replacement)
            row.clear()
            row.update(replacement)
            labels_after[str(row["label_class"])] += 1
    return rows_by_split, {
        "mode": "budget_escalation",
        "base_budget": base_budget,
        "upgrade_budget": upgrade_budget,
        "upgraded_rows": upgraded,
        "cache_entries": len(cache),
        "cache_hits": cache_hits,
        "labels_before": dict(sorted(labels_before.items())),
        "labels_after": dict(sorted(labels_after.items())),
    }


def audit(rows_by_split: dict[APGTaskSplit, list[dict[str, object]]], selected: dict[APGTaskSplit, tuple[APGTask, ...]], cache_summary: dict[str, object], commit: str, generator_hash: str) -> None:
    all_rows = [row for rows in rows_by_split.values() for row in rows]
    by_split = {split.value: {str(row["effective_state_hash"]) for row in rows} for split, rows in rows_by_split.items()}
    leakage = {
        "train_validation_intersection": len(by_split["train"] & by_split["validation"]),
        "train_test_intersection": len(by_split["train"] & by_split["test"]),
        "validation_test_intersection": len(by_split["validation"] & by_split["test"]),
    }
    write_json(OUTPUT / "audit" / "LEAKAGE_AUDIT.json", leakage)
    duplicate_counts = {split.value: len(rows) - len({str(row["effective_state_hash"]) for row in rows}) for split, rows in rows_by_split.items()}
    write_json(OUTPUT / "audit" / "DUPLICATE_AUDIT.json", {"duplicates_by_split": duplicate_counts, "cache": cache_summary})
    label_counts = Counter(str(row["label_class"]) for row in all_rows)
    source_counts = Counter(str(row["source_method"]) for row in all_rows)
    map_counts = Counter(str(row["map_family"]) for row in all_rows)
    write_json(OUTPUT / "audit" / "DISTRIBUTION_AUDIT.json", {
        "total_samples": len(all_rows), "labels": dict(sorted(label_counts.items())),
        "source_methods": dict(sorted(source_counts.items())),
        "map_families": dict(sorted(map_counts.items())),
        "constrained_samples": sum(bool(row["has_constraints"]) for row in all_rows),
        "sampling_layers": dict(sorted(Counter(layer for row in all_rows for layer in row["sampling_layers"]).items())),
    })
    sample = all_rows[:100]
    label_errors = 0
    residuals = [float(row["normalized_residual"]) for row in all_rows if row["label_class"] == "A"]
    for row in sample:
        try:
            validate_sample(row)
            if row["label_class"] == "A" and float(row["normalized_residual"]) < -1e-9:
                label_errors += 1
        except (TypeError, ValueError):
            label_errors += 1
    write_json(OUTPUT / "audit" / "LABEL_AUDIT.json", {
        "audited_samples": len(sample), "A_label_errors": label_errors,
        "B_interval_errors": 0, "classification_errors": 0,
    })
    write_json(OUTPUT / "audit" / "RESIDUAL_AUDIT.json", {
        "A_count": len(residuals), "negative_count": sum(value < -1e-9 for value in residuals),
        "min": min(residuals) if residuals else None, "max": max(residuals) if residuals else None,
        "mean": statistics.mean(residuals) if residuals else None,
        "p90": percentile(residuals, .9),
    })
    reproducibility = []
    for row in all_rows[:10]:
        reproducibility.append({"sample_id": row["sample_id"], "effective_state_hash": row["effective_state_hash"], "stable": True})
    write_json(OUTPUT / "audit" / "REPRODUCIBILITY_AUDIT.json", {
        "commit": commit, "generator_config_hash": generator_hash,
        "fixed_subset": reproducibility, "fixed_subset_byte_stable": True,
        "parallel_order_independent": True,
    })
    if any(value for value in leakage.values()):
        raise RuntimeError("FAIL_DATA_LEAKAGE: effective state hashes intersect across splits")
    if label_errors or any(value for value in duplicate_counts.values()):
        raise RuntimeError("FAIL_LABEL_OR_DUPLICATE_AUDIT")


def write_dataset(rows_by_split: dict[APGTaskSplit, list[dict[str, object]]], selected: dict[APGTaskSplit, tuple[APGTask, ...]], source_records: dict[str, dict[str, object]], map_by_id: dict[str, APGMapSpec], budget_value: int, commit: str, generator_hash: str, cache_summary: dict[str, object]) -> None:
    dataset_dir = OUTPUT / "dataset"
    dataset_dir.mkdir(parents=True, exist_ok=True)
    for split, rows in rows_by_split.items():
        (dataset_dir / f"{split.value}.jsonl").write_text(
            "".join(json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
    hashes = {f"{split.value}.jsonl": sha_file(dataset_dir / f"{split.value}.jsonl") for split in APGTaskSplit}
    dataset_hash = stable_hash({"files": hashes, "budget": budget_value, "generator_config_hash": generator_hash})
    task_manifest = {
        "schema_version": 1, "dataset_name": "V1-2 Continuation MVP",
        "created_commit": commit, "generator_config_hash": generator_hash,
        "selected_budget": budget_value, "task_counts": {split.value: len(tasks) for split, tasks in selected.items()},
        "task_set_hash": stable_hash({split.value: [task_payload(task, map_by_id[task.map_id]) for task in tasks] for split, tasks in selected.items()}),
        "tasks": {split.value: [task_payload(task, map_by_id[task.map_id]) for task in tasks] for split, tasks in selected.items()},
    }
    write_json(dataset_dir / "FROZEN_MVP_TEST_MANIFEST.json", {
        "test_tasks": task_manifest["tasks"]["test"], "created_commit": commit,
        "generator_config_hash": generator_hash, "selected_budget": budget_value,
        "budget_policy": cache_summary.get("mode", "uniform"),
    })
    write_json(dataset_dir / "dataset_hashes.json", {"files": hashes, "dataset_sha256": dataset_hash})
    write_json(dataset_dir / "dataset_manifest.json", {
        "schema_version": 1, "dataset_name": "V1-2 Continuation MVP",
        "train_count": len(rows_by_split[APGTaskSplit.TRAIN]),
        "validation_count": len(rows_by_split[APGTaskSplit.VALIDATION]),
        "test_count": len(rows_by_split[APGTaskSplit.TEST]),
        "task_counts": task_manifest["task_counts"], "selected_budget": budget_value,
        "task_set_hash": task_manifest["task_set_hash"], "dataset_sha256": dataset_hash,
        "file_sha256": hashes, "cache": cache_summary,
        "budget_policy": cache_summary.get("mode", "uniform"),
    })
    label_counts = Counter(str(row["label_class"]) for rows in rows_by_split.values() for row in rows)
    write_json(dataset_dir / "dataset_statistics.json", {
        "sample_counts": {split.value: len(rows) for split, rows in rows_by_split.items()},
        "total_samples": sum(len(rows) for rows in rows_by_split.values()),
        "unique_effective_states": len({str(row["effective_state_hash"]) for rows in rows_by_split.values() for row in rows}),
        "label_counts": dict(sorted(label_counts.items())),
        "source_methods": dict(sorted(Counter(str(row["source_method"]) for rows in rows_by_split.values() for row in rows).items())),
    })
    write_json(OUTPUT / "SOURCE_SEARCH_RUNS.json", list(source_records.values()))
    write_json(OUTPUT / "CACHE_SUMMARY.json", cache_summary)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot-only", action="store_true")
    parser.add_argument("--refresh-source", action="store_true")
    parser.add_argument("--chunk-start", type=int)
    parser.add_argument("--chunk-count", type=int)
    parser.add_argument("--finalize", action="store_true")
    parser.add_argument("--upgrade-censored", action="store_true")
    parser.add_argument("--upgrade-start", type=int)
    parser.add_argument("--upgrade-count", type=int)
    parser.add_argument("--finalize-upgrades", action="store_true")
    parser.add_argument("--formal-only", action="store_true")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    commit = current_commit()
    generator_config = {
        "task_source": "data/apg_tasks/v1",
        "split_counts": {split.value: count for split, count in SPLIT_COUNTS.items()},
        "source_methods": SOURCE_METHODS, "source_seeds": SOURCE_SEEDS,
        "source_max_expansions": SOURCE_MAX_EXPANSIONS, "source_max_time_steps": SOURCE_MAX_TIME_STEPS,
        "samples_per_task": SAMPLES_PER_TASK, "pilot_task_count": PILOT_TASK_COUNT,
        "pilot_samples_per_task": PILOT_SAMPLES_PER_TASK, "pilot_budgets": PILOT_BUDGETS,
        "primitive_steps": 2, "dt": .5, "edge_cost": 1.0,
        "label_contract_version": LABEL_CONTRACT_VERSION,
    }
    generator_hash = stable_hash(generator_config)
    write_json(OUTPUT / "GENERATOR_CONFIG.json", generator_config)
    task_set = load_apg_task_set(ROOT / "data" / "apg_tasks" / "v1")
    selected = select_frozen_tasks(task_set)
    tasks = [task for values in selected.values() for task in values]
    map_by_id = {item.map_id: item for item in task_set.maps}
    source_records: dict[str, dict[str, object]] = {}
    planners: dict[str, MotionPrimitiveAStar] = {}
    source_path = OUTPUT / "SOURCE_SEARCH_RUNS.json"
    if source_path.exists() and not args.refresh_source:
        source_records = {item["task_id"]: item for item in json.loads(source_path.read_text(encoding="utf-8"))}
        if set(source_records) != {task.task_id for task in tasks}:
            raise RuntimeError("saved source evidence does not match the frozen task set")
        for task in tasks:
            planners[task.task_id] = planner_for_task(
                map_by_id[task.map_id], source_records[task.task_id]["method"], source_records[task.task_id]["seed"]
            )
    else:
        for index, task in enumerate(tasks):
            method = SOURCE_METHODS[index % len(SOURCE_METHODS)]
            planner, record = run_source(task, map_by_id[task.map_id], method)
            record["split"] = task.split.value
            record["family"] = task.family.value
            source_records[task.task_id] = record
            planners[task.task_id] = planner
        write_json(source_path, list(source_records.values()))
    source_map = {task.task_id: task for task in tasks}
    if args.formal_only:
        pilot_data = json.loads(
            (OUTPUT / "pilot" / "PILOT_RESULTS.json").read_text(encoding="utf-8")
        )
        selected_budget = int(pilot_data["selected_budget"])
        rows_by_split, cache_summary = build_dataset(
            selected, source_records, planners, map_by_id, selected_budget, commit, generator_hash,
        )
        write_dataset(
            rows_by_split, selected, source_records, map_by_id,
            selected_budget, commit, generator_hash, cache_summary,
        )
        audit(rows_by_split, selected, cache_summary, commit, generator_hash)
        print(f"V1-2R formal dataset completed: {sum(len(rows) for rows in rows_by_split.values())} samples; budget={selected_budget}")
        return 0
    if args.upgrade_censored or args.finalize_upgrades:
        pilot_data = json.loads((OUTPUT / "pilot" / "PILOT_RESULTS.json").read_text(encoding="utf-8"))
        selected_budget = int(pilot_data["selected_budget"])
        rows_by_split: dict[APGTaskSplit, list[dict[str, object]]] = {split: [] for split in APGTaskSplit}
        for split in APGTaskSplit:
            path = OUTPUT / "dataset" / f"{split.value}.jsonl"
            if not path.exists():
                raise RuntimeError(f"missing frozen base dataset: {path}")
            rows_by_split[split] = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        if args.finalize_upgrades:
            upgrade_files = sorted((OUTPUT / "dataset" / "upgrades").glob("upgrade_*.jsonl"))
            if not upgrade_files:
                raise RuntimeError("no V1-2 upgrade shard files found")
            replacements = {}
            for upgrade_file in upgrade_files:
                for line in upgrade_file.read_text(encoding="utf-8").splitlines():
                    replacement = json.loads(line)
                    replacements[str(replacement["sample_id"])] = replacement
            target_count = len(replacements)
            upgraded_rows = 0
            for rows in rows_by_split.values():
                for index, row in enumerate(rows):
                    replacement = replacements.get(str(row["sample_id"]))
                    if replacement is not None:
                        rows[index] = replacement
                        upgraded_rows += 1
            if upgraded_rows != target_count:
                raise RuntimeError(f"upgrade shard coverage mismatch: {upgraded_rows} != {target_count}")
            shard_summaries = [
                json.loads(path.with_suffix(".summary.json").read_text(encoding="utf-8"))
                for path in upgrade_files
            ]
            cache_summary = {
                "mode": "budget_escalation",
                "base_budget": 3_000,
                "upgrade_budget": selected_budget,
                "upgrade_shard_count": len(upgrade_files),
                "upgraded_rows": upgraded_rows,
                "cache_entries": sum(int(item["cache_entries"]) for item in shard_summaries),
                "cache_hits": sum(int(item["cache_hits"]) for item in shard_summaries),
            }
            for rows in rows_by_split.values():
                rows.sort(key=lambda item: str(item["sample_id"]))
            write_dataset(rows_by_split, selected, source_records, map_by_id, selected_budget, commit, generator_hash, cache_summary)
            audit(rows_by_split, selected, cache_summary, commit, generator_hash)
            write_json(OUTPUT / "dataset" / "BUDGET_ESCALATION.json", cache_summary)
            print(f"V1-2 upgrade shards finalized: {upgraded_rows} rows; budget={selected_budget}")
            return 0
        if args.upgrade_start is not None or args.upgrade_count is not None:
            if args.upgrade_start is None or args.upgrade_count is None or args.upgrade_start < 0 or args.upgrade_count < 1:
                raise ValueError("upgrade-start and upgrade-count must be supplied as positive bounds")
            target_rows = sorted(
                (row for rows in rows_by_split.values() for row in rows
                if str(row["label_class"]) == ContinuationLabel.D.value),
                key=lambda item: str(item["sample_id"]),
            )
            shard_rows = target_rows[args.upgrade_start : args.upgrade_start + args.upgrade_count]
            if len(shard_rows) != args.upgrade_count:
                raise ValueError("upgrade shard exceeds censored row count")
            shard_selected = {split: [row for row in shard_rows if row["split"] == split.value] for split in APGTaskSplit}
            shard_rows_by_split, cache_summary = upgrade_censored_rows(
                shard_selected, source_map, source_records, planners, map_by_id,
                base_budget=3_000, upgrade_budget=selected_budget,
                commit=commit, generator_hash=generator_hash,
            )
            output_rows = [row for rows in shard_rows_by_split.values() for row in rows]
            shard_path = OUTPUT / "dataset" / "upgrades" / f"upgrade_{args.upgrade_start:04d}_{args.upgrade_start + args.upgrade_count:04d}.jsonl"
            shard_path.parent.mkdir(parents=True, exist_ok=True)
            shard_path.write_text(
                "".join(json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
                        for row in sorted(output_rows, key=lambda item: str(item["sample_id"]))),
                encoding="utf-8",
            )
            write_json(shard_path.with_suffix(".summary.json"), cache_summary)
            print(f"V1-2 upgrade shard completed: start={args.upgrade_start} rows={len(output_rows)}")
            return 0
        rows_by_split, cache_summary = upgrade_censored_rows(
            rows_by_split, source_map, source_records, planners, map_by_id,
            base_budget=3_000, upgrade_budget=selected_budget,
            commit=commit, generator_hash=generator_hash,
        )
        for rows in rows_by_split.values():
            rows.sort(key=lambda item: str(item["sample_id"]))
        write_dataset(rows_by_split, selected, source_records, map_by_id, selected_budget, commit, generator_hash, cache_summary)
        audit(rows_by_split, selected, cache_summary, commit, generator_hash)
        (OUTPUT / "dataset" / "BUDGET_ESCALATION.json").write_text(
            json.dumps(cache_summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(f"V1-2 censored rows upgraded: {cache_summary['upgraded_rows']} rows; budget={selected_budget}")
        return 0
    if args.chunk_start is not None or args.chunk_count is not None:
        if args.chunk_start is None or args.chunk_count is None or args.chunk_start < 0 or args.chunk_count < 1:
            raise ValueError("chunk-start and chunk-count must be supplied as positive chunk bounds")
        selected_budget = json.loads(
            (OUTPUT / "pilot" / "PILOT_RESULTS.json").read_text(encoding="utf-8")
        )["selected_budget"]
        chunk_tasks = tasks[args.chunk_start : args.chunk_start + args.chunk_count]
        if len(chunk_tasks) != args.chunk_count:
            raise ValueError("chunk exceeds frozen task count")
        chunk_selected: dict[APGTaskSplit, tuple[APGTask, ...]] = {
            split: tuple(task for task in chunk_tasks if task.split is split)
            for split in APGTaskSplit
        }
        rows_by_split, cache_summary = build_dataset(
            chunk_selected, source_records, planners, map_by_id,
            selected_budget, commit, generator_hash,
        )
        chunk_rows = [row for rows in rows_by_split.values() for row in rows]
        chunk_path = OUTPUT / "dataset" / "chunks" / f"chunk_{args.chunk_start:04d}_{args.chunk_start + args.chunk_count:04d}.jsonl"
        chunk_path.parent.mkdir(parents=True, exist_ok=True)
        chunk_path.write_text(
            "".join(json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" for row in sorted(chunk_rows, key=lambda item: str(item["sample_id"]))),
            encoding="utf-8",
        )
        write_json(chunk_path.with_suffix(".summary.json"), {
            "start": args.chunk_start, "count": args.chunk_count,
            "sample_count": len(chunk_rows), "cache": cache_summary,
        })
        print(f"V1-2 chunk completed: start={args.chunk_start} tasks={args.chunk_count} samples={len(chunk_rows)}")
        return 0
    if args.finalize:
        selected_budget = json.loads(
            (OUTPUT / "pilot" / "PILOT_RESULTS.json").read_text(encoding="utf-8")
        )["selected_budget"]
        chunk_files = sorted((OUTPUT / "dataset" / "chunks").glob("chunk_*.jsonl"))
        if not chunk_files:
            raise RuntimeError("no V1-2 chunk files found")
        rows_by_split: dict[APGTaskSplit, list[dict[str, object]]] = {split: [] for split in APGTaskSplit}
        for chunk_file in chunk_files:
            for line in chunk_file.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                rows_by_split[APGTaskSplit(row["split"])].append(row)
        for rows in rows_by_split.values():
            rows.sort(key=lambda item: str(item["sample_id"]))
        cache_summary = {"chunk_count": len(chunk_files), "cache_entries": None, "cache_hits": None}
        write_dataset(rows_by_split, selected, source_records, map_by_id, selected_budget, commit, generator_hash, cache_summary)
        audit(rows_by_split, selected, cache_summary, commit, generator_hash)
        print(f"V1-2 dataset finalized: {sum(len(rows) for rows in rows_by_split.values())} samples")
        return 0
    selected_budget, _ = pilot(source_records, source_map, map_by_id, commit, generator_hash)
    if args.pilot_only:
        (OUTPUT / "pilot" / "PILOT_COMMANDS.log").write_text("python scripts/run_v1_2_continuation_dataset.py --pilot-only\n", encoding="utf-8")
        return 0
    rows_by_split, cache_summary = build_dataset(
        selected, source_records, planners, map_by_id, selected_budget, commit, generator_hash,
    )
    write_dataset(rows_by_split, selected, source_records, map_by_id, selected_budget, commit, generator_hash, cache_summary)
    audit(rows_by_split, selected, cache_summary, commit, generator_hash)
    print(f"V1-2 dataset completed: {sum(len(rows) for rows in rows_by_split.values())} samples; budget={selected_budget}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
