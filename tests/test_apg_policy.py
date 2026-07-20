import pytest
import torch
from torch import nn

from diffguide_cbs.apg import APGPolicyConfig, APGPrimitivePolicy
from diffguide_cbs.policy import PolicyObservation, PrimitiveActionSpec, PrimitiveScoreAction
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def observation(batch: int = 2, *, dtype: torch.dtype = torch.float32) -> PolicyObservation:
    return PolicyObservation(
        torch.zeros((batch, 4), dtype=dtype),
        torch.ones((batch, 4), dtype=dtype),
        torch.arange(9, dtype=dtype).expand(batch, 9),
        torch.zeros((batch, 2, 5), dtype=dtype),
        torch.zeros((batch, 2), dtype=torch.bool),
    )


def test_config_defaults_and_network_structure() -> None:
    config = APGPolicyConfig(29, 5)
    policy = APGPrimitivePolicy(config)
    assert config.hidden_sizes == (128, 128)
    assert [type(layer) for layer in policy.network] == [
        nn.Linear, nn.Tanh, nn.Linear, nn.Tanh, nn.Linear
    ]
    expected = 29 * 128 + 128 + 128 * 128 + 128 + 128 * 5 + 5
    assert policy.num_parameters == expected


@pytest.mark.parametrize("name", ["observation_dim", "num_primitives"])
@pytest.mark.parametrize("value", [0, -1, 1.5, True])
def test_config_rejects_invalid_dimensions(name: str, value: object) -> None:
    kwargs = {"observation_dim": 29, "num_primitives": 5}
    kwargs[name] = value
    with pytest.raises((TypeError, ValueError)):
        APGPolicyConfig(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize("sizes", [(), [], (0,), (-1,), (True,), (4, 1.5)])
def test_config_rejects_invalid_hidden_sizes(sizes: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        APGPolicyConfig(29, 5, sizes)  # type: ignore[arg-type]


@pytest.mark.parametrize("batch", [1, 3])
@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_forward_returns_finite_raw_scores_for_explicit_batch(
    batch: int, dtype: torch.dtype
) -> None:
    torch.manual_seed(3)
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5, (16, 8))).to(dtype=dtype)
    value = observation(batch, dtype=dtype)
    flattened_before = value.flatten().clone()
    result = policy(value)
    assert isinstance(result, PrimitiveScoreAction)
    assert result.scores.shape == (batch, 5)
    assert result.scores.dtype == dtype
    assert result.scores.device.type == "cpu"
    assert torch.isfinite(result.scores).all()
    assert torch.equal(value.flatten(), flattened_before)
    assert not torch.allclose(result.scores.sum(dim=1), torch.ones(batch, dtype=dtype))
    assert not hasattr(result, "probabilities")


def test_forward_is_deterministic_and_does_not_rank() -> None:
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5, (8,)))
    value = observation()
    first = policy(value).scores
    second = policy(value).scores
    torch.testing.assert_close(first, second)
    assert not any("rank" in name for name in policy.__class__.__dict__)


def test_forward_rejects_observation_dimension_and_dtype_mismatch() -> None:
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
    with pytest.raises(ValueError, match="dimension"):
        policy(PolicyObservation(
            torch.zeros((1, 4)), torch.zeros((1, 4)), torch.zeros((1, 8)),
            torch.zeros((1, 2, 5)), torch.zeros((1, 2), dtype=torch.bool),
        ))
    with pytest.raises(TypeError, match="dtype"):
        policy(observation(dtype=torch.float64))


def test_action_dimension_matches_real_primitive_library() -> None:
    library = FixedMotionPrimitiveLibrary(
        amax=1, acceleration_levels=1, primitive_steps=2
    )
    policy = APGPrimitivePolicy(APGPolicyConfig(29, len(library), (8,)))
    PrimitiveActionSpec.from_library(library).validate_action(policy(observation()))


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is unavailable")
def test_policy_supports_cuda() -> None:
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5)).cuda()
    assert policy(observation().to(device="cuda")).scores.device.type == "cuda"
