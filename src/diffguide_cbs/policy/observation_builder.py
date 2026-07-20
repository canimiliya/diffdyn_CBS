"""Deterministic construction of batched policy observations."""

from __future__ import annotations

import math
from collections.abc import Sequence
from numbers import Real

import torch

from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.geometry import OccupancyGridSDF

from .contracts import PolicyObservation, PolicyObservationSpec


class PolicyObservationBuilder:
    OFFSETS = ((0, 0), (0, 1), (0, -1), (-1, 0), (1, 0),
               (-1, 1), (1, 1), (-1, -1), (1, -1))

    def __init__(self, *, map_sdf: OccupancyGridSDF, spec: PolicyObservationSpec) -> None:
        if not isinstance(map_sdf, OccupancyGridSDF):
            raise TypeError("map_sdf must be an OccupancyGridSDF")
        if not isinstance(spec, PolicyObservationSpec):
            raise TypeError("spec must be a PolicyObservationSpec")
        self.map_sdf = map_sdf
        self.spec = spec

    @staticmethod
    def _sequence(value: object, name: str) -> tuple[object, ...]:
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            raise TypeError(f"{name} must be a sequence")
        return tuple(value)

    @staticmethod
    def _nonnegative(value: float, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be finite and non-negative")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative")
        return float(value)

    def build(
        self,
        states: Sequence[State2D],
        goals: Sequence[State2D],
        constraints: Sequence[Sequence[SpaceTimeConstraint]],
        *,
        robot_radius: float,
        safety_margin: float = 0.0,
        dtype: torch.dtype = torch.float32,
        device: torch.device | str | None = None,
    ) -> PolicyObservation:
        states_tuple = self._sequence(states, "states")
        goals_tuple = self._sequence(goals, "goals")
        constraints_tuple = self._sequence(constraints, "constraints")
        if not states_tuple or not (
            len(states_tuple) == len(goals_tuple) == len(constraints_tuple)
        ):
            raise ValueError("states, goals, and constraints must have equal positive lengths")
        if any(not isinstance(item, State2D) for item in states_tuple):
            raise TypeError("states must contain only State2D values")
        if any(not isinstance(item, State2D) for item in goals_tuple):
            raise TypeError("goals must contain only State2D values")
        nested = tuple(self._sequence(items, "constraints batch item") for items in constraints_tuple)
        if any(not isinstance(item, SpaceTimeConstraint) for items in nested for item in items):
            raise TypeError("constraints must contain only SpaceTimeConstraint values")
        radius = self._nonnegative(robot_radius, "robot_radius")
        margin = self._nonnegative(safety_margin, "safety_margin")
        if not isinstance(dtype, torch.dtype) or not dtype.is_floating_point:
            raise TypeError("dtype must be a floating torch.dtype")
        target_device = self.map_sdf.sdf_grid.device if device is None else torch.device(device)
        if target_device != self.map_sdf.sdf_grid.device:
            raise ValueError("device mismatch: map_sdf and positions must use the same device")

        ego = torch.tensor(
            [[s.px, s.py, s.vx, s.vy] for s in states_tuple],
            dtype=dtype, device=target_device,
        )
        goal_delta = torch.tensor(
            [[g.px-s.px, g.py-s.py, g.vx-s.vx, g.vy-s.vy]
             for s, g in zip(states_tuple, goals_tuple)],
            dtype=dtype, device=target_device,
        )
        offsets = torch.tensor(self.OFFSETS, dtype=dtype, device=target_device)
        positions = ego[:, None, :2] + offsets[None] * self.spec.sdf_sample_distance
        local_sdf = self.map_sdf.circle_clearance(positions, radius + margin)
        features = torch.zeros(
            (len(states_tuple), self.spec.max_constraints, 5),
            dtype=dtype, device=target_device,
        )
        mask = torch.zeros(
            (len(states_tuple), self.spec.max_constraints),
            dtype=torch.bool, device=target_device,
        )
        for batch_index, (current, items) in enumerate(zip(states_tuple, nested)):
            candidates = [
                (item, index) for index, item in enumerate(items)
                if item.end_step >= current.t
            ]
            candidates.sort(key=lambda pair: (
                pair[0].start_step,
                math.hypot(pair[0].center_x-current.px, pair[0].center_y-current.py),
                pair[0].agent_id,
                pair[1],
            ))
            for slot, (item, _) in enumerate(candidates[:self.spec.max_constraints]):
                features[batch_index, slot] = torch.tensor(
                    [item.center_x-current.px, item.center_y-current.py, item.radius,
                     item.start_step-current.t, item.end_step-current.t],
                    dtype=dtype, device=target_device,
                )
                mask[batch_index, slot] = True
        return PolicyObservation(ego, goal_delta, local_sdf, features, mask)

    def build_from_tensors(
        self,
        states: torch.Tensor,
        goals: torch.Tensor,
        time_steps: torch.Tensor,
        constraint_geometry: torch.Tensor,
        constraint_time_bounds: torch.Tensor,
        constraint_mask: torch.Tensor,
        *,
        robot_radius: float,
        safety_margin: float = 0.0,
    ) -> PolicyObservation:
        """Build the T200 observation without breaking tensor gradients."""
        tensors = (
            states, goals, time_steps, constraint_geometry,
            constraint_time_bounds, constraint_mask,
        )
        if any(not isinstance(value, torch.Tensor) for value in tensors):
            raise TypeError("all tensor observation inputs must be torch.Tensor values")
        if not torch.is_floating_point(states) or not torch.is_floating_point(goals):
            raise TypeError("states and goals must use floating dtypes")
        if states.ndim != 2 or states.shape[0] < 1 or states.shape[1] != 4:
            raise ValueError("states shape must be [batch, 4] with batch > 0")
        if goals.shape != states.shape:
            raise ValueError("goals shape must match states")
        if time_steps.ndim != 1 or time_steps.shape[0] != states.shape[0]:
            raise ValueError("time_steps shape must be [batch]")
        integer_dtypes = (torch.uint8, torch.int8, torch.int16, torch.int32, torch.int64)
        if time_steps.dtype not in integer_dtypes:
            raise TypeError("time_steps must use an integer dtype")
        batch = states.shape[0]
        expected_m = self.spec.max_constraints
        if constraint_geometry.shape != (batch, expected_m, 3):
            raise ValueError("constraint_geometry shape must be [batch, max_constraints, 3]")
        if not torch.is_floating_point(constraint_geometry):
            raise TypeError("constraint_geometry must use a floating dtype")
        if constraint_time_bounds.shape != (batch, expected_m, 2):
            raise ValueError(
                "constraint_time_bounds shape must be [batch, max_constraints, 2]"
            )
        if constraint_time_bounds.dtype not in integer_dtypes:
            raise TypeError("constraint_time_bounds must use an integer dtype")
        if constraint_mask.shape != (batch, expected_m) or constraint_mask.dtype != torch.bool:
            raise TypeError("constraint_mask must be a [batch, max_constraints] bool tensor")
        float_inputs = (states, goals, constraint_geometry)
        if len({value.dtype for value in float_inputs}) != 1:
            raise TypeError("floating tensor observation inputs must share one dtype")
        if len({value.device for value in tensors}) != 1:
            raise ValueError("all tensor observation inputs must share one device")
        if states.device != self.map_sdf.sdf_grid.device:
            raise ValueError("device mismatch: map_sdf and positions must use the same device")
        if any(not torch.isfinite(value).all() for value in float_inputs):
            raise ValueError("floating tensor observation inputs must be finite")
        if torch.any(time_steps < 0):
            raise ValueError("time_steps must be non-negative")
        if torch.any(constraint_geometry[..., 2] < 0):
            raise ValueError("constraint radii must be non-negative")
        if torch.any(constraint_time_bounds < 0):
            raise ValueError("constraint time bounds must be non-negative")
        if torch.any(
            constraint_time_bounds[..., 1] < constraint_time_bounds[..., 0]
        ):
            raise ValueError("constraint end steps must not precede start steps")
        if torch.count_nonzero(constraint_geometry[~constraint_mask]):
            raise ValueError("padding constraint geometry must be zero")
        if torch.count_nonzero(constraint_time_bounds[~constraint_mask]):
            raise ValueError("padding constraint time bounds must be zero")
        radius = self._nonnegative(robot_radius, "robot_radius")
        margin = self._nonnegative(safety_margin, "safety_margin")

        offsets = states.new_tensor(self.OFFSETS) * self.spec.sdf_sample_distance
        sample_positions = states[:, None, :2] + offsets[None]
        local_sdf = self.map_sdf.circle_clearance(
            sample_positions, radius + margin
        )
        relative_geometry = torch.cat(
            (
                constraint_geometry[..., :2] - states[:, None, :2],
                constraint_geometry[..., 2:3],
            ),
            dim=-1,
        )
        relative_times = (
            constraint_time_bounds - time_steps[:, None, None]
        ).to(states.dtype)
        features = torch.cat((relative_geometry, relative_times), dim=-1)
        features = torch.where(constraint_mask[..., None], features, torch.zeros_like(features))
        return PolicyObservation(
            states,
            goals - states,
            local_sdf,
            features,
            constraint_mask,
        )
