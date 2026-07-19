#!/usr/bin/env python3
"""Lightweight acceptance check for T100 core data structures."""

from dataclasses import FrozenInstanceError

from diffguide_cbs.core.types import Control2D, State2D, Trajectory


def validate() -> None:
    start = State2D(0.0, 0.0, 0.0, 0.0, 0)
    end = State2D(0.1, 0.0, 1.0, 0.0, 2)
    trajectory = Trajectory([start, end], [Control2D(1.0, 0.0)], cost=1.0)
    assert trajectory.start == start
    assert trajectory.end == end
    assert trajectory.duration_steps == 2
    assert len(trajectory) == 1

    try:
        start.px = 1.0  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("State2D must be frozen")

    for constructor in (
        lambda: State2D(float("nan"), 0.0, 0.0, 0.0, 0),
        lambda: Control2D(float("inf"), 0.0),
        lambda: Trajectory([start], [Control2D(0.0, 0.0)], 0.0),
    ):
        try:
            constructor()
        except (TypeError, ValueError):
            pass
        else:
            raise AssertionError("Invalid core type input was accepted")


def main() -> int:
    validate()
    print("T100 core types validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
