import pytest
import torch

from diffguide_cbs.policy import (
    PolicyObservation,
    PolicyObservationSpec,
    PrimitiveActionSpec,
    PrimitiveScoreAction,
)
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def observation(*, dtype: torch.dtype = torch.float32) -> PolicyObservation:
    return PolicyObservation(
        ego_state=torch.tensor([[1, 2, 3, 4], [5, 6, 7, 8]], dtype=dtype),
        goal_delta=torch.tensor([[4, 3, 2, 1], [8, 7, 6, 5]], dtype=dtype),
        local_sdf=torch.arange(18, dtype=dtype).reshape(2, 9),
        constraint_features=torch.tensor(
            [[[1, 2, 3, 4, 5], [0, 0, 0, 0, 0]],
             [[6, 7, 8, 9, 10], [11, 12, 13, 14, 15]]],
            dtype=dtype,
        ),
        constraint_mask=torch.tensor([[True, False], [True, True]]),
    )


def test_observation_shapes_properties_and_flatten_order() -> None:
    value = observation()
    assert value.batch_size == 2
    assert value.num_sdf_samples == 9
    assert value.max_constraints == 2
    assert value.flat_feature_dim == 29
    assert value.flatten().shape == (2, 29)
    torch.testing.assert_close(value.flatten()[0, :27], torch.cat((
        value.ego_state[0], value.goal_delta[0], value.local_sdf[0],
        value.constraint_features[0].flatten(),
    )))
    torch.testing.assert_close(value.flatten()[0, -2:], torch.tensor([1.0, 0.0]))


def test_observation_dtype_conversion_preserves_boolean_mask() -> None:
    converted = observation().to(dtype=torch.float64, device="cpu")
    assert converted.ego_state.dtype == torch.float64
    assert converted.local_sdf.device.type == "cpu"
    assert converted.constraint_mask.dtype == torch.bool


def test_observation_supports_batch_one_without_implicit_squeeze() -> None:
    value = PolicyObservation(
        torch.zeros((1, 4)), torch.zeros((1, 4)), torch.zeros((1, 9)),
        torch.zeros((1, 0, 5)), torch.zeros((1, 0), dtype=torch.bool),
    )
    assert value.flatten().shape == (1, 17)


def test_observation_rejects_constraint_dimension_or_device_mismatch() -> None:
    base = observation()
    with pytest.raises(ValueError, match="constraint_mask"):
        PolicyObservation(
            base.ego_state, base.goal_delta, base.local_sdf,
            base.constraint_features, torch.ones((2, 1), dtype=torch.bool),
        )
    with pytest.raises(ValueError, match="device"):
        PolicyObservation(
            base.ego_state, base.goal_delta, base.local_sdf,
            base.constraint_features, base.constraint_mask.to("meta"),
        )


@pytest.mark.parametrize(
    "change, error",
    [
        ({"ego_state": torch.zeros(2, 3)}, ValueError),
        ({"goal_delta": torch.zeros(1, 4)}, ValueError),
        ({"local_sdf": torch.zeros(1, 9)}, ValueError),
        ({"constraint_features": torch.zeros(2, 2, 4)}, ValueError),
        ({"constraint_mask": torch.zeros(2, 2)}, TypeError),
        ({"local_sdf": torch.zeros(2, 9, dtype=torch.int64)}, TypeError),
        ({"ego_state": torch.full((2, 4), float("nan"))}, ValueError),
        ({"constraint_features": torch.ones(2, 2, 5)}, ValueError),
    ],
)
def test_observation_rejects_contract_violations(
    change: dict[str, torch.Tensor], error: type[Exception]
) -> None:
    base = observation()
    values = {
        "ego_state": base.ego_state,
        "goal_delta": base.goal_delta,
        "local_sdf": base.local_sdf,
        "constraint_features": base.constraint_features,
        "constraint_mask": base.constraint_mask,
    }
    values.update(change)
    with pytest.raises(error):
        PolicyObservation(**values)


@pytest.mark.parametrize(
    "kwargs", [{"max_constraints": -1, "sdf_sample_distance": 1.0},
               {"max_constraints": True, "sdf_sample_distance": 1.0},
               {"max_constraints": 1, "sdf_sample_distance": -1.0},
               {"max_constraints": 1, "sdf_sample_distance": float("nan")},
               {"max_constraints": 1, "sdf_sample_distance": float("inf")}]
)
def test_observation_spec_rejects_invalid_values(kwargs: dict[str, object]) -> None:
    with pytest.raises((TypeError, ValueError)):
        PolicyObservationSpec(**kwargs)  # type: ignore[arg-type]


def test_observation_spec_accepts_zero_values() -> None:
    assert PolicyObservationSpec(0, 0).max_constraints == 0


def test_action_spec_uses_true_library_size_and_validates_shape() -> None:
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=2, primitive_steps=3
    )
    spec = PrimitiveActionSpec.from_library(library)
    assert spec.num_primitives == len(library) == 13
    spec.validate_action(PrimitiveScoreAction(torch.zeros((2, 13))))
    with pytest.raises(ValueError, match="primitive"):
        spec.validate_action(PrimitiveScoreAction(torch.zeros((2, 12))))


@pytest.mark.parametrize("value", [0, -1, 1.5, True])
def test_action_spec_rejects_nonpositive_or_noninteger_size(value: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        PrimitiveActionSpec(value)  # type: ignore[arg-type]


def test_action_returns_full_stable_ranking_without_deleting_low_scores() -> None:
    action = PrimitiveScoreAction(
        torch.tensor([[2.0, -1.0e30, 2.0, 0.5], [-3.0, -2.0, -1.0, -4.0]])
    )
    ranking = action.full_ranking()
    assert ranking.tolist() == [[0, 2, 3, 1], [2, 1, 0, 3]]
    assert torch.sort(ranking, dim=1).values.tolist() == [[0, 1, 2, 3]] * 2


def test_action_supports_one_primitive_and_does_not_modify_scores() -> None:
    scores = torch.tensor([[9.0], [-3.0]])
    saved = scores.clone()
    action = PrimitiveScoreAction(scores)
    assert action.full_ranking().tolist() == [[0], [0]]
    assert action.full_ranking().dtype == torch.long
    assert torch.equal(scores, saved)


@pytest.mark.parametrize(
    "scores", [torch.zeros(3), torch.zeros((1, 0)), torch.ones((1, 2), dtype=torch.int64),
               torch.tensor([[float("inf")]])]
)
def test_action_rejects_invalid_scores(scores: torch.Tensor) -> None:
    with pytest.raises((TypeError, ValueError)):
        PrimitiveScoreAction(scores)
