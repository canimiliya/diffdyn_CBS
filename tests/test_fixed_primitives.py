from dataclasses import FrozenInstanceError

import pytest
import torch

from diffguide_cbs.core import Control2D
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary, MotionPrimitive


def library(*, levels: int = 1, steps: int = 4) -> FixedMotionPrimitiveLibrary:
    return FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=levels, primitive_steps=steps
    )


def test_motion_primitive_constructs_frozen_and_slotted() -> None:
    primitive = MotionPrimitive(3, (Control2D(1, 0), Control2D(1, 0)))
    assert primitive.horizon == 2
    assert primitive.first_control == Control2D(1, 0)
    assert not hasattr(primitive, "__dict__")
    with pytest.raises(FrozenInstanceError):
        primitive.primitive_id = 2  # type: ignore[misc]


@pytest.mark.parametrize("primitive_id", [-1, 1.5, True])
def test_motion_primitive_rejects_invalid_id(primitive_id: object) -> None:
    with pytest.raises((TypeError, ValueError), match="primitive_id"):
        MotionPrimitive(primitive_id, (Control2D(0, 0),))  # type: ignore[arg-type]


@pytest.mark.parametrize("controls", [[], (), (object(),)])
def test_motion_primitive_rejects_invalid_controls(controls: object) -> None:
    with pytest.raises((TypeError, ValueError), match="controls"):
        MotionPrimitive(0, controls)  # type: ignore[arg-type]


def test_library_properties_iteration_and_tuple_storage() -> None:
    primitives = library(levels=2, steps=3)
    assert primitives.amax == 1
    assert primitives.acceleration_levels == 2
    assert primitives.primitive_steps == 3
    assert isinstance(primitives.primitives, tuple)
    assert tuple(primitives) == primitives.primitives
    assert len(primitives) == 13


@pytest.mark.parametrize("amax", [0, -1, float("nan"), float("inf"), True, "1"])
def test_library_rejects_invalid_amax(amax: object) -> None:
    with pytest.raises((TypeError, ValueError), match="amax"):
        FixedMotionPrimitiveLibrary(amax=amax, acceleration_levels=1, primitive_steps=1)  # type: ignore[arg-type]


@pytest.mark.parametrize("name", ["acceleration_levels", "primitive_steps"])
@pytest.mark.parametrize("value", [0, -1, 1.5, True])
def test_library_rejects_invalid_integer_parameters(name: str, value: object) -> None:
    values = dict(amax=1, acceleration_levels=1, primitive_steps=1)
    values[name] = value
    with pytest.raises((TypeError, ValueError), match=name):
        FixedMotionPrimitiveLibrary(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize("tolerance", [-1, float("nan"), float("inf"), True, "0"])
def test_library_rejects_invalid_tolerance(tolerance: object) -> None:
    with pytest.raises((TypeError, ValueError), match="tolerance"):
        FixedMotionPrimitiveLibrary(
            amax=1, acceleration_levels=1, primitive_steps=1, tolerance=tolerance
        )  # type: ignore[arg-type]


def test_grid_counts_order_ids_horizons_and_constant_controls() -> None:
    level_one = library(levels=1, steps=3)
    level_two = library(levels=2, steps=2)
    assert len(level_one) == 5
    assert len(level_two) == 13
    assert level_one.primitives[0].first_control == Control2D(0, 0)
    expected = [(0.0, 0.0), (-1.0, 0.0), (0.0, -1.0), (0.0, 1.0), (1.0, 0.0)]
    assert [(p.first_control.ax, p.first_control.ay) for p in level_one] == expected
    assert [p.primitive_id for p in level_two] == list(range(13))
    assert all(p.horizon == 2 for p in level_two)
    assert all(len(set(p.controls)) == 1 for p in level_two)


def test_candidates_are_unique_l2_bounded_and_exclude_square_corners() -> None:
    primitives = library(levels=2)
    controls = [(p.first_control.ax, p.first_control.ay) for p in primitives]
    assert len(controls) == len(set(controls))
    assert all(ax * ax + ay * ay <= 1 + 1e-12 for ax, ay in controls)
    assert (1.0, 1.0) not in controls
    assert (-1.0, -1.0) not in controls


def test_repeated_construction_has_identical_order() -> None:
    assert library(levels=3).primitives == library(levels=3).primitives


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_action_tensor_shape_values_dtype_and_cpu(dtype: torch.dtype) -> None:
    primitives = library(levels=1, steps=3)
    actions = primitives.to_action_tensor(dtype=dtype, device="cpu")
    assert actions.shape == (5, 3, 2)
    assert actions.dtype == dtype
    assert actions.device.type == "cpu"
    assert torch.isfinite(actions).all()
    for index, primitive in enumerate(primitives):
        expected = torch.tensor(
            [primitive.first_control.ax, primitive.first_control.ay], dtype=dtype
        )
        torch.testing.assert_close(actions[index], expected.expand(3, 2))


@pytest.mark.parametrize("dtype", [torch.int64, torch.bool, "float32"])
def test_action_tensor_rejects_nonfloating_dtype(dtype: object) -> None:
    with pytest.raises(TypeError, match="dtype"):
        library().to_action_tensor(dtype=dtype)  # type: ignore[arg-type]


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is unavailable")
def test_action_tensor_supports_cuda() -> None:
    assert library().to_action_tensor(device="cuda").device.type == "cuda"


def test_rollout_compatibility_shape_and_no_action_clipping() -> None:
    primitives = library(levels=2, steps=4)
    actions = primitives.to_action_tensor(dtype=torch.float64)
    dynamics = DifferentiableDoubleIntegrator(dt=0.1, amax=1.0)
    initial = torch.zeros((len(primitives), 4), dtype=torch.float64)
    states = dynamics.rollout(initial, actions)
    assert states.shape == (len(primitives), 5, 4)
    torch.testing.assert_close(dynamics.clamp_action(actions), actions)


def test_zero_control_with_zero_velocity_stays_fixed() -> None:
    actions = library(steps=4).to_action_tensor(dtype=torch.float64)[0:1]
    states = DifferentiableDoubleIntegrator(dt=0.25, amax=1).rollout(
        torch.zeros((1, 4), dtype=torch.float64), actions
    )
    torch.testing.assert_close(states, torch.zeros_like(states))


def test_zero_control_with_nonzero_velocity_coasts() -> None:
    actions = library(steps=4).to_action_tensor(dtype=torch.float64)[0:1]
    initial = torch.tensor([[1.0, -2.0, 2.0, -1.0]], dtype=torch.float64)
    states = DifferentiableDoubleIntegrator(dt=0.25, amax=1).rollout(initial, actions)
    torch.testing.assert_close(states[0, :, 2:], initial[0, 2:].expand(5, 2))
    torch.testing.assert_close(states[0, -1, :2], torch.tensor([3.0, -3.0], dtype=torch.float64))


def test_library_exposes_no_search_interfaces_and_does_not_mutate_core_values() -> None:
    control = Control2D(0.25, -0.5)
    snapshot = (control.ax, control.ay)
    primitives = library()
    assert not any(hasattr(primitives, name) for name in ("successor", "search", "kino_astar"))
    assert (control.ax, control.ay) == snapshot
