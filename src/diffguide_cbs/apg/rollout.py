"""Closed-loop differentiable rollout through a soft fixed-primitive mixture."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

import torch
from torch import nn

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.policy import PolicyObservationBuilder
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary

from .policy import APGPrimitivePolicy


_INTEGER_DTYPES = (torch.uint8, torch.int8, torch.int16, torch.int32, torch.int64)


@dataclass(frozen=True, slots=True)
class APGRolloutConfig:
    decision_horizon: int
    temperature: float = 1.0

    def __post_init__(self) -> None:
        if isinstance(self.decision_horizon, bool) or not isinstance(
            self.decision_horizon, int
        ):
            raise TypeError("decision_horizon must be a positive integer")
        if self.decision_horizon < 1:
            raise ValueError("decision_horizon must be a positive integer")
        if isinstance(self.temperature, bool) or not isinstance(self.temperature, Real):
            raise TypeError("temperature must be a finite positive real number")
        if not math.isfinite(self.temperature) or self.temperature <= 0:
            raise ValueError("temperature must be a finite positive real number")


@dataclass(frozen=True, slots=True)
class APGRolloutBatch:
    initial_states: torch.Tensor
    goals: torch.Tensor
    start_steps: torch.Tensor
    constraint_geometry: torch.Tensor
    constraint_time_bounds: torch.Tensor
    constraint_mask: torch.Tensor

    def __post_init__(self) -> None:
        values = (
            self.initial_states, self.goals, self.start_steps,
            self.constraint_geometry, self.constraint_time_bounds,
            self.constraint_mask,
        )
        if any(not isinstance(value, torch.Tensor) for value in values):
            raise TypeError("all rollout batch fields must be torch.Tensor values")
        if not torch.is_floating_point(self.initial_states):
            raise TypeError("initial_states must use a floating dtype")
        if self.initial_states.ndim != 2 or self.initial_states.shape[0] < 1:
            raise ValueError("initial_states shape must be [batch, 4]")
        if self.initial_states.shape[1] != 4 or self.goals.shape != self.initial_states.shape:
            raise ValueError("initial_states and goals shapes must be [batch, 4]")
        if not torch.is_floating_point(self.goals):
            raise TypeError("goals must use a floating dtype")
        batch = self.initial_states.shape[0]
        if self.start_steps.ndim != 1 or self.start_steps.shape[0] != batch:
            raise ValueError("start_steps shape must be [batch]")
        if self.start_steps.dtype not in _INTEGER_DTYPES:
            raise TypeError("start_steps must use an integer dtype")
        if self.constraint_geometry.ndim != 3 or self.constraint_geometry.shape[:1] != (batch,):
            raise ValueError("constraint_geometry shape must be [batch, M, 3]")
        if self.constraint_geometry.shape[2] != 3 or not torch.is_floating_point(
            self.constraint_geometry
        ):
            raise TypeError("constraint_geometry must be a floating [batch, M, 3] tensor")
        constraints = self.constraint_geometry.shape[1]
        if self.constraint_time_bounds.shape != (batch, constraints, 2):
            raise ValueError("constraint_time_bounds shape must be [batch, M, 2]")
        if self.constraint_time_bounds.dtype not in _INTEGER_DTYPES:
            raise TypeError("constraint_time_bounds must use an integer dtype")
        if (
            self.constraint_mask.shape != (batch, constraints)
            or self.constraint_mask.dtype != torch.bool
        ):
            raise TypeError("constraint_mask must be a bool [batch, M] tensor")
        floats = (self.initial_states, self.goals, self.constraint_geometry)
        if len({value.dtype for value in floats}) != 1:
            raise TypeError("floating rollout batch fields must share one dtype")
        if len({value.device for value in values}) != 1:
            raise ValueError("all rollout batch fields must share one device")
        if any(not torch.isfinite(value).all() for value in floats):
            raise ValueError("floating rollout batch fields must be finite")
        if torch.any(self.start_steps < 0):
            raise ValueError("start_steps must be non-negative")
        if torch.any(self.constraint_geometry[..., 2] < 0):
            raise ValueError("constraint radii must be non-negative")
        if torch.any(self.constraint_time_bounds < 0):
            raise ValueError("constraint time bounds must be non-negative")
        if torch.any(
            self.constraint_time_bounds[..., 1] < self.constraint_time_bounds[..., 0]
        ):
            raise ValueError("constraint end steps must not precede start steps")
        if torch.count_nonzero(self.constraint_geometry[~self.constraint_mask]):
            raise ValueError("padding constraint geometry must be zero")
        if torch.count_nonzero(self.constraint_time_bounds[~self.constraint_mask]):
            raise ValueError("padding constraint time bounds must be zero")


@dataclass(frozen=True, slots=True)
class APGRolloutResult:
    states: torch.Tensor
    decision_states: torch.Tensor
    controls: torch.Tensor
    primitive_scores: torch.Tensor
    primitive_weights: torch.Tensor
    flat_observations: torch.Tensor
    time_steps: torch.Tensor

    def __post_init__(self) -> None:
        floats = (
            self.states, self.decision_states, self.controls,
            self.primitive_scores, self.primitive_weights,
            self.flat_observations,
        )
        if any(not isinstance(value, torch.Tensor) for value in (*floats, self.time_steps)):
            raise TypeError("all rollout result fields must be torch.Tensor values")
        if any(not torch.is_floating_point(value) for value in floats):
            raise TypeError("floating rollout result fields must use floating dtypes")
        if len({value.dtype for value in floats}) != 1:
            raise TypeError("floating rollout result fields must share one dtype")
        if len({value.device for value in (*floats, self.time_steps)}) != 1:
            raise ValueError("all rollout result fields must share one device")
        if any(not torch.isfinite(value).all() for value in floats):
            raise ValueError("floating rollout result fields must be finite")
        if self.time_steps.dtype not in _INTEGER_DTYPES:
            raise TypeError("time_steps must use an integer dtype")
        if self.states.ndim != 3 or self.states.shape[0] < 1 or self.states.shape[2] != 4:
            raise ValueError("states shape must be [batch, total_steps + 1, 4]")
        batch, state_count, _ = self.states.shape
        if (
            self.decision_states.ndim != 3
            or self.decision_states.shape[0] != batch
            or self.decision_states.shape[2] != 4
            or self.decision_states.shape[1] < 2
        ):
            raise ValueError("decision_states shape must be [batch, horizon + 1, 4]")
        horizon = self.decision_states.shape[1] - 1
        total_steps = state_count - 1
        if total_steps < 1 or total_steps % horizon:
            raise ValueError("total micro steps must be divisible by decision horizon")
        primitive_steps = total_steps // horizon
        if self.controls.shape != (batch, total_steps, 2):
            raise ValueError("controls shape must be [batch, total_steps, 2]")
        if (
            self.primitive_scores.ndim != 3
            or self.primitive_scores.shape[:2] != (batch, horizon)
            or self.primitive_scores.shape[2] < 1
        ):
            raise ValueError("primitive_scores shape must be [batch, horizon, primitives]")
        if self.primitive_weights.shape != self.primitive_scores.shape:
            raise ValueError("primitive_weights shape must match primitive_scores")
        if self.flat_observations.ndim != 3 or self.flat_observations.shape[:2] != (
            batch, horizon
        ):
            raise ValueError("flat_observations shape must be [batch, horizon, features]")
        if self.time_steps.shape != (batch, state_count):
            raise ValueError("time_steps shape must match state sequence")
        if torch.any(self.time_steps < 0):
            raise ValueError("time_steps must be non-negative")
        if not torch.allclose(
            self.decision_states, self.states[:, ::primitive_steps, :]
        ):
            raise ValueError("decision_states must sample states at primitive boundaries")
        if not torch.allclose(
            self.primitive_weights.sum(dim=-1),
            torch.ones_like(self.primitive_weights[..., 0]),
        ):
            raise ValueError("primitive weights must sum to one")


class APGRollout(nn.Module):
    """Rebuild observations and mix every primitive at each decision step."""

    def __init__(
        self,
        *,
        policy: APGPrimitivePolicy,
        observation_builder: PolicyObservationBuilder,
        dynamics: DifferentiableDoubleIntegrator,
        primitive_library: FixedMotionPrimitiveLibrary,
        config: APGRolloutConfig,
    ) -> None:
        super().__init__()
        if not isinstance(policy, APGPrimitivePolicy):
            raise TypeError("policy must be an APGPrimitivePolicy")
        if not isinstance(observation_builder, PolicyObservationBuilder):
            raise TypeError("observation_builder must be a PolicyObservationBuilder")
        if not isinstance(dynamics, DifferentiableDoubleIntegrator):
            raise TypeError("dynamics must be a DifferentiableDoubleIntegrator")
        if not isinstance(primitive_library, FixedMotionPrimitiveLibrary):
            raise TypeError("primitive_library must be a FixedMotionPrimitiveLibrary")
        if not isinstance(config, APGRolloutConfig):
            raise TypeError("config must be an APGRolloutConfig")
        if policy.config.num_primitives != len(primitive_library):
            raise ValueError("policy primitive count must match primitive library")
        expected_dim = 8 + 9 + 6 * observation_builder.spec.max_constraints
        if policy.config.observation_dim != expected_dim:
            raise ValueError("policy observation dimension must match T200 flatten dimension")
        if dynamics.amax is not None and primitive_library.amax > dynamics.amax:
            raise ValueError("primitive library amax must not exceed dynamics amax")
        reference = next(policy.parameters())
        if reference.device != observation_builder.map_sdf.sdf_grid.device:
            raise ValueError("policy and map SDF devices must match at construction")
        self.policy = policy
        self.observation_builder = observation_builder
        self.dynamics = dynamics
        self.primitive_library = primitive_library
        self.config = config

    def forward(
        self,
        batch: APGRolloutBatch,
        *,
        robot_radius: float,
        safety_margin: float = 0.0,
        decision_horizon: int | None = None,
    ) -> APGRolloutResult:
        if not isinstance(batch, APGRolloutBatch):
            raise TypeError("batch must be an APGRolloutBatch")
        if batch.constraint_geometry.shape[1] != self.observation_builder.spec.max_constraints:
            raise ValueError("batch constraint dimension must match observation spec")
        reference = next(self.policy.parameters())
        if batch.initial_states.dtype != reference.dtype:
            raise TypeError("rollout batch and policy dtype must match")
        if batch.initial_states.device != reference.device:
            raise ValueError("rollout batch and policy device must match")
        if batch.initial_states.device != self.observation_builder.map_sdf.sdf_grid.device:
            raise ValueError("rollout batch and map SDF device must match")
        if decision_horizon is None:
            effective_horizon = self.config.decision_horizon
        else:
            if isinstance(decision_horizon, bool) or not isinstance(decision_horizon, int):
                raise TypeError("decision_horizon must be a positive integer")
            if decision_horizon < 1:
                raise ValueError("decision_horizon must be a positive integer")
            effective_horizon = decision_horizon

        primitive_controls = self.primitive_library.to_action_tensor(
            dtype=batch.initial_states.dtype, device=batch.initial_states.device
        )
        current_states = batch.initial_states
        current_times = batch.start_steps
        state_segments = [current_states[:, None, :]]
        decision_states = [current_states]
        controls = []
        scores = []
        weights = []
        observations = []
        for _ in range(effective_horizon):
            observation = self.observation_builder.build_from_tensors(
                current_states,
                batch.goals,
                current_times,
                batch.constraint_geometry,
                batch.constraint_time_bounds,
                batch.constraint_mask,
                robot_radius=robot_radius,
                safety_margin=safety_margin,
            )
            action = self.policy(observation)
            step_weights = torch.softmax(
                action.scores / self.config.temperature, dim=-1
            )
            mixed_controls = torch.einsum(
                "bn,npd->bpd", step_weights, primitive_controls
            )
            local_states = self.dynamics.rollout(current_states, mixed_controls)
            current_states = local_states[:, -1, :]
            current_times = current_times + self.primitive_library.primitive_steps
            state_segments.append(local_states[:, 1:, :])
            decision_states.append(current_states)
            controls.append(mixed_controls)
            scores.append(action.scores)
            weights.append(step_weights)
            observations.append(observation.flatten())

        total_steps = effective_horizon * self.primitive_library.primitive_steps
        time_offsets = torch.arange(
            total_steps + 1, dtype=batch.start_steps.dtype, device=batch.start_steps.device
        )
        return APGRolloutResult(
            states=torch.cat(state_segments, dim=1),
            decision_states=torch.stack(decision_states, dim=1),
            controls=torch.cat(controls, dim=1),
            primitive_scores=torch.stack(scores, dim=1),
            primitive_weights=torch.stack(weights, dim=1),
            flat_observations=torch.stack(observations, dim=1),
            time_steps=batch.start_steps[:, None] + time_offsets[None],
        )
