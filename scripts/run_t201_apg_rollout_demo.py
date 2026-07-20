"""Generate deterministic T201 rollout and gradient evidence."""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (
    APGPolicyConfig,
    APGPrimitivePolicy,
    APGRollout,
    APGRolloutBatch,
    APGRolloutConfig,
)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def save_json(directory: Path, name: str, value: object) -> None:
    (directory / name).write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def tensor_values(value: torch.Tensor) -> list[object]:
    return value.detach().cpu().tolist()


def main() -> None:
    torch.manual_seed(201)
    output = ROOT / "artifacts" / "t201" / "demo"
    output.mkdir(parents=True, exist_ok=True)
    batch_size, horizon, primitive_steps = 4, 8, 2
    occupancy = torch.zeros((12, 12), dtype=torch.bool)
    occupancy[4:8, 6] = True
    builder = PolicyObservationBuilder(
        map_sdf=OccupancyGridSDF(occupancy, 1.0),
        spec=PolicyObservationSpec(2, .5),
    )
    library = FixedMotionPrimitiveLibrary(
        amax=1, acceleration_levels=1, primitive_steps=primitive_steps
    )
    policy = APGPrimitivePolicy(APGPolicyConfig(29, len(library)))
    rollout = APGRollout(
        policy=policy,
        observation_builder=builder,
        dynamics=DifferentiableDoubleIntegrator(dt=.2, vmax=1.5, amax=1),
        primitive_library=library,
        config=APGRolloutConfig(horizon, temperature=.8),
    )
    initial = torch.tensor(
        [[2.5, 2.5, 0., 0.], [3.5, 2.5, .1, 0.],
         [4.5, 2.5, 0., .1], [5.5, 2.5, -.1, 0.]],
        requires_grad=True,
    )
    geometry = torch.zeros((batch_size, 2, 3))
    geometry[:, 0] = torch.tensor([5.5, 4.5, .4])
    bounds = torch.zeros((batch_size, 2, 2), dtype=torch.int64)
    bounds[:, 0] = torch.tensor([2, 20])
    mask = torch.tensor([[True, False]] * batch_size)
    batch = APGRolloutBatch(
        initial,
        torch.tensor([[9., 8., 0., 0.]] * batch_size),
        torch.arange(batch_size),
        geometry,
        bounds,
        mask,
    )
    start = time.perf_counter()
    result = rollout(batch, robot_radius=.2, safety_margin=.05)
    forward_seconds = time.perf_counter() - start
    smoke_scalar = result.states[:, -1, :2].square().sum()
    start = time.perf_counter()
    smoke_scalar.backward()
    backward_seconds = time.perf_counter() - start
    gradients = [
        parameter.grad for parameter in policy.parameters()
        if parameter.grad is not None
    ]
    total_grad_norm = torch.sqrt(sum(gradient.square().sum() for gradient in gradients))
    nonfinite = sum((~torch.isfinite(gradient)).sum() for gradient in gradients)

    save_json(output, "config.json", {
        "batch": batch_size, "decision_horizon": horizon,
        "primitive_steps": primitive_steps, "total_micro_steps": horizon * primitive_steps,
        "num_primitives": len(library), "temperature": .8,
        "dtype": "torch.float32", "device": "cpu",
        "hidden_sizes": [128, 128], "policy_num_parameters": policy.num_parameters,
    })
    save_json(output, "input_batch.json", {
        "initial_states": tensor_values(batch.initial_states),
        "goals": tensor_values(batch.goals),
        "start_steps": tensor_values(batch.start_steps),
        "constraint_geometry": tensor_values(batch.constraint_geometry),
        "constraint_time_bounds": tensor_values(batch.constraint_time_bounds),
        "constraint_mask": tensor_values(batch.constraint_mask),
    })
    save_json(output, "rollout_shapes.json", {
        name: list(getattr(result, name).shape)
        for name in ("states", "decision_states", "controls", "primitive_scores",
                     "primitive_weights", "flat_observations", "time_steps")
    })
    for name in ("states", "controls", "primitive_scores", "primitive_weights"):
        save_json(output, f"{name}.json", tensor_values(getattr(result, name)))
    save_json(output, "gradient_report.json", {
        "smoke_scalar": float(smoke_scalar.detach()),
        "policy_total_grad_norm": float(total_grad_norm.detach()),
        "initial_state_grad_norm": float(initial.grad.norm().detach()),
        "num_parameters_with_grad": len(gradients),
        "num_nonfinite_gradients": int(nonfinite.detach()),
    })
    save_json(output, "metadata.json", {
        "forward_seconds": forward_seconds,
        "backward_seconds": backward_seconds,
        "peak_cuda_memory_bytes": None,
        "cpu": platform.processor(),
        "statement": "This smoke scalar is not the formal T202 loss.",
        "limitation": "This result does not show that the policy learned planning or avoidance.",
        "soft_controls_are_discrete_primitives": False,
        "search_integration": False,
    })
    lines = [
        f"batch={batch_size}, horizon={horizon}, primitives={len(library)}, steps={primitive_steps}",
        f"states={tuple(result.states.shape)}, controls={tuple(result.controls.shape)}",
        f"forward_seconds={forward_seconds:.9f}",
        f"backward_seconds={backward_seconds:.9f}",
        f"policy_grad_norm={float(total_grad_norm.detach()):.9f}",
        f"initial_state_grad_norm={float(initial.grad.norm().detach()):.9f}",
        "T201 APG rollout demo completed",
    ]
    text = "\n".join(lines) + "\n"
    (output / "stdout.log").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
