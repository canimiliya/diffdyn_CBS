"""Differentiable APG loss components without optimization or training logic."""

from __future__ import annotations

import math
from dataclasses import dataclass, fields
from numbers import Real

import torch
from torch import nn
from torch.nn import functional as F

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF

from .rollout import APGRolloutBatch, APGRolloutResult


@dataclass(frozen=True, slots=True)
class APGLossConfig:
    goal_weight: float = 1.0
    obstacle_weight: float = 1.0
    dynamic_weight: float = 1.0
    control_weight: float = 0.01
    smoothness_weight: float = 0.01
    boundary_weight: float = 1.0
    goal_velocity_scale: float = 1.0
    obstacle_softness: float = 0.05
    dynamic_softness: float = 0.05

    def __post_init__(self) -> None:
        nonnegative = (
            "goal_weight",
            "obstacle_weight",
            "dynamic_weight",
            "control_weight",
            "smoothness_weight",
            "boundary_weight",
            "goal_velocity_scale",
        )
        positive = ("obstacle_softness", "dynamic_softness")
        for name in nonnegative:
            self._validate_real(getattr(self, name), name, strictly_positive=False)
        for name in positive:
            self._validate_real(getattr(self, name), name, strictly_positive=True)

    @staticmethod
    def _validate_real(value: float, name: str, *, strictly_positive: bool) -> None:
        description = "positive" if strictly_positive else "non-negative"
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite {description} real number")
        if not math.isfinite(value) or (value <= 0 if strictly_positive else value < 0):
            raise ValueError(f"{name} must be a finite {description} real number")


@dataclass(frozen=True, slots=True)
class APGLossResult:
    total: torch.Tensor
    goal: torch.Tensor
    obstacle: torch.Tensor
    dynamic: torch.Tensor
    control: torch.Tensor
    smoothness: torch.Tensor
    boundary: torch.Tensor
    terminal_position_error: torch.Tensor
    terminal_velocity_error: torch.Tensor
    minimum_static_clearance: torch.Tensor
    minimum_dynamic_clearance: torch.Tensor
    maximum_speed: torch.Tensor
    maximum_acceleration: torch.Tensor

    def __post_init__(self) -> None:
        values = tuple(getattr(self, field.name) for field in fields(self))
        if any(not isinstance(value, torch.Tensor) for value in values):
            raise TypeError("all loss result fields must be torch.Tensor values")
        if any(value.ndim != 0 for value in values):
            raise ValueError("all loss result fields must be scalar tensors")
        if any(not torch.is_floating_point(value) for value in values):
            raise TypeError("all loss result fields must use floating dtypes")
        if len({value.dtype for value in values}) != 1:
            raise TypeError("all loss result fields must share one dtype")
        if len({value.device for value in values}) != 1:
            raise ValueError("all loss result fields must share one device")
        if any(not torch.isfinite(value) for value in values):
            raise ValueError("all loss result fields must be finite")


class APGLoss(nn.Module):
    """Compute the six fixed T202 loss components and their diagnostics."""

    def __init__(
        self,
        *,
        map_sdf: OccupancyGridSDF,
        dynamics: DifferentiableDoubleIntegrator,
        config: APGLossConfig,
    ) -> None:
        super().__init__()
        if not isinstance(map_sdf, OccupancyGridSDF):
            raise TypeError("map_sdf must be an OccupancyGridSDF")
        if not isinstance(dynamics, DifferentiableDoubleIntegrator):
            raise TypeError("dynamics must be a DifferentiableDoubleIntegrator")
        if not isinstance(config, APGLossConfig):
            raise TypeError("config must be an APGLossConfig")
        self.map_sdf = map_sdf
        self.dynamics = dynamics
        self.config = config

    @staticmethod
    def _nonnegative_real(value: float, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite non-negative real number")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative real number")
        return float(value)

    @staticmethod
    def _soft_hinge(value: torch.Tensor, softness: float) -> torch.Tensor:
        return F.softplus(value / softness) * softness

    def _validate_inputs(
        self, rollout: APGRolloutResult, batch: APGRolloutBatch
    ) -> None:
        if not isinstance(rollout, APGRolloutResult):
            raise TypeError("rollout must be an APGRolloutResult")
        if not isinstance(batch, APGRolloutBatch):
            raise TypeError("batch must be an APGRolloutBatch")
        batch_size = batch.initial_states.shape[0]
        if rollout.states.shape[0] != batch_size:
            raise ValueError("rollout and input batch sizes must match")
        if rollout.states[:, 0].shape != batch.initial_states.shape:
            raise ValueError("rollout initial state shape must match batch initial_states")
        if batch.goals.shape != batch.initial_states.shape:
            raise ValueError("batch goals shape must match initial_states")
        if rollout.time_steps.shape != rollout.states.shape[:2]:
            raise ValueError("rollout time_steps shape must match states")
        if batch.constraint_geometry.shape[:2] != batch.constraint_mask.shape:
            raise ValueError("constraint dimensions must match")
        float_inputs = (
            rollout.states,
            rollout.controls,
            batch.initial_states,
            batch.goals,
            batch.constraint_geometry,
        )
        if len({value.dtype for value in float_inputs}) != 1:
            raise TypeError("loss floating inputs must share one dtype")
        tensors = (*float_inputs, rollout.time_steps, batch.constraint_time_bounds,
                   batch.constraint_mask)
        if len({value.device for value in tensors}) != 1:
            raise ValueError("all loss inputs must share one device")
        if rollout.states.device != self.map_sdf.sdf_grid.device:
            raise ValueError("rollout positions and map SDF device must match")
        if any(not torch.isfinite(value).all() for value in float_inputs):
            raise ValueError("all floating loss inputs must be finite")

    def forward(
        self,
        rollout: APGRolloutResult,
        batch: APGRolloutBatch,
        *,
        robot_radius: float,
        safety_margin: float = 0.0,
    ) -> APGLossResult:
        self._validate_inputs(rollout, batch)
        radius = self._nonnegative_real(robot_radius, "robot_radius")
        margin = self._nonnegative_real(safety_margin, "safety_margin")

        terminal = rollout.states[:, -1]
        position_error = terminal[:, :2] - batch.goals[:, :2]
        velocity_error = terminal[:, 2:] - batch.goals[:, 2:]
        goal = (
            position_error.square().sum(dim=-1)
            + self.config.goal_velocity_scale
            * velocity_error.square().sum(dim=-1)
        ).mean()
        terminal_position_error = torch.linalg.vector_norm(
            position_error, dim=-1
        ).mean()
        terminal_velocity_error = torch.linalg.vector_norm(
            velocity_error, dim=-1
        ).mean()

        static_clearance = self.map_sdf.circle_clearance(
            rollout.states[..., :2], radius + margin
        )
        obstacle = self._soft_hinge(
            -static_clearance, self.config.obstacle_softness
        ).square().mean()
        minimum_static_clearance = static_clearance.amin()

        if batch.constraint_geometry.shape[1] == 0:
            dynamic = rollout.states.sum() * 0
            minimum_dynamic_clearance = dynamic
        else:
            positions = rollout.states[..., None, :2]
            centers = batch.constraint_geometry[:, None, :, :2]
            constraint_radii = batch.constraint_geometry[:, None, :, 2]
            dynamic_clearance = torch.linalg.vector_norm(
                positions - centers, dim=-1
            ) - constraint_radii
            times = rollout.time_steps[..., None]
            starts = batch.constraint_time_bounds[:, None, :, 0]
            ends = batch.constraint_time_bounds[:, None, :, 1]
            active = (
                batch.constraint_mask[:, None, :]
                & (times >= starts)
                & (times <= ends)
            )
            dynamic_penalty = self._soft_hinge(
                -dynamic_clearance, self.config.dynamic_softness
            ).square()
            active_values = torch.where(
                active, dynamic_penalty, torch.zeros_like(dynamic_penalty)
            )
            active_count = active.sum()
            dynamic = (
                active_values.sum()
                / active_count.clamp_min(1).to(rollout.states.dtype)
            )
            finite_sentinel = torch.full_like(
                dynamic_clearance, torch.finfo(rollout.states.dtype).max
            )
            active_clearance = torch.where(
                active, dynamic_clearance, finite_sentinel
            )
            minimum_dynamic_clearance = torch.where(
                active.any(), active_clearance.amin(), rollout.states.sum() * 0
            )

        control = rollout.controls.square().sum(dim=-1).mean()
        if rollout.controls.shape[1] < 2:
            smoothness = rollout.controls.sum() * 0
        else:
            control_delta = rollout.controls[:, 1:] - rollout.controls[:, :-1]
            smoothness = control_delta.square().sum(dim=-1).mean()

        speed = torch.linalg.vector_norm(rollout.states[..., 2:], dim=-1)
        acceleration = torch.linalg.vector_norm(rollout.controls, dim=-1)
        zero = rollout.states.sum() * 0
        speed_boundary = (
            torch.relu(speed - self.dynamics.vmax).square().mean()
            if self.dynamics.vmax is not None else zero
        )
        acceleration_boundary = (
            torch.relu(acceleration - self.dynamics.amax).square().mean()
            if self.dynamics.amax is not None else zero
        )
        boundary = speed_boundary + acceleration_boundary
        maximum_speed = speed.amax()
        maximum_acceleration = acceleration.amax()

        total = (
            self.config.goal_weight * goal
            + self.config.obstacle_weight * obstacle
            + self.config.dynamic_weight * dynamic
            + self.config.control_weight * control
            + self.config.smoothness_weight * smoothness
            + self.config.boundary_weight * boundary
        )
        return APGLossResult(
            total=total,
            goal=goal,
            obstacle=obstacle,
            dynamic=dynamic,
            control=control,
            smoothness=smoothness,
            boundary=boundary,
            terminal_position_error=terminal_position_error,
            terminal_velocity_error=terminal_velocity_error,
            minimum_static_clearance=minimum_static_clearance,
            minimum_dynamic_clearance=minimum_dynamic_clearance,
            maximum_speed=maximum_speed,
            maximum_acceleration=maximum_acceleration,
        )
