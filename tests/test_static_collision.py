import math

import pytest
import torch

from diffguide_cbs.collision import StaticCollisionChecker
from diffguide_cbs.core import Control2D, State2D, Trajectory
from diffguide_cbs.geometry import OccupancyGridSDF


def checker_with_cell(row: int = 4, col: int = 4) -> StaticCollisionChecker:
    occupancy = torch.zeros((10, 10), dtype=torch.bool)
    occupancy[row, col] = True
    return StaticCollisionChecker(OccupancyGridSDF(occupancy, 1.0))


def state(x: float, y: float, t: int = 0) -> State2D:
    return State2D(x, y, 0.0, 0.0, t)


def trajectory(points: list[tuple[float, float]]) -> Trajectory:
    states = [state(x, y, index) for index, (x, y) in enumerate(points)]
    return Trajectory(states, [Control2D(0.0, 0.0) for _ in points[1:]], 0.0)


def test_constructor_validation() -> None:
    grid = OccupancyGridSDF(torch.zeros((2, 2), dtype=torch.bool), 1.0)
    assert StaticCollisionChecker(grid, geometry_tolerance=0.0)
    assert StaticCollisionChecker(grid, geometry_tolerance=1e-9)
    with pytest.raises(TypeError, match="map_sdf"):
        StaticCollisionChecker(object())  # type: ignore[arg-type]
    for value in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="geometry_tolerance"):
            StaticCollisionChecker(grid, geometry_tolerance=value)
    for value in (True, "0"):
        with pytest.raises(TypeError, match="geometry_tolerance"):
            StaticCollisionChecker(grid, geometry_tolerance=value)  # type: ignore[arg-type]


def test_state_checks_free_obstacle_and_cell_edge() -> None:
    checker = checker_with_cell()
    assert checker.state_static_valid(state(2.0, 2.0), radius=0)
    assert not checker.state_static_valid(state(4.5, 4.5), radius=0)
    assert not checker.state_static_valid(state(4.01, 4.8), radius=0)
    assert not checker.state_static_valid(state(4.0, 4.5), radius=0)


def test_radius_margin_and_obstacle_tangency() -> None:
    checker = checker_with_cell()
    center = state(3.5, 4.5)
    assert checker.state_static_valid(center, radius=0.4)
    assert not checker.state_static_valid(center, radius=0.5)
    assert checker.state_static_valid(center, radius=0.3, safety_margin=0.1)
    assert not checker.state_static_valid(center, radius=0.3, safety_margin=0.2)


def test_obstacle_corner_tangency_and_nearby_clearance() -> None:
    checker = checker_with_cell()
    radius = math.sqrt(0.5)
    assert not checker.state_static_valid(state(3.5, 3.5), radius=radius)
    assert not checker.state_static_valid(state(3.51, 3.51), radius=radius)
    assert checker.state_static_valid(state(3.49, 3.49), radius=radius)


def test_map_boundary_contact_and_oversized_robot() -> None:
    checker = checker_with_cell()
    assert checker.state_static_valid(state(2.0, 2.0), radius=0)
    assert not checker.state_static_valid(state(0.0, 2.0), radius=0)
    assert not checker.state_static_valid(state(0.5, 2.0), radius=0.5)
    assert checker.state_static_valid(state(0.51, 2.0), radius=0.5)
    assert not checker.state_static_valid(state(-0.1, 2.0), radius=0)
    assert not checker.state_static_valid(state(5.0, 2.0), radius=5.0)


def test_zero_length_segment_matches_state_check() -> None:
    checker = checker_with_cell()
    for point in (state(2.0, 2.0), state(4.5, 4.5)):
        assert checker.segment_static_valid(point, point, radius=0) == checker.state_static_valid(point, radius=0)


def test_safe_and_endpoint_safe_wall_crossings() -> None:
    checker = checker_with_cell()
    assert checker.segment_static_valid(state(1.0, 2.0), state(8.0, 2.0, 1), radius=0)
    assert not checker.segment_static_valid(state(2.0, 4.5), state(7.0, 4.5, 1), radius=0)
    assert not checker.segment_static_valid(state(4.5, 2.0), state(4.5, 7.0, 1), radius=0)
    assert not checker.segment_static_valid(state(3.0, 3.0), state(6.0, 6.0, 1), radius=0)


def test_segment_tangent_near_safe_and_collinear_contact() -> None:
    checker = checker_with_cell()
    assert not checker.segment_static_valid(state(2.0, 3.5), state(7.0, 3.5, 1), radius=0.5)
    assert checker.segment_static_valid(state(2.0, 3.49), state(7.0, 3.49, 1), radius=0.5)
    assert not checker.segment_static_valid(state(2.0, 4.0), state(7.0, 4.0, 1), radius=0)
    assert not checker.segment_static_valid(state(2.0, 4.5), state(4.0, 4.5, 1), radius=0)


def test_trajectory_checks_single_state_middle_wall_and_safe_multisegment() -> None:
    checker = checker_with_cell()
    assert checker.trajectory_static_valid(trajectory([(2.0, 2.0)]), radius=0)
    assert not checker.trajectory_static_valid(
        trajectory([(1.0, 2.0), (2.0, 4.5), (7.0, 4.5), (8.0, 2.0)]), radius=0
    )
    assert checker.trajectory_static_valid(
        trajectory([(1.0, 2.0), (3.0, 2.0), (6.0, 2.0), (8.0, 2.0)]), radius=0
    )


def test_time_spacing_does_not_change_static_result() -> None:
    checker = checker_with_cell()
    a0, a1 = state(2.0, 4.5, 0), state(7.0, 4.5, 1)
    b0, b1 = state(2.0, 4.5, 4), state(7.0, 4.5, 20)
    assert checker.segment_static_valid(a0, a1, radius=0) == checker.segment_static_valid(b0, b1, radius=0)


def test_row_zero_geometry_is_at_low_world_y() -> None:
    checker = checker_with_cell(row=0, col=1)
    assert not checker.state_static_valid(state(1.5, 0.5), radius=0)
    assert checker.state_static_valid(state(1.5, 8.5), radius=0)


@pytest.mark.parametrize("name", ["radius", "safety_margin"])
@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), True, "0"])
def test_query_parameters_reject_invalid_values(name: str, value: object) -> None:
    checker = checker_with_cell()
    kwargs = {"radius": 0.0, "safety_margin": 0.0, name: value}
    with pytest.raises((TypeError, ValueError), match=name):
        checker.state_static_valid(state(2.0, 2.0), **kwargs)  # type: ignore[arg-type]


def test_input_types_are_validated() -> None:
    checker = checker_with_cell()
    with pytest.raises(TypeError, match="state"):
        checker.state_static_valid((2.0, 2.0), radius=0)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="start"):
        checker.segment_static_valid((1.0, 1.0), state(2.0, 2.0), radius=0)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="end"):
        checker.segment_static_valid(state(1.0, 1.0), (2.0, 2.0), radius=0)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="trajectory"):
        checker.trajectory_static_valid([], radius=0)  # type: ignore[arg-type]


def test_checker_copies_geometry_and_never_calls_sdf_queries(monkeypatch: pytest.MonkeyPatch) -> None:
    occupancy = torch.zeros((10, 10), dtype=torch.bool)
    occupancy[4, 4] = True
    map_sdf = OccupancyGridSDF(occupancy, 1.0)
    checker = StaticCollisionChecker(map_sdf)
    occupancy[:] = False
    map_sdf.occupancy[:] = False
    monkeypatch.setattr(map_sdf, "point_sdf", lambda *_: (_ for _ in ()).throw(AssertionError()))
    monkeypatch.setattr(map_sdf, "circle_clearance", lambda *_: (_ for _ in ()).throw(AssertionError()))

    assert not checker.segment_static_valid(state(2.0, 4.5), state(7.0, 4.5, 1), radius=0)


def test_trajectory_inputs_are_not_modified() -> None:
    checker = checker_with_cell()
    path = trajectory([(1.0, 2.0), (3.0, 2.0)])
    snapshot = (list(path.states), list(path.controls), path.cost)

    checker.trajectory_static_valid(path, radius=0.1)

    assert (path.states, path.controls, path.cost) == snapshot
