import math

import pytest
import torch

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator


def test_bounds_can_be_enabled_independently() -> None:
    both = DifferentiableDoubleIntegrator(0.1, vmax=1.5, amax=1.0)
    neither = DifferentiableDoubleIntegrator(0.1, vmax=None, amax=None)
    velocity_only = DifferentiableDoubleIntegrator(0.1, vmax=1)

    assert (both.vmax, both.amax) == (1.5, 1.0)
    assert (neither.vmax, neither.amax) == (None, None)
    assert (velocity_only.vmax, velocity_only.amax) == (1.0, None)


@pytest.mark.parametrize("name", ["vmax", "amax"])
@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf"), float("-inf")])
def test_bounds_reject_nonpositive_or_nonfinite_values(name: str, value: float) -> None:
    with pytest.raises(ValueError, match=name):
        DifferentiableDoubleIntegrator(0.1, **{name: value})


@pytest.mark.parametrize("name", ["vmax", "amax"])
@pytest.mark.parametrize("value", [True, "1.0"])
def test_bounds_reject_invalid_types(name: str, value: object) -> None:
    with pytest.raises(TypeError, match=name):
        DifferentiableDoubleIntegrator(0.1, **{name: value})  # type: ignore[arg-type]


def test_action_projection_handles_inside_boundary_outside_and_zero() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, amax=1.0)
    actions = torch.tensor([[0.3, 0.4], [0.6, 0.8], [3.0, 4.0], [0.0, 0.0]])
    expected = torch.tensor([[0.3, 0.4], [0.6, 0.8], [0.6, 0.8], [0.0, 0.0]])

    projected = dynamics.clamp_action(actions)

    torch.testing.assert_close(projected, expected)
    assert torch.isfinite(projected).all()


def test_action_projection_is_l2_not_per_component() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, amax=1.0)

    projected = dynamics.clamp_action(torch.tensor([[1.0, 1.0]]))

    expected = torch.tensor([[1 / math.sqrt(2), 1 / math.sqrt(2)]])
    torch.testing.assert_close(projected, expected)
    assert not torch.equal(projected, torch.tensor([[1.0, 1.0]]))


def test_action_projection_supports_arbitrary_leading_dimensions() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, amax=2.0)
    actions = torch.tensor([[[3.0, 4.0], [0.0, 0.0]], [[1.0, 0.0], [0.0, -3.0]]])

    projected = dynamics.clamp_action(actions)

    assert projected.shape == actions.shape
    assert torch.all(torch.linalg.vector_norm(projected, dim=-1) <= 2.0 + 1e-6)


def test_velocity_projection_inside_and_outside() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, vmax=1.5)
    velocity = torch.tensor([[0.9, 1.2], [3.0, 4.0]])

    projected = dynamics.clamp_velocity(velocity)

    torch.testing.assert_close(projected, torch.tensor([[0.9, 1.2], [0.9, 1.2]]))


def test_step_applies_action_projection_before_analytic_dynamics() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.5, amax=2.0)
    state = torch.tensor([[1.0, 2.0, 0.5, -0.5]])
    action = torch.tensor([[3.0, 4.0]])
    applied = torch.tensor([[1.2, 1.6]])
    expected_position = state[:, :2] + state[:, 2:] * 0.5 + 0.5 * applied * 0.5**2
    expected_velocity = state[:, 2:] + applied * 0.5

    torch.testing.assert_close(
        dynamics.step(state, action), torch.cat((expected_position, expected_velocity), dim=-1)
    )


def test_step_projects_velocity_without_reintegrating_position() -> None:
    dynamics = DifferentiableDoubleIntegrator(1.0, vmax=1.0)
    state = torch.tensor([[0.0, 0.0, 0.5, 0.0]])
    action = torch.tensor([[2.0, 0.0]])

    result = dynamics.step(state, action)

    torch.testing.assert_close(result[:, :2], torch.tensor([[1.5, 0.0]]))
    torch.testing.assert_close(result[:, 2:], torch.tensor([[1.0, 0.0]]))


def test_amax_only_does_not_impose_velocity_limit() -> None:
    dynamics = DifferentiableDoubleIntegrator(1.0, amax=1.0)
    result = dynamics.step(torch.tensor([[0.0, 0.0, 10.0, 0.0]]), torch.tensor([[3.0, 4.0]]))

    assert torch.linalg.vector_norm(result[:, 2:], dim=-1).item() > 1.0


def test_vmax_only_does_not_clip_action_before_position_update() -> None:
    dynamics = DifferentiableDoubleIntegrator(1.0, vmax=1.0)
    result = dynamics.step(torch.zeros((1, 4)), torch.tensor([[4.0, 0.0]]))

    torch.testing.assert_close(result, torch.tensor([[2.0, 0.0, 1.0, 0.0]]))


def test_unbounded_mode_preserves_t101_large_action_behavior() -> None:
    result = DifferentiableDoubleIntegrator(0.5).step(
        torch.zeros((1, 4)), torch.tensor([[1000.0, -1000.0]])
    )
    torch.testing.assert_close(result, torch.tensor([[125.0, -125.0, 500.0, -500.0]]))


def test_rollout_bounds_all_successor_velocities_and_matches_step() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.2, vmax=1.0, amax=2.0)
    state0 = torch.zeros((2, 4))
    actions = torch.full((2, 6, 2), 100.0)
    expected = [state0]
    for index in range(actions.shape[1]):
        expected.append(dynamics.step(expected[-1], actions[:, index]))

    states = dynamics.rollout(state0, actions)

    assert torch.all(torch.linalg.vector_norm(states[:, 1:, 2:], dim=-1) <= 1.0 + 1e-6)
    torch.testing.assert_close(states, torch.stack(expected, dim=1))


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_bounded_operations_preserve_dtype(dtype: torch.dtype) -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, vmax=1.0, amax=1.0)
    state = torch.zeros((2, 4), dtype=dtype)
    action = torch.ones((2, 2), dtype=dtype)
    actions = action[:, None, :].expand(-1, 2, -1).clone()

    assert dynamics.clamp_action(action).dtype == dtype
    assert dynamics.clamp_velocity(action).dtype == dtype
    assert dynamics.step(state, action).dtype == dtype
    assert dynamics.rollout(state, actions).dtype == dtype


def test_bounded_operations_do_not_modify_inputs() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, vmax=1.0, amax=1.0)
    state = torch.randn(2, 4)
    action = torch.randn(2, 2)
    actions = torch.randn(2, 3, 2)
    originals = [tensor.clone() for tensor in (state, action, actions)]

    dynamics.clamp_action(action)
    dynamics.clamp_velocity(state[:, 2:])
    dynamics.step(state, action)
    dynamics.rollout(state, actions)

    for actual, expected in zip((state, action, actions), originals):
        torch.testing.assert_close(actual, expected)


def test_action_projection_preserves_gradient() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, amax=2.0)
    action = torch.tensor([[3.0, 4.0]], requires_grad=True)

    dynamics.clamp_action(action)[:, 0].sum().backward()

    assert action.grad is not None
    assert torch.isfinite(action.grad).all()
    assert torch.count_nonzero(action.grad) > 0


def test_velocity_projection_preserves_state_and_action_gradients() -> None:
    dynamics = DifferentiableDoubleIntegrator(1.0, vmax=1.0)
    state = torch.tensor([[0.0, 0.0, 0.5, 0.5]], requires_grad=True)
    action = torch.tensor([[3.0, 1.0]], requires_grad=True)

    dynamics.step(state, action)[:, 2].sum().backward()

    assert state.grad is not None and torch.isfinite(state.grad).all()
    assert action.grad is not None and torch.isfinite(action.grad).all()


def test_zero_vector_projection_has_finite_gradients() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1, vmax=1.0, amax=1.0)
    action = torch.zeros((1, 2), requires_grad=True)
    velocity = torch.zeros((1, 2), requires_grad=True)

    (dynamics.clamp_action(action).sum() + dynamics.clamp_velocity(velocity).sum()).backward()

    assert action.grad is not None and torch.isfinite(action.grad).all()
    assert velocity.grad is not None and torch.isfinite(velocity.grad).all()


@pytest.mark.parametrize("method_name", ["clamp_action", "clamp_velocity"])
def test_projection_rejects_invalid_inputs(method_name: str) -> None:
    method = getattr(DifferentiableDoubleIntegrator(0.1), method_name)
    with pytest.raises(TypeError, match="action|velocity"):
        method([1.0, 2.0])
    with pytest.raises(TypeError, match="floating point"):
        method(torch.tensor([1, 2]))
    with pytest.raises(ValueError, match="last dimension"):
        method(torch.tensor(1.0))
    with pytest.raises(ValueError, match="last dimension"):
        method(torch.zeros(2, 3))
