"""Record validation-only diagnostics for every repair checkpoint."""

from __future__ import annotations

import json
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (APGPolicyConfig, APGPrimitivePolicy, APGRollout,
    APGRolloutConfig, load_checkpoint, trajectory_diagnostics)
from diffguide_cbs.collision import StaticCollisionChecker
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import collate_apg_tasks, load_apg_task_set


def main() -> None:
    task_set = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    maps = {item.map_id: item for item in task_set.maps}
    dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
    library = FixedMotionPrimitiveLibrary(
        amax=1., acceleration_levels=1, primitive_steps=2)
    for directory in sorted((ROOT / "artifacts/t205_repair/checkpoints").iterdir()):
        if not directory.is_dir():
            continue
        checkpoint = load_checkpoint(directory / "best.pt")
        policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
        policy.load_state_dict(checkpoint["policy_state"])
        temperature = checkpoint["metadata"]["training_config"]["temperature"]
        rows = []
        with torch.no_grad():
            for map_id in sorted({task.map_id for task in task_set.validation}):
                tasks = tuple(task for task in task_set.validation
                              if task.map_id == map_id)
                sdf = OccupancyGridSDF(
                    maps[map_id].occupancy_tensor(), maps[map_id].resolution)
                module = APGRollout(policy=policy,
                    observation_builder=PolicyObservationBuilder(
                        map_sdf=sdf, spec=PolicyObservationSpec(2, .5)),
                    dynamics=dynamics, primitive_library=library,
                    config=APGRolloutConfig(32, temperature))
                for start in range(0, len(tasks), 16):
                    chosen = tasks[start:start + 16]
                    batch = collate_apg_tasks(chosen, max_constraints=2)
                    rollout = module(batch.rollout_batch,
                        robot_radius=batch.robot_radius,
                        safety_margin=batch.safety_margin)
                    rows.extend(asdict(value) for value in trajectory_diagnostics(
                        chosen, rollout, StaticCollisionChecker(sdf)))
        collision = {"none": 0, "early": 0, "middle": 0, "late": 0}
        starts = {task.task_id: task.start.t for task in task_set.validation}
        for row in rows:
            time = row["first_static_collision_time"]
            key = "none" if time is None else (
                "early" if time - starts[row["task_id"]] <= 10 else
                "middle" if time - starts[row["task_id"]] <= 21 else "late")
            collision[key] += 1
        summary = {
            "source_split": "validation",
            "ever_goal_reached_rate": statistics.mean(
                row["ever_goal_reached"] for row in rows),
            "terminal_goal_reached_rate": statistics.mean(
                row["terminal_goal_reached"] for row in rows),
            "collision_timing": collision,
            "mean_primitive_entropy": statistics.mean(
                row["mean_primitive_entropy"] for row in rows),
            "minimum_primitive_entropy": min(
                row["minimum_primitive_entropy"] for row in rows),
            "mean_zero_control_weight": statistics.mean(
                row["zero_control_primitive_mean_weight"] for row in rows),
            "mean_primitive_weights": [
                statistics.mean(row["primitive_mean_weights"][i] for row in rows)
                for i in range(5)],
            "mean_acceleration_norm": statistics.mean(
                row["mean_acceleration_norm"] for row in rows),
            "maximum_acceleration_norm": max(
                row["maximum_acceleration_norm"] for row in rows),
        }
        (directory / "trajectory_diagnostics.json").write_text(
            json.dumps(rows, indent=2, sort_keys=True) + "\n")
        (directory / "trajectory_diagnostic_summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print("repair-run validation diagnostics completed")


if __name__ == "__main__":
    main()
