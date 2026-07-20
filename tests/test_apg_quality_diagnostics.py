import torch

from diffguide_cbs.apg import component_gradient_norms, weighted_loss_values
from diffguide_cbs.apg.losses import APGLossConfig, APGLossResult


def _losses(parameter):
    values = [parameter.square(), parameter * 2, parameter * 3,
              parameter * 4, parameter * 5, parameter * 6]
    return APGLossResult(sum(values), *values, *(parameter for _ in range(6)))


def test_weighted_loss_and_component_gradients_use_real_graph():
    parameter = torch.nn.Parameter(torch.tensor(2.0))
    losses = _losses(parameter)
    config = APGLossConfig(obstacle_weight=10., dynamic_weight=5.)
    weighted = weighted_loss_values(losses, config)
    gradients = component_gradient_norms(losses, (parameter,))
    assert weighted["obstacle"] == 40.
    assert weighted["dynamic"] == 30.
    assert gradients["goal"] == 4.
    assert gradients["boundary"] == 6.
