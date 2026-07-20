import pytest
import torch

from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec


def builder(*, max_constraints: int = 2) -> PolicyObservationBuilder:
    occupancy = torch.zeros((10, 10), dtype=torch.bool)
    occupancy[4, 6] = True
    return PolicyObservationBuilder(
        map_sdf=OccupancyGridSDF(occupancy, 1.0),
        spec=PolicyObservationSpec(
            max_constraints=max_constraints, sdf_sample_distance=0.5
        ),
    )


def state(px: float = 4.5, py: float = 4.5, *, t: int = 2) -> State2D:
    return State2D(px, py, 0.25, -0.5, t)


def constraint(
    agent: int, x: float, y: float, start: int, end: int, radius: float = 0.4
) -> SpaceTimeConstraint:
    return SpaceTimeConstraint(agent, x, y, radius, start, end)


def test_builds_batched_ego_goal_sdf_and_padding_with_fixed_shapes() -> None:
    states = [state(), state(2.5, 3.5, t=1)]
    goals = [State2D(8.5, 7.5, 0, 0, 10), State2D(1.5, 5.5, 1, 0, 10)]
    value = builder(max_constraints=3).build(
        states, goals, [[], [constraint(1, 3.5, 3.5, 1, 4)]],
        robot_radius=0.2, safety_margin=0.1, dtype=torch.float64,
    )
    assert value.ego_state.shape == (2, 4)
    assert value.goal_delta.shape == (2, 4)
    assert value.local_sdf.shape == (2, 9)
    assert value.constraint_features.shape == (2, 3, 5)
    assert value.constraint_mask.tolist() == [[False] * 3, [True, False, False]]
    torch.testing.assert_close(
        value.goal_delta,
        torch.tensor([[4, 3, -.25, .5], [-1, 2, .75, .5]], dtype=torch.float64),
    )
    assert value.ego_state.dtype == torch.float64


def test_sdf_layout_and_radius_margin_are_exact() -> None:
    build = builder(max_constraints=0)
    current = state()
    value = build.build(
        [current], [current], [[]], robot_radius=0.2, safety_margin=0.3
    )
    offsets = torch.tensor(build.OFFSETS, dtype=torch.float32) * 0.5
    expected = build.map_sdf.point_sdf(
        torch.tensor([current.px, current.py]) + offsets
    ) - 0.5
    torch.testing.assert_close(value.local_sdf[0], expected)


def test_constraints_are_relative_masked_and_deterministically_truncated() -> None:
    current = state(t=5)
    ended = constraint(9, 4.5, 4.5, 1, 4)
    far = constraint(3, 9.5, 4.5, 6, 9)
    later = constraint(2, 4.5, 4.5, 7, 8)
    near = constraint(1, 5.5, 4.5, 6, 10)
    original = [far, ended, later, near]
    snapshot = tuple(original)
    value = builder(max_constraints=2).build(
        [current], [current], [original], robot_radius=0.2
    )
    assert tuple(original) == snapshot
    assert value.constraint_mask.tolist() == [[True, True]]
    torch.testing.assert_close(
        value.constraint_features[0],
        torch.tensor([[1.0, 0.0, 0.4, 1.0, 5.0],
                      [5.0, 0.0, 0.4, 1.0, 4.0]]),
    )


def test_equal_constraint_keys_preserve_input_order() -> None:
    first = constraint(1, 5.5, 4.5, 6, 8, 0.2)
    second = constraint(1, 3.5, 4.5, 6, 8, 0.8)
    value = builder(max_constraints=2).build(
        [state(t=5)], [state(t=5)], [[first, second]], robot_radius=0
    )
    assert value.constraint_features[0, :, 0].tolist() == [1.0, -1.0]
    assert value.constraint_features[0, :, 2].tolist() == pytest.approx([0.2, 0.8])


def test_repeated_build_is_deterministic_and_preserves_inputs() -> None:
    states = [state()]
    goals = [State2D(8.5, 8.5, 0, 0, 9)]
    constraints = [[constraint(1, 5.5, 4.5, 3, 8)]]
    before = (tuple(states), tuple(goals), tuple(constraints[0]))
    first = builder().build(states, goals, constraints, robot_radius=0.2)
    second = builder().build(states, goals, constraints, robot_radius=0.2)
    torch.testing.assert_close(first.flatten(), second.flatten())
    assert (tuple(states), tuple(goals), tuple(constraints[0])) == before


@pytest.mark.parametrize(
    "states, goals, constraints",
    [([], [], []), ([state()], [], [[]]), ([state()], [state()], [])],
)
def test_builder_rejects_empty_or_mismatched_batches(
    states: list[State2D], goals: list[State2D],
    constraints: list[list[SpaceTimeConstraint]],
) -> None:
    with pytest.raises(ValueError):
        builder().build(states, goals, constraints, robot_radius=0.1)


def test_builder_rejects_device_mismatch_when_cuda_is_available() -> None:
    if not torch.cuda.is_available():
        pytest.skip("CUDA is unavailable")
    with pytest.raises(ValueError, match="device mismatch"):
        builder().build([state()], [state()], [[]], robot_radius=0, device="cuda")


@pytest.mark.parametrize(
    "field, value",
    [
        ("states", [object()]),
        ("goals", [object()]),
        ("constraints", [[object()]]),
        ("states", "state"),
        ("constraints", ["constraint"]),
    ],
)
def test_builder_rejects_invalid_input_types(field: str, value: object) -> None:
    inputs: dict[str, object] = {
        "states": [state()], "goals": [state()], "constraints": [[]]
    }
    inputs[field] = value
    with pytest.raises(TypeError):
        builder().build(**inputs, robot_radius=0.1)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "name, value",
    [
        ("robot_radius", -1),
        ("robot_radius", float("nan")),
        ("robot_radius", True),
        ("safety_margin", -1),
        ("safety_margin", float("inf")),
    ],
)
def test_builder_rejects_invalid_radius_or_margin(name: str, value: object) -> None:
    kwargs = {"robot_radius": 0.1, "safety_margin": 0.0}
    kwargs[name] = value
    with pytest.raises((TypeError, ValueError)):
        builder().build([state()], [state()], [[]], **kwargs)  # type: ignore[arg-type]


def test_builder_rejects_nonfloating_dtype() -> None:
    with pytest.raises(TypeError, match="dtype"):
        builder().build(
            [state()], [state()], [[]], robot_radius=0.1, dtype=torch.int64
        )
