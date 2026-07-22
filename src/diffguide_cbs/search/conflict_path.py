"""Independent cumulative conflict accounting for fixed external tracks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Sequence

from diffguide_cbs.collision.trajectory_semantics import state_at_time
from diffguide_cbs.core import Trajectory


@dataclass(frozen=True, slots=True)
class PairwiseCollisionModel:
    robot_radius: float
    safety_margin: float = 0.0
    geometry_tolerance: float = 1e-12

    def __post_init__(self) -> None:
        for name in ("robot_radius", "safety_margin", "geometry_tolerance"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                raise TypeError(f"{name} must be a finite non-negative real number")
            if value < 0:
                raise ValueError(f"{name} must be a finite non-negative real number")

    @property
    def distance_threshold(self) -> float:
        return 2.0 * self.robot_radius + self.safety_margin


def _point_to_segment_distance_sq(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return px * px + py * py
    fraction = max(0.0, min(1.0, -(ax * dx + ay * dy) / length_sq))
    qx, qy = ax + fraction * dx, ay + fraction * dy
    return qx * qx + qy * qy


def _interval_collision(
    robot: Trajectory,
    other: Trajectory,
    start: float,
    end: float,
    model: PairwiseCollisionModel,
    terminal_wait: bool,
) -> bool:
    breakpoints = {float(start), float(end)}
    breakpoints.update(float(state.t) for state in other.states if start < state.t < end)
    for left, right in zip(sorted(breakpoints), sorted(breakpoints)[1:]):
        robot_left = state_at_time(robot, left, terminal_wait=terminal_wait)
        robot_right = state_at_time(robot, right, terminal_wait=terminal_wait)
        other_left = state_at_time(other, left, terminal_wait=terminal_wait)
        other_right = state_at_time(other, right, terminal_wait=terminal_wait)
        distance_sq = _point_to_segment_distance_sq(
            robot_left.px - other_left.px,
            robot_left.py - other_left.py,
            (robot_left.px - other_left.px),
            (robot_left.py - other_left.py),
            (robot_right.px - other_right.px),
            (robot_right.py - other_right.py),
        )
        threshold = model.distance_threshold
        if distance_sq <= threshold * threshold + model.geometry_tolerance:
            return True
    if start == end:
        robot_state = state_at_time(robot, start, terminal_wait=terminal_wait)
        other_state = state_at_time(other, start, terminal_wait=terminal_wait)
        dx = robot_state.px - other_state.px
        dy = robot_state.py - other_state.py
        return dx * dx + dy * dy <= model.distance_threshold**2 + model.geometry_tolerance
    return False


def count_edge_conflict_steps(
    robot_edge: Trajectory,
    other_paths: Sequence[Trajectory],
    collision_model: PairwiseCollisionModel,
    terminal_wait: bool = True,
) -> int:
    if not isinstance(robot_edge, Trajectory):
        raise TypeError("robot_edge must be a Trajectory")
    if isinstance(other_paths, (str, bytes)) or not isinstance(other_paths, Sequence):
        raise TypeError("other_paths must be a sequence of Trajectory values")
    if any(not isinstance(path, Trajectory) for path in other_paths):
        raise TypeError("other_paths must contain only Trajectory values")
    if not isinstance(collision_model, PairwiseCollisionModel):
        raise TypeError("collision_model must be a PairwiseCollisionModel")
    if not isinstance(terminal_wait, bool):
        raise TypeError("terminal_wait must be a bool")
    if any(path.start.t > robot_edge.start.t for path in other_paths):
        raise ValueError("external paths must start no later than robot_edge.start.t")
    total = 0
    for start, end in zip(robot_edge.states, robot_edge.states[1:]):
        if any(
            _interval_collision(
                robot_edge, path, start.t, end.t, collision_model, terminal_wait
            )
            for path in other_paths
        ):
            total += 1
    return total


def cumulative_path_conflict(
    parent_c_path: int,
    robot_edge: Trajectory,
    other_paths: Sequence[Trajectory],
    collision_model: PairwiseCollisionModel,
    terminal_wait: bool = True,
) -> int:
    if isinstance(parent_c_path, bool) or not isinstance(parent_c_path, int) or parent_c_path < 0:
        raise ValueError("parent_c_path must be a non-negative integer")
    return parent_c_path + count_edge_conflict_steps(
        robot_edge, other_paths, collision_model, terminal_wait
    )


delta_c_edge = count_edge_conflict_steps
