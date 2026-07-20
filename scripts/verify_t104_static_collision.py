#!/usr/bin/env python3
"""Lightweight acceptance check for T104 static continuous collision."""

import torch

from diffguide_cbs.collision import StaticCollisionChecker
from diffguide_cbs.core import Control2D, State2D, Trajectory
from diffguide_cbs.geometry import OccupancyGridSDF


def s(x: float, y: float, t: int) -> State2D:
    return State2D(x, y, 0.0, 0.0, t)


def path(points: list[tuple[float, float]]) -> Trajectory:
    states = [s(x, y, index) for index, (x, y) in enumerate(points)]
    return Trajectory(states, [Control2D(0.0, 0.0) for _ in states[1:]], 0.0)


def validate() -> None:
    occupancy = torch.zeros((10, 10), dtype=torch.bool)
    occupancy[4, 4] = True
    map_sdf = OccupancyGridSDF(occupancy, 1.0)
    checker = StaticCollisionChecker(map_sdf)
    assert checker.state_static_valid(s(2.0, 2.0, 0), radius=0)
    assert not checker.state_static_valid(s(4.5, 4.5, 0), radius=0)
    assert not checker.state_static_valid(s(3.5, 4.5, 0), radius=0.5)
    assert checker.segment_static_valid(s(1.0, 2.0, 0), s(8.0, 2.0, 1), radius=0)
    assert not checker.segment_static_valid(s(2.0, 4.5, 0), s(7.0, 4.5, 1), radius=0)
    assert not checker.state_static_valid(s(0.0, 2.0, 0), radius=0)
    assert checker.trajectory_static_valid(path([(1.0, 2.0), (4.0, 2.0), (8.0, 2.0)]), radius=0)
    assert not checker.trajectory_static_valid(path([(1.0, 2.0), (2.0, 4.5), (7.0, 4.5)]), radius=0)

    map_sdf.point_sdf = lambda *_: (_ for _ in ()).throw(AssertionError())  # type: ignore[method-assign]
    map_sdf.circle_clearance = lambda *_: (_ for _ in ()).throw(AssertionError())  # type: ignore[method-assign]
    assert checker.state_static_valid(s(2.0, 2.0, 0), radius=0)
    assert not hasattr(checker, "trajectory_constraints_valid")


def main() -> int:
    validate()
    print("T104 static continuous collision validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
