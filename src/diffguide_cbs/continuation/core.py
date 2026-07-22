"""Small, auditable continuation labels built on the frozen Anchor planner."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, replace
from enum import Enum
from numbers import Real
from typing import Any, Mapping

from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.search import (
    FocalStrategy,
    MotionPrimitiveAStar,
    MotionPrimitiveAStarConfig,
    MotionPrimitiveAStarResult,
    SearchMode,
)
from diffguide_cbs.search.contracts import compute_B


class ContinuationLabel(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


class TerminationReason(str, Enum):
    OPTIMAL_PROVEN = "OPTIMAL_PROVEN"
    INFEASIBLE_PROVEN = "INFEASIBLE_PROVEN"
    CENSORED_MAX_EXPANSIONS = "CENSORED_MAX_EXPANSIONS"
    CENSORED_WALL_CLOCK = "CENSORED_WALL_CLOCK"
    FAILED_INVALID_CONFIG = "FAILED_INVALID_CONFIG"
    FAILED_INTERNAL_ERROR = "FAILED_INTERNAL_ERROR"


LABEL_CONTRACT_VERSION = "continuation-label-v2"


def _positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


@dataclass(frozen=True, slots=True)
class ContinuationBudget:
    max_expansions: int
    wall_clock_timeout: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "max_expansions", _positive_int(self.max_expansions, "max_expansions"))
        if self.wall_clock_timeout is not None:
            if (
                isinstance(self.wall_clock_timeout, bool)
                or not isinstance(self.wall_clock_timeout, Real)
                or not math.isfinite(self.wall_clock_timeout)
                or self.wall_clock_timeout < 0
            ):
                raise ValueError("wall_clock_timeout must be finite and non-negative")
            object.__setattr__(self, "wall_clock_timeout", float(self.wall_clock_timeout))


def _canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def stable_hash(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def state_data(state: State2D) -> dict[str, object]:
    return {"px": state.px, "py": state.py, "vx": state.vx, "vy": state.vy, "t": state.t}


def constraint_data(constraint: SpaceTimeConstraint) -> dict[str, object]:
    return {
        "agent_id": constraint.agent_id,
        "center_x": constraint.center_x,
        "center_y": constraint.center_y,
        "radius": constraint.radius,
        "start_step": constraint.start_step,
        "end_step": constraint.end_step,
    }


def effective_state_hash(
    *,
    state: State2D,
    goal: State2D,
    position_tolerance: float,
    velocity_tolerance: float,
    h_plan: float,
    map_hash: str,
    constraint_hash: str,
    dynamics_hash: str,
    primitive_hash: str,
    quantization_hash: str,
) -> str:
    """Hash only deployment-relevant state and environment content.

    Source node IDs, parent IDs, source strategies, seeds, budgets, and file paths
    are deliberately absent so equivalent continuation queries share one cache key.
    """
    return stable_hash(
        {
            "physical_state": state_data(state),
            "time_index": state.t,
            "goal": state_data(goal),
            "goal_tolerances": [position_tolerance, velocity_tolerance],
            "H_plan": h_plan,
            "map_hash": map_hash,
            "constraint_hash": constraint_hash,
            "dynamics_hash": dynamics_hash,
            "primitive_hash": primitive_hash,
            "quantization_hash": quantization_hash,
        }
    )


def classify_continuation_result(
    result: MotionPrimitiveAStarResult,
    *,
    incumbent: float | None = None,
    lower_bound: float | None = None,
) -> ContinuationLabel:
    """Classify only from explicit proof/censoring facts on the search result."""
    if not isinstance(result, MotionPrimitiveAStarResult):
        raise TypeError("result must be a MotionPrimitiveAStarResult")
    if result.optimality_proven:
        if not result.success or not result.goal_popped or result.solution_cost is None:
            raise ValueError("optimality proof requires a safely popped goal")
        return ContinuationLabel.A
    if result.infeasibility_proven:
        if result.success or not result.open_exhausted or incumbent is not None:
            raise ValueError("infeasibility proof requires an exhausted OPEN without incumbent")
        return ContinuationLabel.E
    if incumbent is not None:
        if not math.isfinite(incumbent) or incumbent < 0:
            raise ValueError("incumbent must be finite and non-negative")
        if lower_bound is not None:
            if not math.isfinite(lower_bound) or lower_bound < 0 or lower_bound > incumbent:
                raise ValueError("lower_bound must satisfy 0 <= lower_bound <= incumbent")
            return ContinuationLabel.B
        return ContinuationLabel.C
    if result.expansion_budget_censored or result.wall_clock_censored:
        return ContinuationLabel.D
    raise ValueError(
        "unproven continuation result cannot be assigned an A/E label: "
        f"{result.termination_reason!r}"
    )


def continuation_termination_reason(result: MotionPrimitiveAStarResult) -> TerminationReason:
    if result.optimality_proven:
        return TerminationReason.OPTIMAL_PROVEN
    if result.infeasibility_proven:
        return TerminationReason.INFEASIBLE_PROVEN
    if result.expansion_budget_censored:
        return TerminationReason.CENSORED_MAX_EXPANSIONS
    if result.wall_clock_censored:
        return TerminationReason.CENSORED_WALL_CLOCK
    if result.termination_reason.startswith("invalid_"):
        return TerminationReason.FAILED_INVALID_CONFIG
    return TerminationReason.FAILED_INTERNAL_ERROR


class ContinuationExpert:
    """Run an independent Anchor continuation from a sampled search node."""

    def __init__(self, planner: MotionPrimitiveAStar, *, task_start_t: int) -> None:
        if not isinstance(planner, MotionPrimitiveAStar):
            raise TypeError("planner must be a MotionPrimitiveAStar")
        if isinstance(task_start_t, bool) or not isinstance(task_start_t, int) or task_start_t < 0:
            raise ValueError("task_start_t must be a non-negative integer")
        self.planner = planner
        self.task_start_t = task_start_t

    def _anchor_planner(self, budget: ContinuationBudget, start: State2D) -> MotionPrimitiveAStar:
        elapsed_steps = start.t - self.task_start_t
        remaining_steps = self.planner._max_time_index - elapsed_steps
        if remaining_steps < 1:
            remaining_steps = 1
        base = self.planner.config
        config = replace(
            base,
            max_expansions=budget.max_expansions,
            max_time_steps=remaining_steps,
            h_plan=remaining_steps * self.planner.dynamics.dt,
            wall_clock_timeout=budget.wall_clock_timeout,
            heuristic_weight=1.0,
            search_mode=SearchMode.ANCHOR,
            focal_weight=1.0,
            focal_strategy=FocalStrategy.FIFO,
            focal_random_seed=None,
        )
        return MotionPrimitiveAStar(
            dynamics=self.planner.dynamics,
            primitive_library=self.planner.primitive_library,
            static_collision_checker=self.planner.static_collision_checker,
            space_time_collision_checker=self.planner.space_time_collision_checker,
            config=config,
        )

    def run(
        self,
        start: State2D,
        goal: State2D,
        *,
        constraints: tuple[SpaceTimeConstraint, ...],
        radius: float,
        safety_margin: float,
        budget: ContinuationBudget,
    ) -> dict[str, object]:
        if not isinstance(start, State2D) or not isinstance(goal, State2D):
            raise TypeError("start and goal must be State2D values")
        if start.t < self.task_start_t:
            raise ValueError("continuation start cannot precede task start")
        expert = self._anchor_planner(budget, start)
        result = expert.plan(
            start,
            goal,
            constraints=constraints,
            radius=radius,
            safety_margin=safety_margin,
        )
        incumbent = (
            result.incumbent_trajectory.cost
            if result.incumbent_trajectory is not None else None
        )
        lower_bound = result.open_lower_bound
        label = classify_continuation_result(
            result, incumbent=incumbent, lower_bound=lower_bound
        )
        termination_reason = continuation_termination_reason(result)
        if label is ContinuationLabel.A:
            lower_bound = upper_bound = result.solution_cost
        elif label is ContinuationLabel.B:
            upper_bound = incumbent
        elif label is ContinuationLabel.C:
            lower_bound = None
            upper_bound = incumbent
        else:
            lower_bound = upper_bound = None
        return {
            "label_class": label.value,
            "J_star": result.solution_cost if label is ContinuationLabel.A else None,
            "J_expert": result.solution_cost if label is ContinuationLabel.A else incumbent,
            "lower_bound": lower_bound,
            "upper_bound": upper_bound,
            "termination_reason": termination_reason.value,
            "continuation_open_lower_bound": result.open_lower_bound,
            "continuation_incumbent_cost": incumbent,
            "continuation_expansions": result.expansions,
            "continuation_runtime": result.planning_time_seconds,
            "continuation_collision_checks": result.collision_checks,
            "continuation_constraint_checks": result.hard_constraint_checks,
            "continuation_budget": budget.max_expansions,
            "result": result,
        }


def make_continuation_sample(
    *,
    task_id: str,
    task_hash: str,
    source_method: str,
    source_run_seed: int | None,
    source_node: Mapping[str, object],
    start: State2D,
    goal: State2D,
    planner: MotionPrimitiveAStar,
    constraints: tuple[SpaceTimeConstraint, ...],
    radius: float,
    safety_margin: float,
    map_hash: str,
    obstacle_hash: str,
    constraint_hash: str,
    dynamics_hash: str,
    primitive_hash: str,
    quantization_hash: str,
    oracle: Mapping[str, object],
    oracle_commit: str,
    generator_config_hash: str,
) -> dict[str, object]:
    state = State2D(**source_node["state"])  # type: ignore[arg-type]
    h_plan = planner.h_plan
    elapsed = max(0, state.t - start.t) * planner.dynamics.dt
    remaining = max(0.0, h_plan - elapsed)
    anchor_h = planner._heuristic(state, goal)
    edge_cost = planner.primitive_library.primitive_steps * planner.dynamics.dt
    bound_scale = compute_B(anchor_h, edge_cost, planner.epsilon_g)
    j_star = oracle["J_star"]
    residual = None if j_star is None else (float(j_star) - anchor_h) / bound_scale
    effective_hash = effective_state_hash(
        state=state,
        goal=goal,
        position_tolerance=planner.config.goal_position_tolerance,
        velocity_tolerance=planner.config.goal_velocity_tolerance,
        h_plan=h_plan,
        map_hash=map_hash,
        constraint_hash=constraint_hash,
        dynamics_hash=dynamics_hash,
        primitive_hash=primitive_hash,
        quantization_hash=quantization_hash,
    )
    sample_id = f"{task_id}:{effective_hash}"
    return {
        "sample_id": sample_id,
        "task_id": task_id,
        "task_hash": task_hash,
        "effective_state_hash": effective_hash,
        "source_method": source_method,
        "source_run_seed": source_run_seed,
        "source_methods": [source_method],
        "source_run_seeds": [] if source_run_seed is None else [source_run_seed],
        "source_node_id": source_node["node_id"],
        "source_parent_id": source_node["parent_id"],
        "source_depth": source_node["source_depth"],
        "source_focal_rank": source_node["source_focal_rank"],
        "source_focal_size": source_node["source_focal_size"],
        "source_open_size": source_node["source_open_size"],
        "physical_state": state_data(state),
        "goal_state": state_data(goal),
        "relative_goal": {
            "px": goal.px - state.px,
            "py": goal.py - state.py,
            "vx": goal.vx - state.vx,
            "vy": goal.vy - state.vy,
        },
        "time_index": state.t,
        "time_seconds": state.t * planner.dynamics.dt,
        "H_plan": h_plan,
        "b_rem": remaining / h_plan,
        "position_tolerance": planner.config.goal_position_tolerance,
        "velocity_tolerance": planner.config.goal_velocity_tolerance,
        "map_hash": map_hash,
        "obstacle_hash": obstacle_hash,
        "constraint_hash": constraint_hash,
        "constraint_count": len(constraints),
        "dynamics_config_hash": dynamics_hash,
        "primitive_library_hash": primitive_hash,
        "quantization_config_hash": quantization_hash,
        "g": source_node["g"],
        "h_anchor": anchor_h,
        "f_anchor": source_node["f_A"],
        "B": bound_scale,
        "c_edge": edge_cost,
        "label_class": oracle["label_class"],
        "J_star": j_star,
        "J_expert": oracle["J_expert"],
        "lower_bound": oracle["lower_bound"],
        "upper_bound": oracle["upper_bound"],
        "normalized_residual": residual,
        "termination_reason": oracle["termination_reason"],
        "continuation_expansions": oracle["continuation_expansions"],
        "continuation_runtime": oracle["continuation_runtime"],
        "continuation_collision_checks": oracle["continuation_collision_checks"],
        "continuation_constraint_checks": oracle["continuation_constraint_checks"],
        "continuation_budget": oracle["continuation_budget"],
        "continuation_open_lower_bound": oracle.get("continuation_open_lower_bound"),
        "continuation_incumbent_cost": oracle.get("continuation_incumbent_cost"),
        "oracle_commit": oracle_commit,
        "generator_config_hash": generator_config_hash,
        "label_contract_version": LABEL_CONTRACT_VERSION,
    }


_REQUIRED_FIELDS = {
    "sample_id", "task_id", "task_hash", "effective_state_hash", "source_method",
    "source_run_seed", "source_methods", "source_run_seeds", "source_node_id",
    "source_parent_id", "source_depth",
    "source_focal_rank", "source_focal_size", "source_open_size", "physical_state",
    "goal_state", "relative_goal", "time_index", "time_seconds", "H_plan", "b_rem",
    "position_tolerance", "velocity_tolerance", "map_hash", "obstacle_hash",
    "constraint_hash", "constraint_count", "dynamics_config_hash",
    "primitive_library_hash", "quantization_config_hash", "g", "h_anchor", "f_anchor",
    "B", "c_edge", "label_class", "J_star", "J_expert", "lower_bound", "upper_bound",
    "normalized_residual", "termination_reason", "continuation_expansions",
    "continuation_runtime", "continuation_collision_checks", "continuation_constraint_checks",
    "continuation_budget", "continuation_open_lower_bound",
    "continuation_incumbent_cost", "oracle_commit", "generator_config_hash",
    "label_contract_version",
}


def validate_sample(sample: Mapping[str, object]) -> None:
    missing = _REQUIRED_FIELDS.difference(sample)
    if missing:
        raise ValueError(f"sample is missing fields: {sorted(missing)}")
    label = ContinuationLabel(sample["label_class"])
    if sample["label_contract_version"] != LABEL_CONTRACT_VERSION:
        raise ValueError("unsupported label contract version")
    termination = TerminationReason(sample["termination_reason"])
    if label is ContinuationLabel.A and termination is not TerminationReason.OPTIMAL_PROVEN:
        raise ValueError("A requires OPTIMAL_PROVEN")
    if label is ContinuationLabel.E and termination is not TerminationReason.INFEASIBLE_PROVEN:
        raise ValueError("E requires INFEASIBLE_PROVEN")
    if label is ContinuationLabel.D and termination not in {
        TerminationReason.CENSORED_MAX_EXPANSIONS,
        TerminationReason.CENSORED_WALL_CLOCK,
    }:
        raise ValueError("D requires a censored termination reason")
    if label in {ContinuationLabel.D, ContinuationLabel.E} and any(
        sample[field] is not None
        for field in ("J_expert", "lower_bound", "upper_bound")
    ):
        raise ValueError(f"{label.value} cannot contain finite bounds or an incumbent")
    if label is ContinuationLabel.B and any(
        sample[field] is None for field in ("lower_bound", "upper_bound")
    ):
        raise ValueError("B requires both bounds")
    if label is ContinuationLabel.C and sample["upper_bound"] is None:
        raise ValueError("C requires an upper bound")
    for field in ("J_star", "lower_bound", "normalized_residual"):
        if label is ContinuationLabel.A and sample[field] is None:
            raise ValueError(f"A label requires {field}")
    if label is not ContinuationLabel.A and sample["J_star"] is not None:
        raise ValueError("only an A label may contain J_star")
    if sample["lower_bound"] is not None and sample["upper_bound"] is not None:
        if float(sample["lower_bound"]) > float(sample["upper_bound"]):
            raise ValueError("lower_bound must not exceed upper_bound")
