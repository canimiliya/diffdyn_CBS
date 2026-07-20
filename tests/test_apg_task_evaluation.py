import torch

from diffguide_cbs.apg import APGRolloutResult
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.tasksets import (
    APGTaskEvaluationConfig, APGTaskEvaluator, APGTaskSetConfig,
    generate_apg_task_set,
)


def rollout(states: torch.Tensor, controls: torch.Tensor) -> APGRolloutResult:
    batch, state_count, _ = states.shape
    horizon = state_count - 1
    return APGRolloutResult(
        states, states, controls,
        torch.zeros((batch, horizon, 1)),
        torch.ones((batch, horizon, 1)),
        torch.zeros((batch, horizon, 1)),
        torch.arange(state_count).repeat(batch, 1))


def test_evaluator_joint_success_and_failure_summary() -> None:
    task_set, _, _ = generate_apg_task_set(
        APGTaskSetConfig(train_size=4, validation_size=4, test_size=4))
    task = task_set.train[0]
    map_spec = next(item for item in task_set.maps if item.map_id == task.map_id)
    evaluator = APGTaskEvaluator(
        map_spec=map_spec,
        dynamics=DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1),
        config=APGTaskEvaluationConfig())
    states = torch.tensor([[
        [task.start.px, task.start.py, 0., 0.],
        [task.goal.px, task.goal.py, 0., 0.],
    ]])
    good, summary = evaluator.evaluate((task,), rollout(states, torch.zeros((1, 1, 2))))
    assert good[0].success and summary.success_rate == 1
    bad_states = states.clone()
    bad_states[0, -1, 0] -= 1
    bad, summary = evaluator.evaluate((task,), rollout(bad_states, torch.zeros((1, 1, 2))))
    assert not bad[0].goal_reached and not bad[0].success
    assert summary.goal_reach_rate == 0
    fast = states.clone()
    fast[0, -1, 2] = 2
    bad, summary = evaluator.evaluate((task,), rollout(fast, torch.full((1, 1, 2), 2.)))
    assert not bad[0].dynamics_bounds_valid and summary.dynamics_violation_rate == 1
