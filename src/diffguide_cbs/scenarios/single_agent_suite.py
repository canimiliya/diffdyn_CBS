"""Fixed single-agent scenarios for the T108 planner acceptance suite."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from numbers import Real

import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import (
    MotionPrimitiveAStar,
    MotionPrimitiveAStarConfig,
    MotionPrimitiveAStarResult,
)


DT = 0.5
VMAX = 1.5
AMAX = 1.0
ACCELERATION_LEVELS = 1
PRIMITIVE_STEPS = 2
REPETITIONS = 3
NARROW_GAP_WIDTH = 0.75
BLOCKED_GAP_WIDTH = 0.5


def _nonnegative(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a finite non-negative real number")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite non-negative real number")
    return float(value)


@dataclass(frozen=True, slots=True)
class SingleAgentScenario:
    name: str
    occupancy: torch.Tensor
    resolution: float
    origin_x: float
    origin_y: float
    start: State2D
    goal: State2D
    robot_radius: float
    safety_margin: float
    constraints: tuple[SpaceTimeConstraint, ...]
    planner_config: MotionPrimitiveAStarConfig
    expected_success: bool

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("name must be a non-empty string")
        if (
            not isinstance(self.occupancy, torch.Tensor)
            or self.occupancy.dtype != torch.bool
            or self.occupancy.ndim != 2
            or 0 in self.occupancy.shape
        ):
            raise TypeError("occupancy must be a non-empty two-dimensional bool tensor")
        object.__setattr__(self, "occupancy", self.occupancy.detach().cpu().clone())
        if isinstance(self.resolution, bool) or not isinstance(self.resolution, Real):
            raise TypeError("resolution must be a finite positive real number")
        if not math.isfinite(self.resolution) or self.resolution <= 0:
            raise ValueError("resolution must be a finite positive real number")
        for name in ("origin_x", "origin_y"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite real number")
            if not math.isfinite(value):
                raise ValueError(f"{name} must be a finite real number")
        if not isinstance(self.start, State2D):
            raise TypeError("start must be a State2D")
        if not isinstance(self.goal, State2D):
            raise TypeError("goal must be a State2D")
        object.__setattr__(self, "robot_radius", _nonnegative(self.robot_radius, "robot_radius"))
        object.__setattr__(
            self, "safety_margin", _nonnegative(self.safety_margin, "safety_margin")
        )
        if not isinstance(self.constraints, tuple) or any(
            not isinstance(item, SpaceTimeConstraint) for item in self.constraints
        ):
            raise TypeError("constraints must be a tuple of SpaceTimeConstraint values")
        if not isinstance(self.planner_config, MotionPrimitiveAStarConfig):
            raise TypeError("planner_config must be a MotionPrimitiveAStarConfig")
        if not isinstance(self.expected_success, bool):
            raise TypeError("expected_success must be a bool")


def _config(max_expansions: int) -> MotionPrimitiveAStarConfig:
    return MotionPrimitiveAStarConfig(
        position_resolution=0.125,
        velocity_resolution=0.25,
        goal_position_tolerance=0.13,
        goal_velocity_tolerance=0.13,
        max_expansions=max_expansions,
        max_time_steps=32,
        heuristic_weight=1.0,
    )


def build_t108_scenarios() -> tuple[SingleAgentScenario, ...]:
    free = torch.zeros((24, 40), dtype=torch.bool)
    obstacle = free.clone()
    obstacle[8:16, 12:16] = True
    narrow = free.clone()
    narrow[:, 11:13] = True
    narrow[11:14, 11:13] = False
    blocked = free.clone()
    blocked[:, 11:13] = True
    blocked[12:14, 11:13] = False
    common = dict(
        resolution=0.25,
        origin_x=0.0,
        origin_y=0.0,
        robot_radius=0.2,
        safety_margin=0.05,
    )
    return (
        SingleAgentScenario(
            "open_map", free.clone(), start=State2D(1, 3, 0, 0, 0),
            goal=State2D(3, 3, 0, 0, 0), constraints=(),
            planner_config=_config(5000), expected_success=True, **common,
        ),
        SingleAgentScenario(
            "single_obstacle", obstacle, start=State2D(1, 3, 0, 0, 0),
            goal=State2D(5, 3, 0, 0, 0), constraints=(),
            planner_config=_config(10000), expected_success=True, **common,
        ),
        SingleAgentScenario(
            "narrow_passage", narrow, start=State2D(1, 3.125, 0, 0, 0),
            goal=State2D(5, 3.125, 0, 0, 0), constraints=(),
            planner_config=_config(10000), expected_success=True, **common,
        ),
        SingleAgentScenario(
            "narrow_passage_blocked_control", blocked,
            start=State2D(1, 3.25, 0, 0, 0), goal=State2D(5, 3.25, 0, 0, 0),
            constraints=(), planner_config=_config(3000),
            expected_success=False, **common,
        ),
        SingleAgentScenario(
            "time_forbidden_baseline", free.clone(),
            start=State2D(1, 3, 0, 0, 0), goal=State2D(3, 3, 0, 0, 0),
            constraints=(), planner_config=_config(5000),
            expected_success=True, **common,
        ),
        SingleAgentScenario(
            "time_forbidden", free.clone(), start=State2D(1, 3, 0, 0, 0),
            goal=State2D(3, 3, 0, 0, 0),
            constraints=(SpaceTimeConstraint(0, 2, 3, 0.3, 3, 3),),
            planner_config=_config(5000), expected_success=True, **common,
        ),
    )


def make_planner(
    scenario: SingleAgentScenario,
) -> tuple[
    MotionPrimitiveAStar,
    DifferentiableDoubleIntegrator,
    FixedMotionPrimitiveLibrary,
    OccupancyGridSDF,
    StaticCollisionChecker,
    SpaceTimeCollisionChecker,
]:
    dynamics = DifferentiableDoubleIntegrator(DT, vmax=VMAX, amax=AMAX)
    library = FixedMotionPrimitiveLibrary(
        amax=AMAX,
        acceleration_levels=ACCELERATION_LEVELS,
        primitive_steps=PRIMITIVE_STEPS,
    )
    sdf = OccupancyGridSDF(
        scenario.occupancy,
        scenario.resolution,
        origin_x=scenario.origin_x,
        origin_y=scenario.origin_y,
    )
    static_checker = StaticCollisionChecker(sdf)
    space_time_checker = SpaceTimeCollisionChecker()
    planner = MotionPrimitiveAStar(
        dynamics=dynamics,
        primitive_library=library,
        static_collision_checker=static_checker,
        space_time_collision_checker=space_time_checker,
        config=scenario.planner_config,
    )
    return planner, dynamics, library, sdf, static_checker, space_time_checker


def run_scenario(
    scenario: SingleAgentScenario,
) -> tuple[
    MotionPrimitiveAStarResult,
    DifferentiableDoubleIntegrator,
    FixedMotionPrimitiveLibrary,
    OccupancyGridSDF,
    StaticCollisionChecker,
    SpaceTimeCollisionChecker,
]:
    planner, dynamics, library, sdf, static_checker, space_time_checker = make_planner(
        scenario
    )
    result = planner.plan(
        scenario.start,
        scenario.goal,
        constraints=scenario.constraints,
        radius=scenario.robot_radius,
        safety_margin=scenario.safety_margin,
    )
    return result, dynamics, library, sdf, static_checker, space_time_checker


def validate_successful_result(
    scenario: SingleAgentScenario,
    result: MotionPrimitiveAStarResult,
    *,
    dynamics: DifferentiableDoubleIntegrator,
    library: FixedMotionPrimitiveLibrary,
    sdf: OccupancyGridSDF,
    static_checker: StaticCollisionChecker,
    space_time_checker: SpaceTimeCollisionChecker,
) -> dict[str, object]:
    if not result.success or result.trajectory is None:
        raise ValueError("successful scenario validation requires a successful result")
    trajectory = result.trajectory
    states_finite = all(
        math.isfinite(value)
        for state in trajectory.states
        for value in (state.px, state.py, state.vx, state.vy)
    )
    shape_valid = len(trajectory.states) == len(trajectory.controls) + 1
    time_valid = all(
        following.t - current.t == 1
        for current, following in zip(trajectory.states, trajectory.states[1:])
    )
    position_goal_valid = math.hypot(
        trajectory.end.px - scenario.goal.px,
        trajectory.end.py - scenario.goal.py,
    ) <= scenario.planner_config.goal_position_tolerance
    velocity_goal_valid = math.hypot(
        trajectory.end.vx - scenario.goal.vx,
        trajectory.end.vy - scenario.goal.vy,
    ) <= scenario.planner_config.goal_velocity_tolerance
    cost_valid = math.isclose(
        trajectory.cost, len(trajectory.controls) * dynamics.dt,
        rel_tol=1e-12, abs_tol=1e-12,
    )
    actions_valid = all(
        math.hypot(control.ax, control.ay) <= library.amax + 1e-12
        for control in trajectory.controls
    )
    speeds_valid = all(
        dynamics.vmax is None
        or math.hypot(state.vx, state.vy) <= dynamics.vmax + 1e-12
        for state in trajectory.states[1:]
    )
    state0 = torch.tensor(
        [[trajectory.start.px, trajectory.start.py,
          trajectory.start.vx, trajectory.start.vy]],
        dtype=torch.float64,
    )
    actions = torch.tensor(
        [[control.ax, control.ay] for control in trajectory.controls],
        dtype=torch.float64,
    ).reshape(1, -1, 2)
    replay = dynamics.rollout(state0, actions)[0]
    saved = torch.tensor(
        [[state.px, state.py, state.vx, state.vy] for state in trajectory.states],
        dtype=torch.float64,
    )
    dynamics_replay_valid = bool(torch.allclose(replay, saved, rtol=1e-9, atol=1e-9))
    static_valid = static_checker.trajectory_static_valid(
        trajectory,
        radius=scenario.robot_radius,
        safety_margin=scenario.safety_margin,
    )
    space_time_valid = space_time_checker.trajectory_constraints_valid(
        trajectory, scenario.constraints
    )
    positions = torch.tensor(
        [[state.px, state.py] for state in trajectory.states], dtype=torch.float64
    )
    clearances = sdf.circle_clearance(
        positions, scenario.robot_radius + scenario.safety_margin
    )
    minimum_sampled_clearance = float(clearances.min().item())
    checks = {
        "shape_valid": shape_valid,
        "time_valid": time_valid,
        "start_valid": trajectory.start == scenario.start,
        "position_goal_valid": position_goal_valid,
        "velocity_goal_valid": velocity_goal_valid,
        "cost_valid": cost_valid,
        "actions_valid": actions_valid,
        "speeds_valid": speeds_valid,
        "dynamics_replay_valid": dynamics_replay_valid,
        "static_valid": static_valid,
        "space_time_valid": space_time_valid,
        "states_finite": states_finite,
        "minimum_sampled_clearance": minimum_sampled_clearance,
    }
    if not all(value for key, value in checks.items() if key != "minimum_sampled_clearance"):
        raise AssertionError(f"independent trajectory validation failed: {checks}")
    return checks


def deterministic_signature(result: MotionPrimitiveAStarResult) -> tuple[object, ...]:
    trajectory = result.trajectory
    return (
        result.success,
        result.termination_reason,
        tuple(trajectory.states) if trajectory else None,
        tuple(trajectory.controls) if trajectory else None,
        result.expansions,
        result.generated,
        result.accepted,
        result.reopened,
        result.closed_size,
        result.solution_cost,
        result.pruned_time,
        result.pruned_static,
        result.pruned_constraints,
        result.pruned_closed,
    )


def validate_repetitions(
    results: Sequence[MotionPrimitiveAStarResult],
) -> bool:
    if not results:
        raise ValueError("results must not be empty")
    first = deterministic_signature(results[0])
    return all(deterministic_signature(result) == first for result in results[1:])
