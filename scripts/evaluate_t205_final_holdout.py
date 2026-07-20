"""One-shot evaluation of the frozen T205 repair selection."""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (APGPolicyConfig, APGPrimitivePolicy, APGRollout,
    APGRolloutConfig, RandomPrimitiveBaselineConfig, evaluate_random_baseline,
    load_checkpoint)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import (APGTaskEvaluationConfig, APGTaskEvaluator,
    APGTaskFamily, collate_apg_tasks, load_apg_task_set)

ART = ROOT / "artifacts/t205_repair"


def save(name: str, value: object) -> None:
    path = ART / "holdout" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def evaluate(path: Path, tasks, maps, dynamics, library, temperature):
    checkpoint = load_checkpoint(path)
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
    policy.load_state_dict(checkpoint["policy_state"])
    before = tuple(value.detach().clone() for value in policy.parameters())
    rows = []
    with torch.no_grad():
        for map_id in sorted({task.map_id for task in tasks}):
            group = tuple(task for task in tasks if task.map_id == map_id)
            spec = maps[map_id]
            sdf = OccupancyGridSDF(spec.occupancy_tensor(), spec.resolution)
            module = APGRollout(policy=policy,
                observation_builder=PolicyObservationBuilder(
                    map_sdf=sdf, spec=PolicyObservationSpec(2, .5)),
                dynamics=dynamics, primitive_library=library,
                config=APGRolloutConfig(32, temperature))
            evaluator = APGTaskEvaluator(
                map_spec=spec, dynamics=dynamics,
                config=APGTaskEvaluationConfig())
            for start in range(0, len(group), 16):
                chosen = group[start:start + 16]
                batch = collate_apg_tasks(chosen, max_constraints=2)
                rollout = module(batch.rollout_batch,
                    robot_radius=batch.robot_radius,
                    safety_margin=batch.safety_margin)
                evaluated, _ = evaluator.evaluate(chosen, rollout)
                rows.extend(evaluated)
    assert all(torch.equal(left, right) for left, right in
               zip(before, policy.parameters()))
    by_id = {task.task_id: task.family.value for task in tasks}
    return {
        "seed": checkpoint["metadata"]["seed"],
        "success_rate": statistics.mean(row.success for row in rows),
        "goal_reach_rate": statistics.mean(row.goal_reached for row in rows),
        "static_violation_rate": statistics.mean(not row.static_valid for row in rows),
        "space_time_violation_rate": statistics.mean(
            not row.space_time_valid for row in rows),
        "parameters_unchanged": True,
        "family_success_rates": {
            family.value: statistics.mean(
                row.success for row in rows
                if by_id[row.task_id] == family.value)
            for family in APGTaskFamily},
    }


def main() -> None:
    sentinel = ART / "holdout/final_evaluation_status.json"
    if sentinel.exists():
        raise FileExistsError("final holdout has already been evaluated")
    gate = json.loads((ART / "validation_gate.json").read_text())
    if not gate["passed"]:
        raise RuntimeError("validation gate did not pass")
    freeze = json.loads((ART / "holdout/freeze_status.json").read_text())
    if not freeze["frozen_before_repair_training"] or freeze["policy_evaluated"]:
        raise RuntimeError("final holdout was not frozen in a clean state")
    selection = json.loads((ART / "selected_candidate.json").read_text())
    checkpoints = json.loads((ART / "selected_checkpoints.json").read_text())
    task_set = load_apg_task_set(ROOT / "data/apg_tasks/final_holdout_v1")
    tasks = task_set.test
    maps = {item.map_id: item for item in task_set.maps}
    dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
    library = FixedMotionPrimitiveLibrary(
        amax=1., acceleration_levels=1, primitive_steps=2)
    temperature = 1. if selection["selected_candidate"] == "R3" else .8
    apg = [evaluate(ROOT / path, tasks, maps, dynamics, library, temperature)
           for path in checkpoints["paths"]]
    random_trials, random_summary = evaluate_random_baseline(
        tasks, maps, dynamics, library, APGTaskEvaluationConfig(),
        RandomPrimitiveBaselineConfig())
    apg_rates = [row["success_rate"] for row in apg]
    family = {
        item.value: {
            "apg_mean": statistics.mean(
                row["family_success_rates"][item.value] for row in apg),
            "random_mean": random_summary["family_mean_success_rates"][item.value],
        } for item in APGTaskFamily}
    apg_mean = statistics.mean(apg_rates)
    quality = {
        "apg_success_at_least_10_percent": apg_mean >= .10,
        "apg_advantage_at_least_5_points":
            apg_mean - random_summary["mean_success_rate"] >= .05,
        "at_least_two_families_better": sum(
            row["apg_mean"] > row["random_mean"] for row in family.values()) >= 2,
    }
    quality["passed"] = all(quality.values())
    save("apg_by_seed.json", apg)
    save("random_trials.json", random_trials)
    save("final_comparison.json", {
        "apg_mean": apg_mean, "apg_std": statistics.pstdev(apg_rates),
        "random_mean": random_summary["mean_success_rate"],
        "random_std": random_summary["std_success_rate"],
        "difference": apg_mean - random_summary["mean_success_rate"],
        "family": family, "quality_gate": quality})
    save("final_evaluation_status.json", {
        "completed_once": True, "parameter_updates": False,
        "selected_candidate": selection["selected_candidate"],
        "quality_gate_passed": quality["passed"]})
    status = json.loads((ART / "repair_status.json").read_text())
    status.update({"final_holdout_evaluated": True,
                   "status": "COMPLETED" if quality["passed"]
                             else "BLOCKED_MODEL_QUALITY",
                   "quality_gate_passed": quality["passed"]})
    (ART / "repair_status.json").write_text(
        json.dumps(status, indent=2, sort_keys=True) + "\n")
    print(f"final holdout completed; quality gate passed={quality['passed']}")


if __name__ == "__main__":
    main()
