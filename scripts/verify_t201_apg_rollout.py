"""Independent acceptance validation for the differentiable T201 rollout."""

from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (
    APGPolicyConfig,
    APGPrimitivePolicy,
    APGRollout,
    APGRolloutBatch,
    APGRolloutConfig,
)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import MotionPrimitiveAStar


def components(horizon: int) -> tuple[APGRollout, APGRolloutBatch]:
    occupancy = torch.zeros((12, 12), dtype=torch.bool)
    occupancy[4:8, 6] = True
    builder = PolicyObservationBuilder(
        map_sdf=OccupancyGridSDF(occupancy, 1.0),
        spec=PolicyObservationSpec(max_constraints=2, sdf_sample_distance=0.5),
    )
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=1, primitive_steps=2
    )
    policy = APGPrimitivePolicy(APGPolicyConfig(29, len(library), (128, 128)))
    rollout = APGRollout(
        policy=policy,
        observation_builder=builder,
        dynamics=DifferentiableDoubleIntegrator(dt=0.2, vmax=1.5, amax=1.0),
        primitive_library=library,
        config=APGRolloutConfig(horizon, temperature=0.8),
    )
    initial = torch.tensor(
        [[2.5, 2.5, 0., 0.], [3.5, 2.5, .1, 0.], [4.5, 2.5, 0., .1]],
        requires_grad=True,
    )
    geometry = torch.zeros((3, 2, 3))
    geometry[:, 0] = torch.tensor([5.5, 4.5, .4])
    bounds = torch.zeros((3, 2, 2), dtype=torch.int64)
    bounds[:, 0] = torch.tensor([2, 20])
    mask = torch.tensor([[True, False]] * 3)
    batch = APGRolloutBatch(
        initial,
        torch.tensor([[9., 8., 0., 0.]] * 3),
        torch.tensor([0, 1, 2]),
        geometry,
        bounds,
        mask,
    )
    return rollout, batch


def verify_result(rollout: APGRollout, batch: APGRolloutBatch, horizon: int) -> None:
    result = rollout(batch, robot_radius=.2, safety_margin=.05)
    batch_size = batch.initial_states.shape[0]
    steps = horizon * rollout.primitive_library.primitive_steps
    primitives = len(rollout.primitive_library)
    assert result.states.shape == (batch_size, steps + 1, 4)
    assert result.decision_states.shape == (batch_size, horizon + 1, 4)
    assert result.controls.shape == (batch_size, steps, 2)
    assert result.primitive_scores.shape == (batch_size, horizon, primitives)
    assert result.primitive_weights.shape == (batch_size, horizon, primitives)
    assert result.flat_observations.shape == (batch_size, horizon, 29)
    assert result.time_steps.shape == (batch_size, steps + 1)
    torch.testing.assert_close(
        result.primitive_weights.sum(-1), torch.ones((batch_size, horizon))
    )
    assert torch.linalg.vector_norm(result.controls, dim=-1).max() <= 1 + 1e-6
    assert torch.linalg.vector_norm(result.states[..., 2:], dim=-1).max() <= 1.5 + 1e-6
    assert all(torch.isfinite(value).all() for value in (
        result.states, result.controls, result.primitive_scores,
        result.primitive_weights, result.flat_observations,
    ))
    result.states[:, -1, 0].sum().backward()
    gradients = [
        parameter.grad for parameter in rollout.policy.parameters()
        if parameter.grad is not None
    ]
    assert gradients and all(torch.isfinite(gradient).all() for gradient in gradients)
    assert any(torch.count_nonzero(gradient) for gradient in gradients)
    assert batch.initial_states.grad is not None
    assert torch.isfinite(batch.initial_states.grad).all()
    assert torch.count_nonzero(batch.initial_states.grad)


def verify() -> None:
    torch.manual_seed(201)
    rollout, batch = components(8)
    verify_result(rollout, batch, 8)
    rollout.policy.zero_grad(set_to_none=True)
    batch.initial_states.grad = None
    first = rollout(batch, robot_radius=.2)
    second = rollout(batch, robot_radius=.2)
    for name in ("states", "controls", "primitive_scores", "primitive_weights",
                 "flat_observations", "time_steps"):
        torch.testing.assert_close(getattr(first, name), getattr(second, name))
    for horizon in (4, 8, 16, 32):
        smoke_rollout, smoke_batch = components(horizon)
        verify_result(smoke_rollout, smoke_batch, horizon)

    source_paths = (
        ROOT / "src" / "diffguide_cbs" / "apg" / "policy.py",
        ROOT / "src" / "diffguide_cbs" / "apg" / "rollout.py",
        ROOT / "src" / "diffguide_cbs" / "policy" / "observation_builder.py",
    )
    source = "\n".join(path.read_text(encoding="utf-8") for path in source_paths)
    forbidden = (".detach(", "torch.no_grad(", ".numpy(", ".tolist(", ".item(",
                 "argmax(", "topk(", "multinomial(")
    assert not any(token in source for token in forbidden)
    assert not (ROOT / "src" / "diffguide_cbs" / "losses").exists()
    assert not any("apg" in name.lower() for name in MotionPrimitiveAStar.__dict__)


def main() -> None:
    verify()
    print("T201 differentiable APG rollout validation passed")


if __name__ == "__main__":
    main()
