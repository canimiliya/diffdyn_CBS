"""Single trajectory-query and terminal-wait semantics."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

from diffguide_cbs.core import State2D, Trajectory


@dataclass(frozen=True, slots=True)
class TrajectoryStateSample:
    px: float
    py: float
    vx: float
    vy: float
    t: float


def state_at_time(
    path: Trajectory,
    query_time: float,
    terminal_wait: bool = True,
) -> State2D | TrajectoryStateSample:
    if not isinstance(path, Trajectory):
        raise TypeError("path must be a Trajectory")
    if isinstance(query_time, bool) or not isinstance(query_time, Real) or not math.isfinite(query_time):
        raise TypeError("query_time must be a finite real number")
    if not isinstance(terminal_wait, bool):
        raise TypeError("terminal_wait must be a bool")
    query = float(query_time)
    if query < path.start.t:
        raise ValueError("query_time must not precede path.start.t")
    if query > path.end.t:
        if not terminal_wait:
            raise ValueError("query_time is after path.end.t and terminal_wait is disabled")
        return _sample(path.end, query)
    for state in path.states:
        if query == state.t:
            return state
    for start, end in zip(path.states, path.states[1:]):
        if start.t < query < end.t:
            fraction = (query - start.t) / (end.t - start.t)
            return TrajectoryStateSample(
                px=start.px + fraction * (end.px - start.px),
                py=start.py + fraction * (end.py - start.py),
                vx=start.vx + fraction * (end.vx - start.vx),
                vy=start.vy + fraction * (end.vy - start.vy),
                t=query,
            )
    raise RuntimeError("trajectory query did not resolve to a state")


def _sample(state: State2D, query_time: float) -> TrajectoryStateSample | State2D:
    if query_time.is_integer():
        return State2D(state.px, state.py, state.vx, state.vy, int(query_time))
    return TrajectoryStateSample(state.px, state.py, state.vx, state.vy, query_time)
