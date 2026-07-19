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

    def __init__(self, dt: float) -> None:
        super().__init__()
        if isinstance(dt, bool) or not isinstance(dt, Real):
            raise TypeError("dt must be a finite positive real number")
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("dt must be finite and positive")
        self._dt = float(dt)

    @property
    def dt(self) -> float:
        return self._dt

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

        position = state[:, :2]
        velocity = state[:, 2:]
        next_position = position + velocity * self.dt + 0.5 * action * self.dt**2
        next_velocity = velocity + action * self.dt
        return torch.cat((next_position, next_velocity), dim=-1)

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
