import torch
from diffguide_cbs.apg import APGPolicyConfig, APGPrimitivePolicy
from diffguide_cbs.ppo import PPOActor, PPOCritic

def test_models_and_fair_parameter_counts():
    actor, critic = PPOActor(), PPOCritic()
    x = torch.zeros(3, 29)
    assert actor(x).shape == (3, 5) and critic(x).shape == (3,)
    assert actor.num_parameters == APGPrimitivePolicy(
        APGPolicyConfig(29, 5)).num_parameters == 20997
    assert critic.num_parameters == 20481
    assert not ({id(p) for p in actor.parameters()} & {id(p) for p in critic.parameters()})

def test_all_actions_positive_and_argmax_tie_is_lowest():
    actor = PPOActor()
    for parameter in actor.parameters(): parameter.data.zero_()
    logits = actor(torch.zeros(2, 29))
    assert torch.all(torch.softmax(logits, -1) > 0)
    assert actor.deterministic_action(torch.zeros(2, 29)).tolist() == [0, 0]
