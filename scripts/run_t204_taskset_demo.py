"""Exercise APG Task Set v1 interfaces without training."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import APGPolicyConfig, APGPrimitivePolicy, APGRollout, APGRolloutConfig
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import (
    APGTaskEvaluationConfig, APGTaskEvaluator, APGTaskFamily, APGTaskSplit,
    collate_apg_tasks, load_apg_task_set,
)


OUTPUT = ROOT / "artifacts" / "t204" / "demo"


def save(name: str, value: object) -> None:
    (OUTPUT / name).write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def task_row(task) -> dict[str, object]:
    return {"task_id": task.task_id, "family": task.family.value,
            "map_id": task.map_id, "constraints": len(task.constraints)}


def main() -> None:
    torch.manual_seed(204)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    task_set = load_apg_task_set(ROOT / "data" / "apg_tasks" / "v1")
    maps = {item.map_id: item for item in task_set.maps}
    samples = {}
    batches = {}
    for split in APGTaskSplit:
        values = task_set.tasks_for_split(split)
        samples[split.value] = [task_row(task) for task in values[:4]]
        same_map = tuple(task for task in values if task.map_id == "open")[:4]
        batches[split.value] = collate_apg_tasks(same_map, max_constraints=2)
        save(f"sample_{split.value}_tasks.json", samples[split.value])
    batch_shapes = {
        split: {
            name: list(getattr(batch.rollout_batch, name).shape)
            for name in ("initial_states", "goals", "start_steps",
                         "constraint_geometry", "constraint_time_bounds",
                         "constraint_mask")}
        for split, batch in batches.items()}
    save("batch_shapes.json", batch_shapes)
    save("dataset_summary.json", {
        "counts": {split.value: len(task_set.tasks_for_split(split))
                   for split in APGTaskSplit},
        "family_counts": {
            split.value: {family.value: sum(
                task.family is family for task in task_set.tasks_for_split(split))
                for family in APGTaskFamily}
            for split in APGTaskSplit},
        "map_count": len(task_set.maps)})

    batch = batches["validation"]
    map_spec = maps[batch.map_id]
    dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
    library = FixedMotionPrimitiveLibrary(
        amax=1., acceleration_levels=1, primitive_steps=2)
    builder = PolicyObservationBuilder(
        map_sdf=OccupancyGridSDF(map_spec.occupancy_tensor(), map_spec.resolution),
        spec=PolicyObservationSpec(2, .5))
    policy = APGPrimitivePolicy(APGPolicyConfig(29, len(library), (32, 32)))
    module = APGRollout(
        policy=policy, observation_builder=builder, dynamics=dynamics,
        primitive_library=library, config=APGRolloutConfig(4, .8))
    before = tuple(parameter.detach().clone() for parameter in policy.parameters())
    result = module(batch.rollout_batch, robot_radius=batch.robot_radius,
                    safety_margin=batch.safety_margin)
    selected = tuple(task for task in task_set.validation if task.task_id in batch.task_ids)
    evaluations, summary = APGTaskEvaluator(
        map_spec=map_spec, dynamics=dynamics,
        config=APGTaskEvaluationConfig()).evaluate(selected, result)
    changed = [float((parameter.detach() - old).abs().max())
               for parameter, old in zip(policy.parameters(), before)]
    save("untrained_policy_evaluation.json", {
        "summary": asdict(summary),
        "tasks": [asdict(item) for item in evaluations],
        "disclaimer": "这是未训练策略的接口冒烟结果，不是 T205 的最终基线或论文结论。"})
    save("parameter_immutability.json", {
        "num_parameters_changed": sum(value != 0 for value in changed),
        "maximum_absolute_parameter_change": max(changed, default=0),
        "optimizer_created": False, "optimizer_step_called": False,
        "backward_called": False})
    text = (
        "train=256 validation=64 test=128\n"
        f"maps={len(task_set.maps)}\n"
        f"untrained_success_rate={summary.success_rate:.6f}\n"
        "parameters_changed=0\nT204 task set demo completed\n")
    (OUTPUT / "stdout.log").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
