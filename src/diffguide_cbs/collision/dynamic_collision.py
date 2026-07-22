"""Continuous checks between piecewise-linear trajectories and space-time constraints."""

from __future__ import annotations

import math
from collections.abc import Sequence
from numbers import Real

from diffguide_cbs.core import SpaceTimeConstraint, State2D, Trajectory
from .trajectory_semantics import state_at_time


def _point_to_segment_distance_sq(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return (px - ax) ** 2 + (py - ay) ** 2
    fraction = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    qx, qy = ax + fraction * dx, ay + fraction * dy
    return (px - qx) ** 2 + (py - qy) ** 2


class SpaceTimeCollisionChecker:
    """Validate a saved trajectory against closed circular space-time constraints."""

    def __init__(self, *, geometry_tolerance: float = 1e-12) -> None:
        if isinstance(geometry_tolerance, bool) or not isinstance(geometry_tolerance, Real):
            raise TypeError("geometry_tolerance must be a finite non-negative real number")
        if not math.isfinite(geometry_tolerance) or geometry_tolerance < 0:
            raise ValueError("geometry_tolerance must be a finite non-negative real number")
        self._tolerance = float(geometry_tolerance)

    @staticmethod
    def state_at_time(
        trajectory: Trajectory,
        query_time: float,
        *,
        terminal_wait: bool = True,
    ):
        """Expose the shared trajectory query through the collision checker."""
        return state_at_time(trajectory, query_time, terminal_wait)

    @staticmethod
    def _position_at(start: object, end: object, time: float) -> tuple[float, float]:
        fraction = (time - start.t) / (end.t - start.t)
        return (
            start.px + fraction * (end.px - start.px),
            start.py + fraction * (end.py - start.py),
        )

    def _constraint_valid(self, trajectory: Trajectory, constraint: SpaceTimeConstraint) -> bool:
        if constraint.end_step < trajectory.start.t:
            return True
        threshold = constraint.radius**2 + self._tolerance
        for start, end in zip(trajectory.states, trajectory.states[1:]):
            overlap_start = max(start.t, constraint.start_step)
            overlap_end = min(end.t, constraint.end_step)
            if overlap_start <= overlap_end:
                ax, ay = self._position_at(start, end, overlap_start)
                bx, by = self._position_at(start, end, overlap_end)
                if _point_to_segment_distance_sq(
                    constraint.center_x, constraint.center_y, ax, ay, bx, by
                ) <= threshold:
                    return False
        if constraint.end_step >= trajectory.end.t:
            wait_start = max(trajectory.end.t, constraint.start_step)
            if wait_start <= constraint.end_step:
                waited = state_at_time(trajectory, wait_start, terminal_wait=True)
                distance_sq = (waited.px - constraint.center_x) ** 2 + (
                    waited.py - constraint.center_y
                ) ** 2
                if distance_sq <= threshold:
                    return False
        return True

    @staticmethod
    def _validated_constraints(
        constraints: Sequence[SpaceTimeConstraint],
    ) -> tuple[SpaceTimeConstraint, ...]:
        if isinstance(constraints, (str, bytes)) or not isinstance(constraints, Sequence):
            raise TypeError("constraints must be a sequence of SpaceTimeConstraint values")
        frozen_constraints = tuple(constraints)
        if any(not isinstance(item, SpaceTimeConstraint) for item in frozen_constraints):
            raise TypeError("constraints must contain only SpaceTimeConstraint values")
        return frozen_constraints

    def segment_constraints_valid(
        self,
        start: State2D,
        end: State2D,
        constraints: Sequence[SpaceTimeConstraint],
    ) -> bool:
        """Check only the closed segment interval, without endpoint waiting."""
        if not isinstance(start, State2D):
            raise TypeError("start must be a State2D")
        if not isinstance(end, State2D):
            raise TypeError("end must be a State2D")
        if end.t <= start.t:
            raise ValueError("end.t must be greater than start.t")
        frozen_constraints = self._validated_constraints(constraints)
        for constraint in frozen_constraints:
            overlap_start = max(start.t, constraint.start_step)
            overlap_end = min(end.t, constraint.end_step)
            if overlap_start > overlap_end:
                continue
            ax, ay = self._position_at(start, end, overlap_start)
            bx, by = self._position_at(start, end, overlap_end)
            distance_sq = _point_to_segment_distance_sq(
                constraint.center_x, constraint.center_y, ax, ay, bx, by
            )
            if distance_sq <= constraint.radius**2 + self._tolerance:
                return False
        return True

    def trajectory_constraints_valid(
        self,
        trajectory: Trajectory,
        constraints: Sequence[SpaceTimeConstraint],
    ) -> bool:
        if not isinstance(trajectory, Trajectory):
            raise TypeError("trajectory must be a Trajectory")
        frozen_constraints = self._validated_constraints(constraints)
        return all(
            self._constraint_valid(trajectory, constraint)
            for constraint in frozen_constraints
        )
