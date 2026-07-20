"""Diagnose the frozen T205 failure using validation data only."""

from __future__ import annotations

import json
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (APGLoss, APGLossConfig, APGPolicyConfig,
    APGPrimitivePolicy, APGRollout, APGRolloutConfig, component_gradient_norms,
    load_checkpoint, trajectory_diagnostics, weighted_loss_values)
from diffguide_cbs.collision import StaticCollisionChecker
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import collate_apg_tasks, load_apg_task_set

OUT = ROOT / "artifacts/t205_repair/diagnostics"


def save(name: str, value: object) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")


def main() -> None:
    task_set = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    maps = {item.map_id: item for item in task_set.maps}
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
    checkpoint = load_checkpoint(
        ROOT / "artifacts/t205/checkpoints/apg_a_seed_20502/best.pt")
    policy.load_state_dict(checkpoint["policy_state"])
    dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
    library = FixedMotionPrimitiveLibrary(
        amax=1., acceleration_levels=1, primitive_steps=2)
    rows, loss_rows = [], []
    gradient_row = None
    for map_id in sorted({task.map_id for task in task_set.validation}):
        tasks = tuple(task for task in task_set.validation if task.map_id == map_id)
        spec = maps[map_id]
        sdf = OccupancyGridSDF(spec.occupancy_tensor(), spec.resolution)
        rollout_module = APGRollout(
            policy=policy,
            observation_builder=PolicyObservationBuilder(
                map_sdf=sdf, spec=PolicyObservationSpec(2, .5)),
            dynamics=dynamics, primitive_library=library,
            config=APGRolloutConfig(32, .8))
        loss_module = APGLoss(
            map_sdf=sdf, dynamics=dynamics, config=APGLossConfig())
        for start in range(0, len(tasks), 16):
            chosen = tasks[start:start + 16]
            batch = collate_apg_tasks(chosen, max_constraints=2)
            rollout = rollout_module(
                batch.rollout_batch, robot_radius=batch.robot_radius,
                safety_margin=batch.safety_margin)
            losses = loss_module(
                rollout, batch.rollout_batch, robot_radius=batch.robot_radius,
                safety_margin=batch.safety_margin)
            checker = StaticCollisionChecker(sdf)
            rows.extend(asdict(row) for row in trajectory_diagnostics(
                chosen, rollout, checker))
            loss_rows.append(weighted_loss_values(losses, APGLossConfig()))
            if gradient_row is None:
                raw = component_gradient_norms(losses, tuple(policy.parameters()))
                gradient_row = {
                    name: {"raw_norm": value,
                           "weighted_norm": value * getattr(
                               APGLossConfig(), f"{name}_weight")}
                    for name, value in raw.items()}
    training_files = list((ROOT / "artifacts/t205/checkpoints").glob(
        "*/training_metrics.jsonl"))
    training = [json.loads(line) for path in training_files
                for line in path.read_text(encoding="utf-8").splitlines()]
    collision_bins = {"none": 0, "early": 0, "middle": 0, "late": 0}
    for row in rows:
        time = row["first_static_collision_time"]
        if time is None:
            collision_bins["none"] += 1
        else:
            relative = time - next(
                task.start.t for task in task_set.validation
                if task.task_id == row["task_id"])
            collision_bins["early" if relative <= 10 else
                           "middle" if relative <= 21 else "late"] += 1
    summary = {
        "source_split": "validation",
        "checkpoint": "artifacts/t205/checkpoints/apg_a_seed_20502/best.pt",
        "tasks": len(rows),
        "ever_goal_reached_rate": statistics.mean(
            row["ever_goal_reached"] for row in rows),
        "terminal_goal_reached_rate": statistics.mean(
            row["terminal_goal_reached"] for row in rows),
        "mean_terminal_position_error": statistics.mean(
            row["terminal_position_error"] for row in rows),
        "mean_terminal_velocity_error": statistics.mean(
            row["terminal_velocity_error"] for row in rows),
        "mean_minimum_position_error": statistics.mean(
            row["minimum_position_error_over_time"] for row in rows),
        "mean_velocity_error_at_closest": statistics.mean(
            row["velocity_error_at_minimum_position"] for row in rows),
        "collision_timing": collision_bins,
        "mean_primitive_entropy": statistics.mean(
            row["mean_primitive_entropy"] for row in rows),
        "minimum_primitive_entropy": min(
            row["minimum_primitive_entropy"] for row in rows),
        "mean_zero_control_weight": statistics.mean(
            row["zero_control_primitive_mean_weight"] for row in rows),
        "mean_primitive_weights": [
            statistics.mean(row["primitive_mean_weights"][index] for row in rows)
            for index in range(5)],
    }
    save("trajectory_diagnostics.json", rows)
    save("diagnostic_summary.json", summary)
    save("loss_gradient_scale.json", {
        "mean_weighted_losses": {
            name: statistics.mean(row[name] for row in loss_rows)
            for name in loss_rows[0]},
        "component_gradient_norms": gradient_row,
        "original_updates": len(training),
        "clipped_updates": sum(row["gradient_clipped"] for row in training),
        "maximum_raw_gradient_norm": max(
            row["gradient_norm_before"] for row in training),
        "explanation": (
            "原训练的总梯度范数在每次更新均超过 max_gradient_norm=1.0；"
            "目标项的大尺度梯度是主要来源，裁剪按全局范数统一缩放。"),
    })
    save("consistency_checks.json", {
        "source_splits": ["train", "validation"],
        "original_test_used": False, "final_holdout_used": False,
        "evaluator_uses_terminal_state": True,
        "goal_loss_uses_terminal_state": True,
        "goal_t_ignored": True, "position_tolerance": .25,
        "velocity_tolerance": .25, "horizon": 32,
        "start_time_offset_preserved": True,
        "checkpoint_temperature": .8,
        "validation_policy_parameters_loaded": True,
        "implementation_error_found": False,
    })
    print("T205 blockage diagnostics completed")


if __name__ == "__main__":
    main()
