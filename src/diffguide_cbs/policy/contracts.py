"""Fixed batched tensor contracts shared by future policy implementations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

import torch

from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


@dataclass(frozen=True, slots=True)
class PolicyObservationSpec:
    max_constraints: int
    sdf_sample_distance: float

    def __post_init__(self) -> None:
        if isinstance(self.max_constraints, bool) or not isinstance(self.max_constraints, int):
            raise TypeError("max_constraints must be a non-negative integer")
        if self.max_constraints < 0:
            raise ValueError("max_constraints must be a non-negative integer")
        value = self.sdf_sample_distance
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError("sdf_sample_distance must be finite and non-negative")
        if not math.isfinite(value) or value < 0:
            raise ValueError("sdf_sample_distance must be finite and non-negative")


@dataclass(frozen=True, slots=True)
class PolicyObservation:
    ego_state: torch.Tensor
    goal_delta: torch.Tensor
    local_sdf: torch.Tensor
    constraint_features: torch.Tensor
    constraint_mask: torch.Tensor

    def __post_init__(self) -> None:
        floats = (self.ego_state, self.goal_delta, self.local_sdf, self.constraint_features)
        if any(not isinstance(value, torch.Tensor) for value in (*floats, self.constraint_mask)):
            raise TypeError("all observation fields must be torch.Tensor values")
        if any(not torch.is_floating_point(value) for value in floats):
            raise TypeError("observation feature fields must use floating dtypes")
        if self.ego_state.ndim != 2 or self.ego_state.shape[1] != 4 or self.ego_state.shape[0] < 1:
            raise ValueError("ego_state shape must be [batch, 4] with batch > 0")
        if self.goal_delta.shape != self.ego_state.shape:
            raise ValueError("goal_delta shape must match ego_state")
        if self.local_sdf.ndim != 2:
            raise ValueError("local_sdf shape must be [batch, num_sdf_samples]")
        if self.constraint_features.ndim != 3 or self.constraint_features.shape[2] != 5:
            raise ValueError("constraint_features shape must be [batch, max_constraints, 5]")
        if self.constraint_mask.dtype != torch.bool or self.constraint_mask.ndim != 2:
            raise TypeError("constraint_mask must be a two-dimensional bool tensor")
        batch = self.ego_state.shape[0]
        if self.local_sdf.shape[0] != batch or self.constraint_features.shape[0] != batch:
            raise ValueError("all observation fields must have the same batch size")
        if self.constraint_mask.shape != self.constraint_features.shape[:2]:
            raise ValueError("constraint_mask shape must match constraint dimensions")
        if len({value.dtype for value in floats}) != 1:
            raise TypeError("all floating observation fields must have the same dtype")
        if len({value.device for value in (*floats, self.constraint_mask)}) != 1:
            raise ValueError("all observation fields must use the same device")
        if any(not torch.isfinite(value).all() for value in floats):
            raise ValueError("all observation feature values must be finite")
        if torch.count_nonzero(self.constraint_features[~self.constraint_mask]):
            raise ValueError("padding constraint features must be zero")

    @property
    def batch_size(self) -> int:
        return self.ego_state.shape[0]

    @property
    def num_sdf_samples(self) -> int:
        return self.local_sdf.shape[1]

    @property
    def max_constraints(self) -> int:
        return self.constraint_features.shape[1]

    @property
    def flat_feature_dim(self) -> int:
        return 8 + self.num_sdf_samples + 6 * self.max_constraints

    def flatten(self) -> torch.Tensor:
        return torch.cat(
            (
                self.ego_state,
                self.goal_delta,
                self.local_sdf,
                self.constraint_features.flatten(start_dim=1),
                self.constraint_mask.to(self.ego_state.dtype),
            ),
            dim=1,
        )

    def to(
        self,
        *,
        device: torch.device | str | None = None,
        dtype: torch.dtype | None = None,
    ) -> "PolicyObservation":
        target_dtype = self.ego_state.dtype if dtype is None else dtype
        if not isinstance(target_dtype, torch.dtype) or not target_dtype.is_floating_point:
            raise TypeError("dtype must be a floating torch.dtype")
        return PolicyObservation(
            self.ego_state.to(device=device, dtype=target_dtype),
            self.goal_delta.to(device=device, dtype=target_dtype),
            self.local_sdf.to(device=device, dtype=target_dtype),
            self.constraint_features.to(device=device, dtype=target_dtype),
            self.constraint_mask.to(device=device),
        )


@dataclass(frozen=True, slots=True)
class PrimitiveScoreAction:
    """Scores for every fixed primitive; larger means earlier inspection."""

    scores: torch.Tensor

    def __post_init__(self) -> None:
        if not isinstance(self.scores, torch.Tensor):
            raise TypeError("scores must be a torch.Tensor")
        if not torch.is_floating_point(self.scores):
            raise TypeError("scores must use a floating dtype")
        if self.scores.ndim != 2 or min(self.scores.shape) < 1:
            raise ValueError("scores shape must be [batch, num_primitives] with positive dimensions")
        if not torch.isfinite(self.scores).all():
            raise ValueError("scores must be finite")

    def full_ranking(self) -> torch.Tensor:
        return torch.argsort(self.scores, dim=1, descending=True, stable=True)


@dataclass(frozen=True, slots=True)
class PrimitiveActionSpec:
    num_primitives: int

    def __post_init__(self) -> None:
        if isinstance(self.num_primitives, bool) or not isinstance(self.num_primitives, int):
            raise TypeError("num_primitives must be a positive integer")
        if self.num_primitives < 1:
            raise ValueError("num_primitives must be a positive integer")

    @classmethod
    def from_library(cls, library: FixedMotionPrimitiveLibrary) -> "PrimitiveActionSpec":
        if not isinstance(library, FixedMotionPrimitiveLibrary):
            raise TypeError("library must be a FixedMotionPrimitiveLibrary")
        return cls(len(library))

    def validate_action(self, action: PrimitiveScoreAction) -> None:
        if not isinstance(action, PrimitiveScoreAction):
            raise TypeError("action must be a PrimitiveScoreAction")
        if action.scores.shape[1] != self.num_primitives:
            raise ValueError("action primitive dimension must match num_primitives")
