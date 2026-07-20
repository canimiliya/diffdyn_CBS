#!/usr/bin/env python3
"""Acceptance check for T105 continuous space-time constraint collision."""

import diffguide_cbs.core as core

from diffguide_cbs.collision import SpaceTimeCollisionChecker
from diffguide_cbs.core import Control2D, SpaceTimeConstraint, State2D, Trajectory


def path(points: list[tuple[float, float, int]]) -> Trajectory:
    states = [State2D(x, y, 0, 0, t) for x, y, t in points]
    return Trajectory(states, [Control2D(0, 0) for _ in states[1:]], 0)


def c(x: float, y: float, radius: float, start: int, end: int) -> SpaceTimeConstraint:
    return SpaceTimeConstraint(0, x, y, radius, start, end)


def validate() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(0, 0, 0), (10, 0, 10)])
    assert SpaceTimeConstraint(1, 2, 3, 0, 4, 4).end_step == 4
    assert checker.trajectory_constraints_valid(trajectory, [])
    assert not checker.trajectory_constraints_valid(trajectory, [c(5, 0, 1, 0, 10)])
    assert not checker.trajectory_constraints_valid(trajectory, [c(5, 0, 0, 5, 5)])
    assert not checker.trajectory_constraints_valid(trajectory, [c(5, 1, 1, 0, 10)])
    assert checker.trajectory_constraints_valid(trajectory, [c(0, 0, 1, 20, 30)])
    assert checker.trajectory_constraints_valid(trajectory, [c(8, 0, 0.9, 0, 7)])
    assert not checker.trajectory_constraints_valid(trajectory, [c(8, 0, 1, 0, 7)])
    assert not checker.trajectory_constraints_valid(trajectory, [c(4, 0, 0, 4, 4)])
    assert not checker.trajectory_constraints_valid(trajectory, [c(10, 0, 0, 20, 30)])
    assert not checker.trajectory_constraints_valid(path([(3, 4, 5)]), [c(3, 4, 0, 9, 9)])
    assert not hasattr(checker, "first_pair_conflict")
    assert not hasattr(core, "Conflict")


def main() -> int:
    validate()
    print("T105 space-time continuous collision validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
