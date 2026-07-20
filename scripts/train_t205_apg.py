"""Run the preregistered APG A/B training and freeze validation selection."""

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
    APGCurriculumConfig, APGCurriculumStage, APGLossConfig, APGPolicyConfig,
    APGPrimitivePolicy, APGTrainer, APGTrainingConfig, save_checkpoint,
    write_frozen_selection,
)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import APGTaskEvaluationConfig, load_apg_task_set


DATASET_SHA = "8529cd69a45d24df66e97895b801fdb42c574c7359e911426593be574090d74f"
SEEDS = (20501, 20502, 20503)
# CPU preregistration made before test evaluation; identical for A/B and all seeds.
STAGES = ((4, 10), (8, 10), (16, 20), (32, 40))
ARTIFACT = ROOT / "artifacts" / "t205"


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, values: tuple[object, ...]) -> None:
    path.write_text("".join(
        json.dumps(asdict(value), sort_keys=True, separators=(",", ":")) + "\n"
        for value in values), encoding="utf-8")


def configs() -> tuple[APGTrainingConfig, ...]:
    curriculum = APGCurriculumConfig(tuple(
        APGCurriculumStage(horizon, updates) for horizon, updates in STAGES))
    return (
        APGTrainingConfig("apg_a", 3e-4, 0., 16, curriculum, .8, 1., 20, 10, SEEDS),
        APGTrainingConfig("apg_b", 1e-4, 0., 16, curriculum, 1., 1., 20, 10, SEEDS),
    )


def main() -> None:
    manifest = json.loads(
        (ROOT / "data/apg_tasks/v1/manifest.json").read_text(encoding="utf-8"))
    if manifest["dataset_sha256"] != DATASET_SHA:
        raise RuntimeError("APG Task Set v1 dataset SHA-256 mismatch")
    task_set = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    maps = {item.map_id: item for item in task_set.maps}
    dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
    library = FixedMotionPrimitiveLibrary(
        amax=1., acceleration_levels=1, primitive_steps=2)
    all_summaries = []
    validation_by_config: dict[str, list[dict[str, object]]] = {}
    for config in configs():
        write_json(ARTIFACT / "configs" / f"{config.config_id}.json", {
            **asdict(config), "curriculum": [
                {"decision_horizon": stage.decision_horizon,
                 "num_updates": stage.num_updates}
                for stage in config.curriculum.stages],
            "budget_reduction": {
                "original_updates": 4000, "actual_updates": 80,
                "reason": "CPU runtime constraint decided before any test evaluation"}})
        validation_by_config[config.config_id] = []
        for seed in SEEDS:
            torch.manual_seed(seed)
            policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
            trainer = APGTrainer(
                policy=policy, task_set=task_set, maps=maps, dynamics=dynamics,
                primitive_library=library, loss_config=APGLossConfig(),
                evaluation_config=APGTaskEvaluationConfig(),
                training_config=config, seed=seed)
            result = trainer.train()
            directory = ARTIFACT / "checkpoints" / f"{config.config_id}_seed_{seed}"
            directory.mkdir(parents=True, exist_ok=True)
            metadata_base = {
                "config_id": config.config_id, "seed": seed,
                "dataset_sha256": DATASET_SHA,
                "policy_architecture": [29, 128, 128, 5],
                "parameter_count": policy.num_parameters,
                "loss_config": asdict(APGLossConfig()),
                "training_config": {
                    **asdict(config), "curriculum": [
                        asdict(stage) for stage in config.curriculum.stages]},
                "git_commit_before_training":
                    "56f5dd8c65e2aa760cc8b728a3b4ce3ab1bab7d1",
            }
            for name, state, validation in (
                ("initial", result.initial_state, result.initial_validation),
                ("best", result.best_state, result.best_validation),
                ("final", result.final_state, result.final_validation)):
                metadata = {
                    **metadata_base, "checkpoint_kind": name,
                    "update_index": validation.update_index,
                    "validation_metrics": asdict(validation)}
                digest = save_checkpoint(
                    directory / f"{name}.pt", policy_state=state,
                    optimizer_state=result.optimizer_state, metadata=metadata)
                write_json(directory / f"{name}_metadata.json",
                           {**metadata, "checkpoint_sha256": digest})
            write_jsonl(directory / "training_metrics.jsonl", result.training_metrics)
            write_jsonl(directory / "validation_metrics.jsonl", result.validation_metrics)
            final_stage = [item.total_loss for item in result.training_metrics
                           if item.decision_horizon == 32]
            window = 20
            summary = {
                "config_id": config.config_id, "seed": seed,
                "updates": len(result.training_metrics),
                "initial_validation": asdict(result.initial_validation),
                "best_validation": asdict(result.best_validation),
                "final_validation": asdict(result.final_validation),
                "validation_loss_reduction": (
                    1 - result.best_validation.total_loss
                    / result.initial_validation.total_loss),
                "final_stage_first_window_loss": statistics.mean(final_stage[:window]),
                "final_stage_last_window_loss": statistics.mean(final_stage[-window:]),
                "parameters_changed": result.parameters_changed,
                "gradient_clipped_count": sum(
                    item.gradient_clipped for item in result.training_metrics),
                "maximum_raw_gradient_norm": max(
                    item.gradient_norm_before for item in result.training_metrics),
                "wall_seconds": result.wall_seconds,
                "best_checkpoint": str(
                    (directory / "best.pt").relative_to(ROOT)).replace("\\", "/"),
            }
            write_json(directory / "run_summary.json", summary)
            (directory / "stdout.log").write_text(
                f"{config.config_id} seed={seed} updates=80 "
                f"best_update={result.best_validation.update_index}\n", encoding="utf-8")
            all_summaries.append(summary)
            validation_by_config[config.config_id].append(summary)

    comparison = {}
    for config_id, rows in validation_by_config.items():
        comparison[config_id] = {
            "mean_best_validation_success_rate": statistics.mean(
                row["best_validation"]["success_rate"] for row in rows),
            "mean_best_goal_reach_rate": statistics.mean(
                row["best_validation"]["goal_reach_rate"] for row in rows),
            "mean_best_terminal_position_error": statistics.mean(
                row["best_validation"]["mean_terminal_position_error"] for row in rows),
            "mean_best_validation_total_loss": statistics.mean(
                row["best_validation"]["total_loss"] for row in rows),
        }
    selected = min(comparison, key=lambda config_id: (
        -comparison[config_id]["mean_best_validation_success_rate"],
        -comparison[config_id]["mean_best_goal_reach_rate"],
        comparison[config_id]["mean_best_terminal_position_error"],
        comparison[config_id]["mean_best_validation_total_loss"], config_id))
    selection_data = {
        "selected_config_id": selected,
        "selection_reason": "fixed validation aggregate lexicographic rule",
        "all_validation_metrics": comparison,
        "selected_checkpoint_paths": [
            row["best_checkpoint"] for row in validation_by_config[selected]],
        "selected_seed_for_future_search": min(
            validation_by_config[selected],
            key=lambda row: (
                -row["best_validation"]["success_rate"],
                -row["best_validation"]["goal_reach_rate"],
                row["best_validation"]["mean_terminal_position_error"],
                row["best_validation"]["total_loss"], row["seed"]))["seed"],
    }
    frozen = ARTIFACT / "selection/frozen_selection.json"
    if frozen.exists():
        raise FileExistsError("frozen selection already exists")
    write_frozen_selection(frozen, selection_data)
    write_json(ARTIFACT / "summaries/training_runs.json", all_summaries)
    write_json(ARTIFACT / "summaries/validation_comparison.json", comparison)
    write_json(ARTIFACT / "summaries/selected_config.json", selection_data)
    selected_rows = validation_by_config[selected]
    initial_goal = statistics.mean(
        row["initial_validation"]["goal_loss"] for row in selected_rows)
    best_goal = statistics.mean(
        row["best_validation"]["goal_loss"] for row in selected_rows)
    initial_position = statistics.mean(
        row["initial_validation"]["mean_terminal_position_error"]
        for row in selected_rows)
    best_position = statistics.mean(
        row["best_validation"]["mean_terminal_position_error"]
        for row in selected_rows)
    write_json(ARTIFACT / "summaries/loss_reduction.json", {
        "mean_initial_validation_loss": statistics.mean(
            row["initial_validation"]["total_loss"] for row in selected_rows),
        "mean_best_validation_loss": statistics.mean(
            row["best_validation"]["total_loss"] for row in selected_rows),
        "mean_reduction": statistics.mean(
            row["validation_loss_reduction"] for row in selected_rows),
        "mean_initial_goal_loss": initial_goal,
        "mean_best_goal_loss": best_goal,
        "goal_loss_reduction": 1 - best_goal / initial_goal,
        "mean_initial_terminal_position_error": initial_position,
        "mean_best_terminal_position_error": best_position,
        "terminal_position_error_reduction": 1 - best_position / initial_position})
    print("T205 APG training and validation selection completed")


if __name__ == "__main__":
    main()
