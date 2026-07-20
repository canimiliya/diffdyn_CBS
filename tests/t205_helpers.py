from pathlib import Path

import torch

from diffguide_cbs.apg import (
    APGCurriculumConfig,
    APGCurriculumStage,
    APGLossConfig,
    APGPolicyConfig,
    APGPrimitivePolicy,
    APGTrainer,
    APGTrainingConfig,
)
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import (
    APGTaskEvaluationConfig,
    APGTaskSet,
    load_apg_task_set,
)


ROOT = Path(__file__).parents[1]


def tiny_system(seed: int = 7, updates: int = 4):
    source = load_apg_task_set(ROOT / "data" / "apg_tasks" / "v1")
    task_set = APGTaskSet(1, source.maps, source.train[:8], source.validation[:4], ())
    torch.manual_seed(seed)
    policy = APGPrimitivePolicy(APGPolicyConfig(29, 5))
    config = APGTrainingConfig(
        "tiny", 3e-4, 0., 4,
        APGCurriculumConfig((APGCurriculumStage(4, updates),)),
        .8, 1., max(1, updates // 2), 1, (seed,))
    trainer = APGTrainer(
        policy=policy, task_set=task_set,
        maps={item.map_id: item for item in task_set.maps},
        dynamics=DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.),
        primitive_library=FixedMotionPrimitiveLibrary(
            amax=1., acceleration_levels=1, primitive_steps=2),
        loss_config=APGLossConfig(),
        evaluation_config=APGTaskEvaluationConfig(),
        training_config=config, seed=seed)
    return task_set, policy, trainer
