"""Differentiable bilinear queries over an occupancy-grid SDF approximation."""

from __future__ import annotations

import math
from numbers import Real

import torch
from torch import nn


class OccupancyGridSDF(nn.Module):
    """SDF over `[row, col]`, where rows increase with world y and cols with x."""

    def __init__(
        self,
        occupancy: torch.Tensor,
        resolution: float,
        *,
        origin_x: float = 0.0,
        origin_y: float = 0.0,
    ) -> None:
        super().__init__()
        if not isinstance(occupancy, torch.Tensor):
            raise TypeError("occupancy must be a non-empty 2-D bool tensor")
        if occupancy.ndim != 2 or occupancy.numel() == 0 or occupancy.dtype != torch.bool:
            raise ValueError("occupancy must be a non-empty 2-D bool tensor")
        if bool(occupancy.all()):
            raise ValueError("occupancy must contain at least one free cell")
        self._resolution = self._positive_real(resolution, "resolution")
        self._origin_x = self._finite_real(origin_x, "origin_x")
        self._origin_y = self._finite_real(origin_y, "origin_y")

        occupancy_copy = occupancy.detach().clone()
        self.register_buffer("occupancy", occupancy_copy, persistent=True)
        sdf_grid = self._build_sdf_grid(occupancy_copy)
        self.register_buffer("sdf_grid", sdf_grid.to(torch.float32), persistent=True)

    @staticmethod
    def _positive_real(value: float, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite positive real number")
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite positive real number")
        return float(value)

    @staticmethod
    def _finite_real(value: float, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite real number")
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite real number")
        return float(value)

    @property
    def height(self) -> int:
        return int(self.occupancy.shape[0])

    @property
    def width(self) -> int:
        return int(self.occupancy.shape[1])

    @property
    def resolution(self) -> float:
        return self._resolution

    @property
    def origin_x(self) -> float:
        return self._origin_x

    @property
    def origin_y(self) -> float:
        return self._origin_y

    @property
    def x_min(self) -> float:
        return self.origin_x

    @property
    def x_max(self) -> float:
        return self.origin_x + self.width * self.resolution

    @property
    def y_min(self) -> float:
        return self.origin_y

    @property
    def y_max(self) -> float:
        return self.origin_y + self.height * self.resolution

    def _build_sdf_grid(self, occupancy: torch.Tensor) -> torch.Tensor:
        rows = torch.arange(self.height, dtype=torch.float64, device=occupancy.device)
        cols = torch.arange(self.width, dtype=torch.float64, device=occupancy.device)
        grid_y, grid_x = torch.meshgrid(rows, cols, indexing="ij")
        centers = torch.stack(
            (
                self.origin_x + (grid_x + 0.5) * self.resolution,
                self.origin_y + (grid_y + 0.5) * self.resolution,
            ),
            dim=-1,
        )
        flat = centers.reshape(-1, 2)
        occupied = flat[occupancy.reshape(-1)]
        free = flat[~occupancy.reshape(-1)]
        if occupied.numel() == 0:
            fill = math.hypot(
                self.width * self.resolution, self.height * self.resolution
            ) + self.resolution
            return torch.full((self.height, self.width), fill, dtype=torch.float64, device=occupancy.device)

        result = torch.empty(flat.shape[0], dtype=torch.float64, device=occupancy.device)
        free_mask = ~occupancy.reshape(-1)
        result[free_mask] = self._chunked_nearest_distance(free, occupied) - 0.5 * self.resolution
        result[~free_mask] = -(
            self._chunked_nearest_distance(occupied, free) - 0.5 * self.resolution
        )
        return result.reshape(self.height, self.width)

    @staticmethod
    def _chunked_nearest_distance(
        query_points: torch.Tensor,
        target_points: torch.Tensor,
        *,
        chunk_size: int = 4096,
    ) -> torch.Tensor:
        distances = []
        for start in range(0, query_points.shape[0], chunk_size):
            chunk = query_points[start : start + chunk_size]
            distances.append(torch.cdist(chunk, target_points).amin(dim=1))
        return torch.cat(distances)

    def point_sdf(self, positions: torch.Tensor) -> torch.Tensor:
        """Return signed point distance for positions shaped `[..., 2]`."""
        if not isinstance(positions, torch.Tensor):
            raise TypeError("positions must be a torch.Tensor")
        if not torch.is_floating_point(positions):
            raise TypeError("positions must use a floating point dtype")
        if positions.ndim < 1 or positions.shape[-1] != 2:
            raise ValueError("positions last dimension must be 2")
        if positions.device != self.sdf_grid.device:
            raise ValueError("positions device must match SDF device")

        x, y = positions[..., 0], positions[..., 1]
        gx = (x - self.origin_x) / self.resolution - 0.5
        gy = (y - self.origin_y) / self.resolution - 0.5
        gx_sample = gx.clamp(0, self.width - 1)
        gy_sample = gy.clamp(0, self.height - 1)
        x0 = torch.floor(gx_sample).to(torch.long)
        y0 = torch.floor(gy_sample).to(torch.long)
        x1 = (x0 + 1).clamp_max(self.width - 1)
        y1 = (y0 + 1).clamp_max(self.height - 1)
        wx = gx_sample - torch.floor(gx_sample)
        wy = gy_sample - torch.floor(gy_sample)
        grid = self.sdf_grid.to(positions.dtype)
        v0 = grid[y0, x0] * (1 - wx) + grid[y0, x1] * wx
        v1 = grid[y1, x0] * (1 - wx) + grid[y1, x1] * wx
        obstacle_distance = v0 * (1 - wy) + v1 * wy

        inside_distance = torch.stack(
            (x - self.x_min, self.x_max - x, y - self.y_min, self.y_max - y),
            dim=-1,
        ).amin(dim=-1)
        dx = torch.maximum(
            torch.maximum(self.x_min - x, x - self.x_max), torch.zeros_like(x)
        )
        dy = torch.maximum(
            torch.maximum(self.y_min - y, y - self.y_max), torch.zeros_like(y)
        )
        inside = (x >= self.x_min) & (x <= self.x_max) & (y >= self.y_min) & (y <= self.y_max)
        boundary_distance = torch.where(inside, inside_distance, -torch.sqrt(dx.square() + dy.square()))
        return torch.minimum(obstacle_distance, boundary_distance)

    def circle_clearance(self, positions: torch.Tensor, radius: float) -> torch.Tensor:
        """Return point SDF minus a non-negative circle radius."""
        if isinstance(radius, bool) or not isinstance(radius, Real):
            raise TypeError("radius must be a finite non-negative real number")
        if not math.isfinite(radius) or radius < 0:
            raise ValueError("radius must be a finite non-negative real number")
        return self.point_sdf(positions) - float(radius)
