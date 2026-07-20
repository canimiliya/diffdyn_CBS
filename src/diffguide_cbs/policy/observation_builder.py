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
