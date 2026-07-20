import pytest
import torch

from diffguide_cbs.apg import APGGradientClipConfig, clip_apg_gradients


def test_global_norm_clipping_uses_one_coefficient() -> None:
    first = torch.nn.Parameter(torch.tensor([1., 2.]))
    second = torch.nn.Parameter(torch.tensor([3., 4.]))
    first.grad = torch.tensor([3., 4.])
    second.grad = torch.tensor([0., 12.])
    values_before = (first.detach().clone(), second.detach().clone())
    result = clip_apg_gradients((first, second), APGGradientClipConfig(6.5))
    assert result.norm_before == pytest.approx(13)
    assert result.norm_after == pytest.approx(6.5, rel=1e-6)
    assert result.clip_coefficient == pytest.approx(.5)
    assert result.clipped
    torch.testing.assert_close(first.grad, torch.tensor([1.5, 2.]), rtol=1e-6, atol=1e-6)
    torch.testing.assert_close(second.grad, torch.tensor([0., 6.]), rtol=1e-6, atol=1e-6)
    assert torch.equal(first, values_before[0]) and torch.equal(second, values_before[1])


def test_no_clip_none_and_all_zero_gradients() -> None:
    parameter = torch.nn.Parameter(torch.ones(2))
    assert clip_apg_gradients((parameter,), APGGradientClipConfig(1)).gradient_count == 0
    parameter.grad = torch.zeros(2)
    zero = clip_apg_gradients((parameter,), APGGradientClipConfig(1))
    assert zero.norm_before == zero.norm_after == 0
    assert zero.clip_coefficient == 1 and not zero.clipped
    parameter.grad = torch.tensor([.3, .4])
    small = clip_apg_gradients((parameter,), APGGradientClipConfig(1))
    assert small.norm_before == pytest.approx(.5)
    assert small.clip_coefficient == 1 and not small.clipped


def test_rejects_bad_config_empty_sparse_and_nonfinite_before_mutation() -> None:
    for value in (0, -1, float("inf"), float("nan"), True):
        with pytest.raises((TypeError, ValueError)):
            APGGradientClipConfig(value)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        clip_apg_gradients((), APGGradientClipConfig(1))
    parameter = torch.nn.Parameter(torch.ones(2))
    parameter.grad = torch.tensor([1., float("nan")])
    before = parameter.grad.clone()
    with pytest.raises(FloatingPointError):
        clip_apg_gradients((parameter,), APGGradientClipConfig(1))
    torch.testing.assert_close(parameter.grad, before, equal_nan=True)
    parameter.grad = torch.sparse_coo_tensor(
        torch.tensor([[0]]), torch.tensor([1.]), (2,), check_invariants=True
    )
    with pytest.raises(TypeError, match="sparse"):
        clip_apg_gradients((parameter,), APGGradientClipConfig(1))
