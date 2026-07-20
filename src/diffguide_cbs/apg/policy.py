"""Minimal deterministic MLP producing raw scores for every primitive."""

from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import nn

from diffguide_cbs.policy import PolicyObservation, PrimitiveScoreAction


@dataclass(frozen=True, slots=True)
class APGPolicyConfig:
    observation_dim: int
    num_primitives: int
    hidden_sizes: tuple[int, ...] = (128, 128)

    def __post_init__(self) -> None:
        for name in ("observation_dim", "num_primitives"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be a positive integer")
            if value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if not isinstance(self.hidden_sizes, tuple):
            raise TypeError("hidden_sizes must be a non-empty tuple")
        if not self.hidden_sizes:
            raise ValueError("hidden_sizes must be a non-empty tuple")
        if any(
            isinstance(size, bool) or not isinstance(size, int) or size < 1
            for size in self.hidden_sizes
        ):
            raise ValueError("hidden_sizes must contain only positive integers")


class APGPrimitivePolicy(nn.Module):
    """Map one T200 observation to unnormalized scores for all primitives."""

    def __init__(self, config: APGPolicyConfig) -> None:
        super().__init__()
        if not isinstance(config, APGPolicyConfig):
            raise TypeError("config must be an APGPolicyConfig")
        self.config = config
        dimensions = (config.observation_dim, *config.hidden_sizes, config.num_primitives)
        layers: list[nn.Module] = []
        for layer_index, (input_dim, output_dim) in enumerate(
            zip(dimensions, dimensions[1:])
        ):
            layers.append(nn.Linear(input_dim, output_dim))
            if layer_index < len(dimensions) - 2:
                layers.append(nn.Tanh())
        self.network = nn.Sequential(*layers)

    @property
    def num_parameters(self) -> int:
        return sum(parameter.numel() for parameter in self.parameters() if parameter.requires_grad)

    def forward(self, observation: PolicyObservation) -> PrimitiveScoreAction:
        if not isinstance(observation, PolicyObservation):
            raise TypeError("observation must be a PolicyObservation")
        flattened = observation.flatten()
        if flattened.shape[1] != self.config.observation_dim:
            raise ValueError("observation flattened dimension does not match policy config")
        reference = next(self.parameters())
        if flattened.dtype != reference.dtype:
            raise TypeError("observation and policy dtype must match")
        if flattened.device != reference.device:
            raise ValueError("observation and policy device must match")
        return PrimitiveScoreAction(self.network(flattened))
