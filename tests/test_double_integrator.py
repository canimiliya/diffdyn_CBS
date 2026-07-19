import pytest
import torch

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator


@pytest.mark.parametrize("dt", [0.1, 1])
def test_constructor_accepts_positive_finite_dt(dt: float) -> None:
    assert DifferentiableDoubleIntegrator(dt).dt == float(dt)


@pytest.mark.parametrize("dt", [0, -0.1, float("nan"), float("inf"), float("-inf")])
def test_constructor_rejects_nonpositive_or_nonfinite_dt(dt: float) -> None:
    with pytest.raises(ValueError, match="dt.*finite.*positive"):
        DifferentiableDoubleIntegrator(dt)


@pytest.mark.parametrize("dt", [True, "0.1"])
def test_constructor_rejects_nonreal_dt(dt: object) -> None:
    with pytest.raises(TypeError, match="dt"):
        DifferentiableDoubleIntegrator(dt)  # type: ignore[arg-type]


def test_step_preserves_constant_velocity_without_control() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.5)
    state = torch.tensor([[1.0, 2.0, 3.0, -4.0]])
    action = torch.zeros((1, 2))

    actual = dynamics.step(state, action)

    torch.testing.assert_close(actual, torch.tensor([[2.5, 0.0, 3.0, -4.0]]))


def test_step_matches_constant_acceleration_solution() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.5)
    state = torch.tensor([[0.0, 0.0, 1.0, -2.0]])
    action = torch.tensor([[2.0, 4.0]])

    actual = dynamics.step(state, action)

    torch.testing.assert_close(actual, torch.tensor([[0.75, -0.5, 2.0, 0.0]]))


def test_step_vectorizes_across_batch() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.25)
    state = torch.tensor([
        [0.0, 0.0, 0.0, 0.0],
        [1.0, 2.0, 3.0, 4.0],
        [-1.0, 1.0, -2.0, 2.0],
    ])
    action = torch.tensor([[1.0, -1.0], [0.0, 2.0], [-4.0, 0.0]])
    expected_position = state[:, :2] + state[:, 2:] * 0.25 + 0.5 * action * 0.25**2
    expected_velocity = state[:, 2:] + action * 0.25

    torch.testing.assert_close(dynamics.step(state, action), torch.cat((expected_position, expected_velocity), dim=-1))


def test_step_does_not_modify_inputs() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1)
    state = torch.randn(3, 4)
    action = torch.randn(3, 2)
    state_before = state.clone()
    action_before = action.clone()

    dynamics.step(state, action)

    torch.testing.assert_close(state, state_before)
    torch.testing.assert_close(action, action_before)


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_step_preserves_dtype_and_device(dtype: torch.dtype) -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1)
    state = torch.zeros((2, 4), dtype=dtype)
    action = torch.zeros((2, 2), dtype=dtype)

    result = dynamics.step(state, action)

    assert result.dtype == dtype
    assert result.device == state.device


def test_rollout_shape_and_initial_state() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1)
    state0 = torch.randn(3, 4)
    actions = torch.randn(3, 5, 2)

    states = dynamics.rollout(state0, actions)

    assert states.shape == (3, 6, 4)
    torch.testing.assert_close(states[:, 0], state0)


def test_rollout_matches_repeated_step() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.2)
    state0 = torch.randn(2, 4)
    actions = torch.randn(2, 4, 2)
    expected = [state0]
    for index in range(actions.shape[1]):
        expected.append(dynamics.step(expected[-1], actions[:, index]))

    torch.testing.assert_close(dynamics.rollout(state0, actions), torch.stack(expected, dim=1))


def test_rollout_supports_zero_horizon() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1)
    state0 = torch.randn(2, 4)
    actions = torch.empty((2, 0, 2))

    states = dynamics.rollout(state0, actions)

    assert states.shape == (2, 1, 4)
    torch.testing.assert_close(states[:, 0], state0)


def test_step_preserves_gradients() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1)
    state = torch.zeros((2, 4), requires_grad=True)
    action = torch.ones((2, 2), requires_grad=True)

    dynamics.step(state, action).square().sum().backward()

    assert state.grad is not None and torch.isfinite(state.grad).all()
    assert action.grad is not None and torch.isfinite(action.grad).all()
    assert torch.count_nonzero(action.grad) > 0


def test_rollout_gradient_reaches_every_action_step() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1)
    state0 = torch.ones((2, 4), requires_grad=True)
    actions = torch.randn((2, 5, 2), requires_grad=True)

    dynamics.rollout(state0, actions)[:, -1, :2].square().sum().backward()

    assert actions.grad is not None
    assert actions.grad.shape == actions.shape
    assert torch.isfinite(actions.grad).all()
    assert torch.all(torch.count_nonzero(actions.grad, dim=(0, 2)) > 0)


def test_step_does_not_clip_large_actions() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.5)
    state = torch.zeros((1, 4))
    action = torch.tensor([[1000.0, -1000.0]])

    torch.testing.assert_close(
        dynamics.step(state, action),
        torch.tensor([[125.0, -125.0, 500.0, -500.0]]),
    )


@pytest.mark.parametrize(
    ("state", "action"),
    [
        (torch.zeros(4), torch.zeros(1, 2)),
        (torch.zeros(2, 3), torch.zeros(2, 2)),
        (torch.zeros(2, 1, 4), torch.zeros(2, 2)),
        (torch.zeros(2, 4), torch.zeros(2)),
        (torch.zeros(2, 4), torch.zeros(2, 3)),
        (torch.zeros(2, 4), torch.zeros(3, 2)),
    ],
)
def test_step_rejects_invalid_shapes(state: torch.Tensor, action: torch.Tensor) -> None:
    with pytest.raises(ValueError, match="shape|batch"):
        DifferentiableDoubleIntegrator(0.1).step(state, action)


@pytest.mark.parametrize(
    "actions",
    [torch.zeros(2, 2), torch.zeros(2, 3, 3), torch.zeros(3, 2, 2)],
)
def test_rollout_rejects_invalid_action_shapes(actions: torch.Tensor) -> None:
    with pytest.raises(ValueError, match="shape|batch"):
        DifferentiableDoubleIntegrator(0.1).rollout(torch.zeros(2, 4), actions)


@pytest.mark.parametrize("dtype", [torch.int32, torch.int64, torch.bool])
def test_step_rejects_nonfloating_tensors(dtype: torch.dtype) -> None:
    with pytest.raises(TypeError, match="floating"):
        DifferentiableDoubleIntegrator(0.1).step(
            torch.zeros((2, 4), dtype=dtype), torch.zeros((2, 2), dtype=dtype)
        )


def test_step_rejects_dtype_mismatch() -> None:
    with pytest.raises(TypeError, match="dtype"):
        DifferentiableDoubleIntegrator(0.1).step(
            torch.zeros((2, 4), dtype=torch.float32),
            torch.zeros((2, 2), dtype=torch.float64),
        )


def test_rollout_rejects_nonfloating_actions() -> None:
    with pytest.raises(TypeError, match="floating"):
        DifferentiableDoubleIntegrator(0.1).rollout(
            torch.zeros((2, 4)), torch.zeros((2, 3, 2), dtype=torch.int64)
        )


def test_rollout_rejects_dtype_mismatch() -> None:
    with pytest.raises(TypeError, match="dtype"):
        DifferentiableDoubleIntegrator(0.1).rollout(
            torch.zeros((2, 4), dtype=torch.float32),
            torch.zeros((2, 3, 2), dtype=torch.float64),
        )


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is not available")
def test_step_rejects_device_mismatch() -> None:
    with pytest.raises(ValueError, match="device"):
        DifferentiableDoubleIntegrator(0.1).step(
            torch.zeros((2, 4), device="cpu"), torch.zeros((2, 2), device="cuda")
        )


def test_step_rejects_non_tensor_inputs() -> None:
    dynamics = DifferentiableDoubleIntegrator(0.1)
    with pytest.raises(TypeError, match="state"):
        dynamics.step([[0.0, 0.0, 0.0, 0.0]], torch.zeros(1, 2))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="action"):
        dynamics.step(torch.zeros(1, 4), [[0.0, 0.0]])  # type: ignore[arg-type]
