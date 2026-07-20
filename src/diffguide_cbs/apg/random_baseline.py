"""Uniform hard-discrete primitive baseline with local deterministic RNG."""

from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass
from statistics import mean, pstdev
from typing import Sequence

import torch

from diffguide_cbs.apg.rollout import APGRolloutResult
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets.apg_task_evaluation import (
    APGTaskEvaluationConfig,
    APGTaskEvaluator,
)
from diffguide_cbs.tasksets.apg_tasks import APGMapSpec, APGTask


@dataclass(frozen=True, slots=True)
class RandomPrimitiveBaselineConfig:
    decision_horizon: int = 32
    num_trials: int = 10
    base_seed: int = 20590

    def __post_init__(self) -> None:
        for name in ("decision_horizon", "num_trials"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be a positive integer")
            if value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if isinstance(self.base_seed, bool) or not isinstance(self.base_seed, int):
            raise TypeError("base_seed must be a non-negative integer")
        if self.base_seed < 0:
            raise ValueError("base_seed must be a non-negative integer")


def random_rollout(
    tasks: Sequence[APGTask],
    *,
    dynamics: DifferentiableDoubleIntegrator,
    primitive_library: FixedMotionPrimitiveLibrary,
    decision_horizon: int,
    seed: int,
) -> tuple[APGRolloutResult, tuple[tuple[int, ...], ...]]:
    values = tuple(tasks)
    generator = torch.Generator(device="cpu")
    generator.manual_seed(seed)
    primitive_ids = torch.randint(
        len(primitive_library), (len(values), decision_horizon),
        generator=generator)
    primitive_controls = primitive_library.to_action_tensor()
    controls = primitive_controls[primitive_ids].reshape(
        len(values), decision_horizon * primitive_library.primitive_steps, 2)
    initial = torch.tensor(
        [[task.start.px, task.start.py, task.start.vx, task.start.vy] for task in values])
    states = dynamics.rollout(initial, controls)
    weights = torch.nn.functional.one_hot(
        primitive_ids, len(primitive_library)).to(torch.float32)
    steps = controls.shape[1]
    result = APGRolloutResult(
        states, states[:, ::primitive_library.primitive_steps],
        controls, weights, weights,
        torch.zeros((len(values), decision_horizon, 1)),
        torch.tensor([task.start.t for task in values])[:, None]
        + torch.arange(steps + 1)[None])
    ids = tuple(tuple(int(value) for value in row) for row in primitive_ids.tolist())
    return result, ids


def evaluate_random_baseline(
    tasks: Sequence[APGTask],
    maps: dict[str, APGMapSpec],
    dynamics: DifferentiableDoubleIntegrator,
    primitive_library: FixedMotionPrimitiveLibrary,
    evaluation_config: APGTaskEvaluationConfig,
    config: RandomPrimitiveBaselineConfig,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    values = tuple(tasks)
    trials = []
    for trial in range(config.num_trials):
        seed = config.base_seed + trial
        rows = []
        for map_id in sorted({task.map_id for task in values}):
            group = tuple(task for task in values if task.map_id == map_id)
            rollout, _ = random_rollout(
                group, dynamics=dynamics, primitive_library=primitive_library,
                decision_horizon=config.decision_horizon,
                seed=seed + sum(ord(char) for char in map_id))
            evaluated, _ = APGTaskEvaluator(
                map_spec=maps[map_id], dynamics=dynamics,
                config=evaluation_config).evaluate(group, rollout)
            rows.extend(evaluated)
        families = sorted({task.family.value for task in values})
        by_id = {task.task_id: task.family.value for task in values}
        trial_row = {
            "trial_seed": seed,
            "overall_success_rate": mean(row.success for row in rows),
            "family_success_rates": {
                family: mean(row.success for row in rows if by_id[row.task_id] == family)
                for family in families},
            "goal_reach_rate": mean(row.goal_reached for row in rows),
            "static_violation_rate": mean(not row.static_valid for row in rows),
            "space_time_violation_rate": mean(not row.space_time_valid for row in rows),
            "dynamics_violation_rate": mean(not row.dynamics_bounds_valid for row in rows),
        }
        trials.append(trial_row)
    rates = [float(row["overall_success_rate"]) for row in trials]
    bootstrap_rng = random.Random(20599)
    bootstrap = [mean(bootstrap_rng.choices(rates, k=len(rates))) for _ in range(2000)]
    bootstrap.sort()
    summary = {
        "mean_success_rate": mean(rates), "std_success_rate": pstdev(rates),
        "minimum": min(rates), "maximum": max(rates),
        "bootstrap_95_ci": [bootstrap[49], bootstrap[1949]],
        "family_mean_success_rates": {
            family: mean(float(row["family_success_rates"][family]) for row in trials)
            for family in trials[0]["family_success_rates"]},
    }
    return trials, summary
