"""Small, dependency-free data structures shared by planning interfaces."""

from __future__ import annotations

import math
from dataclasses import dataclass


def _require_finite_number(value: object, field: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field} must be an int or float")
    if not math.isfinite(value):
        raise ValueError(f"{field} must be finite")


@dataclass(frozen=True, slots=True)
class State2D:
    """Position, velocity, and discrete time for a planar robot."""

    px: float
    py: float
    vx: float
    vy: float
    t: int

    def __post_init__(self) -> None:
        for name in ("px", "py", "vx", "vy"):
            _require_finite_number(getattr(self, name), f"State2D.{name}")
        if isinstance(self.t, bool) or not isinstance(self.t, int):
            raise TypeError("State2D.t must be a non-negative integer")
        if self.t < 0:
            raise ValueError("State2D.t must be a non-negative integer")


@dataclass(frozen=True, slots=True)
class Control2D:
    """Planar acceleration command without dynamics-specific bounds."""

    ax: float
    ay: float

    def __post_init__(self) -> None:
        _require_finite_number(self.ax, "Control2D.ax")
        _require_finite_number(self.ay, "Control2D.ay")


@dataclass(frozen=True, slots=True)
class SpaceTimeConstraint:
    """Closed time interval in which a circular planar region is forbidden."""

    agent_id: int
    center_x: float
    center_y: float
    radius: float
    start_step: int
    end_step: int

    def __post_init__(self) -> None:
        if isinstance(self.agent_id, bool) or not isinstance(self.agent_id, int):
            raise TypeError("SpaceTimeConstraint.agent_id must be a non-negative integer")
        if self.agent_id < 0:
            raise ValueError("SpaceTimeConstraint.agent_id must be a non-negative integer")
        for name in ("center_x", "center_y", "radius"):
            _require_finite_number(getattr(self, name), f"SpaceTimeConstraint.{name}")
        if self.radius < 0:
            raise ValueError("SpaceTimeConstraint.radius must be non-negative")
        for name in ("start_step", "end_step"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"SpaceTimeConstraint.{name} must be a non-negative integer")
            if value < 0:
                raise ValueError(f"SpaceTimeConstraint.{name} must be a non-negative integer")
        if self.end_step < self.start_step:
            raise ValueError("SpaceTimeConstraint.end_step must be at least start_step")


@dataclass(slots=True)
class Trajectory:
    """A discrete state sequence with one control per transition."""

    states: list[State2D]
    controls: list[Control2D]
    cost: float

    def __post_init__(self) -> None:
        self.states = list(self.states)
        self.controls = list(self.controls)

        if not self.states or len(self.states) != len(self.controls) + 1:
            raise ValueError("Trajectory requires len(states) == len(controls) + 1")
        if any(not isinstance(state, State2D) for state in self.states):
            raise TypeError("Trajectory.states must contain only State2D values")
        if any(not isinstance(control, Control2D) for control in self.controls):
            raise TypeError("Trajectory.controls must contain only Control2D values")
        if isinstance(self.cost, bool) or not isinstance(self.cost, (int, float)):
            raise TypeError("Trajectory.cost must be an int or float")
        if not math.isfinite(self.cost) or self.cost < 0:
            raise ValueError("Trajectory.cost must be finite and non-negative")
        if any(current.t >= following.t for current, following in zip(self.states, self.states[1:])):
            raise ValueError("Trajectory state times must be strictly increasing")

    @property
    def start(self) -> State2D:
        return self.states[0]

    @property
    def end(self) -> State2D:
        return self.states[-1]

    @property
    def duration_steps(self) -> int:
        return self.end.t - self.start.t

    def __len__(self) -> int:
        return len(self.controls)
