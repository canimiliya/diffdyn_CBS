from collections.abc import Sequence

import pytest

from diffguide_cbs.collision import SpaceTimeCollisionChecker
from diffguide_cbs.core import Control2D, SpaceTimeConstraint, State2D, Trajectory


def path(points: list[tuple[float, float, int]]) -> Trajectory:
    states = [State2D(x, y, 0, 0, t) for x, y, t in points]
    return Trajectory(states, [Control2D(0, 0) for _ in states[1:]], 0)


def constraint(
    x: float, y: float, radius: float, start: int, end: int, agent: int = 0
) -> SpaceTimeConstraint:
    return SpaceTimeConstraint(agent, x, y, radius, start, end)


def test_constructor_validation() -> None:
    assert SpaceTimeCollisionChecker(geometry_tolerance=0)
    assert SpaceTimeCollisionChecker(geometry_tolerance=1e-9)
    for value in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="geometry_tolerance"):
            SpaceTimeCollisionChecker(geometry_tolerance=value)
    for value in (True, "0"):
        with pytest.raises(TypeError, match="geometry_tolerance"):
            SpaceTimeCollisionChecker(geometry_tolerance=value)  # type: ignore[arg-type]


def test_empty_inside_boundary_outside_and_zero_radius() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(0, 0, 0), (10, 0, 10)])
    assert checker.trajectory_constraints_valid(trajectory, [])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(5, 0, 1, 0, 10)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(5, 1, 1, 0, 10)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(5, 1.01, 1, 0, 10)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(5, 0, 0, 5, 5)])


def test_safe_endpoints_still_detect_middle_crossing_and_near_tangent() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(-2, 0, 0), (2, 0, 4)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(0, 0, 0.5, 0, 4)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(0, 0.5, 0.5, 0, 4)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(0, 0.5001, 0.5, 0, 4)])


def test_time_clipping_before_partial_safe_danger_and_single_instant() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(0, 0, 5), (10, 0, 15)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(0, 0, 2, 0, 4)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(8, 0, 1, 5, 10)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(4, 0, 0, 9, 9)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(5, 0, 0, 9, 9)])


def test_precise_nonunit_overlap_clipping() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(0, 0, 0), (10, 0, 10)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(8, 0, 0.9, 0, 7)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(8, 0, 1, 0, 7)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(7, 0, 0, 7, 7)])


def test_multisegment_multiple_constraints_and_order() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(0, 0, 0), (2, 0, 2), (2, 2, 4), (4, 2, 6)])
    safe = constraint(9, 9, 1, 0, 4)
    bad = constraint(2, 1, 0.1, 2, 4)
    assert checker.trajectory_constraints_valid(trajectory, [safe, constraint(-9, -9, 1, 0, 6)])
    assert not checker.trajectory_constraints_valid(trajectory, [safe, bad])
    assert not checker.trajectory_constraints_valid(trajectory, (bad, safe))


def test_endpoint_waiting_closed_time_and_future_constraints() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(0, 0, 0), (2, 0, 2)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(2, 0, 0, 2, 2)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(2, 0, 0.1, 5, 8)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(3, 0, 0.5, 5, 8)])


def test_single_state_waits_forever_but_ignores_past() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(3, 4, 5)])
    assert checker.trajectory_constraints_valid(trajectory, [constraint(3, 4, 1, 0, 4)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(3, 4, 0, 5, 5)])
    assert not checker.trajectory_constraints_valid(trajectory, [constraint(3, 4, 1, 20, 30)])


def test_start_contact_is_closed_and_agent_id_is_not_a_filter() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(1, 1, 3), (2, 1, 4)])
    assert not checker.trajectory_constraints_valid(
        trajectory, [constraint(1, 1, 0, 3, 3, agent=999)]
    )


def test_horizontal_vertical_diagonal_and_zero_spatial_segments() -> None:
    checker = SpaceTimeCollisionChecker()
    cases = [
        ([(0, 0, 0), (2, 0, 2)], constraint(1, 0, 0, 0, 2)),
        ([(0, 0, 0), (0, 2, 2)], constraint(0, 1, 0, 0, 2)),
        ([(0, 0, 0), (2, 2, 2)], constraint(1, 1, 0, 0, 2)),
        ([(1, 1, 0), (1, 1, 2)], constraint(1, 1, 0, 1, 1)),
    ]
    for points, forbidden in cases:
        assert not checker.trajectory_constraints_valid(path(points), [forbidden])


class ConstraintSequence(Sequence[SpaceTimeConstraint]):
    def __init__(self, values: list[SpaceTimeConstraint]) -> None:
        self.values = values

    def __len__(self) -> int:
        return len(self.values)

    def __getitem__(self, index: int) -> SpaceTimeConstraint:
        return self.values[index]


def test_inputs_are_not_modified_and_custom_sequence_is_accepted() -> None:
    checker = SpaceTimeCollisionChecker()
    trajectory = path([(0, 0, 0), (1, 0, 1)])
    values = [constraint(9, 9, 1, 0, 1)]
    snapshot = (
        list(trajectory.states), list(trajectory.controls), trajectory.cost,
        list(values), values[0],
    )
    assert checker.trajectory_constraints_valid(trajectory, ConstraintSequence(values))
    assert (
        trajectory.states, trajectory.controls, trajectory.cost, values, values[0]
    ) == snapshot


@pytest.mark.parametrize("bad", [None, 1, "bad", b"bad", {constraint(0, 0, 1, 0, 1)}])
def test_invalid_constraint_containers_are_rejected(bad: object) -> None:
    with pytest.raises(TypeError, match="constraints"):
        SpaceTimeCollisionChecker().trajectory_constraints_valid(path([(0, 0, 0)]), bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_element", [{}, (0, 0), object()])
def test_invalid_constraint_elements_are_rejected(bad_element: object) -> None:
    checker = SpaceTimeCollisionChecker()
    with pytest.raises(TypeError, match="constraints"):
        checker.trajectory_constraints_valid(path([(0, 0, 0)]), [bad_element])  # type: ignore[list-item]


def test_invalid_trajectory_is_rejected() -> None:
    checker = SpaceTimeCollisionChecker()
    with pytest.raises(TypeError, match="trajectory"):
        checker.trajectory_constraints_valid([], [])  # type: ignore[arg-type]


def test_segment_constraint_check_has_no_endpoint_waiting_semantics() -> None:
    checker = SpaceTimeCollisionChecker()
    start = State2D(0, 0, 0, 0, 0)
    end = State2D(2, 0, 0, 0, 2)
    future = constraint(2, 0, 0.5, 5, 8)

    assert checker.segment_constraints_valid(start, end, [future])
    assert not checker.trajectory_constraints_valid(
        Trajectory([start, end], [Control2D(0, 0)], 0), [future]
    )


def test_segment_constraint_check_clips_time_and_validates_inputs() -> None:
    checker = SpaceTimeCollisionChecker()
    start = State2D(0, 0, 0, 0, 2)
    end = State2D(4, 0, 0, 0, 6)
    assert checker.segment_constraints_valid(start, end, [constraint(4, 0, 0.5, 2, 4)])
    assert not checker.segment_constraints_valid(start, end, [constraint(2, 0, 0, 4, 4)])
    with pytest.raises(TypeError, match="start"):
        checker.segment_constraints_valid(object(), end, [])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="end"):
        checker.segment_constraints_valid(start, object(), [])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="end.t"):
        checker.segment_constraints_valid(end, start, [])
    with pytest.raises(TypeError, match="constraints"):
        checker.segment_constraints_valid(start, end, [object()])  # type: ignore[list-item]
