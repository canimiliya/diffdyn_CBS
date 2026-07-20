"""Run a deterministic 20-update APG trainer demonstration."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (
    APGCurriculumConfig, APGCurriculumStage, APGLossConfig, APGPolicyConfig,
    APGPrimitivePolicy, APGTrainer, APGTrainingConfig, load_checkpoint,
    save_checkpoint,
)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import (
    APGTaskEvaluationConfig, APGTaskSet, load_apg_task_set,
)


OUTPUT = ROOT / "artifacts/t205/demo"


def save(name: str, value: object) -> None:
    (OUTPUT / name).write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    source = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    task_set = APGTaskSet(1, source.maps, source.train[:8], source.validation[:4], ())
    config = APGTrainingConfig(
        "demo", 3e-4, 0., 4,
        APGCurriculumConfig((
            APGCurriculumStage(4, 5), APGCurriculumStage(8, 5),
            APGCurriculumStage(16, 5), APGCurriculumStage(32, 5))),
        .8, 1., 5, 1, (20500,))
    torch.manual_seed(20500)
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
    trainer = APGTrainer(
        policy=policy, task_set=task_set,
        maps={item.map_id: item for item in source.maps},
        dynamics=DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.),
        primitive_library=FixedMotionPrimitiveLibrary(
            amax=1., acceleration_levels=1, primitive_steps=2),
        loss_config=APGLossConfig(),
        evaluation_config=APGTaskEvaluationConfig(),
        training_config=config, seed=20500)
    result = trainer.train()
    save("config.json", {
        **asdict(config), "curriculum": [asdict(stage) for stage in config.curriculum.stages]})
    (OUTPUT / "training_metrics.jsonl").write_text("".join(
        json.dumps(asdict(item), sort_keys=True) + "\n"
        for item in result.training_metrics), encoding="utf-8")
    (OUTPUT / "validation_metrics.jsonl").write_text("".join(
        json.dumps(asdict(item), sort_keys=True) + "\n"
        for item in result.validation_metrics), encoding="utf-8")
    maximum_change = max(
        float((result.initial_state[name] - result.final_state[name]).abs().max())
        for name in result.initial_state)
    save("parameter_change.json", {
        "parameters_changed": result.parameters_changed,
        "maximum_absolute_parameter_change": maximum_change})
    checkpoint = OUTPUT / "demo.pt"
    digest = save_checkpoint(
        checkpoint, policy_state=result.final_state,
        optimizer_state=result.optimizer_state, metadata={"kind": "demo"})
    loaded = load_checkpoint(checkpoint)
    roundtrip = all(torch.equal(result.final_state[name], loaded["policy_state"][name])
                    for name in result.final_state)
    save("checkpoint_roundtrip.json", {
        "roundtrip_equal": roundtrip, "checkpoint_sha256": digest})
    text = (
        f"updates={len(result.training_metrics)}\n"
        f"parameters_changed={result.parameters_changed}\n"
        f"checkpoint_roundtrip={roundtrip}\n"
        "T205 training demo completed\n")
    (OUTPUT / "stdout.log").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
