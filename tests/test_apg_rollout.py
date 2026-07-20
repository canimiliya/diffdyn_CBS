from pathlib import Path

import pytest
import torch

from diffguide_cbs.apg import (
    APGPolicyConfig,
    APGPrimitivePolicy,
    APGRollout,
    APGRolloutBatch,
    APGRolloutConfig,
)
from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def make_batch(
    batch: int = 2,
    constraints: int = 2,
    *,
    dtype: torch.dtype = torch.float32,
    requires_grad: bool = False,
) -> APGRolloutBatch:
    initial = torch.tensor(
        [[2.5 + index, 2.5, 0.1 * index, 0.0] for index in range(batch)],
        dtype=dtype, requires_grad=requires_grad,
    )
    goals = torch.tensor(
        [[8.0, 7.0, 0.0, 0.0]] * batch, dtype=dtype
    )
    geometry = torch.zeros((batch, constraints, 3), dtype=dtype)
    bounds = torch.zeros((batch, constraints, 2), dtype=torch.int64)
    mask = torch.zeros((batch, constraints), dtype=torch.bool)
    if constraints:
        geometry[:, 0] = torch.tensor([5.0, 4.0, 0.4], dtype=dtype)
        bounds[:, 0] = torch.tensor([2, 10])
        mask[:, 0] = True
    return APGRolloutBatch(
        initial, goals, torch.arange(batch, dtype=torch.int64),
        geometry, bounds, mask,
    )


def make_rollout(
    horizon: int = 4,
    *,
    constraints: int = 2,
    dtype: torch.dtype = torch.float32,
    temperature: float = 1.0,
) -> APGRollout:
    occupancy = torch.zeros((12, 12), dtype=torch.bool)
    occupancy[4:7, 6] = True
    sdf = OccupancyGridSDF(occupancy, 1.0)
    builder = PolicyObservationBuilder(
        map_sdf=sdf,
        spec=PolicyObservationSpec(constraints, 0.5),
    )
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=1, primitive_steps=2
    )
    policy = APGPrimitivePolicy(
        APGPolicyConfig(8 + 9 + 6 * constraints, len(library), (16, 16))
    ).to(dtype=dtype)
    return APGRollout(
        policy=policy,
        observation_builder=builder,
        dynamics=DifferentiableDoubleIntegrator(dt=0.2, vmax=1.5, amax=1.0),
        primitive_library=library,
        config=APGRolloutConfig(horizon, temperature),
    )


def test_rollout_config_validation() -> None:
    assert APGRolloutConfig(4).temperature == 1
    for value in (0, -1, 1.5, True):
        with pytest.raises((TypeError, ValueError)):
            APGRolloutConfig(value)  # type: ignore[arg-type]
    for value in (0, -1, float("nan"), float("inf"), True):
        with pytest.raises((TypeError, ValueError)):
            APGRolloutConfig(4, value)  # type: ignore[arg-type]


def test_batch_accepts_m_zero_and_rejects_bad_shape_dtype_and_values() -> None:
    assert make_batch(constraints=0).constraint_mask.shape == (2, 0)
    base = make_batch()
    fields = {
        "initial_states": base.initial_states,
        "goals": base.goals,
        "start_steps": base.start_steps,
        "constraint_geometry": base.constraint_geometry,
        "constraint_time_bounds": base.constraint_time_bounds,
        "constraint_mask": base.constraint_mask,
    }
    changes = [
        ("initial_states", torch.zeros(2, 3)),
        ("goals", torch.zeros(1, 4)),
        ("start_steps", torch.zeros(2)),
        ("constraint_geometry", torch.zeros(2, 2, 2)),
        ("constraint_time_bounds", torch.zeros(2, 2, 2)),
        ("constraint_mask", torch.zeros(2, 2)),
    ]
    for name, value in changes:
        changed = dict(fields)
        changed[name] = value
        with pytest.raises((TypeError, ValueError)):
            APGRolloutBatch(**changed)


def test_batch_rejects_invalid_time_radius_bounds_and_padding() -> None:
    with pytest.raises(ValueError, match="start_steps"):
        batch = make_batch()
        APGRolloutBatch(
            batch.initial_states, batch.goals, torch.tensor([-1, 0]),
            batch.constraint_geometry, batch.constraint_time_bounds, batch.constraint_mask,
        )
    base = make_batch()
    geometry = base.constraint_geometry.clone()
    geometry[0, 0, 2] = -1
    with pytest.raises(ValueError, match="radii"):
        APGRolloutBatch(
            base.initial_states, base.goals, base.start_steps, geometry,
            base.constraint_time_bounds, base.constraint_mask,
        )
    bounds = base.constraint_time_bounds.clone()
    bounds[0, 0] = torch.tensor([5, 2])
    with pytest.raises(ValueError, match="precede"):
        APGRolloutBatch(
            base.initial_states, base.goals, base.start_steps,
            base.constraint_geometry, bounds, base.constraint_mask,
        )
    geometry = base.constraint_geometry.clone()
    geometry[0, 1, 0] = 1
    with pytest.raises(ValueError, match="padding"):
        APGRolloutBatch(
            base.initial_states, base.goals, base.start_steps, geometry,
            base.constraint_time_bounds, base.constraint_mask,
        )


@pytest.mark.parametrize("batch_size", [1, 3])
@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_rollout_shapes_values_bounds_and_input_preservation(
    batch_size: int, dtype: torch.dtype
) -> None:
    torch.manual_seed(7)
    rollout = make_rollout(dtype=dtype)
    batch = make_batch(batch_size, dtype=dtype)
    initial_before = batch.initial_states.clone()
    result = rollout(batch, robot_radius=0.2, safety_margin=0.05)
    assert result.states.shape == (batch_size, 9, 4)
    assert result.decision_states.shape == (batch_size, 5, 4)
    assert result.controls.shape == (batch_size, 8, 2)
    assert result.primitive_scores.shape == (batch_size, 4, 5)
    assert result.primitive_weights.shape == (batch_size, 4, 5)
    assert result.flat_observations.shape == (batch_size, 4, 29)
    assert result.time_steps.shape == (batch_size, 9)
    torch.testing.assert_close(result.states[:, 0], batch.initial_states)
    torch.testing.assert_close(result.decision_states, result.states[:, ::2])
    torch.testing.assert_close(
        result.primitive_weights.sum(dim=-1),
        torch.ones((batch_size, 4), dtype=dtype),
    )
    torch.testing.assert_close(
        rollout.dynamics.clamp_action(result.controls), result.controls
    )
    assert torch.linalg.vector_norm(result.controls, dim=-1).max() <= 1 + 1e-6
    assert torch.linalg.vector_norm(result.states[..., 2:], dim=-1).max() <= 1.5 + 1e-6
    assert all(torch.isfinite(value).all() for value in (
        result.states, result.controls, result.primitive_scores,
        result.primitive_weights, result.flat_observations,
    ))
    assert result.states.dtype == dtype
    assert torch.equal(batch.initial_states, initial_before)
    expected_times = batch.start_steps[:, None] + torch.arange(9)
    assert torch.equal(result.time_steps, expected_times)


def test_tensor_builder_matches_original_builder() -> None:
    builder = make_rollout().observation_builder
    states = [State2D(2.5, 2.5, 0.1, 0, 1)]
    goals = [State2D(8, 7, 0, 0, 9)]
    constraints = [[
        SpaceTimeConstraint(1, 5, 4, 0.4, 2, 10),
    ]]
    original = builder.build(
        states, goals, constraints, robot_radius=0.2, safety_margin=0.05
    )
    geometry = torch.tensor([[[5, 4, .4], [0, 0, 0]]])
    bounds = torch.tensor([[[2, 10], [0, 0]]])
    mask = torch.tensor([[True, False]])
    tensor = builder.build_from_tensors(
        torch.tensor([[2.5, 2.5, .1, 0]]), torch.tensor([[8., 7., 0., 0.]]),
        torch.tensor([1]), geometry, bounds, mask,
        robot_radius=.2, safety_margin=.05,
    )
    torch.testing.assert_close(original.flatten(), tensor.flatten())


def test_closed_loop_rebuilds_state_goal_sdf_and_relative_time() -> None:
    torch.manual_seed(11)
    result = make_rollout()(make_batch(1), robot_radius=0.2)
    first = result.flat_observations[:, 0]
    second = result.flat_observations[:, 1]
    torch.testing.assert_close(second[:, :4], result.decision_states[:, 1])
    assert not torch.equal(first[:, :4], second[:, :4])
    assert not torch.equal(first[:, 4:8], second[:, 4:8])
    assert not torch.equal(first[:, 8:17], second[:, 8:17])
    assert torch.equal(second[:, 20:22], first[:, 20:22] - 2)


def test_uniform_scores_make_uniform_weights_and_zero_symmetric_control() -> None:
    rollout = make_rollout(horizon=1)
    for parameter in rollout.policy.parameters():
        parameter.data.zero_()
    result = rollout(make_batch(1), robot_radius=0)
    torch.testing.assert_close(result.primitive_weights, torch.full((1, 1, 5), .2))
    torch.testing.assert_close(result.controls, torch.zeros_like(result.controls), atol=1e-7, rtol=0)


def test_finite_high_score_softly_concentrates_and_temperature_controls_focus() -> None:
    rollout = make_rollout(horizon=1, temperature=.25)
    final_layer = rollout.policy.network[-1]
    assert isinstance(final_layer, torch.nn.Linear)
    for parameter in rollout.policy.parameters():
        parameter.data.zero_()
    final_layer.bias.data[3] = 4
    result = rollout(make_batch(1), robot_radius=0)
    controls = rollout.primitive_library.to_action_tensor()
    scores = torch.tensor([[0., 0., 0., 4., 0.]])
    hot = torch.softmax(scores / 2, dim=-1)
    cold = torch.softmax(scores / .25, dim=-1)
    assert cold[0, 3] > hot[0, 3]
    mixed = torch.einsum("bn,npd->bpd", cold, controls)
    torch.testing.assert_close(mixed, controls[3:4], atol=1e-5, rtol=1e-5)
    torch.testing.assert_close(result.controls, mixed, atol=1e-5, rtol=1e-5)
    torch.testing.assert_close(result.primitive_weights[:, 0], cold)
    low = torch.tensor([[0., -30., 0., 0., 0.]])
    assert torch.softmax(low, -1).shape[-1] == len(controls)


def test_policy_initial_state_and_sdf_condition_have_finite_nonzero_gradients() -> None:
    torch.manual_seed(5)
    rollout = make_rollout(horizon=4)
    batch = make_batch(2, requires_grad=True)
    result = rollout(batch, robot_radius=0.2)
    sdf_condition_gradient = torch.autograd.grad(
        result.primitive_scores[:, 0].sum(),
        batch.initial_states,
        retain_graph=True,
    )[0]
    assert torch.isfinite(sdf_condition_gradient).all()
    assert torch.count_nonzero(sdf_condition_gradient)
    smoke_scalar = result.states[:, -1, :2].square().sum()
    smoke_scalar.backward(retain_graph=True)
    gradients = [p.grad for p in rollout.policy.parameters() if p.grad is not None]
    assert gradients and all(torch.isfinite(gradient).all() for gradient in gradients)
    assert any(torch.count_nonzero(gradient) for gradient in gradients)
    assert batch.initial_states.grad is not None
    assert batch.initial_states.grad.shape == batch.initial_states.shape
    assert torch.isfinite(batch.initial_states.grad).all()
    assert torch.count_nonzero(batch.initial_states.grad)
    sdf_only = result.flat_observations[:, :, 8:17].sum()
    gradient = torch.autograd.grad(sdf_only, batch.initial_states, retain_graph=True)[0]
    assert torch.isfinite(gradient).all() and torch.count_nonzero(gradient)


@pytest.mark.parametrize("horizon", [4, 8, 16, 32])
def test_horizon_forward_backward_smoke(horizon: int) -> None:
    torch.manual_seed(13)
    rollout = make_rollout(horizon=horizon)
    batch = make_batch(1, requires_grad=True)
    result = rollout(batch, robot_radius=.2)
    assert result.states.shape == (1, horizon * 2 + 1, 4)
    result.states[:, -1, 0].sum().backward()
    gradients = [p.grad for p in rollout.policy.parameters() if p.grad is not None]
    assert gradients and all(torch.isfinite(gradient).all() for gradient in gradients)


def test_repeated_rollout_is_deterministic() -> None:
    torch.manual_seed(17)
    rollout = make_rollout()
    batch = make_batch()
    first = rollout(batch, robot_radius=.2)
    second = rollout(batch, robot_radius=.2)
    for name in (
        "states", "controls", "primitive_scores", "primitive_weights",
        "flat_observations", "time_steps",
    ):
        torch.testing.assert_close(getattr(first, name), getattr(second, name))


@pytest.mark.parametrize("horizon", [4, 8, 16, 32])
def test_decision_horizon_override_preserves_config_and_shapes(horizon: int) -> None:
    rollout = make_rollout(horizon=3)
    result = rollout(make_batch(1), robot_radius=.2, decision_horizon=horizon)
    assert rollout.config.decision_horizon == 3
    assert result.states.shape == (1, horizon * 2 + 1, 4)
    assert result.decision_states.shape == (1, horizon + 1, 4)
    assert result.controls.shape == (1, horizon * 2, 2)
    assert result.primitive_scores.shape == (1, horizon, 5)


def test_decision_horizon_override_validation_and_default_compatibility() -> None:
    rollout = make_rollout(horizon=3)
    batch = make_batch(1)
    default = rollout(batch, robot_radius=.2)
    explicit = rollout(batch, robot_radius=.2, decision_horizon=3)
    torch.testing.assert_close(default.states, explicit.states)
    for value in (0, -1, 1.5, True):
        with pytest.raises((TypeError, ValueError)):
            rollout(batch, robot_radius=.2, decision_horizon=value)  # type: ignore[arg-type]


def test_core_training_path_contains_no_forbidden_discrete_or_detach_operations() -> None:
    root = Path(__file__).parents[1] / "src" / "diffguide_cbs"
    paths = [
        root / "apg" / "policy.py",
        root / "apg" / "rollout.py",
        root / "policy" / "observation_builder.py",
    ]
    text = "\n".join(path.read_text(encoding="utf-8") for path in paths)
    forbidden = (".detach(", "torch.no_grad(", ".numpy(", ".tolist(", ".item(",
                 "argmax(", "topk(", "multinomial(")
    assert not any(token in text for token in forbidden)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is unavailable")
def test_rollout_supports_cuda() -> None:
    rollout = make_rollout().cuda()
    rollout.observation_builder.map_sdf.cuda()
    source = make_batch()
    batch = APGRolloutBatch(
        source.initial_states.cuda(),
        source.goals.cuda(),
        source.start_steps.cuda(),
        source.constraint_geometry.cuda(),
        source.constraint_time_bounds.cuda(),
        source.constraint_mask.cuda(),
    )
    assert rollout(batch, robot_radius=.2).states.device.type == "cuda"
