import torch

from t205_helpers import tiny_system


def test_train_step_uses_adam_curriculum_clipping_and_changes_parameters() -> None:
    task_set, policy, trainer = tiny_system()
    assert isinstance(trainer.optimizer, torch.optim.Adam)
    before = tuple(parameter.detach().clone() for parameter in policy.parameters())
    metrics = trainer.train_step(tuple(task_set.train[:4]), 0)
    assert metrics.decision_horizon == 4
    assert metrics.total_loss >= 0
    assert metrics.gradient_norm_after <= 1.000001
    assert any(not torch.equal(old, parameter) for old, parameter in
               zip(before, policy.parameters()))
    assert all(torch.isfinite(parameter).all() for parameter in policy.parameters())
    assert trainer.map_cache_size >= 1


def test_validation_does_not_change_parameters_or_leave_gradients() -> None:
    _, policy, trainer = tiny_system()
    for parameter in policy.parameters():
        parameter.grad = None
    before = tuple(parameter.detach().clone() for parameter in policy.parameters())
    metrics = trainer.validate(0)
    assert metrics.total_loss >= 0
    assert all(torch.equal(old, parameter) for old, parameter in zip(before, policy.parameters()))
    assert all(parameter.grad is None for parameter in policy.parameters())


def test_short_training_is_deterministic() -> None:
    _, first_policy, first = tiny_system(seed=11, updates=2)
    _, second_policy, second = tiny_system(seed=11, updates=2)
    first_result = first.train()
    second_result = second.train()
    assert [m.total_loss for m in first_result.training_metrics] == [
        m.total_loss for m in second_result.training_metrics]
    assert [m.batch_ids for m in first_result.training_metrics] == [
        m.batch_ids for m in second_result.training_metrics]
    for left, right in zip(first_policy.parameters(), second_policy.parameters()):
        torch.testing.assert_close(left, right)
