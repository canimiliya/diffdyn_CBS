from dataclasses import replace

import pytest

from diffguide_cbs.search import (
    FocalStrategy,
    MotionPrimitiveAStar,
    SearchMode,
)
from test_motion_primitive_astar import planner, state


def focal_planner(
    strategy: FocalStrategy,
    *,
    weight: float = 1.2,
    random_seed: int | None = 17,
) -> MotionPrimitiveAStar:
    base = planner()
    return MotionPrimitiveAStar(
        dynamics=base.dynamics,
        primitive_library=base.primitive_library,
        static_collision_checker=base.static_collision_checker,
        space_time_collision_checker=base.space_time_collision_checker,
        config=replace(
            base.config,
            search_mode=SearchMode.FOCAL,
            focal_weight=weight,
            focal_strategy=strategy,
            focal_random_seed=random_seed if strategy is FocalStrategy.RANDOM else None,
        ),
    )


@pytest.mark.parametrize(
    "strategy",
    [
        FocalStrategy.FIFO,
        FocalStrategy.RANDOM,
        FocalStrategy.GEOMETRY,
        FocalStrategy.CONSTRAINT_RISK,
    ],
)
def test_all_v1_1_control_groups_run_without_membership_or_network_violations(
    strategy: FocalStrategy,
) -> None:
    result = focal_planner(strategy).plan(state(1, 3), state(3, 3), radius=0.1)
    assert result.success
    assert result.search_mode == "focal"
    assert result.focal_rebuilds == len(result.focal_sizes)
    assert result.focal_membership_violations == 0
    assert result.network_calls == 0
    assert result.collision_checks > 0
    assert result.hard_constraint_checks > 0
    assert all(
        record["selected"]["f_A"] <= record["threshold"] + record["epsilon_F"]
        for record in result.focal_trace
    )


def test_anchor_compatible_w1_matches_anchor_step_by_step() -> None:
    base = planner()
    anchor = base.plan(state(1, 3), state(3, 3), radius=0.1)
    compatible = focal_planner(
        FocalStrategy.ANCHOR_COMPATIBLE,
        weight=1.0,
    ).plan(state(1, 3), state(3, 3), radius=0.1)
    assert compatible.success == anchor.success
    assert compatible.termination_reason == anchor.termination_reason
    assert compatible.trajectory == anchor.trajectory
    assert compatible.solution_cost == anchor.solution_cost
    assert compatible.expansions == anchor.expansions
    assert compatible.collision_checks == anchor.collision_checks
    assert compatible.pop_sequence == anchor.pop_sequence
    assert compatible.focal_membership_violations == 0


def test_random_repeats_pop_sequence_with_same_seed() -> None:
    first = focal_planner(FocalStrategy.RANDOM, random_seed=31).plan(
        state(1, 3), state(5, 3), radius=0.1
    )
    second = focal_planner(FocalStrategy.RANDOM, random_seed=31).plan(
        state(1, 3), state(5, 3), radius=0.1
    )
    other = focal_planner(FocalStrategy.RANDOM, random_seed=32).plan(
        state(1, 3), state(5, 3), radius=0.1
    )
    assert first.pop_sequence == second.pop_sequence
    assert first.pop_sequence != other.pop_sequence


def test_task_hash_is_shared_but_run_configuration_hash_is_distinct() -> None:
    anchor = planner().plan(state(1, 3), state(3, 3), radius=0.1)
    focal = focal_planner(FocalStrategy.FIFO).plan(state(1, 3), state(3, 3), radius=0.1)
    assert anchor.task_definition_hash == focal.task_definition_hash
    assert anchor.run_configuration_hash != focal.run_configuration_hash


def test_focal_configuration_fails_fast_for_incompatible_values() -> None:
    base = planner()
    with pytest.raises(ValueError, match="heuristic_weight"):
        replace(base.config, search_mode="focal", heuristic_weight=2.0)
    with pytest.raises(ValueError, match="random_seed"):
        replace(base.config, search_mode="focal", focal_strategy="random")
    with pytest.raises(ValueError, match="Anchor mode"):
        replace(base.config, search_mode="anchor", focal_strategy="geometry")
