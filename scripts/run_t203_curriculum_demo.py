"""Generate deterministic T203 curriculum and gradient-clipping evidence."""

from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from diffguide_cbs.apg import (
    APGCurriculum,
    APGCurriculumConfig,
    APGCurriculumStage,
    APGGradientClipConfig,
    clip_apg_gradients,
)
from run_t202_apg_loss_demo import build


OUTPUT = ROOT / "artifacts" / "t203" / "demo"


def save(name: str, value: object) -> None:
    (OUTPUT / name).write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def execute() -> tuple[list[dict[str, object]], bool]:
    torch.manual_seed(203)
    rollout_module, batch, losses, _ = build()
    stages = tuple(APGCurriculumStage(horizon, 2) for horizon in (4, 8, 16, 32))
    curriculum = APGCurriculum(APGCurriculumConfig(stages))
    parameters = tuple(rollout_module.policy.parameters())
    initial = tuple(parameter.detach().clone() for parameter in parameters)
    rows: list[dict[str, object]] = []
    for update_index in range(9):
        for parameter in parameters:
            parameter.grad = None
        progress = curriculum.progress(update_index)
        result = rollout_module(
            batch, robot_radius=.2, safety_margin=.05,
            decision_horizon=progress.decision_horizon,
        )
        value = losses(result, batch, robot_radius=.2, safety_margin=.05)
        value.total.backward()
        clip = clip_apg_gradients(parameters, APGGradientClipConfig(1))
        rows.append({
            "update_index": update_index,
            "stage_index": progress.stage_index,
            "decision_horizon": progress.decision_horizon,
            "schedule_complete": progress.schedule_complete,
            "loss": float(value.total.detach()),
            "gradient_norm_before": clip.norm_before,
            "gradient_norm_after": clip.norm_after,
            "clip_coefficient": clip.clip_coefficient,
            "clipped": clip.clipped,
            "states_shape": list(result.states.shape),
            "controls_shape": list(result.controls.shape),
        })
    unchanged = all(torch.equal(parameter, before) for parameter, before in zip(parameters, initial))
    return rows, unchanged


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rows, unchanged = execute()
    repeated, repeated_unchanged = execute()
    deterministic = rows == repeated
    stage_config = [
        {"decision_horizon": horizon, "num_updates": 2} for horizon in (4, 8, 16, 32)
    ]
    save("curriculum_config.json", {
        "stages": stage_config, "total_scheduled_updates": 8,
        "batch_size": 4, "primitive_steps": 2, "temperature": .8,
    })
    save("stage_boundaries.json", [
        {"stage_index": index, "start_update": index * 2,
         "end_update_exclusive": index * 2 + 2, **stage}
        for index, stage in enumerate(stage_config)
    ])
    save("per_update_metrics.json", rows)
    save("per_horizon_summary.json", [
        {
            "decision_horizon": horizon,
            "updates": sum(row["decision_horizon"] == horizon for row in rows),
            "all_finite": all(
                torch.isfinite(torch.tensor(row["loss"]))
                for row in rows if row["decision_horizon"] == horizon
            ),
        }
        for horizon in (4, 8, 16, 32)
    ])
    save("clipping_report.json", {
        "max_norm": 1.0,
        "any_clipped": any(row["clipped"] for row in rows),
        "all_after_within_limit": all(row["gradient_norm_after"] <= 1.000001 for row in rows),
    })
    save("parameter_immutability.json", {
        "unchanged_without_optimizer": unchanged and repeated_unchanged,
        "optimizer_created": False, "optimizer_step_called": False,
    })
    save("determinism.json", {"identical_repeated_run": deterministic, "seed": 203})
    save("metadata.json", {
        "task": "T203", "device": "cpu", "dtype": "torch.float32",
        "python": sys.version, "torch": torch.__version__, "os": platform.platform(),
    })
    text = (
        f"updates={len(rows)}\n"
        f"horizons={[row['decision_horizon'] for row in rows]}\n"
        f"any_clipped={any(row['clipped'] for row in rows)}\n"
        f"parameters_unchanged={unchanged and repeated_unchanged}\n"
        f"deterministic={deterministic}\n"
        "T203 curriculum and gradient clipping demo completed\n"
    )
    (OUTPUT / "stdout.log").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
