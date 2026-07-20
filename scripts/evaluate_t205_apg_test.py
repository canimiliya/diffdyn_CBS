"""One-shot test evaluation after validation selection is frozen."""

from __future__ import annotations

import json
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (
    APGPolicyConfig, APGPrimitivePolicy, APGRollout, APGRolloutConfig,
    RandomPrimitiveBaselineConfig, evaluate_random_baseline, load_checkpoint,
    selection_sha256,
)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import (
    APGTaskEvaluationConfig, APGTaskEvaluator, APGTaskFamily,
    collate_apg_tasks, load_apg_task_set,
)


ARTIFACT = ROOT / "artifacts/t205"


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def evaluate_checkpoint(path: Path, task_set, maps, dynamics, library, temperature):
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
    checkpoint = load_checkpoint(path)
    policy.load_state_dict(checkpoint["policy_state"])
    before = tuple(parameter.detach().clone() for parameter in policy.parameters())
    rows = []
    with torch.no_grad():
        for map_id in sorted({task.map_id for task in task_set.test}):
            tasks = tuple(task for task in task_set.test if task.map_id == map_id)
            spec = maps[map_id]
            sdf = OccupancyGridSDF(spec.occupancy_tensor(), spec.resolution)
            rollout_module = APGRollout(
                policy=policy,
                observation_builder=PolicyObservationBuilder(
                    map_sdf=sdf, spec=PolicyObservationSpec(2, .5)),
                dynamics=dynamics, primitive_library=library,
                config=APGRolloutConfig(32, temperature))
            evaluator = APGTaskEvaluator(
                map_spec=spec, dynamics=dynamics,
                config=APGTaskEvaluationConfig())
            for start in range(0, len(tasks), 16):
                batch_tasks = tasks[start:start + 16]
                batch = collate_apg_tasks(batch_tasks, max_constraints=2)
                rollout = rollout_module(
                    batch.rollout_batch, robot_radius=batch.robot_radius,
                    safety_margin=batch.safety_margin)
                evaluated, _ = evaluator.evaluate(batch_tasks, rollout)
                rows.extend(evaluated)
    assert all(torch.equal(left, right) for left, right in zip(before, policy.parameters()))
    by_id = {task.task_id: task.family.value for task in task_set.test}
    return {
        "seed": checkpoint["metadata"]["seed"],
        "overall_success_rate": statistics.mean(row.success for row in rows),
        "goal_reach_rate": statistics.mean(row.goal_reached for row in rows),
        "static_violation_rate": statistics.mean(not row.static_valid for row in rows),
        "space_time_violation_rate": statistics.mean(
            not row.space_time_valid for row in rows),
        "dynamics_violation_rate": statistics.mean(
            not row.dynamics_bounds_valid for row in rows),
        "mean_terminal_position_error": statistics.mean(
            row.terminal_position_error for row in rows),
        "mean_terminal_velocity_error": statistics.mean(
            row.terminal_velocity_error for row in rows),
        "family": {
            family.value: {
                "success_rate": statistics.mean(
                    row.success for row in rows if by_id[row.task_id] == family.value),
                "goal_reach_rate": statistics.mean(
                    row.goal_reached for row in rows
                    if by_id[row.task_id] == family.value),
                "static_violation_rate": statistics.mean(
                    not row.static_valid for row in rows
                    if by_id[row.task_id] == family.value),
                "space_time_violation_rate": statistics.mean(
                    not row.space_time_valid for row in rows
                    if by_id[row.task_id] == family.value),
            } for family in APGTaskFamily},
        "parameters_unchanged": True,
    }


def main() -> None:
    status_path = ARTIFACT / "test/test_status.json"
    if status_path.exists():
        raise FileExistsError("T205 test evaluation has already been executed")
    frozen = json.loads(
        (ARTIFACT / "selection/frozen_selection.json").read_text(encoding="utf-8"))
    source = {key: value for key, value in frozen.items()
              if key not in ("selection_sha256", "test_evaluated")}
    if frozen["selection_sha256"] != selection_sha256(source):
        raise RuntimeError("frozen selection hash mismatch")
    if frozen["test_evaluated"] is not False:
        raise RuntimeError("frozen selection is not in pre-test state")
    task_set = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    maps = {item.map_id: item for item in task_set.maps}
    dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
    library = FixedMotionPrimitiveLibrary(
        amax=1., acceleration_levels=1, primitive_steps=2)
    selected = frozen["selected_config_id"]
    temperature = .8 if selected == "apg_a" else 1.
    apg_rows = [evaluate_checkpoint(
        ROOT / path, task_set, maps, dynamics, library, temperature)
        for path in frozen["selected_checkpoint_paths"]]
    apg_rates = [row["overall_success_rate"] for row in apg_rows]
    apg_summary = {
        "mean_success_rate": statistics.mean(apg_rates),
        "std_success_rate": statistics.pstdev(apg_rates),
        "mean_goal_reach_rate": statistics.mean(
            row["goal_reach_rate"] for row in apg_rows),
        "mean_static_violation_rate": statistics.mean(
            row["static_violation_rate"] for row in apg_rows),
        "mean_space_time_violation_rate": statistics.mean(
            row["space_time_violation_rate"] for row in apg_rows),
        "mean_dynamics_violation_rate": statistics.mean(
            row["dynamics_violation_rate"] for row in apg_rows),
        "family_mean_success_rates": {
            family.value: statistics.mean(
                row["family"][family.value]["success_rate"] for row in apg_rows)
            for family in APGTaskFamily},
    }
    random_trials, random_summary = evaluate_random_baseline(
        task_set.test, maps, dynamics, library, APGTaskEvaluationConfig(),
        RandomPrimitiveBaselineConfig())
    difference = apg_summary["mean_success_rate"] - random_summary["mean_success_rate"]
    family = {
        item.value: {
            "apg_mean_success_rate": apg_summary["family_mean_success_rates"][item.value],
            "random_mean_success_rate":
                random_summary["family_mean_success_rates"][item.value],
            "difference": (
                apg_summary["family_mean_success_rates"][item.value]
                - random_summary["family_mean_success_rates"][item.value]),
            "apg_goal_reach_rate": statistics.mean(
                row["family"][item.value]["goal_reach_rate"] for row in apg_rows),
            "apg_static_violation_rate": statistics.mean(
                row["family"][item.value]["static_violation_rate"] for row in apg_rows),
            "apg_space_time_violation_rate": statistics.mean(
                row["family"][item.value]["space_time_violation_rate"] for row in apg_rows),
        } for item in APGTaskFamily}
    loss = json.loads(
        (ARTIFACT / "summaries/loss_reduction.json").read_text(encoding="utf-8"))
    selected_runs = [
        row for row in json.loads(
            (ARTIFACT / "summaries/training_runs.json").read_text(encoding="utf-8"))
        if row["config_id"] == selected]
    quality = {
        "validation_loss_reduction_at_least_10_percent": loss["mean_reduction"] >= .10,
        "final_stage_training_loss_decreased": all(
            row["final_stage_last_window_loss"] < row["final_stage_first_window_loss"]
            for row in selected_runs),
        "apg_success_at_least_10_percent": apg_summary["mean_success_rate"] >= .10,
        "apg_advantage_at_least_5_points": difference >= .05,
        "at_least_two_families_better": sum(
            row["difference"] > 0 for row in family.values()) >= 2,
    }
    quality["passed"] = all(quality.values())
    save(ARTIFACT / "summaries/apg_test_by_seed.json", apg_rows)
    save(ARTIFACT / "summaries/apg_test_summary.json", apg_summary)
    save(ARTIFACT / "summaries/random_test_trials.json", random_trials)
    save(ARTIFACT / "summaries/random_test_summary.json", random_summary)
    save(ARTIFACT / "summaries/overall_comparison.json", {
        "apg_mean": apg_summary["mean_success_rate"],
        "random_mean": random_summary["mean_success_rate"],
        "difference": difference})
    save(ARTIFACT / "summaries/family_comparison.json", family)
    save(ARTIFACT / "summaries/quality_gate.json", quality)
    save(ARTIFACT / "random_baseline/trials.json", random_trials)
    save(ARTIFACT / "random_baseline/summary.json", random_summary)
    save(status_path, {
        "completed": True, "quality_gate_passed": quality["passed"],
        "selection_sha256": frozen["selection_sha256"],
        "parameter_updates_during_test": False})
    report = (
        "# T205 final report\n\n"
        f"- Dataset SHA-256: 8529cd69a45d24df66e97895b801fdb42c574c7359e911426593be574090d74f\n"
        f"- Selected config: {selected}\n"
        f"- Updates per run: 80; seeds: 20501, 20502, 20503\n"
        f"- Mean initial validation loss: {loss['mean_initial_validation_loss']:.9f}\n"
        f"- Mean best validation loss: {loss['mean_best_validation_loss']:.9f}\n"
        f"- Mean loss reduction: {loss['mean_reduction']:.6%}\n"
        f"- APG test rates: {apg_rates}\n"
        f"- APG mean/std: {apg_summary['mean_success_rate']:.6f}/"
        f"{apg_summary['std_success_rate']:.6f}\n"
        f"- Random mean/std: {random_summary['mean_success_rate']:.6f}/"
        f"{random_summary['std_success_rate']:.6f}\n"
        f"- Difference: {difference:.6f}\n"
        f"- Family comparison: {json.dumps(family, sort_keys=True)}\n"
        f"- Quality gate passed: {quality['passed']}\n\n"
        "This result does not compare against PPO, measure search efficiency, "
        "or establish multi-robot performance.\n")
    (ARTIFACT / "summaries/final_report.md").write_text(report, encoding="utf-8")
    if quality["passed"]:
        print("T205 APG test evaluation passed")
    else:
        print("T205 APG test evaluation completed but model quality gate failed")


if __name__ == "__main__":
    main()
