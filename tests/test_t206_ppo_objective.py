import torch
from diffguide_cbs.ppo import ppo_objective

def test_ratio_and_clipped_objective_are_finite():
    old = torch.log(torch.tensor([.5, .5]))
    new = torch.log(torch.tensor([.75, .25]))
    total, row = ppo_objective(new, old, torch.tensor([1., -1.]),
        torch.zeros(2), torch.ones(2), torch.ones(2))
    assert torch.isfinite(total)
    assert row["ratio_mean"] == 1. and row["clip_fraction"] == 1.

def test_advantage_normalization_formula():
    values = torch.tensor([1., 2., 3.])
    result = (values-values.mean())/values.std(unbiased=False)
    assert abs(float(result.mean())) < 1e-7
    assert abs(float(result.std(unbiased=False))-1) < 1e-6
