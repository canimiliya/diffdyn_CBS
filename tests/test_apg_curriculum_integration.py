import torch

from diffguide_cbs.apg import (
    APGCurriculum,
    APGCurriculumConfig,
    APGCurriculumStage,
    APGGradientClipConfig,
    APGLoss,
    APGLossConfig,
    clip_apg_gradients,
)
from test_apg_rollout import make_batch, make_rollout


def run_chain() -> tuple[list[tuple[int, float, float, bool]], tuple[torch.Tensor, ...]]:
    torch.manual_seed(203)
    rollout_module = make_rollout(horizon=4)
    batch = make_batch(batch=4)
    losses = APGLoss(
        map_sdf=rollout_module.observation_builder.map_sdf,
        dynamics=rollout_module.dynamics,
        config=APGLossConfig(),
    )
    curriculum = APGCurriculum(APGCurriculumConfig(tuple(
        APGCurriculumStage(horizon, 2) for horizon in (4, 8, 16, 32)
    )))
    parameters = tuple(rollout_module.policy.parameters())
    initial = tuple(parameter.detach().clone() for parameter in parameters)
    rows = []
    for update_index in range(9):
        for parameter in parameters:
            parameter.grad = None
        horizon = curriculum.decision_horizon(update_index)
        rollout = rollout_module(
            batch, robot_radius=.2, safety_margin=.05, decision_horizon=horizon
        )
        value = losses(rollout, batch, robot_radius=.2, safety_margin=.05)
        assert torch.isfinite(value.total)
        value.total.backward()
        assert all(parameter.grad is not None for parameter in parameters)
        clip = clip_apg_gradients(parameters, APGGradientClipConfig(1))
        assert clip.norm_after <= 1 + 1e-6
        rows.append((horizon, float(value.total.detach()), clip.norm_after, clip.clipped))
    assert any(row[3] for row in rows)
    for parameter, before in zip(parameters, initial):
        torch.testing.assert_close(parameter, before)
    return rows, tuple(parameter.detach().clone() for parameter in parameters)


def test_real_curriculum_rollout_loss_backward_and_clipping_is_deterministic() -> None:
    first_rows, first_parameters = run_chain()
    second_rows, second_parameters = run_chain()
    assert first_rows == second_rows
    for first, second in zip(first_parameters, second_parameters):
        torch.testing.assert_close(first, second)
    assert [row[0] for row in first_rows] == [4, 4, 8, 8, 16, 16, 32, 32, 32]
