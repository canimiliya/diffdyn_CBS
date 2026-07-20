import random

import pytest
import torch

from diffguide_cbs.apg import RandomPrimitiveBaselineConfig, random_rollout
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import load_apg_task_set
from t205_helpers import ROOT


def test_random_config_validation() -> None:
    assert RandomPrimitiveBaselineConfig().num_trials == 10
    for kwargs in ({"decision_horizon": 0}, {"num_trials": True}, {"base_seed": -1}):
        with pytest.raises((TypeError, ValueError)):
            RandomPrimitiveBaselineConfig(**kwargs)


def test_random_rollout_is_local_deterministic_and_uses_valid_primitives() -> None:
    tasks = load_apg_task_set(ROOT / "data/apg_tasks/v1").test[:8]
    dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
    library = FixedMotionPrimitiveLibrary(amax=1., acceleration_levels=1, primitive_steps=2)
    random.seed(3)
    torch.manual_seed(3)
    py_state, torch_state = random.getstate(), torch.random.get_rng_state()
    first, ids = random_rollout(
        tasks, dynamics=dynamics, primitive_library=library,
        decision_horizon=32, seed=9)
    second, second_ids = random_rollout(
        tasks, dynamics=dynamics, primitive_library=library,
        decision_horizon=32, seed=9)
    assert ids == second_ids
    torch.testing.assert_close(first.states, second.states)
    assert random.getstate() == py_state
    assert torch.equal(torch.random.get_rng_state(), torch_state)
    assert first.states.shape == (8, 65, 4)
    assert {value for row in ids for value in row} == set(range(5))
    assert torch.linalg.vector_norm(first.controls, dim=-1).max() <= 1
