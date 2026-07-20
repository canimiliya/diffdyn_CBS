"""Deterministic APG Task Set v1 data contracts and generation."""

from __future__ import annotations

import hashlib
import json
import math
import random
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from numbers import Real

import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import MotionPrimitiveAStar, MotionPrimitiveAStarConfig


class APGTaskSplit(str, Enum):
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


class APGTaskFamily(str, Enum):
    OPEN_SPACE = "open_space"
    STATIC_OBSTACLE = "static_obstacle"
    TIME_FORBIDDEN = "time_forbidden"
    MIXED_HIGH_CONFLICT = "mixed_high_conflict"


def _integer(value: int, name: str, *, positive: bool = True) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value < (1 if positive else 0):
        raise ValueError(f"{name} is outside its valid range")
    return value


def _real(value: float, name: str, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a finite real number")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"{name} is outside its valid range")
    return float(value)


@dataclass(frozen=True, slots=True)
class APGTaskSetConfig:
    train_size: int = 256
    validation_size: int = 64
    test_size: int = 128
    train_seed: int = 20401
    validation_seed: int = 20402
    test_seed: int = 20403
    max_constraints: int = 2
    robot_radius: float = .25
    safety_margin: float = 0.
    minimum_start_goal_distance: float = 2.
    maximum_generation_attempts_per_task: int = 200
    maximum_decision_horizon: int = 32
    primitive_steps: int = 2

    def __post_init__(self) -> None:
        for name in ("train_size", "validation_size", "test_size",
                     "maximum_generation_attempts_per_task",
                     "maximum_decision_horizon", "primitive_steps"):
            _integer(getattr(self, name), name)
        for name in ("train_seed", "validation_seed", "test_seed", "max_constraints"):
            _integer(getattr(self, name), name, positive=False)
        _real(self.robot_radius, "robot_radius", positive=True)
        _real(self.safety_margin, "safety_margin")
        _real(self.minimum_start_goal_distance, "minimum_start_goal_distance")
        for size in (self.train_size, self.validation_size, self.test_size):
            if size % len(APGTaskFamily):
                raise ValueError("each split size must be divisible by four families")


@dataclass(frozen=True, slots=True)
class APGMapSpec:
    map_id: str
    width: int
    height: int
    resolution: float
    origin_x: float
    origin_y: float
    occupied_cells: tuple[tuple[int, int], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.map_id, str) or not self.map_id:
            raise ValueError("map_id must be a non-empty string")
        _integer(self.width, "width")
        _integer(self.height, "height")
        _real(self.resolution, "resolution", positive=True)
        for name in ("origin_x", "origin_y"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                raise ValueError(f"{name} must be finite")
        if not isinstance(self.occupied_cells, tuple):
            raise TypeError("occupied_cells must be a tuple")
        if tuple(sorted(self.occupied_cells)) != self.occupied_cells:
            raise ValueError("occupied_cells must use stable sorted order")
        if len(set(self.occupied_cells)) != len(self.occupied_cells):
            raise ValueError("occupied_cells must not contain duplicates")
        for cell in self.occupied_cells:
            if (not isinstance(cell, tuple) or len(cell) != 2
                    or any(isinstance(v, bool) or not isinstance(v, int) for v in cell)):
                raise TypeError("occupied cells must be (row, col) integer tuples")
            if not (0 <= cell[0] < self.height and 0 <= cell[1] < self.width):
                raise ValueError("occupied cell is outside map")
        if len(self.occupied_cells) == self.width * self.height:
            raise ValueError("map must contain a free cell")

    def occupancy_tensor(self, *, device: torch.device | str | None = None) -> torch.Tensor:
        result = torch.zeros((self.height, self.width), dtype=torch.bool, device=device)
        for row, col in self.occupied_cells:
            result[row, col] = True
        return result


@dataclass(frozen=True, slots=True)
class APGTask:
    task_id: str
    split: APGTaskSplit
    family: APGTaskFamily
    map_id: str
    start: State2D
    goal: State2D
    robot_radius: float
    safety_margin: float
    constraints: tuple[SpaceTimeConstraint, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, str) or not self.task_id:
            raise ValueError("task_id must be non-empty")
        if not isinstance(self.split, APGTaskSplit) or not isinstance(self.family, APGTaskFamily):
            raise TypeError("split and family must use their enums")
        if not isinstance(self.map_id, str) or not self.map_id:
            raise ValueError("map_id must be non-empty")
        if not isinstance(self.start, State2D) or not isinstance(self.goal, State2D):
            raise TypeError("start and goal must be State2D")
        _real(self.robot_radius, "robot_radius", positive=True)
        _real(self.safety_margin, "safety_margin")
        if not isinstance(self.constraints, tuple):
            raise TypeError("constraints must be a tuple")
        if len(self.constraints) > 2:
            raise ValueError("constraints exceed APG Task Set v1 maximum")
        if any(not isinstance(item, SpaceTimeConstraint) or item.agent_id != 0
               for item in self.constraints):
            raise TypeError("constraints must target agent 0")
        keys = tuple((c.start_step, c.end_step, c.center_x, c.center_y, c.radius)
                     for c in self.constraints)
        if keys != tuple(sorted(keys)):
            raise ValueError("constraints must use stable order")


def map_content_hash(map_spec: APGMapSpec) -> str:
    return hashlib.sha256(_canonical({
        "width": map_spec.width, "height": map_spec.height,
        "resolution": map_spec.resolution, "origin_x": map_spec.origin_x,
        "origin_y": map_spec.origin_y, "occupied_cells": map_spec.occupied_cells,
    })).hexdigest()


def task_content_signature(task: APGTask, map_spec: APGMapSpec) -> str:
    return hashlib.sha256(_canonical({
        "map_sha256": map_content_hash(map_spec),
        "start": _state_data(task.start), "goal": _state_data(task.goal),
        "robot_radius": task.robot_radius, "safety_margin": task.safety_margin,
        "constraints": [_constraint_data(c) for c in task.constraints],
    })).hexdigest()


@dataclass(frozen=True, slots=True)
class APGTaskSet:
    schema_version: int
    maps: tuple[APGMapSpec, ...]
    train: tuple[APGTask, ...]
    validation: tuple[APGTask, ...]
    test: tuple[APGTask, ...]

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise ValueError("schema_version must be 1")
        if any(not isinstance(value, tuple) for value in
               (self.maps, self.train, self.validation, self.test)):
            raise TypeError("maps and task splits must be tuples")
        map_by_id = {item.map_id: item for item in self.maps}
        if len(map_by_id) != len(self.maps):
            raise ValueError("map IDs must be unique")
        tasks = self.train + self.validation + self.test
        if len({task.task_id for task in tasks}) != len(tasks):
            raise ValueError("task IDs must be globally unique")
        for split, values in ((APGTaskSplit.TRAIN, self.train),
                              (APGTaskSplit.VALIDATION, self.validation),
                              (APGTaskSplit.TEST, self.test)):
            if any(task.split is not split for task in values):
                raise ValueError("task split does not match containing tuple")
        if any(task.map_id not in map_by_id for task in tasks):
            raise ValueError("task references an unknown map")
        signatures = [task_content_signature(task, map_by_id[task.map_id]) for task in tasks]
        if len(set(signatures)) != len(signatures):
            raise ValueError("task content signatures must be globally unique")

    def tasks_for_split(self, split: APGTaskSplit) -> tuple[APGTask, ...]:
        if not isinstance(split, APGTaskSplit):
            raise TypeError("split must be APGTaskSplit")
        return getattr(self, split.value)


@dataclass(frozen=True, slots=True)
class APGOracleAudit:
    task_id: str
    family: str
    success: bool
    termination_reason: str
    expansions: int
    generated: int
    accepted: int
    solution_cost: float
    number_of_controls: int
    decision_steps_required: int
    static_valid: bool
    space_time_valid: bool
    dynamics_replay_valid: bool
    baseline_violates_constraint: bool | None
    planning_time_seconds: float


def _canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            + "\n").encode("utf-8")


def _state_data(value: State2D) -> list[float | int]:
    return [value.px, value.py, value.vx, value.vy, value.t]


def _constraint_data(value: SpaceTimeConstraint) -> list[float | int]:
    return [value.agent_id, value.center_x, value.center_y, value.radius,
            value.start_step, value.end_step]


def canonical_maps() -> tuple[APGMapSpec, ...]:
    maps = [APGMapSpec("open", 40, 24, .25, 0., 0., ())]
    for split_index, split in enumerate(APGTaskSplit):
        col0 = 12
        cells = tuple((row, col) for row in range(8, 16)
                      for col in range(col0, col0 + 4)) + ((20, 30 + split_index),)
        maps.append(APGMapSpec(f"static_{split.value}", 40, 24, .25, 0., 0., cells))
        mixed_cells = tuple((row, col) for row in range(8, 16)
                            for col in range(col0, col0 + 4)) + ((21, 30 + split_index),)
        maps.append(APGMapSpec(f"mixed_{split.value}", 40, 24, .25, 0., 0.,
                              tuple(sorted(mixed_cells))))
    return tuple(maps)


def _planner(map_spec: APGMapSpec) -> MotionPrimitiveAStar:
    sdf = OccupancyGridSDF(map_spec.occupancy_tensor(), map_spec.resolution)
    return MotionPrimitiveAStar(
        dynamics=DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.),
        primitive_library=FixedMotionPrimitiveLibrary(
            amax=1., acceleration_levels=1, primitive_steps=2),
        static_collision_checker=StaticCollisionChecker(sdf),
        space_time_collision_checker=SpaceTimeCollisionChecker(),
        config=MotionPrimitiveAStarConfig(.125, .25, .13, .13, 10000, 64, 1.),
    )


def _candidate(
    rng: random.Random, split: APGTaskSplit, family: APGTaskFamily,
    index: int, maps: dict[str, APGMapSpec], config: APGTaskSetConfig,
) -> tuple[APGTask, APGOracleAudit] | tuple[None, str]:
    obstacle = family in (APGTaskFamily.STATIC_OBSTACLE,
                          APGTaskFamily.MIXED_HIGH_CONFLICT)
    map_id = (f"{'mixed' if family is APGTaskFamily.MIXED_HIGH_CONFLICT else 'static'}_{split.value}"
              if obstacle else "open")
    map_spec = maps[map_id]
    planner = _planner(map_spec)
    seed_marker = rng.randrange(1_000_000)
    start_t = list(APGTaskSplit).index(split)
    y = 3.
    if obstacle:
        wall_x = min(col for _, col in map_spec.occupied_cells) * .25
        start_x = 1.
        goal_x = wall_x + 2.
    else:
        start_x = 1.
        goal_x = 3.
    velocity = (0., 0.)
    start = State2D(start_x, y, *velocity, start_t)
    goal = State2D(goal_x, y, 0., 0., 1_000_000 + seed_marker + index)
    if math.hypot(goal.px - start.px, goal.py - start.py) < config.minimum_start_goal_distance:
        return None, "too_close"
    baseline = planner.plan(start, goal, radius=config.robot_radius,
                            safety_margin=config.safety_margin)
    if not baseline.success or baseline.trajectory is None:
        return None, "oracle_open_failed"
    direct_valid = planner.static_collision_checker.segment_static_valid(
        start, goal, radius=config.robot_radius, safety_margin=config.safety_margin)
    if obstacle and direct_valid:
        return None, "direct_path_not_blocked"
    constraints: tuple[SpaceTimeConstraint, ...] = ()
    baseline_violation: bool | None = None
    final = baseline
    if family in (APGTaskFamily.TIME_FORBIDDEN, APGTaskFamily.MIXED_HIGH_CONFLICT):
        states = baseline.trajectory.states
        if len(states) < 5:
            return None, "constraint_invalid"
        selected = states[len(states) // 2]
        constraint = SpaceTimeConstraint(
            0, selected.px, selected.py, .3, max(0, selected.t - 1), selected.t + 1)
        constraints = (constraint,)
        baseline_violation = not planner.space_time_collision_checker.trajectory_constraints_valid(
            baseline.trajectory, constraints)
        if not baseline_violation:
            return None, "baseline_does_not_violate_constraint"
        final = planner.plan(start, goal, constraints=constraints,
                             radius=config.robot_radius, safety_margin=config.safety_margin)
        if not final.success or final.trajectory is None:
            return None, "oracle_constrained_failed"
    trajectory = final.trajectory
    assert trajectory is not None
    controls = len(trajectory.controls)
    decision_steps = math.ceil(controls / config.primitive_steps)
    if decision_steps > config.maximum_decision_horizon:
        return None, "oracle_too_long"
    task = APGTask(
        f"{split.value}-{family.value}-{index:04d}", split, family, map_id,
        start, goal, config.robot_radius, config.safety_margin, constraints)
    audit = APGOracleAudit(
        task.task_id, family.value, True, final.termination_reason,
        final.expansions, final.generated, final.accepted, float(final.solution_cost),
        controls, decision_steps,
        planner.static_collision_checker.trajectory_static_valid(
            trajectory, radius=config.robot_radius, safety_margin=config.safety_margin),
        planner.space_time_collision_checker.trajectory_constraints_valid(
            trajectory, constraints),
        True, baseline_violation, final.planning_time_seconds,
    )
    return (task, audit), ""


def generate_apg_task_set(
    config: APGTaskSetConfig = APGTaskSetConfig(),
) -> tuple[APGTaskSet, tuple[APGOracleAudit, ...], dict[str, int]]:
    maps = canonical_maps()
    map_by_id = {item.map_id: item for item in maps}
    all_tasks: dict[APGTaskSplit, list[APGTask]] = {split: [] for split in APGTaskSplit}
    audits: list[APGOracleAudit] = []
    rejections: Counter[str] = Counter()
    signatures: set[str] = set()
    sizes = {
        APGTaskSplit.TRAIN: config.train_size,
        APGTaskSplit.VALIDATION: config.validation_size,
        APGTaskSplit.TEST: config.test_size,
    }
    seeds = {
        APGTaskSplit.TRAIN: config.train_seed,
        APGTaskSplit.VALIDATION: config.validation_seed,
        APGTaskSplit.TEST: config.test_seed,
    }
    for split in APGTaskSplit:
        rng = random.Random(seeds[split])
        per_family = sizes[split] // 4
        for family in APGTaskFamily:
            for index in range(per_family):
                last_reason = ""
                for _ in range(config.maximum_generation_attempts_per_task):
                    candidate, detail = _candidate(
                        rng, split, family, index, map_by_id, config)
                    if candidate is None:
                        last_reason = detail
                        rejections[detail] += 1
                        continue
                    task, audit = candidate
                    signature = task_content_signature(task, map_by_id[task.map_id])
                    if signature in signatures:
                        last_reason = "duplicate_task"
                        rejections[last_reason] += 1
                        continue
                    signatures.add(signature)
                    all_tasks[split].append(task)
                    audits.append(audit)
                    break
                else:
                    rejections["generation_limit"] += 1
                    raise RuntimeError(
                        f"{split.value}/{family.value}/{index}: "
                        f"{config.maximum_generation_attempts_per_task} attempts; {last_reason}")
    task_set = APGTaskSet(1, maps, tuple(all_tasks[APGTaskSplit.TRAIN]),
                          tuple(all_tasks[APGTaskSplit.VALIDATION]),
                          tuple(all_tasks[APGTaskSplit.TEST]))
    return task_set, tuple(audits), dict(sorted(rejections.items()))
