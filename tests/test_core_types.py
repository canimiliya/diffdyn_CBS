from dataclasses import FrozenInstanceError

import pytest

from diffguide_cbs.core.types import Control2D, SpaceTimeConstraint, State2D, Trajectory


def test_state2d_constructs_with_expected_fields() -> None:
    state = State2D(px=1.0, py=2.0, vx=0.5, vy=-0.25, t=3)

    assert (state.px, state.py, state.vx, state.vy, state.t) == (1.0, 2.0, 0.5, -0.25, 3)


def test_state2d_is_frozen() -> None:
    state = State2D(0.0, 0.0, 0.0, 0.0, 0)

    with pytest.raises(FrozenInstanceError):
        state.px = 2.0  # type: ignore[misc]


@pytest.mark.parametrize("time_step", [-1, 1.5, True])
def test_state2d_rejects_invalid_time(time_step: object) -> None:
    with pytest.raises((TypeError, ValueError), match="State2D.t"):
        State2D(0.0, 0.0, 0.0, 0.0, time_step)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("field", "value"),
    [("px", float("nan")), ("py", float("inf")), ("vx", float("-inf")), ("vy", float("nan"))],
)
def test_state2d_rejects_nonfinite_fields(field: str, value: float) -> None:
    values = {"px": 0.0, "py": 0.0, "vx": 0.0, "vy": 0.0, "t": 0}
    values[field] = value

    with pytest.raises(ValueError, match=rf"State2D\.{field} must be finite"):
        State2D(**values)  # type: ignore[arg-type]


def test_control2d_constructs_and_is_frozen() -> None:
    control = Control2D(ax=1.0, ay=-0.5)

    assert (control.ax, control.ay) == (1.0, -0.5)
    with pytest.raises(FrozenInstanceError):
        control.ax = 0.0  # type: ignore[misc]


@pytest.mark.parametrize(("field", "value"), [("ax", float("nan")), ("ay", float("inf"))])
def test_control2d_rejects_nonfinite_fields(field: str, value: float) -> None:
    values = {"ax": 0.0, "ay": 0.0}
    values[field] = value

    with pytest.raises(ValueError, match=rf"Control2D\.{field} must be finite"):
        Control2D(**values)


def test_trajectory_constructs_with_lightweight_properties() -> None:
    states = [State2D(0.0, 0.0, 0.0, 0.0, 0), State2D(0.1, 0.0, 1.0, 0.0, 1)]
    controls = [Control2D(1.0, 0.0)]
    trajectory = Trajectory(states=states, controls=controls, cost=1.25)

    assert trajectory.start == states[0]
    assert trajectory.end == states[1]
    assert trajectory.duration_steps == 1
    assert len(trajectory) == 1
    assert trajectory.cost == 1.25


def test_trajectory_allows_zero_control_segment() -> None:
    state = State2D(0.0, 0.0, 0.0, 0.0, 4)
    trajectory = Trajectory(states=[state], controls=[], cost=0.0)

    assert trajectory.start == trajectory.end == state
    assert trajectory.duration_steps == 0
    assert len(trajectory) == 0


@pytest.mark.parametrize(
    ("states", "controls"),
    [
        ([], []),
        ([State2D(0.0, 0.0, 0.0, 0.0, 0)], [Control2D(0.0, 0.0)]),
        ([State2D(0.0, 0.0, 0.0, 0.0, 0), State2D(0.0, 0.0, 0.0, 0.0, 1)], []),
    ],
)
def test_trajectory_rejects_invalid_lengths(states: list[State2D], controls: list[Control2D]) -> None:
    with pytest.raises(ValueError, match=r"len\(states\) == len\(controls\) \+ 1"):
        Trajectory(states=states, controls=controls, cost=0.0)


@pytest.mark.parametrize("cost", [-0.1, float("nan"), float("inf"), float("-inf")])
def test_trajectory_rejects_invalid_cost(cost: float) -> None:
    with pytest.raises(ValueError, match="Trajectory.cost must be finite and non-negative"):
        Trajectory(states=[State2D(0.0, 0.0, 0.0, 0.0, 0)], controls=[], cost=cost)


@pytest.mark.parametrize("bad_state", [(0.0, 0.0), {"px": 0.0}, [0.0]])
def test_trajectory_rejects_invalid_state_elements(bad_state: object) -> None:
    with pytest.raises(TypeError, match="Trajectory.states"):
        Trajectory(states=[bad_state], controls=[], cost=0.0)  # type: ignore[list-item]


@pytest.mark.parametrize("bad_control", [(0.0, 0.0), {"ax": 0.0}, [0.0]])
def test_trajectory_rejects_invalid_control_elements(bad_control: object) -> None:
    states = [State2D(0.0, 0.0, 0.0, 0.0, 0), State2D(0.0, 0.0, 0.0, 0.0, 1)]
    with pytest.raises(TypeError, match="Trajectory.controls"):
        Trajectory(states=states, controls=[bad_control], cost=0.0)  # type: ignore[list-item]


@pytest.mark.parametrize("times", [(0, 0), (2, 1)])
def test_trajectory_rejects_nonincreasing_times(times: tuple[int, int]) -> None:
    states = [State2D(0.0, 0.0, 0.0, 0.0, times[0]), State2D(0.0, 0.0, 0.0, 0.0, times[1])]

    with pytest.raises(ValueError, match="Trajectory state times must be strictly increasing"):
        Trajectory(states=states, controls=[Control2D(0.0, 0.0)], cost=0.0)


def test_trajectory_accepts_nonunit_time_gap() -> None:
    states = [State2D(0.0, 0.0, 0.0, 0.0, 0), State2D(0.0, 0.0, 0.0, 0.0, 2)]

    assert Trajectory(states=states, controls=[Control2D(0.0, 0.0)], cost=0.0).duration_steps == 2


def test_trajectory_defensively_copies_input_lists() -> None:
    first = State2D(0.0, 0.0, 0.0, 0.0, 0)
    second = State2D(0.0, 0.0, 0.0, 0.0, 1)
    control = Control2D(0.0, 0.0)
    states = [first, second]
    controls = [control]
    trajectory = Trajectory(states=states, controls=controls, cost=0.0)

    states.clear()
    controls.clear()

    assert trajectory.states == [first, second]
    assert trajectory.controls == [control]


def test_space_time_constraint_constructs_frozen_slotted_value() -> None:
    constraint = SpaceTimeConstraint(2, 1.5, -2.0, 0.0, 3, 3)
    assert constraint == SpaceTimeConstraint(2, 1.5, -2.0, 0, 3, 3)
    assert not hasattr(constraint, "__dict__")
    with pytest.raises(FrozenInstanceError):
        constraint.radius = 1.0  # type: ignore[misc]


@pytest.mark.parametrize("agent_id", [-1, 1.5, True])
def test_space_time_constraint_rejects_invalid_agent_id(agent_id: object) -> None:
    with pytest.raises((TypeError, ValueError), match="agent_id"):
        SpaceTimeConstraint(agent_id, 0, 0, 1, 0, 1)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("center_x", float("nan")), ("center_y", float("inf")),
        ("center_x", True), ("radius", -1), ("radius", float("nan")),
        ("radius", float("inf")), ("radius", True),
    ],
)
def test_space_time_constraint_rejects_invalid_geometry(field: str, value: object) -> None:
    values = dict(agent_id=0, center_x=0, center_y=0, radius=1, start_step=0, end_step=1)
    values[field] = value
    with pytest.raises((TypeError, ValueError), match=field):
        SpaceTimeConstraint(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("start_step", "end_step"),
    [(-1, 0), (0, -1), (2, 1), (True, 1), (0, True), (0, 1.5)],
)
def test_space_time_constraint_rejects_invalid_times(
    start_step: object, end_step: object
) -> None:
    with pytest.raises((TypeError, ValueError), match="start_step|end_step"):
        SpaceTimeConstraint(0, 0, 0, 1, start_step, end_step)  # type: ignore[arg-type]
