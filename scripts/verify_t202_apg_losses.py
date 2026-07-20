"""Independent validation of the six differentiable T202 APG losses."""

from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import (
    APGLoss,
    APGLossConfig,
    APGPolicyConfig,
    APGPrimitivePolicy,
    APGRollout,
    APGRolloutBatch,
    APGRolloutConfig,
    APGRolloutResult,
)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import MotionPrimitiveAStar


def system() -> tuple[APGRollout, APGRolloutBatch, APGLoss]:
    occupancy = torch.zeros((12, 12), dtype=torch.bool)
    occupancy[4:8, 6] = True
    map_sdf = OccupancyGridSDF(occupancy, 1.0)
    builder = PolicyObservationBuilder(
        map_sdf=map_sdf, spec=PolicyObservationSpec(2, .5)
    )
    library = FixedMotionPrimitiveLibrary(
        amax=1, acceleration_levels=1, primitive_steps=2
    )
    policy = APGPrimitivePolicy(APGPolicyConfig(29, len(library), (32, 32)))
    dynamics = DifferentiableDoubleIntegrator(.2, vmax=1.5, amax=1)
    rollout = APGRollout(
        policy=policy, observation_builder=builder, dynamics=dynamics,
        primitive_library=library, config=APGRolloutConfig(8, .8),
    )
    initial = torch.tensor(
        [[2.5, 2.5, 0., 0.], [5.5, 2.5, .1, 0.], [8.5, 2.5, 0., .1]],
        requires_grad=True,
    )
    geometry = torch.zeros((3, 2, 3))
    geometry[0, 0] = torch.tensor([3., 2.5, .8])
    geometry[1, 0] = torch.tensor([5.5, 3., .7])
    bounds = torch.zeros((3, 2, 2), dtype=torch.int64)
    bounds[:2, 0] = torch.tensor([0, 16])
    mask = torch.tensor([[True, False], [True, False], [False, False]])
    batch = APGRolloutBatch(
        initial,
        torch.tensor([[9., 9., 0., 0.], [2., 9., 0., 0.], [3., 8., 0., 0.]]),
        torch.zeros(3, dtype=torch.int64),
        geometry, bounds, mask,
    )
    losses = APGLoss(
        map_sdf=map_sdf, dynamics=dynamics, config=APGLossConfig()
    )
    return rollout, batch, losses


def verify() -> None:
    torch.manual_seed(202)
    rollout_module, batch, losses = system()
    rollout = rollout_module(batch, robot_radius=.2, safety_margin=.05)
    value = losses(rollout, batch, robot_radius=.2, safety_margin=.05)
    names = ("goal", "obstacle", "dynamic", "control", "smoothness", "boundary")
    for name in ("total", *names):
        component = getattr(value, name)
        assert component.ndim == 0 and torch.isfinite(component)
    expected = (
        value.goal + value.obstacle + value.dynamic
        + .01 * value.control + .01 * value.smoothness + value.boundary
    )
    torch.testing.assert_close(value.total, expected)
    assert value.goal > 0
    assert value.obstacle >= 0
    assert value.dynamic > 0
    assert value.control >= 0
    assert value.smoothness >= 0
    torch.testing.assert_close(
        value.boundary, torch.zeros_like(value.boundary), atol=1e-10, rtol=0
    )
    value.total.backward()
    gradients = [
        parameter.grad for parameter in rollout_module.policy.parameters()
        if parameter.grad is not None
    ]
    assert gradients and all(torch.isfinite(gradient).all() for gradient in gradients)
    assert any(torch.count_nonzero(gradient) for gradient in gradients)
    assert batch.initial_states.grad is not None
    assert torch.isfinite(batch.initial_states.grad).all()

    states = rollout.states.clone()
    states[..., 2:] = torch.tensor([2., 0.])
    controls = torch.full_like(rollout.controls, 2)
    artificial = APGRolloutResult(
        states=states,
        decision_states=states[:, ::rollout_module.primitive_library.primitive_steps],
        controls=controls,
        primitive_scores=rollout.primitive_scores,
        primitive_weights=rollout.primitive_weights,
        flat_observations=rollout.flat_observations,
        time_steps=rollout.time_steps,
    )
    assert losses(artificial, batch, robot_radius=.2).boundary > 0

    empty_batch = APGRolloutBatch(
        batch.initial_states, batch.goals, batch.start_steps,
        batch.constraint_geometry[:, :0], batch.constraint_time_bounds[:, :0],
        batch.constraint_mask[:, :0],
    )
    empty_value = losses(rollout, empty_batch, robot_radius=.2)
    assert empty_value.dynamic == 0
    assert empty_value.minimum_dynamic_clearance == 0

    short = APGRolloutResult(
        states=rollout.states[:, :2],
        decision_states=rollout.states[:, :2],
        controls=rollout.controls[:, :1],
        primitive_scores=rollout.primitive_scores[:, :1],
        primitive_weights=rollout.primitive_weights[:, :1],
        flat_observations=rollout.flat_observations[:, :1],
        time_steps=rollout.time_steps[:, :2],
    )
    assert losses(short, batch, robot_radius=.2).smoothness == 0

    source = (ROOT / "src" / "diffguide_cbs" / "apg" / "losses.py").read_text(
        encoding="utf-8"
    )
    forbidden = (
        ".detach(", ".numpy(", ".tolist(", ".item(", "torch.no_grad(",
        ".backward(", "optimizer", "trajectory_static_valid",
        "trajectory_constraints_valid",
    )
    assert not any(token in source for token in forbidden)
    assert not (ROOT / "src" / "diffguide_cbs" / "apg" / "optimizer.py").exists()
    assert not any("apg" in name.lower() for name in MotionPrimitiveAStar.__dict__)


def main() -> None:
    verify()
    print("T202 APG loss suite validation passed")


if __name__ == "__main__":
    main()
