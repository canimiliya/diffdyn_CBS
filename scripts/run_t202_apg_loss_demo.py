"""Generate deterministic T202 loss, gradient, scale, and safety evidence."""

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
    APGLoss,
    APGLossConfig,
    APGPolicyConfig,
    APGPrimitivePolicy,
    APGRollout,
    APGRolloutBatch,
    APGRolloutConfig,
)
from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import Control2D, SpaceTimeConstraint, State2D, Trajectory
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def save(directory: Path, name: str, payload: object) -> None:
    (directory / name).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def number(value: torch.Tensor) -> float:
    return float(value.detach().cpu())


def build() -> tuple[APGRollout, APGRolloutBatch, APGLoss, OccupancyGridSDF]:
    occupancy = torch.zeros((12, 12), dtype=torch.bool)
    occupancy[4:8, 6] = True
    map_sdf = OccupancyGridSDF(occupancy, 1)
    builder = PolicyObservationBuilder(
        map_sdf=map_sdf, spec=PolicyObservationSpec(2, .5)
    )
    library = FixedMotionPrimitiveLibrary(
        amax=1, acceleration_levels=1, primitive_steps=2
    )
    policy = APGPrimitivePolicy(APGPolicyConfig(29, len(library)))
    dynamics = DifferentiableDoubleIntegrator(.2, vmax=1.5, amax=1)
    rollout = APGRollout(
        policy=policy, observation_builder=builder, dynamics=dynamics,
        primitive_library=library, config=APGRolloutConfig(8, .8),
    )
    initial = torch.tensor(
        [[2.5, 2.5, 0., 0.], [5.5, 3.5, .1, 0.],
         [8.5, 2.5, 0., .1], [9.0, 8.0, -.1, 0.]],
        requires_grad=True,
    )
    geometry = torch.zeros((4, 2, 3))
    geometry[0, 0] = torch.tensor([3., 2.5, .8])
    geometry[1, 0] = torch.tensor([5.5, 3.5, .7])
    geometry[2, 0] = torch.tensor([7.5, 3.5, .5])
    bounds = torch.zeros((4, 2, 2), dtype=torch.int64)
    bounds[:3, 0] = torch.tensor([0, 16])
    mask = torch.tensor(
        [[True, False], [True, False], [True, False], [False, False]]
    )
    batch = APGRolloutBatch(
        initial,
        torch.tensor(
            [[9., 9., 0., 0.], [2., 9., 0., 0.],
             [3., 8., 0., 0.], [2., 2., 0., 0.]]
        ),
        torch.zeros(4, dtype=torch.int64),
        geometry, bounds, mask,
    )
    losses = APGLoss(
        map_sdf=map_sdf, dynamics=dynamics, config=APGLossConfig()
    )
    return rollout, batch, losses, map_sdf


def policy_gradient_norm(
    rollout_module: APGRollout,
    batch: APGRolloutBatch,
    losses: APGLoss,
    component: str,
) -> float:
    rollout = rollout_module(batch, robot_radius=.2, safety_margin=.05)
    value = getattr(
        losses(rollout, batch, robot_radius=.2, safety_margin=.05), component
    )
    gradients = torch.autograd.grad(
        value, tuple(rollout_module.policy.parameters()), allow_unused=True
    )
    squares = [
        gradient.square().sum() for gradient in gradients if gradient is not None
    ]
    return number(torch.sqrt(sum(squares)))


def safety_report(
    rollout_states: torch.Tensor,
    rollout_controls: torch.Tensor,
    batch: APGRolloutBatch,
    map_sdf: OccupancyGridSDF,
) -> dict[str, object]:
    states_values = rollout_states.detach().cpu().tolist()
    controls_values = rollout_controls.detach().cpu().tolist()
    geometry = batch.constraint_geometry.detach().cpu().tolist()
    bounds = batch.constraint_time_bounds.detach().cpu().tolist()
    masks = batch.constraint_mask.detach().cpu().tolist()
    static_checker = StaticCollisionChecker(map_sdf)
    dynamic_checker = SpaceTimeCollisionChecker()
    rows = []
    for batch_index, (state_rows, control_rows) in enumerate(
        zip(states_values, controls_values)
    ):
        states = [
            State2D(px, py, vx, vy, time_index)
            for time_index, (px, py, vx, vy) in enumerate(state_rows)
        ]
        controls = [Control2D(ax, ay) for ax, ay in control_rows]
        trajectory = Trajectory(states, controls, float(len(controls)))
        constraints = [
            SpaceTimeConstraint(
                constraint_index,
                geometry[batch_index][constraint_index][0],
                geometry[batch_index][constraint_index][1],
                geometry[batch_index][constraint_index][2],
                bounds[batch_index][constraint_index][0],
                bounds[batch_index][constraint_index][1],
            )
            for constraint_index, valid in enumerate(masks[batch_index])
            if valid
        ]
        rows.append({
            "batch_index": batch_index,
            "static_valid_t104": static_checker.trajectory_static_valid(
                trajectory, radius=.2, safety_margin=.05
            ),
            "dynamic_valid_t105": dynamic_checker.trajectory_constraints_valid(
                trajectory, constraints
            ),
            "num_constraints": len(constraints),
        })
    return {
        "trajectories": rows,
        "all_static_valid": all(row["static_valid_t104"] for row in rows),
        "all_dynamic_valid": all(row["dynamic_valid_t105"] for row in rows),
        "warning": "Randomly initialized policy trajectories may be unsafe.",
        "distinction": "T202 losses are differentiable signals; T104/T105 are independent safety checks.",
    }


def main() -> None:
    torch.manual_seed(202)
    output = ROOT / "artifacts" / "t202" / "demo"
    output.mkdir(parents=True, exist_ok=True)
    rollout_module, batch, losses, map_sdf = build()

    start = time.perf_counter()
    rollout = rollout_module(batch, robot_radius=.2, safety_margin=.05)
    rollout_seconds = time.perf_counter() - start
    start = time.perf_counter()
    value = losses(rollout, batch, robot_radius=.2, safety_margin=.05)
    loss_seconds = time.perf_counter() - start

    component_names = (
        "goal", "obstacle", "dynamic", "control", "smoothness", "boundary"
    )
    gradient_norms = {
        f"{name}_grad_norm": policy_gradient_norm(
            rollout_module, batch, losses, name
        )
        for name in component_names
    }
    start = time.perf_counter()
    value.total.backward()
    backward_seconds = time.perf_counter() - start
    policy_gradients = [
        parameter.grad for parameter in rollout_module.policy.parameters()
        if parameter.grad is not None
    ]
    total_grad_norm = torch.sqrt(
        sum(gradient.square().sum() for gradient in policy_gradients)
    )
    gradient_norms["total_grad_norm"] = number(total_grad_norm)
    gradient_norms["initial_state_grad_norm"] = number(
        batch.initial_states.grad.norm()
    )
    gradient_norms["num_nonfinite_gradients"] = int(sum(
        (~torch.isfinite(gradient)).sum() for gradient in policy_gradients
    ).detach().cpu())

    weights = {
        "goal": losses.config.goal_weight,
        "obstacle": losses.config.obstacle_weight,
        "dynamic": losses.config.dynamic_weight,
        "control": losses.config.control_weight,
        "smoothness": losses.config.smoothness_weight,
        "boundary": losses.config.boundary_weight,
    }
    component_values = {name: number(getattr(value, name)) for name in component_names}
    weighted = {
        name: component_values[name] * weights[name] for name in component_names
    }
    absolute_total = sum(abs(component) for component in weighted.values())
    scale_rows = {
        name: {
            "unweighted": component_values[name],
            "weight": weights[name],
            "weighted": weighted[name],
            "absolute_fraction": (
                abs(weighted[name]) / absolute_total if absolute_total else 0
            ),
        }
        for name in component_names
    }

    save(output, "config.json", {
        "batch": 4, "decision_horizon": 8, "primitive_steps": 2,
        "micro_steps": 16, "num_primitives": 5, "temperature": .8,
        "robot_radius": .2, "safety_margin": .05,
        "loss_config": losses.config.__dict__ if hasattr(losses.config, "__dict__") else {
            field: getattr(losses.config, field) for field in (
                "goal_weight", "obstacle_weight", "dynamic_weight",
                "control_weight", "smoothness_weight", "boundary_weight",
                "goal_velocity_scale", "obstacle_softness", "dynamic_softness",
            )
        },
    })
    save(output, "component_values.json", {
        "total": number(value.total), **component_values
    })
    save(output, "weighted_components.json", scale_rows)
    save(output, "diagnostics.json", {
        name: number(getattr(value, name)) for name in (
            "terminal_position_error", "terminal_velocity_error",
            "minimum_static_clearance", "minimum_dynamic_clearance",
            "maximum_speed", "maximum_acceleration",
        )
    })
    save(output, "gradient_norms.json", gradient_norms)
    save(output, "rollout_metadata.json", {
        "rollout_forward_seconds": rollout_seconds,
        "loss_forward_seconds": loss_seconds,
        "backward_seconds": backward_seconds,
        "policy_num_parameters": rollout_module.policy.num_parameters,
        "device": "cpu", "dtype": "torch.float32",
        "cpu": platform.processor(), "peak_cuda_memory_bytes": None,
    })
    save(
        output, "safety_validation.json",
        safety_report(rollout.states, rollout.controls, batch, map_sdf),
    )
    lines = [
        f"total={number(value.total):.9f}",
        "components=" + ", ".join(
            f"{name}:{component_values[name]:.9f}" for name in component_names
        ),
        f"rollout_forward_seconds={rollout_seconds:.9f}",
        f"loss_forward_seconds={loss_seconds:.9f}",
        f"backward_seconds={backward_seconds:.9f}",
        f"total_grad_norm={number(total_grad_norm):.9f}",
        "Loss values and gradients do not mean the policy has been trained.",
        "T202 APG loss demo completed",
    ]
    text = "\n".join(lines) + "\n"
    (output / "stdout.log").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
