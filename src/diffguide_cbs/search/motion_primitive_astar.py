"""Deterministic, non-learning motion-primitive A* for a planar double integrator."""

from __future__ import annotations

import heapq
import math
import random
import time
from collections.abc import Sequence
from dataclasses import dataclass
from numbers import Real

import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.search.contracts import (
    BestLabel,
    BestLabelStore,
    QuantizationConfig,
    compute_task_definition_hash,
    derive_epsilon_g,
    horizon_to_time_index,
    make_state_key,
)
from diffguide_cbs.search.contracts import SearchContractError
from diffguide_cbs.search.focal import FocalCandidate, build_focal, candidate_record
from diffguide_cbs.search.focal_strategies import (
    FocalStrategy,
    SearchMode,
    constraint_risk_score,
    select_focal_candidate,
)
from diffguide_cbs.core import Control2D, SpaceTimeConstraint, State2D, Trajectory
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def _positive_real(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a finite positive real number")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive real number")
    return float(value)


def _nonnegative_real(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a finite non-negative real number")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite non-negative real number")
    return float(value)


def _positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a positive integer")
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


@dataclass(frozen=True, slots=True)
class MotionPrimitiveAStarConfig:
    position_resolution: float
    velocity_resolution: float
    goal_position_tolerance: float
    goal_velocity_tolerance: float
    max_expansions: int
    max_time_steps: int
    heuristic_weight: float = 1.0
    h_plan: float | None = None
    wall_clock_timeout: float | None = None
    search_mode: SearchMode | str = SearchMode.ANCHOR
    focal_weight: float = 1.0
    focal_strategy: FocalStrategy | str = FocalStrategy.FIFO
    focal_random_seed: int | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "position_resolution",
            _positive_real(self.position_resolution, "position_resolution"),
        )
        object.__setattr__(
            self, "velocity_resolution",
            _positive_real(self.velocity_resolution, "velocity_resolution"),
        )
        object.__setattr__(
            self, "goal_position_tolerance",
            _nonnegative_real(self.goal_position_tolerance, "goal_position_tolerance"),
        )
        object.__setattr__(
            self, "goal_velocity_tolerance",
            _nonnegative_real(self.goal_velocity_tolerance, "goal_velocity_tolerance"),
        )
        object.__setattr__(
            self, "max_expansions", _positive_int(self.max_expansions, "max_expansions")
        )
        object.__setattr__(
            self, "max_time_steps", _positive_int(self.max_time_steps, "max_time_steps")
        )
        object.__setattr__(
            self, "heuristic_weight",
            _nonnegative_real(self.heuristic_weight, "heuristic_weight"),
        )
        if self.h_plan is not None:
            object.__setattr__(self, "h_plan", _positive_real(self.h_plan, "h_plan"))
        if self.wall_clock_timeout is not None:
            object.__setattr__(
                self,
                "wall_clock_timeout",
                _nonnegative_real(self.wall_clock_timeout, "wall_clock_timeout"),
            )
        try:
            search_mode = SearchMode(self.search_mode)
        except (TypeError, ValueError) as error:
            raise ValueError(f"unsupported search_mode: {self.search_mode!r}") from error
        try:
            focal_strategy = FocalStrategy(self.focal_strategy)
        except (TypeError, ValueError) as error:
            raise ValueError(f"unsupported focal_strategy: {self.focal_strategy!r}") from error
        object.__setattr__(self, "search_mode", search_mode)
        object.__setattr__(self, "focal_strategy", focal_strategy)
        focal_weight = _positive_real(self.focal_weight, "focal_weight")
        if focal_weight < 1.0:
            raise ValueError("focal_weight must be at least 1")
        object.__setattr__(self, "focal_weight", focal_weight)
        if self.focal_random_seed is not None:
            if isinstance(self.focal_random_seed, bool) or not isinstance(self.focal_random_seed, int):
                raise TypeError("focal_random_seed must be an integer or None")
        if search_mode is SearchMode.ANCHOR:
            if focal_weight != 1.0 or focal_strategy is not FocalStrategy.FIFO or self.focal_random_seed is not None:
                raise ValueError("Anchor mode cannot carry non-default FOCAL configuration")
        else:
            if self.heuristic_weight != 1.0:
                raise ValueError("FOCAL mode requires heuristic_weight == 1.0")
            if focal_strategy is FocalStrategy.RANDOM and self.focal_random_seed is None:
                raise ValueError("Random FOCAL strategy requires focal_random_seed")
            if focal_strategy is not FocalStrategy.RANDOM and self.focal_random_seed is not None:
                raise ValueError("focal_random_seed is only valid for Random FOCAL")

    @property
    def wall_clock_timeout_seconds(self) -> float | None:
        return self.wall_clock_timeout


@dataclass(frozen=True, slots=True)
class MotionPrimitiveAStarResult:
    success: bool
    trajectory: Trajectory | None
    expansions: int
    generated: int
    accepted: int
    reopened: int
    closed_size: int
    planning_time_seconds: float
    solution_cost: float | None
    termination_reason: str
    pruned_time: int = 0
    pruned_static: int = 0
    pruned_constraints: int = 0
    pruned_closed: int = 0
    stale_nodes_detected: int = 0
    stale_nodes_expanded: int = 0
    search_mode: str = SearchMode.ANCHOR.value
    focal_weight: float | None = None
    focal_strategy: str | None = None
    focal_random_seed: int | None = None
    task_definition_hash: str = ""
    run_configuration_hash: str = ""
    collision_checks: int = 0
    hard_constraint_checks: int = 0
    focal_rebuilds: int = 0
    focal_membership_violations: int = 0
    network_calls: int = 0
    focal_open_sizes: tuple[int, ...] = ()
    focal_sizes: tuple[int, ...] = ()
    focal_min_values: tuple[float, ...] = ()
    focal_thresholds: tuple[float, ...] = ()
    focal_selected_scores: tuple[float, ...] = ()
    pop_sequence: tuple[int, ...] = ()
    focal_trace: tuple[dict[str, object], ...] = ()
    expanded_nodes: tuple[dict[str, object], ...] = ()
    incumbent_trajectory: Trajectory | None = None
    open_lower_bound: float | None = None
    proof_open_lower_bound: float | None = None
    goal_popped: bool = False
    optimality_proven: bool = False
    open_exhausted: bool = False
    infeasibility_proven: bool = False
    expansion_budget_censored: bool = False
    wall_clock_censored: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.success, bool):
            raise TypeError("success must be a bool")
        for name in (
            "expansions", "generated", "accepted", "reopened", "closed_size",
            "pruned_time", "pruned_static", "pruned_constraints", "pruned_closed",
            "stale_nodes_detected", "stale_nodes_expanded",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be a non-negative integer")
            if value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        _nonnegative_real(self.planning_time_seconds, "planning_time_seconds")
        if not isinstance(self.termination_reason, str) or not self.termination_reason:
            raise ValueError("termination_reason must be a non-empty string")
        if self.success:
            if not isinstance(self.trajectory, Trajectory):
                raise ValueError("successful result requires a trajectory")
            if self.solution_cost is None:
                raise ValueError("successful result requires solution_cost")
            _nonnegative_real(self.solution_cost, "solution_cost")
        elif self.trajectory is not None or self.solution_cost is not None:
            raise ValueError("failed result must not contain trajectory or solution_cost")


@dataclass(slots=True)
class _SearchNode:
    node_id: int
    state: State2D
    g: float
    h: float
    parent_id: int | None
    primitive_id: int | None
    segment_states: tuple[State2D, ...]
    segment_controls: tuple[Control2D, ...]
    conflict_path: int = 0
    generation: int = 0


def _state_key(
    state: State2D,
    *,
    position_resolution: float = 0.125,
    velocity_resolution: float = 0.25,
) -> tuple[int, int, int, int, int]:
    return make_state_key(
        state,
        state.t,
        QuantizationConfig(position_resolution, velocity_resolution),
    )


class MotionPrimitiveAStar:
    """A deterministic A* that expands every fixed primitive without learning."""

    _G_TOLERANCE = 1e-12

    def __init__(
        self,
        *,
        dynamics: DifferentiableDoubleIntegrator,
        primitive_library: FixedMotionPrimitiveLibrary,
        static_collision_checker: StaticCollisionChecker,
        space_time_collision_checker: SpaceTimeCollisionChecker,
        config: MotionPrimitiveAStarConfig,
    ) -> None:
        if not isinstance(dynamics, DifferentiableDoubleIntegrator):
            raise TypeError("dynamics must be a DifferentiableDoubleIntegrator")
        if not isinstance(primitive_library, FixedMotionPrimitiveLibrary):
            raise TypeError("primitive_library must be a FixedMotionPrimitiveLibrary")
        if not isinstance(static_collision_checker, StaticCollisionChecker):
            raise TypeError("static_collision_checker must be a StaticCollisionChecker")
        if not isinstance(space_time_collision_checker, SpaceTimeCollisionChecker):
            raise TypeError(
                "space_time_collision_checker must be a SpaceTimeCollisionChecker"
            )
        if not isinstance(config, MotionPrimitiveAStarConfig):
            raise TypeError("config must be a MotionPrimitiveAStarConfig")
        if (
            dynamics.amax is not None
            and primitive_library.amax > dynamics.amax + self._G_TOLERANCE
        ):
            raise ValueError("primitive_library.amax must not exceed dynamics.amax")
        self.dynamics = dynamics
        self.primitive_library = primitive_library
        self.static_collision_checker = static_collision_checker
        self.space_time_collision_checker = space_time_collision_checker
        self.config = config
        self._actions = primitive_library.to_action_tensor(dtype=torch.float64)
        self._edge_cost = primitive_library.primitive_steps * dynamics.dt
        self._h_plan = (
            config.h_plan
            if config.h_plan is not None
            else config.max_time_steps * dynamics.dt
        )
        self._max_time_index = horizon_to_time_index(self._h_plan, dynamics.dt)
        self._epsilon_g = derive_epsilon_g(
            max(1, self._max_time_index // primitive_library.primitive_steps + 1),
            self._edge_cost,
        )

    def _key(self, state: State2D) -> tuple[int, int, int, int, int]:
        return make_state_key(
            state,
            state.t,
            QuantizationConfig(
                self.config.position_resolution,
                self.config.velocity_resolution,
            ),
        )

    @property
    def h_plan(self) -> float:
        return self._h_plan

    @property
    def epsilon_g(self) -> float:
        return self._epsilon_g

    def run_configuration_hash(self) -> str:
        return compute_task_definition_hash({
            "search_mode": self.config.search_mode.value,
            "heuristic_weight": self.config.heuristic_weight,
            "focal_weight": self.config.focal_weight,
            "focal_strategy": self.config.focal_strategy.value,
            "focal_random_seed": self.config.focal_random_seed,
        })

    def task_definition_hash(
        self,
        start: State2D,
        goal: State2D,
        *,
        constraints: Sequence[SpaceTimeConstraint] = (),
        radius: float = 0.0,
        safety_margin: float = 0.0,
    ) -> str:
        primitive_content = [
            {
                "primitive_id": primitive.primitive_id,
                "controls": [[control.ax, control.ay] for control in primitive.controls],
            }
            for primitive in self.primitive_library.primitives
        ]
        occupied = [
            [cell.x_min, cell.x_max, cell.y_min, cell.y_max]
            for cell in self.static_collision_checker._occupied_cells
        ]
        return compute_task_definition_hash({
            "dynamics": {
                "dt": self.dynamics.dt,
                "vmax": self.dynamics.vmax,
                "amax": self.dynamics.amax,
            },
            "primitive_library": primitive_content,
            "primitive_count": len(self.primitive_library),
            "primitive_steps": self.primitive_library.primitive_steps,
            "map_obstacles": occupied,
            "map_bounds": [
                self.static_collision_checker.x_min,
                self.static_collision_checker.x_max,
                self.static_collision_checker.y_min,
                self.static_collision_checker.y_max,
            ],
            "start": start,
            "goal": goal,
            "goal_tolerances": [
                self.config.goal_position_tolerance,
                self.config.goal_velocity_tolerance,
            ],
            "H_plan": self.h_plan,
            "constraints": list(constraints),
            "radius": radius,
            "safety_margin": safety_margin,
            "quantization": {
                "position_resolution": self.config.position_resolution,
                "velocity_resolution": self.config.velocity_resolution,
            },
        })

    def _goal_reached(self, state: State2D, goal: State2D) -> bool:
        """Check position and velocity only; goal.t is not an arrival deadline."""
        position_residual, velocity_residual = self._goal_residuals(state, goal)
        return position_residual == 0.0 and velocity_residual == 0.0

    def _goal_residuals(self, state: State2D, goal: State2D) -> tuple[float, float]:
        return (
            max(
                0.0,
                math.hypot(state.px - goal.px, state.py - goal.py)
                - self.config.goal_position_tolerance,
            ),
            max(
                0.0,
                math.hypot(state.vx - goal.vx, state.vy - goal.vy)
                - self.config.goal_velocity_tolerance,
            ),
        )

    def _heuristic(self, state: State2D, goal: State2D) -> float:
        position_residual, velocity_residual = self._goal_residuals(state, goal)
        acceleration_bound = self.primitive_library.amax
        if self.dynamics.amax is not None:
            acceleration_bound = min(acceleration_bound, self.dynamics.amax)
        current_speed = math.hypot(state.vx, state.vy)
        if self.dynamics.vmax is None:
            velocity_change_bound = acceleration_bound
        elif current_speed <= self.dynamics.vmax:
            velocity_change_bound = acceleration_bound
        else:
            velocity_change_bound = max(
                acceleration_bound,
                (current_speed + self.dynamics.vmax) / self.dynamics.dt,
            )
        position_time = (
            0.0
            if self.dynamics.vmax is None
            else position_residual
            / (
                max(self.dynamics.vmax, current_speed)
                + 0.5 * acceleration_bound * self.dynamics.dt
            )
        )
        velocity_time = velocity_residual / velocity_change_bound
        return max(position_time, velocity_time)

    def _geometry_score(self, state: State2D, goal: State2D) -> float:
        position_residual, velocity_residual = self._goal_residuals(state, goal)
        acceleration_bound = self.primitive_library.amax
        if self.dynamics.amax is not None:
            acceleration_bound = min(acceleration_bound, self.dynamics.amax)
        current_speed = math.hypot(state.vx, state.vy)
        if self.dynamics.vmax is None:
            velocity_change_bound = acceleration_bound
            position_time = 0.0
        else:
            velocity_change_bound = (
                acceleration_bound
                if current_speed <= self.dynamics.vmax
                else max(
                    acceleration_bound,
                    (current_speed + self.dynamics.vmax) / self.dynamics.dt,
                )
            )
            position_time = position_residual / (
                max(self.dynamics.vmax, current_speed)
                + 0.5 * acceleration_bound * self.dynamics.dt
            )
        velocity_time = velocity_residual / velocity_change_bound
        return position_time + velocity_time

    def _focal_candidate(
        self,
        node: _SearchNode,
        *,
        state_key: tuple[int, ...],
        goal: State2D,
        constraints: tuple[SpaceTimeConstraint, ...],
    ) -> FocalCandidate:
        return FocalCandidate(
            node_id=node.node_id,
            state_key=state_key,
            state=node.state,
            g=node.g,
            h=node.h,
            anchor_score=node.g + node.h,
            insertion_sequence=node.node_id,
            conflict_path=node.conflict_path,
            geometry_score=self._geometry_score(node.state, goal),
            constraint_risk_score=constraint_risk_score(
                node.state,
                constraints,
                edge_horizon=self.primitive_library.primitive_steps,
            ),
        )

    @staticmethod
    def _validated_constraints(
        constraints: Sequence[SpaceTimeConstraint],
    ) -> tuple[SpaceTimeConstraint, ...]:
        if isinstance(constraints, (str, bytes)) or not isinstance(constraints, Sequence):
            raise TypeError("constraints must be a sequence of SpaceTimeConstraint values")
        frozen = tuple(constraints)
        if any(not isinstance(item, SpaceTimeConstraint) for item in frozen):
            raise TypeError("constraints must contain only SpaceTimeConstraint values")
        return frozen

    def _start_constraints_valid(
        self, start: State2D, constraints: tuple[SpaceTimeConstraint, ...]
    ) -> bool:
        active = tuple(
            SpaceTimeConstraint(
                item.agent_id, item.center_x, item.center_y, item.radius, start.t, start.t
            )
            for item in constraints
            if item.start_step <= start.t <= item.end_step
        )
        trajectory = Trajectory([start], [], 0.0)
        return self.space_time_collision_checker.trajectory_constraints_valid(
            trajectory, active
        )

    def _reconstruct(
        self, goal_node: _SearchNode, nodes: dict[int, _SearchNode]
    ) -> Trajectory:
        chain: list[_SearchNode] = []
        current = goal_node
        while current.parent_id is not None:
            chain.append(current)
            current = nodes[current.parent_id]
        chain.reverse()
        states = [current.state]
        controls: list[Control2D] = []
        for node in chain:
            states.extend(node.segment_states[1:])
            controls.extend(node.segment_controls)
        return Trajectory(states, controls, goal_node.g)

    def _dynamics_consistent(self, trajectory: Trajectory) -> bool:
        state0 = torch.tensor(
            [[trajectory.start.px, trajectory.start.py,
              trajectory.start.vx, trajectory.start.vy]],
            dtype=torch.float64,
        )
        actions = torch.tensor(
            [[control.ax, control.ay] for control in trajectory.controls],
            dtype=torch.float64,
        ).reshape(1, -1, 2)
        replay = self.dynamics.rollout(state0, actions)[0]
        expected = torch.tensor(
            [[state.px, state.py, state.vx, state.vy] for state in trajectory.states],
            dtype=torch.float64,
        )
        return bool(torch.allclose(replay, expected, rtol=1e-9, atol=1e-9))

    def _final_valid(
        self,
        trajectory: Trajectory,
        goal: State2D,
        constraints: tuple[SpaceTimeConstraint, ...],
        radius: float,
        safety_margin: float,
    ) -> bool:
        return (
            trajectory.start == trajectory.states[0]
            and self._goal_reached(trajectory.end, goal)
            and self.static_collision_checker.trajectory_static_valid(
                trajectory, radius=radius, safety_margin=safety_margin
            )
            and self.space_time_collision_checker.trajectory_constraints_valid(
                trajectory, constraints
            )
            and self._dynamics_consistent(trajectory)
        )

    def _result(
        self,
        *,
        success: bool,
        trajectory: Trajectory | None,
        expansions: int,
        generated: int,
        accepted: int,
        reopened: int,
        closed_size: int,
        started_at: float,
        termination_reason: str,
        pruned_time: int = 0,
        pruned_static: int = 0,
        pruned_constraints: int = 0,
        pruned_closed: int = 0,
        stale_nodes_detected: int = 0,
        stale_nodes_expanded: int = 0,
        collision_checks: int = 0,
        hard_constraint_checks: int = 0,
        focal_rebuilds: int = 0,
        focal_membership_violations: int = 0,
        task_definition_hash: str = "",
        run_configuration_hash: str = "",
        focal_open_sizes: tuple[int, ...] = (),
        focal_sizes: tuple[int, ...] = (),
        focal_min_values: tuple[float, ...] = (),
        focal_thresholds: tuple[float, ...] = (),
        focal_selected_scores: tuple[float, ...] = (),
        pop_sequence: tuple[int, ...] = (),
        focal_trace: tuple[dict[str, object], ...] = (),
        expanded_nodes: tuple[dict[str, object], ...] = (),
        incumbent_trajectory: Trajectory | None = None,
        open_lower_bound: float | None = None,
        proof_open_lower_bound: float | None = None,
        goal_popped: bool = False,
        optimality_proven: bool = False,
        open_exhausted: bool = False,
        infeasibility_proven: bool = False,
        expansion_budget_censored: bool = False,
        wall_clock_censored: bool = False,
    ) -> MotionPrimitiveAStarResult:
        return MotionPrimitiveAStarResult(
            success=success,
            trajectory=trajectory,
            expansions=expansions,
            generated=generated,
            accepted=accepted,
            reopened=reopened,
            closed_size=closed_size,
            planning_time_seconds=time.perf_counter() - started_at,
            solution_cost=trajectory.cost if trajectory is not None else None,
            termination_reason=termination_reason,
            pruned_time=pruned_time,
            pruned_static=pruned_static,
            pruned_constraints=pruned_constraints,
            pruned_closed=pruned_closed,
            stale_nodes_detected=stale_nodes_detected,
            stale_nodes_expanded=stale_nodes_expanded,
            search_mode=self.config.search_mode.value,
            focal_weight=(self.config.focal_weight if self.config.search_mode is SearchMode.FOCAL else None),
            focal_strategy=(self.config.focal_strategy.value if self.config.search_mode is SearchMode.FOCAL else None),
            focal_random_seed=(self.config.focal_random_seed if self.config.search_mode is SearchMode.FOCAL else None),
            task_definition_hash=task_definition_hash,
            run_configuration_hash=run_configuration_hash,
            collision_checks=collision_checks,
            hard_constraint_checks=hard_constraint_checks,
            focal_rebuilds=focal_rebuilds,
            focal_membership_violations=focal_membership_violations,
            network_calls=0,
            focal_open_sizes=focal_open_sizes,
            focal_sizes=focal_sizes,
            focal_min_values=focal_min_values,
            focal_thresholds=focal_thresholds,
            focal_selected_scores=focal_selected_scores,
            pop_sequence=pop_sequence,
            focal_trace=focal_trace,
            expanded_nodes=expanded_nodes,
            incumbent_trajectory=incumbent_trajectory,
            open_lower_bound=open_lower_bound,
            proof_open_lower_bound=proof_open_lower_bound,
            goal_popped=goal_popped,
            optimality_proven=optimality_proven,
            open_exhausted=open_exhausted,
            infeasibility_proven=infeasibility_proven,
            expansion_budget_censored=expansion_budget_censored,
            wall_clock_censored=wall_clock_censored,
        )

    def plan(
        self,
        start: State2D,
        goal: State2D,
        *,
        constraints: Sequence[SpaceTimeConstraint] = (),
        radius: float,
        safety_margin: float = 0.0,
    ) -> MotionPrimitiveAStarResult:
        started_at = time.perf_counter()
        if not isinstance(start, State2D):
            raise TypeError("start must be a State2D")
        if not isinstance(goal, State2D):
            raise TypeError("goal must be a State2D")
        frozen_constraints = self._validated_constraints(constraints)
        radius = _nonnegative_real(radius, "radius")
        safety_margin = _nonnegative_real(safety_margin, "safety_margin")
        definition_hash = self.task_definition_hash(
            start,
            goal,
            constraints=frozen_constraints,
            radius=radius,
            safety_margin=safety_margin,
        )
        run_configuration_hash = self.run_configuration_hash()
        expansions = generated = accepted = reopened = 0
        pruned_time = pruned_static = pruned_constraints = pruned_closed = 0
        stale_nodes_detected = stale_nodes_expanded = 0
        collision_checks = hard_constraint_checks = 0
        focal_rebuilds = focal_membership_violations = 0
        focal_open_sizes: list[int] = []
        focal_sizes: list[int] = []
        focal_min_values: list[float] = []
        focal_thresholds: list[float] = []
        focal_selected_scores: list[float] = []
        pop_sequence: list[int] = []
        focal_trace: list[dict[str, object]] = []
        expanded_nodes: list[dict[str, object]] = []
        nodes: dict[int, _SearchNode] = {}
        open_node_ids: set[int] = set()
        incumbent_trajectory: Trajectory | None = None
        proof_open_lower_bound: float | None = None
        labels = BestLabelStore(self._epsilon_g, strict_cost_invariant=True)

        def finish(
            *,
            success: bool,
            trajectory: Trajectory | None,
            termination_reason: str,
            goal_popped: bool = False,
            optimality_proven: bool = False,
            open_exhausted: bool = False,
            infeasibility_proven: bool = False,
            expansion_budget_censored: bool = False,
            wall_clock_censored: bool = False,
            proof_open_lower_bound: float | None = None,
        ) -> MotionPrimitiveAStarResult:
            open_lower_bound = None
            if nodes and open_node_ids:
                values: list[float] = []
                for candidate_id in open_node_ids:
                    candidate_node = nodes[candidate_id]
                    candidate_key = self._key(candidate_node.state)
                    if candidate_key in labels.closed or not labels.is_current(
                        candidate_key,
                        BestLabel(
                            candidate_node.g,
                            candidate_node.conflict_path,
                            candidate_node.generation,
                        ),
                    ):
                        continue
                    values.append(candidate_node.g + candidate_node.h)
                open_lower_bound = min(values) if values else None
            return self._result(
                success=success,
                trajectory=trajectory,
                expansions=expansions,
                generated=generated,
                accepted=accepted,
                reopened=reopened,
                closed_size=len(labels.closed),
                started_at=started_at,
                termination_reason=termination_reason,
                pruned_time=pruned_time,
                pruned_static=pruned_static,
                pruned_constraints=pruned_constraints,
                pruned_closed=pruned_closed,
                stale_nodes_detected=stale_nodes_detected,
                stale_nodes_expanded=stale_nodes_expanded,
                collision_checks=collision_checks,
                hard_constraint_checks=hard_constraint_checks,
                focal_rebuilds=focal_rebuilds,
                focal_membership_violations=focal_membership_violations,
                task_definition_hash=definition_hash,
                run_configuration_hash=run_configuration_hash,
                focal_open_sizes=tuple(focal_open_sizes),
                focal_sizes=tuple(focal_sizes),
                focal_min_values=tuple(focal_min_values),
                focal_thresholds=tuple(focal_thresholds),
                focal_selected_scores=tuple(focal_selected_scores),
                pop_sequence=tuple(pop_sequence),
                focal_trace=tuple(focal_trace),
                expanded_nodes=tuple(expanded_nodes),
                incumbent_trajectory=incumbent_trajectory,
                open_lower_bound=open_lower_bound,
                proof_open_lower_bound=proof_open_lower_bound,
                goal_popped=goal_popped,
                optimality_proven=optimality_proven,
                open_exhausted=open_exhausted,
                infeasibility_proven=infeasibility_proven,
                expansion_budget_censored=expansion_budget_censored,
                wall_clock_censored=wall_clock_censored,
            )

        collision_checks += 1
        start_static_valid = self.static_collision_checker.state_static_valid(
            start, radius=radius, safety_margin=safety_margin
        )
        if not start_static_valid:
            return finish(success=False, trajectory=None, termination_reason="invalid_start")
        hard_constraint_checks += 1
        if not self._start_constraints_valid(start, frozen_constraints):
            return finish(success=False, trajectory=None, termination_reason="invalid_start")
        collision_checks += 1
        if not self.static_collision_checker.state_static_valid(
            goal, radius=radius, safety_margin=safety_margin
        ):
            return finish(success=False, trajectory=None, termination_reason="invalid_goal")

        root_h = self._heuristic(start, goal)
        root = _SearchNode(0, start, 0.0, root_h, None, None, (start,), ())
        nodes = {0: root}
        root_key = self._key(start)
        labels.update(root_key, g=0.0, conflict_path=0, generation=0)
        raw_states = {root_key: start}
        open_heap = [
            (self.config.heuristic_weight * root_h, root_h, 0.0, root.node_id)
        ]
        open_node_ids = {root.node_id}
        focal_rng = (
            random.Random(self.config.focal_random_seed)
            if self.config.search_mode is SearchMode.FOCAL
            and self.config.focal_strategy is FocalStrategy.RANDOM
            else None
        )
        next_node_id = 1
        edge_cost = self._edge_cost

        while (open_heap if self.config.search_mode is SearchMode.ANCHOR else open_node_ids):
            source_focal_rank: int | None = None
            source_focal_size: int | None = None
            source_open_size: int | None = None
            if self.config.search_mode is SearchMode.ANCHOR:
                _, _, _, node_id = heapq.heappop(open_heap)
                open_node_ids.discard(node_id)
                pop_sequence.append(node_id)
            else:
                candidates: list[FocalCandidate] = []
                stale_ids: list[int] = []
                for candidate_id in sorted(open_node_ids):
                    candidate_node = nodes[candidate_id]
                    candidate_key = self._key(candidate_node.state)
                    if (
                        not labels.is_current(
                            candidate_key,
                            BestLabel(
                                candidate_node.g,
                                candidate_node.conflict_path,
                                candidate_node.generation,
                            ),
                        )
                        or candidate_key in labels.closed
                    ):
                        stale_nodes_detected += 1
                        stale_ids.append(candidate_id)
                        continue
                    candidates.append(
                        self._focal_candidate(
                            candidate_node,
                            state_key=candidate_key,
                            goal=goal,
                            constraints=frozen_constraints,
                        )
                    )
                for stale_id in stale_ids:
                    open_node_ids.discard(stale_id)
                if not candidates:
                    return finish(
                        success=False, trajectory=None,
                        termination_reason="open_exhausted",
                        open_exhausted=True, infeasibility_proven=True,
                    )
                snapshot = build_focal(candidates, weight=self.config.focal_weight)
                focal_rebuilds += 1
                focal_open_sizes.append(len(snapshot.valid_open))
                focal_sizes.append(len(snapshot.focal))
                focal_min_values.append(snapshot.f_a_min)
                focal_thresholds.append(snapshot.threshold)
                selected, selected_score = select_focal_candidate(
                    snapshot, strategy=self.config.focal_strategy, rng=focal_rng
                )
                focal_selected_scores.append(selected_score)
                if selected.anchor_score > snapshot.threshold + snapshot.epsilon_f:
                    focal_membership_violations += 1
                    raise SearchContractError(
                        "selected node is outside FOCAL membership: "
                        f"f_A={selected.anchor_score!r}, "
                        f"threshold={snapshot.threshold!r}, "
                        f"epsilon_F={snapshot.epsilon_f!r}"
                    )
                focal_trace.append(
                    {
                        "f_A_min": snapshot.f_a_min,
                        "threshold": snapshot.threshold,
                        "epsilon_F": snapshot.epsilon_f,
                        "valid_open_size": len(snapshot.valid_open),
                        "focal_size": len(snapshot.focal),
                        "selected": candidate_record(selected, strategy_score=selected_score),
                    }
                )
                node_id = selected.node_id
                source_focal_size = len(snapshot.focal)
                source_open_size = len(snapshot.valid_open)
                source_focal_rank = next(
                    index for index, item in enumerate(snapshot.focal)
                    if item.node_id == node_id
                )
                open_node_ids.discard(node_id)
                pop_sequence.append(node_id)
            node = nodes[node_id]
            key = self._key(node.state)
            if not labels.is_current(
                key, BestLabel(node.g, node.conflict_path, node.generation)
            ):
                stale_nodes_detected += 1
                continue
            labels.mark_closed(key)
            expansions += 1
            expanded_nodes.append(
                {
                    "node_id": node.node_id,
                    "parent_id": node.parent_id,
                    "state_key": list(key),
                    "state": {
                        "px": node.state.px,
                        "py": node.state.py,
                        "vx": node.state.vx,
                        "vy": node.state.vy,
                        "t": node.state.t,
                    },
                    "g": node.g,
                    "h_A": node.h,
                    "f_A": node.g + node.h,
                    "source_depth": (
                        node.state.t - start.t
                    ) // self.primitive_library.primitive_steps,
                    "source_focal_rank": source_focal_rank,
                    "source_focal_size": source_focal_size,
                    "source_open_size": source_open_size,
                }
            )

            if self._goal_reached(node.state, goal):
                candidate = self._reconstruct(node, nodes)
                collision_checks += 1
                hard_constraint_checks += 1
                if self._final_valid(
                    candidate, goal, frozen_constraints, radius, safety_margin
                ):
                    reason = "start_already_at_goal" if node.parent_id is None else "goal_reached"
                    return finish(
                        success=True, trajectory=candidate, termination_reason=reason,
                        goal_popped=True, optimality_proven=(
                            self.config.search_mode is SearchMode.ANCHOR
                            and self.config.heuristic_weight == 1.0
                        ), proof_open_lower_bound=node.g + node.h,
                    )

            if (
                self.config.wall_clock_timeout is not None
                and time.perf_counter() - started_at >= self.config.wall_clock_timeout
            ):
                return finish(
                    success=False, trajectory=None,
                    termination_reason="CENSORED_WALL_CLOCK",
                    wall_clock_censored=True,
                )

            if expansions >= self.config.max_expansions:
                return finish(
                    success=False, trajectory=None,
                    termination_reason="CENSORED_MAX_EXPANSIONS",
                    expansion_budget_censored=True,
                )

            initial = torch.tensor(
                [[node.state.px, node.state.py, node.state.vx, node.state.vy]],
                dtype=torch.float64,
            ).expand(len(self.primitive_library), 4)
            rollouts = self.dynamics.rollout(initial, self._actions)
            timeout_hit = False

            for primitive_index, primitive in enumerate(self.primitive_library.primitives):
                if (
                    self.config.wall_clock_timeout is not None
                    and time.perf_counter() - started_at >= self.config.wall_clock_timeout
                ):
                    timeout_hit = True
                    break
                generated += 1
                child_t = node.state.t + primitive.horizon
                if child_t - start.t > self._max_time_index:
                    pruned_time += 1
                    continue
                local_states = tuple(
                    State2D(
                        px=float(values[0].item()), py=float(values[1].item()),
                        vx=float(values[2].item()), vy=float(values[3].item()),
                        t=node.state.t + step,
                    )
                    for step, values in enumerate(rollouts[primitive_index])
                )
                local = Trajectory(
                    list(local_states), list(primitive.controls), edge_cost
                )
                collision_checks += 1
                if not self.static_collision_checker.trajectory_static_valid(
                    local, radius=radius, safety_margin=safety_margin
                ):
                    pruned_static += 1
                    continue
                hard_constraint_checks += 1
                if not all(
                    self.space_time_collision_checker.segment_constraints_valid(
                        first, second, frozen_constraints
                    )
                    for first, second in zip(local_states, local_states[1:])
                ):
                    pruned_constraints += 1
                    continue
                child = local_states[-1]
                child_key = self._key(child)
                child_g = node.g + edge_cost
                update = labels.update(
                    child_key,
                    g=child_g,
                    conflict_path=0,
                    generation=next_node_id,
                    raw_state=child,
                    previous_raw_state=raw_states.get(child_key),
                    parent=node.node_id,
                    incoming_primitive=primitive.primitive_id,
                    config_hash=definition_hash,
                )
                if not update.accepted:
                    pruned_closed += 1
                    continue
                if update.reopened:
                    reopened += 1
                raw_states[child_key] = child
                child_h = self._heuristic(child, goal)
                child_node = _SearchNode(
                    next_node_id, child, child_g, child_h, node.node_id,
                    primitive.primitive_id, local_states, primitive.controls,
                    0, next_node_id,
                )
                nodes[next_node_id] = child_node
                if self._goal_reached(child, goal):
                    candidate = self._reconstruct(child_node, nodes)
                    collision_checks += 1
                    hard_constraint_checks += 1
                    if self._final_valid(
                        candidate, goal, frozen_constraints, radius, safety_margin
                    ) and (
                        incumbent_trajectory is None
                        or candidate.cost < incumbent_trajectory.cost
                    ):
                        incumbent_trajectory = candidate
                open_node_ids.add(next_node_id)
                heapq.heappush(
                    open_heap,
                    (
                        child_g + self.config.heuristic_weight * child_h,
                        child_h, child_g, next_node_id,
                    ),
                )
                next_node_id += 1
                accepted += 1

            if timeout_hit:
                return finish(
                    success=False, trajectory=None,
                    termination_reason="CENSORED_WALL_CLOCK",
                    wall_clock_censored=True,
                )

        reason = "time_horizon_exhausted" if pruned_time and accepted == 0 else "open_exhausted"
        return finish(
            success=False, trajectory=None, termination_reason=reason,
            open_exhausted=True, infeasibility_proven=True,
        )
