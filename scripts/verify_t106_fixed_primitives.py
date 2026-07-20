#!/usr/bin/env python3
"""Acceptance check for the T106 fixed motion-primitive library."""

import torch

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def validate() -> None:
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=1, primitive_steps=4
    )
    assert len(library) == 5
    assert (library.primitives[0].first_control.ax, library.primitives[0].first_control.ay) == (0, 0)
    assert [primitive.primitive_id for primitive in library] == list(range(5))
    actions = library.to_action_tensor(dtype=torch.float64)
    assert actions.shape == (5, 4, 2)
    assert torch.all(torch.linalg.vector_norm(actions, dim=-1) <= 1 + 1e-12)

    dynamics = DifferentiableDoubleIntegrator(dt=0.25, amax=1.0)
    states = dynamics.rollout(torch.zeros((5, 4), dtype=torch.float64), actions)
    assert states.shape == (5, 5, 4)
    assert torch.count_nonzero(states[0]) == 0
    moving = torch.tensor([[0.0, 0.0, 1.0, -0.5]], dtype=torch.float64)
    coast = dynamics.rollout(moving, actions[0:1])
    torch.testing.assert_close(coast[0, :, 2:], moving[0, 2:].expand(5, 2))
    assert torch.count_nonzero(coast[0, -1, :2]) > 0

    assert len(FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=2, primitive_steps=4
    )) == 13
    assert not any(hasattr(library, name) for name in ("kino_astar", "successor", "search"))


def main() -> int:
    validate()
    print("T106 fixed motion primitive library validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
