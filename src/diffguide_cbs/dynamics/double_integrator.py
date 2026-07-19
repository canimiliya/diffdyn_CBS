"""Analytically discretized planar double-integrator dynamics."""

from __future__ import annotations

import math
from numbers import Real

import torch
from torch import nn


class DifferentiableDoubleIntegrator(nn.Module):
    """Propagate batched planar states while preserving PyTorch autograd."""

    STATE_DIM = 4
    ACTION_DIM = 2

    def __init__(
        self,
        dt: float,
        *,
        vmax: float | None = None,
        amax: float | None = None,
    ) -> None:
        super().__init__()
        if isinstance(dt, bool) or not isinstance(dt, Real):
            raise TypeError("dt must be a finite positive real number")
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("dt must be finite and positive")
        self._dt = float(dt)
        self._vmax = self._validate_bound(vmax, "vmax")
        self._amax = self._validate_bound(amax, "amax")

    @property
    def dt(self) -> float:
        return self._dt

    @property
    def vmax(self) -> float | None:
        return self._vmax

    @property
    def amax(self) -> float | None:
        return self._amax

    @staticmethod
    def _validate_bound(value: float | None, name: str) -> float | None:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite positive real number")
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite positive real number")
        return float(value)

    @staticmethod
    def _validate_tensor(tensor: object, name: str) -> torch.Tensor:
        if not isinstance(tensor, torch.Tensor):
            raise TypeError(f"{name} must be a torch.Tensor")
        if not torch.is_floating_point(tensor):
            raise TypeError(f"{name} must use a floating dtype")
        return tensor

    def step(self, state: torch.Tensor, action: torch.Tensor) -> torch.Tensor:
        """Advance a `[batch, 4]` state by one constant-acceleration step."""
        state = self._validate_tensor(state, "state")
        action = self._validate_tensor(action, "action")
        if state.ndim != 2 or state.shape[1] != self.STATE_DIM:
            raise ValueError("state shape must be [batch, 4]")
        if action.ndim != 2 or action.shape[1] != self.ACTION_DIM:
            raise ValueError("action shape must be [batch, 2]")
        self._validate_compatibility(state, action)

        applied_action = self.clamp_action(action)
        position = state[:, :2]
        velocity = state[:, 2:]
        next_position = position + velocity * self.dt + 0.5 * applied_action * self.dt**2
        raw_next_velocity = velocity + applied_action * self.dt
        next_velocity = self.clamp_velocity(raw_next_velocity)
        return torch.cat((next_position, next_velocity), dim=-1)

    def clamp_action(self, action: torch.Tensor) -> torch.Tensor:
        """Project 2-D acceleration vectors onto the configured L2 ball."""
        action = self._validate_vector(action, "action")
        return self._project_to_l2_ball(action, self.amax)

    def clamp_velocity(self, velocity: torch.Tensor) -> torch.Tensor:
        """Project 2-D velocity vectors onto the configured L2 ball."""
        velocity = self._validate_vector(velocity, "velocity")
        return self._project_to_l2_ball(velocity, self.vmax)

    def _validate_vector(self, vector: object, name: str) -> torch.Tensor:
        if not isinstance(vector, torch.Tensor):
            raise TypeError(f"{name} must be a torch.Tensor")
        if not torch.is_floating_point(vector):
            raise TypeError(f"{name} must use a floating point dtype")
        if vector.ndim < 1 or vector.shape[-1] != self.ACTION_DIM:
            raise ValueError(f"{name} last dimension must be 2")
        return vector

    @staticmethod
    def _project_to_l2_ball(
        vectors: torch.Tensor,
        max_norm: float | None,
    ) -> torch.Tensor:
        if max_norm is None:
            return vectors
        norms = torch.linalg.vector_norm(vectors, ord=2, dim=-1, keepdim=True)
        safe_norms = norms.clamp_min(torch.finfo(vectors.dtype).tiny)
        scale = torch.clamp(max_norm / safe_norms, max=1.0)
        return vectors * scale

    def rollout(self, state0: torch.Tensor, actions: torch.Tensor) -> torch.Tensor:
        """Roll out `[batch, horizon, 2]` actions including the initial state."""
        state0 = self._validate_tensor(state0, "state0")
        actions = self._validate_tensor(actions, "actions")
        if state0.ndim != 2 or state0.shape[1] != self.STATE_DIM:
            raise ValueError("state0 shape must be [batch, 4]")
        if actions.ndim != 3 or actions.shape[2] != self.ACTION_DIM:
            raise ValueError("actions shape must be [batch, horizon, 2]")
        self._validate_compatibility(state0, actions)

        current = state0
        states = [state0]
        for step_index in range(actions.shape[1]):
            current = self.step(current, actions[:, step_index, :])
            states.append(current)
        return torch.stack(states, dim=1)

    @staticmethod
    def _validate_compatibility(state: torch.Tensor, action: torch.Tensor) -> None:
        if state.shape[0] != action.shape[0]:
            raise ValueError("state and action batch sizes must match")
        if state.dtype != action.dtype:
            raise TypeError("state and action dtype must match")
        if state.device != action.device:
            raise ValueError("state and action device must match")
