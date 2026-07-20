"""Train/validation-only diagnostics for APG quality failures."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import torch

from diffguide_cbs.collision import StaticCollisionChecker
from diffguide_cbs.core import State2D
from diffguide_cbs.tasksets import APGTask

from .losses import APGLossResult
from .rollout import APGRolloutResult


@dataclass(frozen=True, slots=True)
class APGTrajectoryDiagnostic:
    task_id: str
    terminal_position_error: float
    terminal_velocity_error: float
    minimum_position_error_over_time: float
    time_of_minimum_position_error: int
    velocity_error_at_minimum_position: float
    ever_goal_reached: bool
    terminal_goal_reached: bool
    first_static_collision_time: int | None
    static_collision_state_count: int
    mean_acceleration_norm: float
    maximum_acceleration_norm: float
    mean_primitive_entropy: float
    minimum_primitive_entropy: float
    zero_control_primitive_mean_weight: float
    primitive_mean_weights: tuple[float, ...]


def trajectory_diagnostics(
    tasks: Sequence[APGTask],
    rollout: APGRolloutResult,
    static_checker: StaticCollisionChecker,
    *,
    position_tolerance: float = .25,
    velocity_tolerance: float = .25,
) -> tuple[APGTrajectoryDiagnostic, ...]:
    values = tuple(tasks)
    rows = []
    states = rollout.states.detach().cpu()
    controls = rollout.controls.detach().cpu()
    weights = rollout.primitive_weights.detach().cpu()
    for index, task in enumerate(values):
        position_errors = torch.linalg.vector_norm(
            states[index, :, :2]
            - torch.tensor([task.goal.px, task.goal.py]), dim=-1)
        velocity_errors = torch.linalg.vector_norm(
            states[index, :, 2:]
            - torch.tensor([task.goal.vx, task.goal.vy]), dim=-1)
        closest = int(position_errors.argmin())
        reached = (position_errors <= position_tolerance) & (
            velocity_errors <= velocity_tolerance)
        collision_times = [
            task.start.t + step for step, state in enumerate(states[index].tolist())
            if not static_checker.state_static_valid(
                State2D(*state, task.start.t + step),
                radius=task.robot_radius, safety_margin=task.safety_margin)]
        acceleration_norms = torch.linalg.vector_norm(controls[index], dim=-1)
        entropy = -(weights[index] * weights[index].clamp_min(1e-12).log()).sum(dim=-1)
        rows.append(APGTrajectoryDiagnostic(
            task.task_id, float(position_errors[-1]), float(velocity_errors[-1]),
            float(position_errors[closest]), task.start.t + closest,
            float(velocity_errors[closest]), bool(reached.any()), bool(reached[-1]),
            collision_times[0] if collision_times else None, len(collision_times),
            float(acceleration_norms.mean()), float(acceleration_norms.max()),
            float(entropy.mean()), float(entropy.min()),
            float(weights[index, :, 0].mean()),
            tuple(float(value) for value in weights[index].mean(dim=0))))
    return tuple(rows)


def weighted_loss_values(losses: APGLossResult, config) -> dict[str, float]:
    return {
        name: float(getattr(losses, name).detach())
        * float(getattr(config, f"{name}_weight"))
        for name in ("goal", "obstacle", "dynamic", "control", "smoothness", "boundary")}


def component_gradient_norms(
    losses: APGLossResult, parameters: Sequence[torch.nn.Parameter]
) -> dict[str, float]:
    result = {}
    for name in ("goal", "obstacle", "dynamic", "control", "smoothness", "boundary"):
        gradients = torch.autograd.grad(
            getattr(losses, name), tuple(parameters), retain_graph=True,
            allow_unused=True)
        squares = [gradient.square().sum() for gradient in gradients
                   if gradient is not None]
        result[name] = float(torch.sqrt(sum(squares)).detach()) if squares else 0.
    return result
