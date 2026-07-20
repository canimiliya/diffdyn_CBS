"""Task collation and deterministic map-grouped batching."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, Sequence

import torch

if TYPE_CHECKING:
    from diffguide_cbs.apg.rollout import APGRolloutBatch

from .apg_tasks import APGTask, APGTaskFamily, APGTaskSet, APGTaskSplit, _integer


@dataclass(frozen=True, slots=True)
class APGCollatedTaskBatch:
    map_id: str
    task_ids: tuple[str, ...]
    family: APGTaskFamily | None
    robot_radius: float
    safety_margin: float
    rollout_batch: "APGRolloutBatch"


def collate_apg_tasks(
    tasks: Sequence[APGTask], *, max_constraints: int,
    dtype: torch.dtype = torch.float32,
    device: torch.device | str | None = None,
) -> APGCollatedTaskBatch:
    from diffguide_cbs.apg.rollout import APGRolloutBatch

    values = tuple(tasks)
    if not values:
        raise ValueError("tasks must not be empty")
    _integer(max_constraints, "max_constraints", positive=False)
    if not isinstance(dtype, torch.dtype) or not dtype.is_floating_point:
        raise TypeError("dtype must be a floating torch dtype")
    first = values[0]
    if any(task.map_id != first.map_id for task in values):
        raise ValueError("a batch cannot mix maps")
    if any(task.robot_radius != first.robot_radius for task in values):
        raise ValueError("a batch cannot mix robot radii")
    if any(task.safety_margin != first.safety_margin for task in values):
        raise ValueError("a batch cannot mix safety margins")
    if any(len(task.constraints) > max_constraints for task in values):
        raise ValueError("task constraints exceed max_constraints")
    batch = len(values)
    initial = torch.tensor([[t.start.px, t.start.py, t.start.vx, t.start.vy]
                            for t in values], dtype=dtype, device=device)
    goals = torch.tensor([[t.goal.px, t.goal.py, t.goal.vx, t.goal.vy]
                          for t in values], dtype=dtype, device=device)
    starts = torch.tensor([t.start.t for t in values], dtype=torch.int64, device=device)
    geometry = torch.zeros((batch, max_constraints, 3), dtype=dtype, device=device)
    bounds = torch.zeros((batch, max_constraints, 2), dtype=torch.int64, device=device)
    mask = torch.zeros((batch, max_constraints), dtype=torch.bool, device=device)
    for row, task in enumerate(values):
        for column, constraint in enumerate(task.constraints):
            geometry[row, column] = torch.tensor(
                [constraint.center_x, constraint.center_y, constraint.radius],
                dtype=dtype, device=device)
            bounds[row, column] = torch.tensor(
                [constraint.start_step, constraint.end_step],
                dtype=torch.int64, device=device)
            mask[row, column] = True
    families = {task.family for task in values}
    return APGCollatedTaskBatch(
        first.map_id, tuple(task.task_id for task in values),
        next(iter(families)) if len(families) == 1 else None,
        first.robot_radius, first.safety_margin,
        APGRolloutBatch(initial, goals, starts, geometry, bounds, mask))


class APGTaskBatchSampler:
    def __init__(self, task_set: APGTaskSet, *, batch_size: int, seed: int) -> None:
        if not isinstance(task_set, APGTaskSet):
            raise TypeError("task_set must be APGTaskSet")
        self.task_set = task_set
        self.batch_size = _integer(batch_size, "batch_size")
        self.seed = _integer(seed, "seed", positive=False)

    def batches(
        self, split: APGTaskSplit, *, epoch: int, shuffle: bool
    ) -> tuple[tuple[str, ...], ...]:
        _integer(epoch, "epoch", positive=False)
        if not isinstance(shuffle, bool):
            raise TypeError("shuffle must be bool")
        grouped: dict[str, list[str]] = {}
        for task in sorted(self.task_set.tasks_for_split(split), key=lambda item: item.task_id):
            grouped.setdefault(task.map_id, []).append(task.task_id)
        result = []
        rng = random.Random(f"{self.seed}:{split.value}:{epoch}")
        map_order = sorted(grouped, key=lambda map_id: grouped[map_id][0])
        for map_id in map_order:
            values = grouped[map_id]
            if shuffle:
                rng.shuffle(values)
            result.extend(tuple(values[start:start + self.batch_size])
                          for start in range(0, len(values), self.batch_size))
        if shuffle:
            rng.shuffle(result)
        return tuple(result)
