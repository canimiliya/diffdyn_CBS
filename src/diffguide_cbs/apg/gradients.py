"""Global gradient-norm clipping for APG policy parameters."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Iterable

import torch
from torch import nn


@dataclass(frozen=True, slots=True)
class APGGradientClipConfig:
    max_norm: float

    def __post_init__(self) -> None:
        if isinstance(self.max_norm, bool) or not isinstance(self.max_norm, Real):
            raise TypeError("max_norm must be a finite positive real number")
        if not math.isfinite(self.max_norm) or self.max_norm <= 0:
            raise ValueError("max_norm must be a finite positive real number")


@dataclass(frozen=True, slots=True)
class APGGradientClipResult:
    norm_before: float
    norm_after: float
    max_norm: float
    clip_coefficient: float
    clipped: bool
    parameter_count: int
    gradient_count: int

    def __post_init__(self) -> None:
        for name in ("norm_before", "norm_after", "max_norm", "clip_coefficient"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite non-negative real number")
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be a finite non-negative real number")
        if self.max_norm <= 0 or self.clip_coefficient > 1:
            raise ValueError("max_norm must be positive and clip_coefficient at most one")
        for name in ("parameter_count", "gradient_count"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be a non-negative integer")
            if value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if not isinstance(self.clipped, bool):
            raise TypeError("clipped must be bool")


def clip_apg_gradients(
    parameters: Iterable[nn.Parameter],
    config: APGGradientClipConfig,
) -> APGGradientClipResult:
    if not isinstance(config, APGGradientClipConfig):
        raise TypeError("config must be an APGGradientClipConfig")
    values = tuple(parameters)
    if not values:
        raise ValueError("parameters must not be empty")
    if any(not isinstance(parameter, nn.Parameter) for parameter in values):
        raise TypeError("parameters must contain only torch.nn.Parameter values")
    gradients = [parameter.grad for parameter in values if parameter.grad is not None]
    for gradient in gradients:
        if gradient.is_sparse:
            raise TypeError("sparse gradients are not supported")
        if not torch.isfinite(gradient).all():
            raise FloatingPointError("non-finite APG gradient")
    if not gradients:
        return APGGradientClipResult(0.0, 0.0, float(config.max_norm), 1.0, False,
                                     len(values), 0)

    norm_before = float(torch.linalg.vector_norm(
        torch.stack([torch.linalg.vector_norm(gradient, 2) for gradient in gradients]), 2
    ).detach().cpu())
    torch.nn.utils.clip_grad_norm_(
        values, float(config.max_norm), norm_type=2.0, error_if_nonfinite=True
    )
    norm_after = float(torch.linalg.vector_norm(
        torch.stack([torch.linalg.vector_norm(gradient, 2) for gradient in gradients]), 2
    ).detach().cpu())
    clipped = norm_before > float(config.max_norm)
    coefficient = min(1.0, float(config.max_norm) / norm_before) if norm_before else 1.0
    return APGGradientClipResult(
        norm_before, norm_after, float(config.max_norm), coefficient, clipped,
        len(values), len(gradients),
    )
