#!/usr/bin/env python3
"""Lightweight acceptance check for T103 occupancy-grid SDF queries."""

import torch

from diffguide_cbs.geometry import OccupancyGridSDF


def validate() -> None:
    occupancy = torch.zeros((5, 5), dtype=torch.bool)
    occupancy[2, 2] = True
    sdf = OccupancyGridSDF(occupancy, 1.0)

    obstacle = torch.tensor([2.5, 2.5])
    neighbor = torch.tensor([3.5, 2.5])
    boundary = torch.tensor([3.0, 2.5])
    assert sdf.point_sdf(obstacle) < 0
    assert sdf.point_sdf(neighbor) > 0
    torch.testing.assert_close(sdf.point_sdf(boundary), torch.tensor(0.0))
    assert sdf.point_sdf(torch.tensor([-0.2, 2.5])) < 0
    torch.testing.assert_close(
        sdf.circle_clearance(neighbor, 0.2), sdf.point_sdf(neighbor) - 0.2
    )
    assert sdf.point_sdf(torch.tensor([[2.5, 2.5], [3.5, 2.5]])).shape == (2,)

    positions = torch.tensor([[3.2, 2.7]], requires_grad=True)
    sdf.point_sdf(positions).sum().backward()
    assert positions.grad is not None and torch.isfinite(positions.grad).all()
    assert not hasattr(sdf, "trajectory_static_valid")


def main() -> int:
    validate()
    print("T103 occupancy-grid SDF validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
