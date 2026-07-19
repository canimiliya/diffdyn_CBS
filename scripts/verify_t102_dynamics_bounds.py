#!/usr/bin/env python3
"""Lightweight acceptance check for T102 dynamics bounds."""

import math

import torch

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator


def validate() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, vmax=1.5, amax=1.0)
    diagonal = dynamics.clamp_action(torch.tensor([[1.0, 1.0]]))
    torch.testing.assert_close(
        diagonal, torch.tensor([[1 / math.sqrt(2), 1 / math.sqrt(2)]])
    )

    direction = dynamics.clamp_action(torch.tensor([[3.0, 4.0]]))
    torch.testing.assert_close(direction, torch.tensor([[0.6, 0.8]]))

    state0 = torch.zeros((2, 4))
    actions = torch.full((2, 5, 2), 100.0)
    states = dynamics.rollout(state0, actions)
    assert torch.all(torch.linalg.vector_norm(states[:, 1:, 2:], dim=-1) <= 1.5 + 1e-6)

    unbounded = DifferentiableDoubleIntegrator(0.5)
    large = unbounded.step(torch.zeros((1, 4)), torch.tensor([[1000.0, -1000.0]]))
    torch.testing.assert_close(large, torch.tensor([[125.0, -125.0, 500.0, -500.0]]))

    action = torch.tensor([[3.0, 4.0]], requires_grad=True)
    dynamics.clamp_action(action)[:, 0].sum().backward()
    assert action.grad is not None
    assert torch.isfinite(action.grad).all()
    assert torch.count_nonzero(action.grad) > 0


def main() -> int:
    validate()
    print("T102 dynamics bounds validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
