import math

import pytest

from diffguide_cbs.continuation import (
    ContinuationBudget,
    ContinuationExpert,
    ContinuationLabel,
    classify_continuation_result,
    effective_state_hash,
    make_continuation_sample,
    validate_sample,
)
from diffguide_cbs.core import State2D, Trajectory
from diffguide_cbs.scenarios.single_agent_suite import build_t108_scenarios, make_planner
from diffguide_cbs.search import MotionPrimitiveAStarResult


def failed(reason: str) -> MotionPrimitiveAStarResult:
    return MotionPrimitiveAStarResult(False, None, 1, 0, 0, 0, 1, 0.0, None, reason)


def test_label_classes_do_not_turn_budget_stops_into_infeasible() -> None:
    trajectory = Trajectory([State2D(0, 0, 0, 0, 0)], [], 0.0)
    success = MotionPrimitiveAStarResult(
        True, trajectory, 1, 0, 0, 0, 1, 0.0, 0.0, "goal_reached",
        goal_popped=True, optimality_proven=True,
    )
    assert classify_continuation_result(success) is ContinuationLabel.A
    assert classify_continuation_result(
        MotionPrimitiveAStarResult(
            False, None, 1, 0, 0, 0, 1, 0.0, None,
            "CENSORED_MAX_EXPANSIONS", expansion_budget_censored=True,
        )
    ) is ContinuationLabel.D
    assert classify_continuation_result(
        MotionPrimitiveAStarResult(
            False, None, 1, 0, 0, 0, 1, 0.0, None,
            "open_exhausted", open_exhausted=True, infeasibility_proven=True,
        )
    ) is ContinuationLabel.E
    assert classify_continuation_result(
        MotionPrimitiveAStarResult(
            False, None, 1, 0, 0, 0, 1, 0.0, None,
            "CENSORED_WALL_CLOCK", wall_clock_censored=True,
        ), incumbent=4.0, lower_bound=3.0,
    ) is ContinuationLabel.B
    assert classify_continuation_result(
        MotionPrimitiveAStarResult(
            False, None, 1, 0, 0, 0, 1, 0.0, None,
            "CENSORED_MAX_EXPANSIONS", expansion_budget_censored=True,
        ), incumbent=4.0,
    ) is ContinuationLabel.C


def test_effective_state_hash_changes_with_state_but_not_provenance() -> None:
    kwargs = dict(
        state=State2D(1, 2, 0, 0, 3), goal=State2D(4, 2, 0, 0, 0),
        position_tolerance=0.13, velocity_tolerance=0.13, h_plan=16.0,
        map_hash="map", constraint_hash="constraint", dynamics_hash="dynamics",
        primitive_hash="primitive", quantization_hash="quantization",
    )
    assert effective_state_hash(**kwargs) == effective_state_hash(**kwargs)
    assert effective_state_hash(**{**kwargs, "state": State2D(1.125, 2, 0, 0, 3)}) != effective_state_hash(**kwargs)


def test_anchor_continuation_expert_returns_a_and_excludes_source_cost() -> None:
    scenario = build_t108_scenarios()[0]
    planner, *_ = make_planner(scenario)
    expert = ContinuationExpert(planner, task_start_t=scenario.start.t)
    result = expert.run(
        State2D(2.0, 3.0, 0.0, 0.0, 2), scenario.goal,
        constraints=scenario.constraints, radius=scenario.robot_radius,
        safety_margin=scenario.safety_margin,
        budget=ContinuationBudget(3000),
    )
    assert result["label_class"] == "A"
    assert result["J_star"] == result["J_expert"]
    full = planner.plan(
        scenario.start, scenario.goal, constraints=scenario.constraints,
        radius=scenario.robot_radius, safety_margin=scenario.safety_margin,
    )
    assert result["J_star"] <= full.solution_cost
    assert result["J_star"] == 2.0


def test_sample_contract_requires_null_for_non_a_labels() -> None:
    scenario = build_t108_scenarios()[0]
    planner, *_ = make_planner(scenario)
    oracle = {
        "label_class": "A", "J_star": 2.0, "J_expert": 2.0,
        "lower_bound": 2.0, "upper_bound": 2.0,
        "termination_reason": "OPTIMAL_PROVEN", "continuation_expansions": 1,
        "continuation_runtime": 0.01, "continuation_collision_checks": 1,
        "continuation_constraint_checks": 1, "continuation_budget": 3000,
    }
    sample = make_continuation_sample(
        task_id="task", task_hash="task-hash", source_method="Anchor",
        source_run_seed=None,
        source_node={
            "node_id": 1, "parent_id": 0,
            "state": {"px": 2.0, "py": 3.0, "vx": 0.0, "vy": 0.0, "t": 2},
            "source_depth": 1, "source_focal_rank": None,
            "source_focal_size": None, "source_open_size": None,
            "g": 1.0, "f_A": 2.0,
        },
        start=scenario.start, goal=scenario.goal, planner=planner,
        constraints=scenario.constraints, radius=scenario.robot_radius,
        safety_margin=scenario.safety_margin, map_hash="map", obstacle_hash="obstacle",
        constraint_hash="constraint", dynamics_hash="dynamics", primitive_hash="primitive",
        quantization_hash="quantization", oracle=oracle, oracle_commit="commit",
        generator_config_hash="generator",
    )
    validate_sample(sample)
    assert math.isclose(float(sample["b_rem"]), 0.9375)
    invalid = dict(
        sample,
        label_class="D",
        J_star=None,
        J_expert=None,
        lower_bound=None,
        upper_bound=None,
        normalized_residual=None,
        termination_reason="CENSORED_MAX_EXPANSIONS",
    )
    validate_sample(invalid)
    with pytest.raises(ValueError, match="D cannot contain finite"):
        validate_sample(dict(invalid, upper_bound=2.0))
