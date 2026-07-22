import torch

from diffguide_cbs.continuation import (
    ContinuationBudget,
    ContinuationExpert,
    ContinuationLabel,
    TerminationReason,
)
from diffguide_cbs.core import State2D
from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import MotionPrimitiveAStar, MotionPrimitiveAStarConfig


def make_planner(*, max_expansions=5000, max_time_steps=20, wall_clock_timeout=None, occupancy=None):
    if occupancy is None:
        occupancy = torch.zeros((12, 20), dtype=torch.bool)
    dynamics = DifferentiableDoubleIntegrator(dt=.5, vmax=1.5, amax=1.0)
    return MotionPrimitiveAStar(
        dynamics=dynamics,
        primitive_library=FixedMotionPrimitiveLibrary(amax=1, acceleration_levels=1, primitive_steps=2),
        static_collision_checker=StaticCollisionChecker(OccupancyGridSDF(occupancy, .5)),
        space_time_collision_checker=SpaceTimeCollisionChecker(),
        config=MotionPrimitiveAStarConfig(
            .125, .25, .13, .13, max_expansions, max_time_steps,
            wall_clock_timeout=wall_clock_timeout,
        ),
    )


def test_goal_is_optimal_only_after_safe_anchor_pop() -> None:
    planner = make_planner()
    result = planner.plan(State2D(1, 3, 0, 0, 0), State2D(3, 3, 0, 0, 0), radius=.1)
    assert result.success
    assert result.goal_popped
    assert result.optimality_proven
    assert not result.expansion_budget_censored
    assert result.termination_reason == "goal_reached"

    limited = make_planner(max_expansions=1).plan(
        State2D(1, 3, 0, 0, 0), State2D(8, 3, 0, 0, 0), radius=.1
    )
    assert not limited.optimality_proven
    assert limited.expansion_budget_censored


def test_continuation_expert_emits_controlled_proof_tokens() -> None:
    planner = make_planner()
    expert = ContinuationExpert(planner, task_start_t=0)
    result = expert.run(
        State2D(1, 3, 0, 0, 0), State2D(3, 3, 0, 0, 0),
        constraints=(), radius=.1, safety_margin=0,
        budget=ContinuationBudget(5000),
    )
    assert result["label_class"] == ContinuationLabel.A.value
    assert result["termination_reason"] == TerminationReason.OPTIMAL_PROVEN.value


def test_budget_and_wall_clock_never_emit_infeasible_proof() -> None:
    start = State2D(1, 3, 0, 0, 0)
    goal = State2D(8, 3, 0, 0, 0)
    budget_result = ContinuationExpert(make_planner(max_expansions=1), task_start_t=0).run(
        start, goal, constraints=(), radius=.1, safety_margin=0,
        budget=ContinuationBudget(1),
    )
    assert budget_result["label_class"] in {"B", "C", "D"}
    assert budget_result["termination_reason"] == TerminationReason.CENSORED_MAX_EXPANSIONS.value
    assert budget_result["label_class"] != ContinuationLabel.E.value

    timeout_result = ContinuationExpert(make_planner(wall_clock_timeout=0), task_start_t=0).run(
        start, goal, constraints=(), radius=.1, safety_margin=0,
        budget=ContinuationBudget(5000, wall_clock_timeout=0),
    )
    assert timeout_result["termination_reason"] == TerminationReason.CENSORED_WALL_CLOCK.value
    assert timeout_result["label_class"] != ContinuationLabel.E.value


def test_finite_open_exhaustion_is_infeasible_proof() -> None:
    occupancy = torch.zeros((12, 20), dtype=torch.bool)
    occupancy[:, 6] = True
    planner = make_planner(max_expansions=1000, max_time_steps=2, occupancy=occupancy)
    result = ContinuationExpert(planner, task_start_t=0).run(
        State2D(1, 3, 0, 0, 0), State2D(5, 3, 0, 0, 0),
        constraints=(), radius=.1, safety_margin=0,
        budget=ContinuationBudget(1000),
    )
    assert result["label_class"] == ContinuationLabel.E.value
    assert result["termination_reason"] == TerminationReason.INFEASIBLE_PROVEN.value
