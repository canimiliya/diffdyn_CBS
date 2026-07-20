"""Deterministic, stateless decision-horizon curriculum."""

from __future__ import annotations

from dataclasses import dataclass


def _positive_integer(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a positive integer")
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True, slots=True)
class APGCurriculumStage:
    decision_horizon: int
    num_updates: int

    def __post_init__(self) -> None:
        _positive_integer(self.decision_horizon, "decision_horizon")
        _positive_integer(self.num_updates, "num_updates")


@dataclass(frozen=True, slots=True)
class APGCurriculumConfig:
    stages: tuple[APGCurriculumStage, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.stages, tuple):
            raise TypeError("stages must be a non-empty tuple")
        if not self.stages:
            raise ValueError("stages must be a non-empty tuple")
        if any(not isinstance(stage, APGCurriculumStage) for stage in self.stages):
            raise TypeError("stages must contain only APGCurriculumStage values")
        horizons = tuple(stage.decision_horizon for stage in self.stages)
        if any(current >= following for current, following in zip(horizons, horizons[1:])):
            raise ValueError("stage decision horizons must be strictly increasing")

    @property
    def total_scheduled_updates(self) -> int:
        return sum(stage.num_updates for stage in self.stages)

    @property
    def min_decision_horizon(self) -> int:
        return self.stages[0].decision_horizon

    @property
    def max_decision_horizon(self) -> int:
        return self.stages[-1].decision_horizon


@dataclass(frozen=True, slots=True)
class APGCurriculumProgress:
    update_index: int
    stage_index: int
    decision_horizon: int
    stage_start_update: int
    stage_end_update_exclusive: int
    stage_update_index: int
    nominal_stage_updates: int
    is_final_stage: bool
    schedule_complete: bool


class APGCurriculum:
    """Map a zero-based update index to a curriculum stage without mutable state."""

    def __init__(self, config: APGCurriculumConfig) -> None:
        if not isinstance(config, APGCurriculumConfig):
            raise TypeError("config must be an APGCurriculumConfig")
        self.config = config

    def progress(self, update_index: int) -> APGCurriculumProgress:
        if isinstance(update_index, bool) or not isinstance(update_index, int):
            raise TypeError("update_index must be a non-negative integer")
        if update_index < 0:
            raise ValueError("update_index must be a non-negative integer")

        start = 0
        final_index = len(self.config.stages) - 1
        for stage_index, stage in enumerate(self.config.stages):
            end = start + stage.num_updates
            if update_index < end or stage_index == final_index:
                return APGCurriculumProgress(
                    update_index=update_index,
                    stage_index=stage_index,
                    decision_horizon=stage.decision_horizon,
                    stage_start_update=start,
                    stage_end_update_exclusive=end,
                    stage_update_index=update_index - start,
                    nominal_stage_updates=stage.num_updates,
                    is_final_stage=stage_index == final_index,
                    schedule_complete=update_index >= self.config.total_scheduled_updates,
                )
            start = end
        raise AssertionError("non-empty curriculum must select a stage")

    def decision_horizon(self, update_index: int) -> int:
        return self.progress(update_index).decision_horizon
