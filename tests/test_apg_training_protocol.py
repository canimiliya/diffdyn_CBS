import inspect

import torch

from diffguide_cbs.apg import APGTrainer
from t205_helpers import tiny_system


def test_trainer_source_never_accesses_test_split() -> None:
    source = inspect.getsource(APGTrainer)
    assert "task_set.test" not in source
    assert "test_tasks" not in source


def test_validation_is_parameter_immutable() -> None:
    _, policy, trainer = tiny_system()
    before = tuple(parameter.detach().clone() for parameter in policy.parameters())
    trainer.validate(0)
    assert all(torch.equal(left, right) for left, right in zip(before, policy.parameters()))
