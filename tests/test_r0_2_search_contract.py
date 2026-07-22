import pytest
from dataclasses import replace

from diffguide_cbs.collision import SpaceTimeCollisionChecker, state_at_time
from diffguide_cbs.core import Control2D, SpaceTimeConstraint, State2D, Trajectory
from diffguide_cbs.search import (
    BestLabel,
    BestLabelStore,
    PairwiseCollisionModel,
    QuantizationConfig,
    SearchContractError,
    compute_B,
    compute_eta_F,
    count_edge_conflict_steps,
    derive_epsilon_g,
    horizon_to_time_index,
    make_state_key,
    task_definition_hash,
)
from diffguide_cbs.search import MotionPrimitiveAStar
from scripts.run_r0_2_search_contract_oracle import run_oracle
from test_motion_primitive_astar import planner, state


def path(states: list[State2D]) -> Trajectory:
    return Trajectory(states, [Control2D(0, 0) for _ in states[1:]], float(len(states) - 1))


def test_public_state_key_and_horizon_contract() -> None:
    config = QuantizationConfig(1.0, 0.5)
    assert make_state_key(State2D(0.5, -0.5, 0.25, -0.25, 3), 3, config) == (1, -1, 1, -1, 3)
    assert make_state_key(State2D(0, 0, 0, 0, 3), 3, config) != make_state_key(State2D(0, 0, 0, 0, 4), 4, config)
    assert horizon_to_time_index(1.0, 0.5) == 2
    assert horizon_to_time_index(0.75, 0.5) == 1
    with pytest.raises((TypeError, ValueError)):
        make_state_key(State2D(0, 0, 0, 0, 0), 0, {"position_resolution": 0, "velocity_resolution": 1})


def test_same_key_cost_fail_fast_and_label_rules() -> None:
    epsilon = derive_epsilon_g(10, 1.0)
    strict = BestLabelStore(epsilon)
    strict.update((1,), g=1.0, conflict_path=3, generation=0)
    with pytest.raises(SearchContractError, match="same state key"):
        strict.update((1,), g=2.0, conflict_path=0, generation=1)
    update = strict.update((1,), g=1.0, conflict_path=1, generation=1)
    assert update.accepted and update.replaced
    assert not strict.is_current((1,), BestLabel(1.0, 3, 0))

    relaxed = BestLabelStore(epsilon, strict_cost_invariant=False)
    relaxed.update((2,), g=2.0, conflict_path=0, generation=0)
    relaxed.mark_closed((2,))
    reopened = relaxed.update((2,), g=1.0, conflict_path=0, generation=1)
    assert reopened.accepted and reopened.reopened and (2,) not in relaxed.closed


def test_terminal_wait_is_frozen_and_reused_by_dynamic_checker() -> None:
    trajectory = path([State2D(0, 0, 0, 0, 0), State2D(1, 0, 3, 0, 1)])
    waited = state_at_time(trajectory, 4)
    assert (waited.px, waited.py, waited.vx, waited.vy) == (1, 0, 3, 0)
    with pytest.raises(ValueError, match="precede"):
        state_at_time(trajectory, -1)
    checker = SpaceTimeCollisionChecker()
    constraint = SpaceTimeConstraint(0, 1, 0, 0, 3, 4)
    assert not checker.trajectory_constraints_valid(trajectory, [constraint])


def test_conflict_path_counts_each_microstep_once_and_adjacent_twice() -> None:
    robot = path([
        State2D(0, 0, 0, 0, 0),
        State2D(1, 0, 0, 0, 1),
        State2D(2, 0, 0, 0, 2),
    ])
    other = path([State2D(1, 0, 0, 0, 0)])
    assert count_edge_conflict_steps(robot, [other, other], PairwiseCollisionModel(0.5)) == 2
    crossing = path([State2D(2, 0, 0, 0, 0), State2D(0, 0, 0, 0, 2)])
    assert count_edge_conflict_steps(robot, [crossing], PairwiseCollisionModel(0.1)) == 2


def test_task_hash_excludes_resources_and_scale_functions_are_pure() -> None:
    base = {"H_plan": 4.0, "goal_tolerance": 0.13, "quantization": QuantizationConfig(0.125, 0.25)}
    assert task_definition_hash(base) == task_definition_hash({**base, "max_expansions": 1, "wall_clock_timeout": 2.0})
    assert task_definition_hash(base) != task_definition_hash({**base, "H_plan": 5.0})
    assert compute_B(2.0, 1.0, 1e-6) == 2.0
    assert compute_eta_F(0.5, 1.0) == 0.5
    with pytest.raises(ValueError):
        compute_eta_F(-1.0, 1.0)
    with pytest.raises(ValueError):
        compute_B(1.0, 0.0, 1e-6)


def test_contract_oracle_has_required_zero_violation_fields() -> None:
    results = run_oracle()
    assert results["primitive_count"] == 5
    assert results["enumerated_nodes"] > 0
    assert results["same_key_cost_violations"] == 0
    assert results["stale_nodes_detected"] >= 1
    assert results["stale_nodes_expanded"] == 0
    assert results["reopen_cases"] >= 1
    assert results["contract_violations"] == 0


def test_planner_separates_horizon_and_resource_censoring() -> None:
    limited = planner(max_expansions=1).plan(state(1, 3), state(8, 3), radius=0.1)
    assert limited.termination_reason == "CENSORED_MAX_EXPANSIONS"
    base = planner()
    timed = MotionPrimitiveAStar(
        dynamics=base.dynamics,
        primitive_library=base.primitive_library,
        static_collision_checker=base.static_collision_checker,
        space_time_collision_checker=base.space_time_collision_checker,
        config=replace(base.config, wall_clock_timeout=0.0),
    )
    result = timed.plan(state(1, 3), state(8, 3), radius=0.1)
    assert result.termination_reason == "CENSORED_WALL_CLOCK"
