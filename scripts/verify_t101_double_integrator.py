#!/usr/bin/env python3
"""Lightweight acceptance check for T101 double-integrator dynamics."""

import torch

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator


def validate() -> None:
    dynamics = DifferentiableDoubleIntegrator(dt=0.5)

    coasting = dynamics.step(
        torch.tensor([[1.0, 2.0, 3.0, -4.0]]), torch.zeros((1, 2))
    )
    torch.testing.assert_close(coasting, torch.tensor([[2.5, 0.0, 3.0, -4.0]]))

    accelerated = dynamics.step(
        torch.tensor([[0.0, 0.0, 1.0, -2.0]]), torch.tensor([[2.0, 4.0]])
    )
    torch.testing.assert_close(accelerated, torch.tensor([[0.75, -0.5, 2.0, 0.0]]))

    actions = torch.ones((2, 3, 2), requires_grad=True)
    states = dynamics.rollout(torch.zeros((2, 4)), actions)
    assert states.shape == (2, 4, 4)
    states[:, -1, :2].square().sum().backward()
    assert actions.grad is not None
    assert torch.isfinite(actions.grad).all()
    assert torch.count_nonzero(actions.grad) == actions.grad.numel()

    large_action = dynamics.step(torch.zeros((1, 4)), torch.tensor([[1000.0, -1000.0]]))
    torch.testing.assert_close(large_action, torch.tensor([[125.0, -125.0, 500.0, -500.0]]))


def main() -> int:
    validate()
    print("T101 differentiable double integrator validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
