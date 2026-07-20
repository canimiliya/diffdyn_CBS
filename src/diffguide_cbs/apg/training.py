"""Deterministic APG training over train tasks with validation-only selection."""

from __future__ import annotations

import math
import random
import time
from dataclasses import asdict, dataclass
from numbers import Real
from typing import Mapping

import torch

from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets.apg_task_batching import collate_apg_tasks
from diffguide_cbs.tasksets.apg_task_evaluation import (
    APGTaskEvaluationConfig,
    APGTaskEvaluator,
)
from diffguide_cbs.tasksets.apg_tasks import APGMapSpec, APGTask, APGTaskSet

from .curriculum import APGCurriculum, APGCurriculumConfig
from .gradients import APGGradientClipConfig, clip_apg_gradients
from .losses import APGLoss, APGLossConfig
from .policy import APGPrimitivePolicy
from .rollout import APGRollout, APGRolloutConfig


def _real(value: float, name: str, *, positive: bool) -> None:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a finite real number")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"{name} is outside its valid range")


def _positive_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a positive integer")
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True, slots=True)
class APGTrainingConfig:
    config_id: str
    learning_rate: float
    weight_decay: float
    batch_size: int
    curriculum: APGCurriculumConfig
    temperature: float
    max_gradient_norm: float
    validation_interval: int
    log_interval: int
    training_seeds: tuple[int, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.config_id, str) or not self.config_id:
            raise ValueError("config_id must be a non-empty string")
        _real(self.learning_rate, "learning_rate", positive=True)
        _real(self.weight_decay, "weight_decay", positive=False)
        _positive_int(self.batch_size, "batch_size")
        if not isinstance(self.curriculum, APGCurriculumConfig):
            raise TypeError("curriculum must be APGCurriculumConfig")
        _real(self.temperature, "temperature", positive=True)
        _real(self.max_gradient_norm, "max_gradient_norm", positive=True)
        _positive_int(self.validation_interval, "validation_interval")
        _positive_int(self.log_interval, "log_interval")
        if not isinstance(self.training_seeds, tuple) or not self.training_seeds:
            raise ValueError("training_seeds must be a non-empty tuple")
        if any(isinstance(seed, bool) or not isinstance(seed, int) or seed < 0
               for seed in self.training_seeds):
            raise TypeError("training seeds must be non-negative integers")
        if len(set(self.training_seeds)) != len(self.training_seeds):
            raise ValueError("training seeds must be unique")


@dataclass(frozen=True, slots=True)
class APGTrainingStepMetrics:
    config_id: str
    seed: int
    update_index: int
    stage_index: int
    decision_horizon: int
    total_loss: float
    goal_loss: float
    obstacle_loss: float
    dynamic_loss: float
    control_loss: float
    smoothness_loss: float
    boundary_loss: float
    gradient_norm_before: float
    gradient_norm_after: float
    gradient_clipped: bool
    learning_rate: float
    batch_size: int
    map_id: str
    batch_ids: tuple[str, ...]
    forward_seconds: float
    backward_seconds: float
    update_seconds: float


@dataclass(frozen=True, slots=True)
class APGValidationMetrics:
    config_id: str
    seed: int
    update_index: int
    total_loss: float
    goal_loss: float
    obstacle_loss: float
    dynamic_loss: float
    control_loss: float
    smoothness_loss: float
    boundary_loss: float
    success_rate: float
    goal_reach_rate: float
    static_violation_rate: float
    space_time_violation_rate: float
    dynamics_violation_rate: float
    mean_terminal_position_error: float
    mean_terminal_velocity_error: float


@dataclass(frozen=True, slots=True)
class APGTrainingRunResult:
    config_id: str
    seed: int
    training_metrics: tuple[APGTrainingStepMetrics, ...]
    validation_metrics: tuple[APGValidationMetrics, ...]
    initial_validation: APGValidationMetrics
    best_validation: APGValidationMetrics
    final_validation: APGValidationMetrics
    initial_state: dict[str, torch.Tensor]
    best_state: dict[str, torch.Tensor]
    final_state: dict[str, torch.Tensor]
    optimizer_state: dict[str, object]
    parameters_changed: bool
    wall_seconds: float


def validation_key(
    value: APGValidationMetrics,
) -> tuple[float, float, float, float, float, float, int]:
    return (-value.success_rate, -value.goal_reach_rate,
            value.static_violation_rate, value.space_time_violation_rate,
            value.mean_terminal_position_error, value.total_loss, value.update_index)


class APGTrainer:
    """Train on `.train` and select checkpoints only with `.validation`."""

    def __init__(
        self, *, policy: APGPrimitivePolicy, task_set: APGTaskSet,
        maps: Mapping[str, APGMapSpec],
        dynamics: DifferentiableDoubleIntegrator,
        primitive_library: FixedMotionPrimitiveLibrary,
        loss_config: APGLossConfig,
        evaluation_config: APGTaskEvaluationConfig,
        training_config: APGTrainingConfig,
        seed: int,
    ) -> None:
        self.policy = policy
        self.train_tasks = task_set.train
        self.validation_tasks = task_set.validation
        self.maps = dict(maps)
        self.dynamics = dynamics
        self.primitive_library = primitive_library
        self.loss_config = loss_config
        self.evaluation_config = evaluation_config
        self.training_config = training_config
        if seed not in training_config.training_seeds:
            raise ValueError("seed must be pre-registered in training_config")
        self.seed = seed
        self.optimizer = torch.optim.Adam(
            policy.parameters(), lr=training_config.learning_rate,
            weight_decay=training_config.weight_decay)
        self.curriculum = APGCurriculum(training_config.curriculum)
        self.gradient_config = APGGradientClipConfig(
            training_config.max_gradient_norm)
        self._cache = {
            map_id: self._components(spec) for map_id, spec in self.maps.items()
            if any(task.map_id == map_id
                   for task in self.train_tasks + self.validation_tasks)
        }

    def _components(self, spec: APGMapSpec) -> tuple[APGRollout, APGLoss, APGTaskEvaluator]:
        sdf = OccupancyGridSDF(
            spec.occupancy_tensor(), spec.resolution,
            origin_x=spec.origin_x, origin_y=spec.origin_y)
        builder = PolicyObservationBuilder(
            map_sdf=sdf, spec=PolicyObservationSpec(2, .5))
        rollout = APGRollout(
            policy=self.policy, observation_builder=builder, dynamics=self.dynamics,
            primitive_library=self.primitive_library,
            config=APGRolloutConfig(4, self.training_config.temperature))
        return (
            rollout,
            APGLoss(map_sdf=sdf, dynamics=self.dynamics, config=self.loss_config),
            APGTaskEvaluator(
                map_spec=spec, dynamics=self.dynamics, config=self.evaluation_config),
        )

    @property
    def map_cache_size(self) -> int:
        return len(self._cache)

    @staticmethod
    def _state(policy: APGPrimitivePolicy) -> dict[str, torch.Tensor]:
        return {name: value.detach().cpu().clone()
                for name, value in policy.state_dict().items()}

    def _ordered_train_batches(self, epoch: int) -> tuple[tuple[APGTask, ...], ...]:
        grouped: dict[str, list[APGTask]] = {}
        for task in self.train_tasks:
            grouped.setdefault(task.map_id, []).append(task)
        rng = random.Random(f"{self.seed}:{epoch}")
        batches = []
        for map_id in sorted(grouped):
            values = sorted(grouped[map_id], key=lambda task: task.task_id)
            rng.shuffle(values)
            batches.extend(tuple(values[start:start + self.training_config.batch_size])
                           for start in range(0, len(values),
                                              self.training_config.batch_size))
        rng.shuffle(batches)
        return tuple(batches)

    def train_step(
        self, tasks: tuple[APGTask, ...], update_index: int
    ) -> APGTrainingStepMetrics:
        started = time.perf_counter()
        batch = collate_apg_tasks(tasks, max_constraints=2)
        rollout_module, loss_module, _ = self._cache[batch.map_id]
        progress = self.curriculum.progress(update_index)
        self.optimizer.zero_grad(set_to_none=True)
        before_forward = time.perf_counter()
        rollout = rollout_module(
            batch.rollout_batch, robot_radius=batch.robot_radius,
            safety_margin=batch.safety_margin,
            decision_horizon=progress.decision_horizon)
        losses = loss_module(
            rollout, batch.rollout_batch, robot_radius=batch.robot_radius,
            safety_margin=batch.safety_margin)
        forward_seconds = time.perf_counter() - before_forward
        components = tuple(getattr(losses, name) for name in
                           ("total", "goal", "obstacle", "dynamic",
                            "control", "smoothness", "boundary"))
        if not all(bool(torch.isfinite(value)) for value in components):
            raise FloatingPointError("non-finite APG loss")
        before_backward = time.perf_counter()
        losses.total.backward()
        backward_seconds = time.perf_counter() - before_backward
        clip = clip_apg_gradients(self.policy.parameters(), self.gradient_config)
        # Float32 reduction can round a correctly clipped large gradient a few
        # ULPs above the configured norm (observed with max_norm=5.0).
        if clip.norm_after > self.training_config.max_gradient_norm * (1 + 1e-6):
            raise FloatingPointError("clipped gradient exceeds configured maximum")
        self.optimizer.step()
        if any(not torch.isfinite(parameter).all() for parameter in self.policy.parameters()):
            raise FloatingPointError("non-finite APG parameter after optimizer step")
        number = lambda value: float(value.detach().cpu())
        return APGTrainingStepMetrics(
            self.training_config.config_id, self.seed, update_index,
            progress.stage_index, progress.decision_horizon,
            *(number(value) for value in components),
            clip.norm_before, clip.norm_after, clip.clipped,
            self.training_config.learning_rate, len(tasks), batch.map_id,
            batch.task_ids, forward_seconds, backward_seconds,
            time.perf_counter() - started)

    def validate(self, update_index: int) -> APGValidationMetrics:
        totals = {name: 0. for name in
                  ("total", "goal", "obstacle", "dynamic",
                   "control", "smoothness", "boundary")}
        evaluations = []
        count = 0
        grouped: dict[str, list[APGTask]] = {}
        for task in self.validation_tasks:
            grouped.setdefault(task.map_id, []).append(task)
        with torch.no_grad():
            for map_id in sorted(grouped):
                values = sorted(grouped[map_id], key=lambda task: task.task_id)
                for start in range(0, len(values), self.training_config.batch_size):
                    tasks = tuple(values[start:start + self.training_config.batch_size])
                    batch = collate_apg_tasks(tasks, max_constraints=2)
                    rollout_module, loss_module, evaluator = self._cache[map_id]
                    rollout = rollout_module(
                        batch.rollout_batch, robot_radius=batch.robot_radius,
                        safety_margin=batch.safety_margin, decision_horizon=32)
                    losses = loss_module(
                        rollout, batch.rollout_batch, robot_radius=batch.robot_radius,
                        safety_margin=batch.safety_margin)
                    size = len(tasks)
                    for name in totals:
                        totals[name] += float(getattr(losses, name).cpu()) * size
                    rows, _ = evaluator.evaluate(tasks, rollout)
                    evaluations.extend(rows)
                    count += size
        return APGValidationMetrics(
            self.training_config.config_id, self.seed, update_index,
            *(totals[name] / count for name in totals),
            sum(row.success for row in evaluations) / count,
            sum(row.goal_reached for row in evaluations) / count,
            sum(not row.static_valid for row in evaluations) / count,
            sum(not row.space_time_valid for row in evaluations) / count,
            sum(not row.dynamics_bounds_valid for row in evaluations) / count,
            sum(row.terminal_position_error for row in evaluations) / count,
            sum(row.terminal_velocity_error for row in evaluations) / count)

    def train(self) -> APGTrainingRunResult:
        started = time.perf_counter()
        initial_state = self._state(self.policy)
        initial_validation = self.validate(0)
        validations = [initial_validation]
        best = initial_validation
        best_state = self._state(self.policy)
        training = []
        total_updates = self.training_config.curriculum.total_scheduled_updates
        epoch = batch_index = 0
        batches = self._ordered_train_batches(epoch)
        for update_index in range(total_updates):
            if batch_index == len(batches):
                epoch += 1
                batch_index = 0
                batches = self._ordered_train_batches(epoch)
            training.append(self.train_step(batches[batch_index], update_index))
            batch_index += 1
            completed = update_index + 1
            if (completed % self.training_config.validation_interval == 0
                    or completed == total_updates):
                current = self.validate(completed)
                validations.append(current)
                if validation_key(current) < validation_key(best):
                    best = current
                    best_state = self._state(self.policy)
        final_state = self._state(self.policy)
        changed = any(not torch.equal(initial_state[name], final_state[name])
                      for name in initial_state)
        return APGTrainingRunResult(
            self.training_config.config_id, self.seed, tuple(training),
            tuple(validations), initial_validation, best, validations[-1],
            initial_state, best_state, final_state, self.optimizer.state_dict(),
            changed, time.perf_counter() - started)


def metrics_dict(value: object) -> dict[str, object]:
    return asdict(value)
