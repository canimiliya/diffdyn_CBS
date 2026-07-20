"""Continuous static collision checks for piecewise-linear center paths."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

from diffguide_cbs.core import State2D, Trajectory
from diffguide_cbs.geometry import OccupancyGridSDF


@dataclass(frozen=True, slots=True)
class _OccupiedCell:
    x_min: float
    x_max: float
    y_min: float
    y_max: float


def _point_to_segment_distance_sq(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    qx, qy = ax + t * dx, ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def _segments_intersect(
    ax: float, ay: float, bx: float, by: float,
    cx: float, cy: float, dx: float, dy: float,
    *, tolerance: float,
) -> bool:
    def cross(px: float, py: float, qx: float, qy: float, rx: float, ry: float) -> float:
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)

    def on_segment(px: float, py: float, qx: float, qy: float, rx: float, ry: float) -> bool:
        return (
            min(px, rx) - tolerance <= qx <= max(px, rx) + tolerance
            and min(py, ry) - tolerance <= qy <= max(py, ry) + tolerance
        )

    o1, o2 = cross(ax, ay, bx, by, cx, cy), cross(ax, ay, bx, by, dx, dy)
    o3, o4 = cross(cx, cy, dx, dy, ax, ay), cross(cx, cy, dx, dy, bx, by)
    if ((o1 > tolerance and o2 < -tolerance) or (o1 < -tolerance and o2 > tolerance)) and (
        (o3 > tolerance and o4 < -tolerance) or (o3 < -tolerance and o4 > tolerance)
    ):
        return True
    return (
        (abs(o1) <= tolerance and on_segment(ax, ay, cx, cy, bx, by))
        or (abs(o2) <= tolerance and on_segment(ax, ay, dx, dy, bx, by))
        or (abs(o3) <= tolerance and on_segment(cx, cy, ax, ay, dx, dy))
        or (abs(o4) <= tolerance and on_segment(cx, cy, bx, by, dx, dy))
    )


def _segment_to_segment_distance_sq(
    ax: float, ay: float, bx: float, by: float,
    cx: float, cy: float, dx: float, dy: float,
    *, tolerance: float,
) -> float:
    if _segments_intersect(ax, ay, bx, by, cx, cy, dx, dy, tolerance=tolerance):
        return 0.0
    return min(
        _point_to_segment_distance_sq(ax, ay, cx, cy, dx, dy),
        _point_to_segment_distance_sq(bx, by, cx, cy, dx, dy),
        _point_to_segment_distance_sq(cx, cy, ax, ay, bx, by),
        _point_to_segment_distance_sq(dx, dy, ax, ay, bx, by),
    )


def _segment_to_aabb_distance_sq(
    sx: float, sy: float, ex: float, ey: float,
    xmin: float, xmax: float, ymin: float, ymax: float,
    *, tolerance: float,
) -> float:
    if xmin <= sx <= xmax and ymin <= sy <= ymax:
        return 0.0
    if xmin <= ex <= xmax and ymin <= ey <= ymax:
        return 0.0
    edges = (
        (xmin, ymin, xmax, ymin), (xmax, ymin, xmax, ymax),
        (xmax, ymax, xmin, ymax), (xmin, ymax, xmin, ymin),
    )
    return min(
        _segment_to_segment_distance_sq(sx, sy, ex, ey, *edge, tolerance=tolerance)
        for edge in edges
    )


class StaticCollisionChecker:
    """Validate piecewise-linear center paths; all obstacle/boundary contact collides."""

    def __init__(
        self,
        map_sdf: OccupancyGridSDF,
        *,
        geometry_tolerance: float = 1e-12,
    ) -> None:
        if not isinstance(map_sdf, OccupancyGridSDF):
            raise TypeError("map_sdf must be an OccupancyGridSDF")
        self._tolerance = self._nonnegative(geometry_tolerance, "geometry_tolerance")
        self.x_min, self.x_max = map_sdf.x_min, map_sdf.x_max
        self.y_min, self.y_max = map_sdf.y_min, map_sdf.y_max
        resolution = map_sdf.resolution
        occupancy = map_sdf.occupancy.detach().to(device="cpu").clone()
        cells = []
        for row, col in occupancy.nonzero(as_tuple=False).tolist():
            xmin = map_sdf.origin_x + col * resolution
            ymin = map_sdf.origin_y + row * resolution
            cells.append(_OccupiedCell(xmin, xmin + resolution, ymin, ymin + resolution))
        self._occupied_cells = tuple(cells)

    @staticmethod
    def _nonnegative(value: float, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite non-negative real number")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative real number")
        return float(value)

    def _effective_radius(self, radius: float, safety_margin: float) -> float:
        return self._nonnegative(radius, "radius") + self._nonnegative(
            safety_margin, "safety_margin"
        )

    def _inside_boundary(self, x: float, y: float, effective_radius: float) -> bool:
        if 2 * effective_radius >= self.x_max - self.x_min:
            return False
        if 2 * effective_radius >= self.y_max - self.y_min:
            return False
        clearance = min(x - self.x_min, self.x_max - x, y - self.y_min, self.y_max - y)
        return clearance > effective_radius + self._tolerance

    @staticmethod
    def _point_aabb_distance_sq(x: float, y: float, cell: _OccupiedCell) -> float:
        dx = max(cell.x_min - x, 0.0, x - cell.x_max)
        dy = max(cell.y_min - y, 0.0, y - cell.y_max)
        return dx * dx + dy * dy

    def state_static_valid(
        self, state: State2D, *, radius: float, safety_margin: float = 0.0
    ) -> bool:
        if not isinstance(state, State2D):
            raise TypeError("state must be a State2D")
        effective = self._effective_radius(radius, safety_margin)
        if not self._inside_boundary(state.px, state.py, effective):
            return False
        threshold = effective * effective + self._tolerance
        return all(
            self._point_aabb_distance_sq(state.px, state.py, cell) > threshold
            for cell in self._occupied_cells
        )

    def segment_static_valid(
        self,
        start: State2D,
        end: State2D,
        *,
        radius: float,
        safety_margin: float = 0.0,
    ) -> bool:
        if not isinstance(start, State2D):
            raise TypeError("start must be a State2D")
        if not isinstance(end, State2D):
            raise TypeError("end must be a State2D")
        effective = self._effective_radius(radius, safety_margin)
        if not self._inside_boundary(start.px, start.py, effective):
            return False
        if not self._inside_boundary(end.px, end.py, effective):
            return False
        threshold = effective * effective + self._tolerance
        sweep = (
            min(start.px, end.px) - effective, max(start.px, end.px) + effective,
            min(start.py, end.py) - effective, max(start.py, end.py) + effective,
        )
        for cell in self._occupied_cells:
            if sweep[1] < cell.x_min or sweep[0] > cell.x_max:
                continue
            if sweep[3] < cell.y_min or sweep[2] > cell.y_max:
                continue
            distance_sq = _segment_to_aabb_distance_sq(
                start.px, start.py, end.px, end.py,
                cell.x_min, cell.x_max, cell.y_min, cell.y_max,
                tolerance=self._tolerance,
            )
            if distance_sq <= threshold:
                return False
        return True

    def trajectory_static_valid(
        self,
        trajectory: Trajectory,
        *,
        radius: float,
        safety_margin: float = 0.0,
    ) -> bool:
        if not isinstance(trajectory, Trajectory):
            raise TypeError("trajectory must be a Trajectory")
        if len(trajectory.states) == 1:
            return self.state_static_valid(
                trajectory.states[0], radius=radius, safety_margin=safety_margin
            )
        return all(
            self.segment_static_valid(
                start, end, radius=radius, safety_margin=safety_margin
            )
            for start, end in zip(trajectory.states, trajectory.states[1:])
        )
