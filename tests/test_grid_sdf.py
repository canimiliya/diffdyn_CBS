import math

import pytest
import torch

from diffguide_cbs.geometry import OccupancyGridSDF


def isolated_grid(size: int = 7) -> torch.Tensor:
    occupancy = torch.zeros((size, size), dtype=torch.bool)
    occupancy[size // 2, size // 2] = True
    return occupancy


def test_constructor_and_coordinate_properties() -> None:
    occupancy = torch.zeros((4, 5), dtype=torch.bool)
    sdf = OccupancyGridSDF(occupancy, 0.5, origin_x=-1.0, origin_y=2.0)

    assert (sdf.height, sdf.width) == (4, 5)
    assert (sdf.x_min, sdf.x_max, sdf.y_min, sdf.y_max) == (-1.0, 1.5, 2.0, 4.0)


@pytest.mark.parametrize(
    "occupancy",
    [
        [[False]],
        torch.zeros(2, dtype=torch.bool),
        torch.zeros((0, 2), dtype=torch.bool),
        torch.zeros((2, 2), dtype=torch.float32),
        torch.ones((2, 2), dtype=torch.bool),
    ],
)
def test_constructor_rejects_invalid_occupancy(occupancy: object) -> None:
    with pytest.raises((TypeError, ValueError), match="occupancy"):
        OccupancyGridSDF(occupancy, 1.0)  # type: ignore[arg-type]


@pytest.mark.parametrize("resolution", [0, -1, float("nan"), float("inf"), True])
def test_constructor_rejects_invalid_resolution(resolution: object) -> None:
    with pytest.raises((TypeError, ValueError), match="resolution"):
        OccupancyGridSDF(torch.zeros((2, 2), dtype=torch.bool), resolution)  # type: ignore[arg-type]


@pytest.mark.parametrize(("name", "value"), [("origin_x", float("nan")), ("origin_y", float("inf")), ("origin_x", True)])
def test_constructor_rejects_invalid_origin(name: str, value: object) -> None:
    with pytest.raises((TypeError, ValueError), match=name):
        OccupancyGridSDF(torch.zeros((2, 2), dtype=torch.bool), 1.0, **{name: value})


def test_row_zero_is_lowest_world_y() -> None:
    occupancy = torch.zeros((4, 4), dtype=torch.bool)
    occupancy[0, 1] = True
    sdf = OccupancyGridSDF(occupancy, 2.0, origin_x=10.0, origin_y=-3.0)

    value = sdf.point_sdf(torch.tensor([13.0, -2.0]))

    torch.testing.assert_close(value, torch.tensor(-1.0))


def test_isolated_obstacle_center_neighbor_boundary_far_and_diagonal() -> None:
    sdf = OccupancyGridSDF(isolated_grid(), 1.0)
    points = torch.tensor([
        [3.5, 3.5],
        [4.5, 3.5],
        [4.0, 3.5],
        [5.5, 3.5],
        [4.5, 4.5],
    ])
    expected = torch.tensor([-0.5, 0.5, 0.0, 1.5, math.sqrt(2) - 0.5])

    torch.testing.assert_close(sdf.point_sdf(points), expected)


def test_connected_obstacle_center_is_more_negative_than_edge() -> None:
    occupancy = torch.zeros((7, 7), dtype=torch.bool)
    occupancy[2:5, 2:5] = True
    sdf = OccupancyGridSDF(occupancy, 1.0)

    values = sdf.point_sdf(torch.tensor([[3.5, 3.5], [2.5, 3.5]]))

    torch.testing.assert_close(values, torch.tensor([-1.5, -0.5]))


def test_all_free_map_uses_finite_boundary_distance() -> None:
    sdf = OccupancyGridSDF(torch.zeros((4, 6), dtype=torch.bool), 1.0)
    values = sdf.point_sdf(torch.tensor([[3.0, 2.0], [0.25, 2.0], [0.0, 2.0]]))

    torch.testing.assert_close(values, torch.tensor([2.0, 0.25, 0.0]))
    assert torch.isfinite(values).all()


def test_map_exterior_is_negative_euclidean_distance() -> None:
    sdf = OccupancyGridSDF(torch.zeros((4, 6), dtype=torch.bool), 1.0)
    values = sdf.point_sdf(torch.tensor([[-0.3, 2.0], [6.3, 4.4]]))

    torch.testing.assert_close(values, torch.tensor([-0.3, -0.5]))


def test_circle_clearance_subtracts_radius() -> None:
    sdf = OccupancyGridSDF(isolated_grid(), 1.0)
    point = torch.tensor([[4.5, 3.5]])

    torch.testing.assert_close(sdf.circle_clearance(point, 0.2), torch.tensor([0.3]))
    torch.testing.assert_close(sdf.circle_clearance(point, 0.5), torch.tensor([0.0]))
    torch.testing.assert_close(sdf.circle_clearance(point, 0.7), torch.tensor([-0.2]))


@pytest.mark.parametrize("radius", [-1, float("nan"), float("inf"), True, "0.2"])
def test_circle_clearance_rejects_invalid_radius(radius: object) -> None:
    with pytest.raises((TypeError, ValueError), match="radius"):
        OccupancyGridSDF(isolated_grid(), 1.0).circle_clearance(torch.tensor([4.5, 3.5]), radius)  # type: ignore[arg-type]


def test_query_shapes_and_dtypes() -> None:
    sdf = OccupancyGridSDF(isolated_grid(), 1.0)
    assert sdf.point_sdf(torch.tensor([4.5, 3.5])).shape == ()
    assert sdf.point_sdf(torch.zeros((3, 2))).shape == (3,)
    assert sdf.point_sdf(torch.zeros((2, 4, 2))).shape == (2, 4)
    for dtype in (torch.float32, torch.float64):
        assert sdf.point_sdf(torch.tensor([[4.5, 3.5]], dtype=dtype)).dtype == dtype


def test_query_and_constructor_defensively_preserve_inputs() -> None:
    occupancy = isolated_grid()
    saved = occupancy.clone()
    sdf = OccupancyGridSDF(occupancy, 1.0)
    positions = torch.tensor([[4.2, 3.7]])
    positions_saved = positions.clone()
    expected = sdf.point_sdf(positions)

    occupancy[:] = False
    actual = sdf.point_sdf(positions)

    torch.testing.assert_close(sdf.occupancy, saved)
    torch.testing.assert_close(positions, positions_saved)
    torch.testing.assert_close(actual, expected)


def test_bilinear_interpolation_matches_grid_values() -> None:
    sdf = OccupancyGridSDF(isolated_grid(), 1.0)
    position = torch.tensor([4.25, 3.75])
    gx, gy = 3.75, 3.25
    x0, y0 = 3, 3
    wx, wy = gx - x0, gy - y0
    grid = sdf.sdf_grid
    expected = (
        (grid[y0, x0] * (1 - wx) + grid[y0, x0 + 1] * wx) * (1 - wy)
        + (grid[y0 + 1, x0] * (1 - wx) + grid[y0 + 1, x0 + 1] * wx) * wy
    )

    torch.testing.assert_close(sdf.point_sdf(position), expected)


def test_point_and_circle_queries_preserve_position_gradients() -> None:
    sdf = OccupancyGridSDF(isolated_grid(9), 1.0)
    positions = torch.tensor([[5.2, 4.7]], dtype=torch.float64, requires_grad=True)

    sdf.point_sdf(positions).sum().backward(retain_graph=True)
    assert positions.grad is not None and torch.isfinite(positions.grad).all()
    assert torch.count_nonzero(positions.grad) > 0
    positions.grad.zero_()
    sdf.circle_clearance(positions, 0.2).sum().backward()
    assert torch.isfinite(positions.grad).all()
    assert positions.grad[0, 0] > 0


def test_occupancy_and_sdf_are_buffers_not_parameters() -> None:
    sdf = OccupancyGridSDF(isolated_grid(), 1.0)
    assert {"occupancy", "sdf_grid"} <= dict(sdf.named_buffers()).keys()
    assert not dict(sdf.named_parameters())


@pytest.mark.parametrize(
    "positions",
    [[[1.0, 2.0]], torch.tensor([1, 2]), torch.tensor(True), torch.zeros(2, 3)],
)
def test_point_sdf_rejects_invalid_positions(positions: object) -> None:
    with pytest.raises((TypeError, ValueError), match="positions"):
        OccupancyGridSDF(isolated_grid(), 1.0).point_sdf(positions)  # type: ignore[arg-type]
