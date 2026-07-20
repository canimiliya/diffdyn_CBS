"""Actor and critic for the discrete motion-primitive PPO baseline."""

from __future__ import annotations

import torch
from torch import nn


def _mlp(output: int) -> nn.Sequential:
    return nn.Sequential(nn.Linear(29, 128), nn.Tanh(), nn.Linear(128, 128),
                         nn.Tanh(), nn.Linear(128, output))


class PPOActor(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.network = _mlp(5)

    @property
    def num_parameters(self) -> int:
        return sum(value.numel() for value in self.parameters())

    def forward(self, observation: torch.Tensor) -> torch.Tensor:
        if observation.ndim != 2 or observation.shape[1] != 29:
            raise ValueError("observation shape must be [B,29]")
        logits = self.network(observation)
        if not torch.isfinite(logits).all():
            raise FloatingPointError("non-finite actor logits")
        return logits

    def deterministic_action(self, observation: torch.Tensor) -> torch.Tensor:
        return self(observation).argmax(dim=-1)


class PPOCritic(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.network = _mlp(1)

    @property
    def num_parameters(self) -> int:
        return sum(value.numel() for value in self.parameters())

    def forward(self, observation: torch.Tensor) -> torch.Tensor:
        if observation.ndim != 2 or observation.shape[1] != 29:
            raise ValueError("observation shape must be [B,29]")
        values = self.network(observation).squeeze(-1)
        if not torch.isfinite(values).all():
            raise FloatingPointError("non-finite critic values")
        return values
