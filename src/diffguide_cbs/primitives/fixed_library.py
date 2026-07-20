"""Fixed constant-acceleration motion primitives for the planar double integrator."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Iterator

import torch

from diffguide_cbs.core import Control2D


@dataclass(frozen=True, slots=True)
class MotionPrimitive:
    """An immutable finite control sequence."""

    primitive_id: int
    controls: tuple[Control2D, ...]

    def __post_init__(self) -> None:
        if isinstance(self.primitive_id, bool) or not isinstance(self.primitive_id, int):
            raise TypeError("primitive_id must be a non-negative integer")
        if self.primitive_id < 0:
            raise ValueError("primitive_id must be a non-negative integer")
        if not isinstance(self.controls, tuple):
            raise TypeError("controls must be a tuple of Control2D values")
        if not self.controls:
            raise ValueError("controls must contain at least one Control2D")
        if any(not isinstance(control, Control2D) for control in self.controls):
            raise TypeError("controls must contain only Control2D values")

    @property
    def horizon(self) -> int:
        return len(self.controls)

    @property
    def first_control(self) -> Control2D:
        return self.controls[0]


class FixedMotionPrimitiveLibrary:
    """Generate a deterministic L2-bounded grid of constant controls."""

    def __init__(
        self,
        *,
        amax: float,
        acceleration_levels: int,
        primitive_steps: int,
        tolerance: float = 1e-12,
    ) -> None:
        self._amax = self._positive_real(amax, "amax")
        self._acceleration_levels = self._positive_int(
            acceleration_levels, "acceleration_levels"
        )
        self._primitive_steps = self._positive_int(primitive_steps, "primitive_steps")
        self._tolerance = self._nonnegative_real(tolerance, "tolerance")

        levels = self.acceleration_levels
        axis = tuple(self.amax * index / levels for index in range(-levels, levels + 1))
        candidates = [
            (ax, ay)
            for ax in axis
            for ay in axis
            if ax * ax + ay * ay <= self.amax * self.amax + self._tolerance
        ]
        candidates.remove((0.0, 0.0))
        ordered = [(0.0, 0.0), *sorted(candidates)]
        self._primitives = tuple(
            MotionPrimitive(
                primitive_id=index,
                controls=(Control2D(ax, ay),) * self.primitive_steps,
            )
            for index, (ax, ay) in enumerate(ordered)
        )

    @staticmethod
    def _positive_real(value: float, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite positive real number")
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite positive real number")
        return float(value)

    @staticmethod
    def _nonnegative_real(value: float, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a finite non-negative real number")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative real number")
        return float(value)

    @staticmethod
    def _positive_int(value: int, name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be a positive integer")
        if value < 1:
            raise ValueError(f"{name} must be a positive integer")
        return value

    @property
    def amax(self) -> float:
        return self._amax

    @property
    def acceleration_levels(self) -> int:
        return self._acceleration_levels

    @property
    def primitive_steps(self) -> int:
        return self._primitive_steps

    @property
    def primitives(self) -> tuple[MotionPrimitive, ...]:
        return self._primitives

    def __len__(self) -> int:
        return len(self.primitives)

    def __iter__(self) -> Iterator[MotionPrimitive]:
        return iter(self.primitives)

    def to_action_tensor(
        self,
        *,
        dtype: torch.dtype = torch.float32,
        device: torch.device | str | None = None,
    ) -> torch.Tensor:
        if not isinstance(dtype, torch.dtype) or not dtype.is_floating_point:
            raise TypeError("dtype must be a floating torch.dtype")
        values = [
            [[control.ax, control.ay] for control in primitive.controls]
            for primitive in self.primitives
        ]
        return torch.tensor(values, dtype=dtype, device=device)
