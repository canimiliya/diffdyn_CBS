"""Differentiable APG policy and closed-loop rollout interfaces."""

from .losses import APGLoss, APGLossConfig, APGLossResult
from .policy import APGPolicyConfig, APGPrimitivePolicy
from .rollout import APGRollout, APGRolloutBatch, APGRolloutConfig, APGRolloutResult
from .training import (
    APGTrainer,
    APGTrainingConfig,
    APGTrainingRunResult,
    APGTrainingStepMetrics,
    APGValidationMetrics,
    validation_key,
)
from .checkpoints import (
    choose_best_validation,
    load_checkpoint,
    save_checkpoint,
    selection_sha256,
    write_frozen_selection,
)
from .random_baseline import (
    RandomPrimitiveBaselineConfig,
    evaluate_random_baseline,
    random_rollout,
)
from .diagnostics import (
    APGTrajectoryDiagnostic,
    component_gradient_norms,
    trajectory_diagnostics,
    weighted_loss_values,
)
from .repair_protocol import (
    canonical_sha256,
    freeze_preregistration,
    repair_validation_key,
)

__all__ = [
    "APGCurriculum",
    "APGCurriculumConfig",
    "APGCurriculumProgress",
    "APGCurriculumStage",
    "APGGradientClipConfig",
    "APGGradientClipResult",
    "clip_apg_gradients",
    "APGPolicyConfig",
    "APGPrimitivePolicy",
    "APGLoss",
    "APGLossConfig",
    "APGLossResult",
    "APGRollout",
    "APGRolloutBatch",
    "APGRolloutConfig",
    "APGRolloutResult",
    "APGTrainer",
    "APGTrainingConfig",
    "APGTrainingRunResult",
    "APGTrainingStepMetrics",
    "APGValidationMetrics",
    "validation_key",
    "choose_best_validation",
    "load_checkpoint",
    "save_checkpoint",
    "selection_sha256",
    "write_frozen_selection",
    "RandomPrimitiveBaselineConfig",
    "evaluate_random_baseline",
    "random_rollout",
    "APGTrajectoryDiagnostic",
    "component_gradient_norms",
    "trajectory_diagnostics",
    "weighted_loss_values",
    "canonical_sha256",
    "freeze_preregistration",
    "repair_validation_key",
]
from .curriculum import (
    APGCurriculum,
    APGCurriculumConfig,
    APGCurriculumProgress,
    APGCurriculumStage,
)
from .gradients import (
    APGGradientClipConfig,
    APGGradientClipResult,
    clip_apg_gradients,
)
