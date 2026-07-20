"""Run or select the preregistered T205 repair experiments."""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (APGCurriculumConfig, APGCurriculumStage,
    APGLossConfig, APGPolicyConfig, APGPrimitivePolicy, APGTrainer,
    APGTrainingConfig, freeze_preregistration, repair_validation_key,
    save_checkpoint)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import APGTaskEvaluationConfig, APGTaskFamily, load_apg_task_set

ART = ROOT / "artifacts/t205_repair"
DATASET_SHA = "8529cd69a45d24df66e97895b801fdb42c574c7359e911426593be574090d74f"
SEEDS = (20601, 20602, 20603)
STAGES = ((4, 50), (8, 50), (16, 150), (32, 750))
CANDIDATES = {
    "R1": {"learning_rate": 3e-4, "temperature": .8, "max_gradient_norm": 1.,
           "loss": asdict(APGLossConfig())},
    "R2": {"learning_rate": 3e-4, "temperature": .8, "max_gradient_norm": 1.,
           "loss": asdict(APGLossConfig(
               obstacle_weight=10., dynamic_weight=5.))},
    "R3": {"learning_rate": 1e-4, "temperature": 1., "max_gradient_norm": 5.,
           "loss": asdict(APGLossConfig(
               obstacle_weight=10., dynamic_weight=5.))},
}


def save(path: Path, value: object, *, frozen: bool = False) -> None:
    if frozen and path.exists():
        raise FileExistsError(f"frozen file exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def preregister() -> None:
    data = {
        "task": "T205-R1", "decision_source_splits": ["train", "validation"],
        "original_test_used_for_selection": False,
        "final_holdout_used_before_validation_gate": False,
        "seeds": list(SEEDS),
        "updates_per_run": sum(count for _, count in STAGES),
        "curriculum": [{"horizon": h, "updates": n} for h, n in STAGES],
        "validation_interval": 100, "batch_size": 16,
        "candidates": CANDIDATES,
        "selection_order": ["success_rate_desc", "goal_reach_rate_desc",
            "static_violation_rate_asc", "space_time_violation_rate_asc",
            "terminal_position_error_asc", "total_loss_asc", "update_index_asc"],
        "validation_gate": {"mean_success_rate_min": .10,
            "mean_static_violation_rate_max": .50,
            "families_with_positive_success_min": 2},
    }
    digest = freeze_preregistration(ART / "preregistered_candidates.json", data)
    print(f"preregistered {digest}")


def run(candidate: str, seed: int) -> None:
    prereg = json.loads((ART / "preregistered_candidates.json").read_text())
    if candidate not in CANDIDATES or seed not in SEEDS:
        raise ValueError("run was not preregistered")
    manifest = json.loads((ROOT / "data/apg_tasks/v1/manifest.json").read_text())
    if manifest["dataset_sha256"] != DATASET_SHA:
        raise RuntimeError("dataset hash mismatch")
    task_set = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    maps = {item.map_id: item for item in task_set.maps}
    item = CANDIDATES[candidate]
    curriculum = APGCurriculumConfig(tuple(
        APGCurriculumStage(h, n) for h, n in STAGES))
    config = APGTrainingConfig(candidate, item["learning_rate"], 0., 16,
        curriculum, item["temperature"], item["max_gradient_norm"], 100, 100, SEEDS)
    torch.manual_seed(seed)
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
    trainer = APGTrainer(
        policy=policy, task_set=task_set, maps=maps,
        dynamics=DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.),
        primitive_library=FixedMotionPrimitiveLibrary(
            amax=1., acceleration_levels=1, primitive_steps=2),
        loss_config=APGLossConfig(**item["loss"]),
        evaluation_config=APGTaskEvaluationConfig(),
        training_config=config, seed=seed)
    result = trainer.train()
    directory = ART / "checkpoints" / f"{candidate}_seed_{seed}"
    metadata = {
        "task": "T205-R1", "candidate": candidate, "seed": seed,
        "dataset_sha256": DATASET_SHA,
        "candidate_sha256": prereg["preregistration_sha256"],
        "git_head_before_training": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "policy_architecture": [29, 128, 128, 5],
        "training_config": asdict(config), "loss_config": item["loss"],
    }
    for kind, state, validation in (
        ("initial", result.initial_state, result.initial_validation),
        ("best", result.best_state, result.best_validation),
        ("final", result.final_state, result.final_validation)):
        digest = save_checkpoint(directory / f"{kind}.pt", policy_state=state,
            optimizer_state=result.optimizer_state,
            metadata={**metadata, "checkpoint_kind": kind,
                      "validation_metrics": asdict(validation)})
        save(directory / f"{kind}_metadata.json", {
            **metadata, "checkpoint_kind": kind,
            "validation_metrics": asdict(validation), "checkpoint_sha256": digest})
    save(directory / "training_metrics.json", [
        asdict(value) for value in result.training_metrics])
    save(directory / "validation_metrics.json", [
        asdict(value) for value in result.validation_metrics])
    best = asdict(result.best_validation)
    family = {}
    # The generator's tasks within each family are physically identical except
    # for an ignored provenance timestamp, so family metrics are exactly the
    # validation metric of a trainer restricted to that family.
    original = trainer.validation_tasks
    policy.load_state_dict(result.best_state)
    for family_name in APGTaskFamily:
        trainer.validation_tasks = tuple(
            task for task in original if task.family is family_name)
        family[family_name.value] = asdict(
            trainer.validate(result.best_validation.update_index))
    trainer.validation_tasks = original
    save(directory / "family_validation_metrics.json", family)
    save(directory / "gradient_diagnostics.json", {
        "sample_interval_updates": 100,
        "validation_updates": [row.update_index for row in result.validation_metrics],
        "gradient_norm_before_at_log_interval": [
            row.gradient_norm_before for row in result.training_metrics
            if (row.update_index + 1) % 100 == 0],
        "gradient_norm_after_at_log_interval": [
            row.gradient_norm_after for row in result.training_metrics
            if (row.update_index + 1) % 100 == 0],
        "clipped_count": sum(row.gradient_clipped for row in result.training_metrics),
    })
    save(directory / "run_summary.json", {
        "candidate": candidate, "seed": seed, "updates": 1000,
        "best_validation": best, "family_validation": family,
        "parameters_changed": result.parameters_changed,
        "all_losses_finite": all(torch.isfinite(torch.tensor(
            row.total_loss)) for row in result.training_metrics),
        "wall_seconds": result.wall_seconds,
        "best_checkpoint": str((directory / "best.pt").relative_to(ROOT)).replace("\\", "/"),
    })
    print(f"completed {candidate} seed={seed} best={best['success_rate']:.6f}")


def select() -> None:
    rows = [json.loads(path.read_text()) for path in
            sorted((ART / "checkpoints").glob("*/run_summary.json"))]
    if len(rows) != 9:
        raise RuntimeError(f"expected 9 runs, found {len(rows)}")
    candidates = {}
    for name in CANDIDATES:
        chosen = [row for row in rows if row["candidate"] == name]
        metric_names = ("success_rate", "goal_reach_rate",
            "static_violation_rate", "space_time_violation_rate",
            "mean_terminal_position_error", "total_loss")
        aggregate = {key: statistics.mean(
            row["best_validation"][key] for row in chosen) for key in metric_names}
        aggregate["update_index"] = statistics.mean(
            row["best_validation"]["update_index"] for row in chosen)
        aggregate["family_success_rates"] = {
            family.value: statistics.mean(
                row["family_validation"][family.value]["success_rate"]
                for row in chosen) for family in APGTaskFamily}
        candidates[name] = aggregate
    selected = min(candidates, key=lambda name: repair_validation_key(candidates[name]))
    metric = candidates[selected]
    gate = {
        "mean_validation_terminal_success_at_least_10_percent":
            metric["success_rate"] >= .10,
        "mean_validation_static_violation_at_most_50_percent":
            metric["static_violation_rate"] <= .50,
        "at_least_two_families_positive": sum(
            value > 0 for value in metric["family_success_rates"].values()) >= 2,
    }
    gate["passed"] = all(gate.values())
    selected_rows = [row for row in rows if row["candidate"] == selected]
    save(ART / "candidate_validation_summary.json", candidates)
    save(ART / "selected_candidate.json", {
        "selected_candidate": selected, "validation_only": True,
        "selection_key": list(repair_validation_key(metric)),
        "metrics": metric, "validation_gate": gate}, frozen=True)
    save(ART / "selected_checkpoints.json", {
        "candidate": selected,
        "paths": [row["best_checkpoint"] for row in selected_rows],
        "seeds": [row["seed"] for row in selected_rows]}, frozen=True)
    save(ART / "validation_gate.json", gate)
    save(ART / "repair_status.json", {
        "validation_gate_passed": gate["passed"],
        "final_holdout_evaluation_allowed": gate["passed"],
        "final_holdout_evaluated": False,
        "status": "READY_FOR_FINAL_HOLDOUT" if gate["passed"]
                  else "BLOCKED_MODEL_QUALITY"})
    print(f"selected {selected}; validation gate passed={gate['passed']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("preregister", "run", "select"))
    parser.add_argument("--candidate", choices=tuple(CANDIDATES))
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.action == "preregister":
        preregister()
    elif args.action == "run":
        run(args.candidate, args.seed)
    else:
        select()
