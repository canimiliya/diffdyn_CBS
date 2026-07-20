from dataclasses import fields
from pathlib import Path

import pytest
import torch

from diffguide_cbs.apg import (
    APGLoss,
    APGLossConfig,
    APGLossResult,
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


def sdf() -> OccupancyGridSDF:
    occupancy = torch.zeros((10, 10), dtype=torch.bool)
    occupancy[4, 4] = True
    return OccupancyGridSDF(occupancy, 1.0)


def batch(
    initial: torch.Tensor,
    goals: torch.Tensor | None = None,
    *,
    geometry: torch.Tensor | None = None,
    bounds: torch.Tensor | None = None,
    mask: torch.Tensor | None = None,
) -> APGRolloutBatch:
    batch_size = initial.shape[0]
    if goals is None:
        goals = initial.clone()
    if geometry is None:
        geometry = initial.new_zeros((batch_size, 0, 3))
    constraints = geometry.shape[1]
    if bounds is None:
        bounds = torch.zeros((batch_size, constraints, 2), dtype=torch.int64)
    if mask is None:
        mask = torch.zeros((batch_size, constraints), dtype=torch.bool)
    return APGRolloutBatch(
        initial,
        goals,
        torch.zeros(batch_size, dtype=torch.int64),
        geometry,
        bounds,
        mask,
    )


def result(states: torch.Tensor, controls: torch.Tensor) -> APGRolloutResult:
    batch_size, state_count, _ = states.shape
    return APGRolloutResult(
        states=states,
        decision_states=torch.stack((states[:, 0], states[:, -1]), dim=1),
        controls=controls,
        primitive_scores=states.new_zeros((batch_size, 1, 1)),
        primitive_weights=states.new_ones((batch_size, 1, 1)),
        flat_observations=states.new_zeros((batch_size, 1, 1)),
        time_steps=torch.arange(state_count, dtype=torch.int64).expand(batch_size, -1),
    )


def loss_module(
    config: APGLossConfig | None = None,
    *,
    vmax: float | None = 1.5,
    amax: float | None = 1.0,
) -> APGLoss:
    return APGLoss(
        map_sdf=sdf(),
        dynamics=DifferentiableDoubleIntegrator(.2, vmax=vmax, amax=amax),
        config=APGLossConfig() if config is None else config,
    )


def evaluate(
    states: torch.Tensor,
    controls: torch.Tensor,
    input_batch: APGRolloutBatch | None = None,
    *,
    module: APGLoss | None = None,
    robot_radius: float = 0,
    safety_margin: float = 0,
) -> APGLossResult:
    if input_batch is None:
        input_batch = batch(states[:, 0])
    return (loss_module() if module is None else module)(
        result(states, controls),
        input_batch,
        robot_radius=robot_radius,
        safety_margin=safety_margin,
    )


def test_loss_config_defaults() -> None:
    config = APGLossConfig()
    assert config == APGLossConfig(
        1, 1, 1, .01, .01, 1, 1, .05, .05
    )


@pytest.mark.parametrize(
    "name",
    [
        "goal_weight", "obstacle_weight", "dynamic_weight", "control_weight",
        "smoothness_weight", "boundary_weight", "goal_velocity_scale",
    ],
)
@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), True])
def test_config_rejects_invalid_nonnegative_values(name: str, value: object) -> None:
    values = {field.name: field.default for field in fields(APGLossConfig)}
    values[name] = value
    with pytest.raises((TypeError, ValueError)):
        APGLossConfig(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize("name", ["obstacle_softness", "dynamic_softness"])
@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf"), True])
def test_config_rejects_invalid_softness(name: str, value: object) -> None:
    values = {field.name: field.default for field in fields(APGLossConfig)}
    values[name] = value
    with pytest.raises((TypeError, ValueError)):
        APGLossConfig(**values)  # type: ignore[arg-type]


def test_config_accepts_zero_weights_and_velocity_scale() -> None:
    assert APGLossConfig(
        goal_weight=0, obstacle_weight=0, dynamic_weight=0,
        control_weight=0, smoothness_weight=0, boundary_weight=0,
        goal_velocity_scale=0,
    ).goal_weight == 0


def test_goal_loss_exact_position_velocity_batch_mean_and_gradient() -> None:
    states = torch.tensor(
        [[[2., 2., 0., 0.], [3., 4., 1., 2.]],
         [[2., 2., 0., 0.], [4., 4., 0., 0.]]],
        requires_grad=True,
    )
    goals = torch.tensor([[3., 4., 1., 2.], [3., 4., 0., 0.]])
    value = evaluate(states, torch.zeros((2, 1, 2)), batch(states[:, 0], goals))
    torch.testing.assert_close(value.goal, torch.tensor(.5))
    value.goal.backward()
    assert states.grad is not None and torch.isfinite(states.grad).all()
    assert torch.count_nonzero(states.grad)


def test_goal_loss_is_zero_when_terminal_state_exactly_matches_goal() -> None:
    states = torch.tensor(
        [[[7., 7., 0., 0.], [8., 8., .5, -.5]]], requires_grad=True
    )
    goals = torch.tensor([[8., 8., .5, -.5]])
    value = evaluate(states, torch.zeros((1, 1, 2)), batch(states[:, 0], goals))
    assert value.goal == 0
    assert value.terminal_position_error == 0
    assert value.terminal_velocity_error == 0


def test_goal_velocity_scale_and_error_monotonicity() -> None:
    base = torch.tensor([[[2., 2., 0., 0.], [2., 2., 1., 0.]]])
    goal = torch.tensor([[2., 2., 0., 0.]])
    no_velocity = evaluate(
        base, torch.zeros((1, 1, 2)), batch(base[:, 0], goal),
        module=loss_module(APGLossConfig(goal_velocity_scale=0)),
    )
    assert no_velocity.goal == 0
    near = evaluate(base, torch.zeros((1, 1, 2)), batch(base[:, 0], goal))
    far_states = base.clone()
    far_states[:, -1, 0] = 5
    far = evaluate(far_states, torch.zeros((1, 1, 2)), batch(base[:, 0], goal))
    assert far.goal > near.goal > no_velocity.goal


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_static_obstacle_order_radius_margin_dtype_and_gradient(dtype: torch.dtype) -> None:
    points = torch.tensor(
        [[[7.5, 7.5, 0, 0], [5.0, 4.5, 0, 0], [4.5, 4.5, 0, 0]]],
        dtype=dtype, requires_grad=True,
    )
    controls = torch.zeros((1, 2, 2), dtype=dtype)
    value = evaluate(points, controls)
    assert value.obstacle.dtype == dtype
    individual = []
    for index in range(3):
        single = points[:, index:index + 1].expand(-1, 2, -1)
        individual.append(evaluate(single, controls[:, :1]).obstacle)
    assert individual[2] > individual[1] > individual[0]
    larger = evaluate(points, controls, robot_radius=.2, safety_margin=.2)
    assert larger.obstacle >= value.obstacle
    value.obstacle.backward()
    assert points.grad is not None and torch.isfinite(points.grad).all()
    assert torch.count_nonzero(points.grad)


def test_static_loss_penalizes_map_exterior_and_deeper_penetration_more() -> None:
    controls = torch.zeros((1, 1, 2))
    exterior = torch.tensor([[[-.5, 2., 0., 0.]]]).expand(-1, 2, -1)
    shallow = torch.tensor([[[4.1, 4.5, 0., 0.]]]).expand(-1, 2, -1)
    deep = torch.tensor([[[4.5, 4.5, 0., 0.]]]).expand(-1, 2, -1)
    assert evaluate(exterior, controls).obstacle > 0
    assert evaluate(deep, controls).obstacle > evaluate(shallow, controls).obstacle


def dynamic_case(
    positions: list[tuple[float, float]], times: tuple[int, int] = (0, 2),
    *, valid: bool = True,
) -> tuple[APGRolloutResult, APGRolloutBatch]:
    states = torch.tensor([[[x, y, 0., 0.] for x, y in positions]], requires_grad=True)
    controls = torch.zeros((1, len(positions) - 1, 2))
    geometry = torch.tensor([[[2., 2., 1.]]]) if valid else torch.zeros((1, 1, 3))
    bounds = torch.tensor([[list(times)]]) if valid else torch.zeros((1, 1, 2), dtype=torch.int64)
    mask = torch.tensor([[valid]])
    return result(states, controls), batch(
        states[:, 0], geometry=geometry, bounds=bounds, mask=mask
    )


def test_dynamic_m_zero_and_all_masked_are_exact_zero() -> None:
    states = torch.tensor([[[2., 2., 0., 0.], [2., 2., 0., 0.]]])
    assert evaluate(states, torch.zeros((1, 1, 2))).dynamic == 0
    rollout, input_batch = dynamic_case([(2, 2), (2, 2)], valid=False)
    value = loss_module()(rollout, input_batch, robot_radius=5)
    assert value.dynamic == 0
    assert value.minimum_dynamic_clearance == 0


def test_dynamic_closed_interval_mask_distance_and_no_robot_radius_addition() -> None:
    module = loss_module()
    outside_time, input_batch = dynamic_case([(2, 2), (2, 2)], times=(3, 4))
    outside = module(outside_time, input_batch, robot_radius=10)
    assert outside.dynamic == 0
    boundary_rollout, boundary_batch = dynamic_case([(3, 2), (3, 2)], times=(0, 1))
    boundary = module(boundary_rollout, boundary_batch, robot_radius=0)
    boundary_large_robot = module(boundary_rollout, boundary_batch, robot_radius=5)
    inside_rollout, inside_batch = dynamic_case([(2, 2), (2, 2)], times=(0, 1))
    inside = module(inside_rollout, inside_batch, robot_radius=0)
    far_rollout, far_batch = dynamic_case([(6, 2), (6, 2)], times=(0, 1))
    far = module(far_rollout, far_batch, robot_radius=0)
    assert inside.dynamic > boundary.dynamic > far.dynamic
    torch.testing.assert_close(boundary.dynamic, boundary_large_robot.dynamic)
    assert boundary.dynamic > 0


def test_dynamic_start_end_active_end_after_inactive_and_position_gradient() -> None:
    rollout, input_batch = dynamic_case([(2, 2), (2, 2), (2, 2)], times=(0, 1))
    value = loss_module()(rollout, input_batch, robot_radius=0)
    expected = APGLoss._soft_hinge(torch.tensor(1.), .05).square()
    torch.testing.assert_close(value.dynamic, expected)
    value.dynamic.backward()
    assert rollout.states.grad is not None
    assert torch.isfinite(rollout.states.grad).all()


def test_dynamic_multiple_batches_constraints_and_active_denominator() -> None:
    states = torch.tensor(
        [[[2., 2., 0., 0.], [2., 2., 0., 0.]],
         [[8., 8., 0., 0.], [8., 8., 0., 0.]]]
    )
    geometry = torch.tensor(
        [[[2., 2., 1.], [0., 0., 0.]], [[8., 8., 1.], [5., 5., 1.]]]
    )
    bounds = torch.tensor([[[0, 1], [0, 0]], [[0, 0], [4, 5]]])
    mask = torch.tensor([[True, False], [True, True]])
    value = evaluate(
        states, torch.zeros((2, 1, 2)),
        batch(states[:, 0], geometry=geometry, bounds=bounds, mask=mask),
    )
    expected = APGLoss._soft_hinge(torch.tensor(1.), .05).square()
    torch.testing.assert_close(value.dynamic, expected)


def test_control_and_smoothness_formulas_gradients_and_single_step() -> None:
    states = torch.tensor([[[7., 7., 0., 0.], [7., 7., 0., 0.], [7., 7., 0., 0.]]])
    controls = torch.tensor([[[0., 0.], [1., 0.]]], requires_grad=True)
    value = evaluate(states, controls)
    torch.testing.assert_close(value.control, torch.tensor(.5))
    torch.testing.assert_close(value.smoothness, torch.tensor(1.))
    (value.control + value.smoothness).backward()
    assert controls.grad is not None and torch.count_nonzero(controls.grad)
    constant = evaluate(states, torch.ones((1, 2, 2)))
    assert constant.smoothness == 0
    single = evaluate(states[:, :2], torch.ones((1, 1, 2), requires_grad=True))
    assert single.smoothness == 0
    single.smoothness.backward()


def test_control_and_smoothness_increase_with_magnitude() -> None:
    states = torch.tensor([[[7., 7., 0., 0.], [7., 7., 0., 0.], [7., 7., 0., 0.]]])
    small = evaluate(states, torch.tensor([[[0., 0.], [.5, 0.]]]))
    large = evaluate(states, torch.tensor([[[0., 0.], [1., 0.]]]))
    assert large.control > small.control
    assert large.smoothness > small.smoothness


@pytest.mark.parametrize(
    "vmax,amax,expected",
    [(None, None, 0), (1., None, .5), (None, 1., 1), (1., 1., 1.5)],
)
def test_boundary_loss_optional_bounds_and_exact_limits(
    vmax: float | None, amax: float | None, expected: float
) -> None:
    states = torch.tensor([[[7., 7., 0., 0.], [7., 7., 2., 0.]]])
    controls = torch.tensor([[[2., 0.]]])
    value = evaluate(states, controls, module=loss_module(vmax=vmax, amax=amax))
    torch.testing.assert_close(value.boundary, torch.tensor(float(expected)))
    exact = evaluate(
        states * torch.tensor([1, 1, .5, .5]),
        controls * .5,
        module=loss_module(vmax=1, amax=1),
    )
    assert exact.boundary == 0


def test_boundary_uses_l2_norm_and_grows_with_violation() -> None:
    states = torch.tensor([[[7., 7., 0., 0.], [7., 7., .8, .8]]])
    small = evaluate(states, torch.tensor([[[.8, .8]]]), module=loss_module(vmax=1, amax=1))
    large = evaluate(states * torch.tensor([1, 1, 2, 2]), torch.tensor([[[1.6, 1.6]]]),
                     module=loss_module(vmax=1, amax=1))
    assert small.boundary > 0
    assert large.boundary > small.boundary


def component_config(name: str) -> APGLossConfig:
    values = {
        "goal_weight": 0, "obstacle_weight": 0, "dynamic_weight": 0,
        "control_weight": 0, "smoothness_weight": 0, "boundary_weight": 0,
    }
    values[f"{name}_weight"] = 1
    return APGLossConfig(**values)


@pytest.mark.parametrize(
    "name", ["goal", "obstacle", "dynamic", "control", "smoothness", "boundary"]
)
def test_single_component_weight_makes_total_equal_component(name: str) -> None:
    rollout, input_batch = dynamic_case([(2, 2), (2.5, 2)], times=(0, 1))
    controls = torch.tensor([[[1.5, 0.]]])
    custom = APGRolloutResult(
        rollout.states, rollout.decision_states, controls,
        rollout.primitive_scores, rollout.primitive_weights,
        rollout.flat_observations, rollout.time_steps,
    )
    value = loss_module(component_config(name))(custom, input_batch, robot_radius=0)
    torch.testing.assert_close(value.total, getattr(value, name))


def test_weighted_sum_and_all_zero_differentiable_total() -> None:
    rollout, input_batch = dynamic_case([(2, 2), (2.5, 2)], times=(0, 1))
    config = APGLossConfig(2, 3, 4, 5, 6, 7)
    value = loss_module(config)(rollout, input_batch, robot_radius=0)
    expected = (
        2 * value.goal + 3 * value.obstacle + 4 * value.dynamic
        + 5 * value.control + 6 * value.smoothness + 7 * value.boundary
    )
    torch.testing.assert_close(value.total, expected)
    zero = loss_module(APGLossConfig(
        goal_weight=0, obstacle_weight=0, dynamic_weight=0,
        control_weight=0, smoothness_weight=0, boundary_weight=0,
    ))(rollout, input_batch, robot_radius=0)
    assert zero.total == 0 and zero.total.requires_grad
    zero.total.backward()


@pytest.mark.parametrize(
    "name,value",
    [
        ("robot_radius", -1),
        ("robot_radius", float("nan")),
        ("robot_radius", True),
        ("safety_margin", -1),
        ("safety_margin", float("inf")),
    ],
)
def test_loss_rejects_invalid_radius_or_margin(name: str, value: object) -> None:
    states = torch.tensor([[[7., 7., 0., 0.], [7., 7., 0., 0.]]])
    kwargs = {"robot_radius": 0., "safety_margin": 0.}
    kwargs[name] = value
    with pytest.raises((TypeError, ValueError)):
        loss_module()(result(states, torch.zeros((1, 1, 2))), batch(states[:, 0]), **kwargs)


def integrated_components() -> tuple[APGRollout, APGRolloutBatch, APGLoss]:
    map_sdf = sdf()
    builder = PolicyObservationBuilder(
        map_sdf=map_sdf, spec=PolicyObservationSpec(2, .5)
    )
    library = FixedMotionPrimitiveLibrary(
        amax=1, acceleration_levels=1, primitive_steps=2
    )
    policy = APGPrimitivePolicy(APGPolicyConfig(29, len(library), (16, 16)))
    dynamics = DifferentiableDoubleIntegrator(.2, vmax=1.5, amax=1)
    rollout = APGRollout(
        policy=policy, observation_builder=builder, dynamics=dynamics,
        primitive_library=library, config=APGRolloutConfig(4, .8),
    )
    initial = torch.tensor([[2.5, 2.5, 0., 0.], [6.5, 2.5, 0., 0.]],
                           requires_grad=True)
    geometry = torch.zeros((2, 2, 3))
    geometry[:, 0] = torch.tensor([3., 2.5, .8])
    bounds = torch.zeros((2, 2, 2), dtype=torch.int64)
    bounds[:, 0] = torch.tensor([0, 8])
    mask = torch.tensor([[True, False], [True, False]])
    input_batch = APGRolloutBatch(
        initial, torch.tensor([[8., 8., 0., 0.], [2., 8., 0., 0.]]),
        torch.zeros(2, dtype=torch.int64), geometry, bounds, mask,
    )
    return rollout, input_batch, APGLoss(
        map_sdf=map_sdf, dynamics=dynamics, config=APGLossConfig()
    )


def test_real_rollout_full_loss_backward_and_boundary_near_zero() -> None:
    torch.manual_seed(202)
    rollout_module, input_batch, losses = integrated_components()
    rollout = rollout_module(input_batch, robot_radius=.2)
    value = losses(rollout, input_batch, robot_radius=.2)
    assert all(getattr(value, field.name).ndim == 0 for field in fields(APGLossResult))
    assert all(torch.isfinite(getattr(value, field.name)) for field in fields(APGLossResult))
    torch.testing.assert_close(value.boundary, torch.zeros_like(value.boundary), atol=1e-10, rtol=0)
    value.total.backward()
    gradients = [p.grad for p in rollout_module.policy.parameters() if p.grad is not None]
    assert gradients and all(torch.isfinite(gradient).all() for gradient in gradients)
    assert any(torch.count_nonzero(gradient) for gradient in gradients)
    assert input_batch.initial_states.grad is not None
    assert torch.isfinite(input_batch.initial_states.grad).all()


def test_each_component_has_finite_policy_gradient_diagnostic() -> None:
    for component in ("goal", "obstacle", "dynamic", "control", "smoothness", "boundary"):
        torch.manual_seed(202)
        rollout_module, input_batch, losses = integrated_components()
        value = losses(
            rollout_module(input_batch, robot_radius=.2), input_batch, robot_radius=.2
        )
        getattr(value, component).backward()
        gradients = [p.grad for p in rollout_module.policy.parameters() if p.grad is not None]
        assert gradients and all(torch.isfinite(gradient).all() for gradient in gradients)


def test_core_losses_have_no_detach_backward_optimizer_or_bool_checker() -> None:
    text = (
        Path(__file__).parents[1] / "src" / "diffguide_cbs" / "apg" / "losses.py"
    ).read_text(encoding="utf-8")
    forbidden = (
        ".detach(", ".numpy(", ".tolist(", ".item(", "torch.no_grad(",
        ".backward(", "optimizer", "trajectory_static_valid",
        "trajectory_constraints_valid",
    )
    assert not any(token in text for token in forbidden)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is unavailable")
def test_loss_supports_cuda() -> None:
    rollout_module, input_batch, losses = integrated_components()
    rollout_module.cuda()
    rollout_module.observation_builder.map_sdf.cuda()
    losses.map_sdf.cuda()
    cuda_batch = APGRolloutBatch(
        input_batch.initial_states.cuda(), input_batch.goals.cuda(),
        input_batch.start_steps.cuda(), input_batch.constraint_geometry.cuda(),
        input_batch.constraint_time_bounds.cuda(), input_batch.constraint_mask.cuda(),
    )
    value = losses(rollout_module(cuda_batch, robot_radius=.2), cuda_batch, robot_radius=.2)
    assert value.total.device.type == "cuda"
