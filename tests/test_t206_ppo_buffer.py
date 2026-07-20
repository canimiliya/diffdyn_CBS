import torch
from diffguide_cbs.ppo import PPORolloutBuffer, compute_gae

def test_gae_termination_and_truncation_semantics():
    r = torch.tensor([1., 1.]); v = torch.tensor([.5, .5]); nv = torch.tensor([2., 2.])
    adv, ret = compute_gae(r, v, nv, torch.tensor([True, False]),
                           torch.tensor([False, True]), 1., 1.)
    assert torch.allclose(adv, torch.tensor([.5, 2.5]))
    assert torch.allclose(ret, adv + v)

def test_buffer_detaches_and_clears():
    b = PPORolloutBuffer()
    b.add(torch.zeros(29, requires_grad=True), 0, 0., 1., 0., 0.,
          True, False, "x", "open", 0)
    data = b.tensors()
    assert not data["old_log_probs"].requires_grad and not data["old_values"].requires_grad
    b.clear(); assert not b.observations
