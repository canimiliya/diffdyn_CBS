"""Independent hard-constraint evaluation of APG rollout candidates."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Sequence

import torch

if TYPE_CHECKING:
    from diffguide_cbs.apg.rollout import APGRolloutResult
from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import Control2D, State2D, Trajectory
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF

from .apg_tasks import APGMapSpec, APGTask, _real


@dataclass(frozen=True, slots=True)
class APGTaskEvaluationConfig:
    goal_position_tolerance: float = .25
    goal_velocity_tolerance: float = .25
    numerical_tolerance: float = 1e-6

    def __post_init__(self) -> None:
        for name in ("goal_position_tolerance", "goal_velocity_tolerance",
                     "numerical_tolerance"):
            _real(getattr(self, name), name)


@dataclass(frozen=True, slots=True)
class APGTaskEvaluation:
    task_id: str
    success: bool
    goal_reached: bool
    static_valid: bool
    space_time_valid: bool
    dynamics_bounds_valid: bool
    terminal_position_error: float
    terminal_velocity_error: float
    maximum_speed: float
    maximum_acceleration: float
    minimum_sampled_static_clearance: float


@dataclass(frozen=True, slots=True)
class APGEvaluationSummary:
    num_tasks: int
    num_successes: int
    success_rate: float
    goal_reach_rate: float
    static_violation_rate: float
    space_time_violation_rate: float
    dynamics_violation_rate: float
    mean_terminal_position_error: float
    mean_terminal_velocity_error: float


class APGTaskEvaluator:
    def __init__(
        self, *, map_spec: APGMapSpec,
        dynamics: DifferentiableDoubleIntegrator,
        config: APGTaskEvaluationConfig,
    ) -> None:
        if not isinstance(map_spec, APGMapSpec):
            raise TypeError("map_spec must be APGMapSpec")
        if not isinstance(dynamics, DifferentiableDoubleIntegrator):
            raise TypeError("dynamics must be DifferentiableDoubleIntegrator")
        if not isinstance(config, APGTaskEvaluationConfig):
            raise TypeError("config must be APGTaskEvaluationConfig")
        self.map_spec = map_spec
        self.dynamics = dynamics
        self.config = config
        self.sdf = OccupancyGridSDF(
            map_spec.occupancy_tensor(), map_spec.resolution,
            origin_x=map_spec.origin_x, origin_y=map_spec.origin_y)
        self.static_checker = StaticCollisionChecker(self.sdf)
        self.space_time_checker = SpaceTimeCollisionChecker()

    def evaluate(
        self, tasks: Sequence[APGTask], rollout: "APGRolloutResult"
    ) -> tuple[tuple[APGTaskEvaluation, ...], APGEvaluationSummary]:
        from diffguide_cbs.apg.rollout import APGRolloutResult

        values = tuple(tasks)
        if not values:
            raise ValueError("tasks must not be empty")
        if not isinstance(rollout, APGRolloutResult):
            raise TypeError("rollout must be APGRolloutResult")
        if len(values) != rollout.states.shape[0]:
            raise ValueError("task and rollout batch sizes differ")
        if any(task.map_id != self.map_spec.map_id for task in values):
            raise ValueError("task map does not match evaluator map")
        states_rows = rollout.states.detach().cpu().tolist()
        controls_rows = rollout.controls.detach().cpu().tolist()
        evaluations = []
        tolerance = self.config.numerical_tolerance
        for task, state_values, control_values in zip(values, states_rows, controls_rows):
            states = tuple(State2D(*state, task.start.t + index)
                           for index, state in enumerate(state_values))
            controls = tuple(Control2D(*control) for control in control_values)
            trajectory = Trajectory(states, controls, len(controls) * self.dynamics.dt)
            position_error = math.hypot(states[-1].px - task.goal.px,
                                        states[-1].py - task.goal.py)
            velocity_error = math.hypot(states[-1].vx - task.goal.vx,
                                        states[-1].vy - task.goal.vy)
            goal_reached = (
                position_error <= self.config.goal_position_tolerance + tolerance
                and velocity_error <= self.config.goal_velocity_tolerance + tolerance)
            static_valid = self.static_checker.trajectory_static_valid(
                trajectory, radius=task.robot_radius,
                safety_margin=task.safety_margin)
            space_time_valid = self.space_time_checker.trajectory_constraints_valid(
                trajectory, task.constraints)
            maximum_speed = max(math.hypot(state.vx, state.vy) for state in states)
            maximum_acceleration = max(
                (math.hypot(control.ax, control.ay) for control in controls), default=0.)
            dynamics_valid = (
                (self.dynamics.vmax is None
                 or maximum_speed <= self.dynamics.vmax + tolerance)
                and (self.dynamics.amax is None
                     or maximum_acceleration <= self.dynamics.amax + tolerance))
            positions = torch.tensor([[state.px, state.py] for state in states])
            clearance = float(self.sdf.circle_clearance(
                positions, task.robot_radius + task.safety_margin).amin())
            success = goal_reached and static_valid and space_time_valid and dynamics_valid
            evaluations.append(APGTaskEvaluation(
                task.task_id, success, goal_reached, static_valid, space_time_valid,
                dynamics_valid, position_error, velocity_error, maximum_speed,
                maximum_acceleration, clearance))
        result = tuple(evaluations)
        count = len(result)
        summary = APGEvaluationSummary(
            count, sum(item.success for item in result),
            sum(item.success for item in result) / count,
            sum(item.goal_reached for item in result) / count,
            sum(not item.static_valid for item in result) / count,
            sum(not item.space_time_valid for item in result) / count,
            sum(not item.dynamics_bounds_valid for item in result) / count,
            sum(item.terminal_position_error for item in result) / count,
            sum(item.terminal_velocity_error for item in result) / count)
        return result, summary
