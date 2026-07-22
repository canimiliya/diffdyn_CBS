import math

import pytest
import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import SpaceTimeConstraint, State2D, Trajectory
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import (
    MotionPrimitiveAStar,
    MotionPrimitiveAStarConfig,
    MotionPrimitiveAStarResult,
)
from diffguide_cbs.search.motion_primitive_astar import _state_key


def state(x: float, y: float, vx: float = 0, vy: float = 0, t: int = 0) -> State2D:
    return State2D(x, y, vx, vy, t)


def planner(
    occupancy: torch.Tensor | None = None,
    *,
    max_expansions: int = 5000,
    max_time_steps: int = 20,
    levels: int = 1,
) -> MotionPrimitiveAStar:
    if occupancy is None:
        occupancy = torch.zeros((12, 20), dtype=torch.bool)
    dynamics = DifferentiableDoubleIntegrator(dt=0.5, vmax=1.5, amax=1.0)
    return MotionPrimitiveAStar(
        dynamics=dynamics,
        primitive_library=FixedMotionPrimitiveLibrary(
            amax=1, acceleration_levels=levels, primitive_steps=2
        ),
        static_collision_checker=StaticCollisionChecker(OccupancyGridSDF(occupancy, 0.5)),
        space_time_collision_checker=SpaceTimeCollisionChecker(),
        config=MotionPrimitiveAStarConfig(
            position_resolution=0.125,
            velocity_resolution=0.25,
            goal_position_tolerance=0.13,
            goal_velocity_tolerance=0.13,
            max_expansions=max_expansions,
            max_time_steps=max_time_steps,
        ),
    )


def test_config_constructs_and_validates_every_field() -> None:
    config = MotionPrimitiveAStarConfig(0.1, 0.2, 0, 0, 1, 2)
    assert config.heuristic_weight == 1
    cases = [
        ("position_resolution", 0), ("velocity_resolution", float("nan")),
        ("goal_position_tolerance", -1), ("goal_velocity_tolerance", True),
        ("max_expansions", 0), ("max_time_steps", 1.5),
        ("heuristic_weight", -0.1),
    ]
    values = dict(
        position_resolution=0.1, velocity_resolution=0.1,
        goal_position_tolerance=0.1, goal_velocity_tolerance=0.1,
        max_expansions=1, max_time_steps=1, heuristic_weight=1,
    )
    for name, value in cases:
        with pytest.raises((TypeError, ValueError), match=name):
            MotionPrimitiveAStarConfig(**{**values, name: value})


def test_result_success_and_failure_invariants() -> None:
    trajectory = Trajectory([state(1, 1)], [], 0)
    success = MotionPrimitiveAStarResult(
        True, trajectory, 1, 0, 0, 0, 1, 0.01, 0, "start_already_at_goal"
    )
    assert success.solution_cost == 0
    failure = MotionPrimitiveAStarResult(
        False, None, 1, 5, 0, 0, 1, 0.01, None, "open_exhausted"
    )
    assert failure.trajectory is None
    with pytest.raises(ValueError, match="trajectory"):
        MotionPrimitiveAStarResult(True, None, 0, 0, 0, 0, 0, 0, 0, "goal_reached")
    with pytest.raises(ValueError, match="must not"):
        MotionPrimitiveAStarResult(False, trajectory, 0, 0, 0, 0, 0, 0, 0, "open_exhausted")


def test_constructor_dependency_types_and_amax_compatibility() -> None:
    valid = planner()
    kwargs = dict(
        dynamics=valid.dynamics,
        primitive_library=valid.primitive_library,
        static_collision_checker=valid.static_collision_checker,
        space_time_collision_checker=valid.space_time_collision_checker,
        config=valid.config,
    )
    for name in kwargs:
        with pytest.raises(TypeError, match=name):
            MotionPrimitiveAStar(**{**kwargs, name: object()})
    kwargs["primitive_library"] = FixedMotionPrimitiveLibrary(
        amax=2, acceleration_levels=1, primitive_steps=2
    )
    with pytest.raises(ValueError, match="amax"):
        MotionPrimitiveAStar(**kwargs)


def test_state_key_rounds_half_away_from_zero_and_keeps_time_velocity() -> None:
    key = lambda item: _state_key(
        item, position_resolution=1, velocity_resolution=0.5
    )
    assert key(state(0.5, -0.5, 0.25, -0.25, 3)) == (1, -1, 1, -1, 3)
    assert key(state(0.49, -0.49, 0.24, -0.24, 3)) == (0, 0, 0, 0, 3)
    assert key(state(0.1, 0.1, 0, 0, 3)) == key(state(0.2, 0.2, 0, 0, 3))
    assert key(state(0, 0, 0, 0, 3)) != key(state(0, 0, 0, 0, 4))
    assert key(state(0, 0, 0, 0, 3)) != key(state(0, 0, 0.5, 0, 3))


def assert_success_invariants(
    search: MotionPrimitiveAStar,
    result: MotionPrimitiveAStarResult,
    start: State2D,
    goal: State2D,
    constraints: tuple[SpaceTimeConstraint, ...] = (),
) -> None:
    assert result.success and result.trajectory is not None
    trajectory = result.trajectory
    assert len(trajectory.states) == len(trajectory.controls) + 1
    assert trajectory.start == start
    assert all(b.t - a.t == 1 for a, b in zip(trajectory.states, trajectory.states[1:]))
    assert math.hypot(trajectory.end.px - goal.px, trajectory.end.py - goal.py) <= 0.13
    assert math.hypot(trajectory.end.vx - goal.vx, trajectory.end.vy - goal.vy) <= 0.13
    assert trajectory.cost == pytest.approx(len(trajectory.controls) * search.dynamics.dt)
    assert all(math.hypot(c.ax, c.ay) <= 1 + 1e-12 for c in trajectory.controls)
    assert all(math.hypot(s.vx, s.vy) <= 1.5 + 1e-12 for s in trajectory.states[1:])
    assert search.static_collision_checker.trajectory_static_valid(
        trajectory, radius=0.1
    )
    assert search.space_time_collision_checker.trajectory_constraints_valid(
        trajectory, constraints
    )
    initial = torch.tensor([[start.px, start.py, start.vx, start.vy]], dtype=torch.float64)
    actions = torch.tensor(
        [[[c.ax, c.ay] for c in trajectory.controls]], dtype=torch.float64
    )
    replay = search.dynamics.rollout(initial, actions)[0]
    expected = torch.tensor(
        [[s.px, s.py, s.vx, s.vy] for s in trajectory.states], dtype=torch.float64
    )
    torch.testing.assert_close(replay, expected)


def test_open_map_success_is_valid_and_deterministic() -> None:
    search = planner()
    start, goal = state(1, 3), state(3, 3, t=99)
    first = search.plan(start, goal, radius=0.1)
    second = search.plan(start, goal, radius=0.1)
    assert_success_invariants(search, first, start, goal)
    assert first.termination_reason == "goal_reached"
    assert first.expansions > 0
    assert first.generated >= len(search.primitive_library)
    assert first.generated == (first.expansions - 1) * len(search.primitive_library)
    assert (
        first.success, first.termination_reason, first.trajectory.states,
        first.trajectory.controls, first.expansions, first.generated,
        first.accepted, first.solution_cost,
    ) == (
        second.success, second.termination_reason, second.trajectory.states,
        second.trajectory.controls, second.expansions, second.generated,
        second.accepted, second.solution_cost,
    )


def test_start_already_at_goal_and_future_constraint_does_not_false_succeed() -> None:
    search = planner(max_expansions=1)
    start = goal = state(2, 2)
    immediate = search.plan(start, goal, radius=0.1)
    assert immediate.success
    assert immediate.termination_reason == "start_already_at_goal"
    assert len(immediate.trajectory.controls) == 0  # type: ignore[union-attr]
    future = (SpaceTimeConstraint(0, 2, 2, 0.2, 2, 4),)
    blocked = search.plan(start, goal, constraints=future, radius=0.1)
    assert not blocked.success
    assert blocked.termination_reason == "CENSORED_MAX_EXPANSIONS"


def test_incremental_future_constraint_allows_search_to_leave_current_node() -> None:
    search = planner()
    start, goal = state(1, 3), state(3, 3)
    future_at_start = (SpaceTimeConstraint(0, 1.5, 3, 0.1, 3, 4),)
    result = search.plan(start, goal, constraints=future_at_start, radius=0.1)
    assert_success_invariants(search, result, start, goal, future_at_start)


def test_expansion_and_time_limits_stop_deterministically() -> None:
    start, goal = state(1, 3), state(8, 3)
    limited = planner(max_expansions=1).plan(start, goal, radius=0.1)
    assert not limited.success and limited.termination_reason == "CENSORED_MAX_EXPANSIONS"
    assert limited.expansions == 1 and limited.generated == 0
    horizon = planner(max_time_steps=1).plan(start, goal, radius=0.1)
    assert not horizon.success
    assert horizon.termination_reason == "time_horizon_exhausted"
    assert horizon.generated == len(planner(max_time_steps=1).primitive_library)


@pytest.mark.parametrize("name", ["radius", "safety_margin"])
@pytest.mark.parametrize("value", [-1, float("nan"), True])
def test_plan_rejects_invalid_query_values(name: str, value: object) -> None:
    kwargs = dict(radius=0.1, safety_margin=0.0)
    kwargs[name] = value
    with pytest.raises((TypeError, ValueError), match=name):
        planner().plan(state(1, 1), state(2, 1), **kwargs)  # type: ignore[arg-type]


def test_plan_rejects_invalid_types_and_constraints() -> None:
    search = planner()
    with pytest.raises(TypeError, match="start"):
        search.plan(object(), state(2, 1), radius=0.1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="goal"):
        search.plan(state(1, 1), object(), radius=0.1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="constraints"):
        search.plan(state(1, 1), state(2, 1), constraints=[object()], radius=0.1)  # type: ignore[list-item]


def test_invalid_start_and_goal_return_without_expansion() -> None:
    occupancy = torch.zeros((12, 20), dtype=torch.bool)
    occupancy[4, 4] = True
    search = planner(occupancy)
    for start, goal, reason in [
        (state(2.25, 2.25), state(4, 2), "invalid_start"),
        (state(0.1, 2), state(4, 2), "invalid_start"),
        (state(1, 2), state(2.25, 2.25), "invalid_goal"),
        (state(1, 2), state(9.9, 2), "invalid_goal"),
    ]:
        result = search.plan(start, goal, radius=0.1)
        assert not result.success and result.termination_reason == reason
        assert result.expansions == 0 and result.trajectory is None


def test_wall_with_gap_requires_and_finds_continuous_detour() -> None:
    occupancy = torch.zeros((12, 20), dtype=torch.bool)
    occupancy[3:9, 6] = True
    search = planner(occupancy)
    start, goal = state(1, 3), state(5, 3)
    result = search.plan(start, goal, radius=0.1)
    assert_success_invariants(search, result, start, goal)
    assert any(item.py < 1.5 for item in result.trajectory.states)  # type: ignore[union-attr]
    assert not search.static_collision_checker.segment_static_valid(
        start, goal, radius=0.1
    )


def test_fully_blocked_map_fails_with_finite_limit() -> None:
    occupancy = torch.zeros((12, 20), dtype=torch.bool)
    occupancy[:, 6] = True
    search = planner(occupancy, max_expansions=1000)
    result = search.plan(state(1, 3), state(5, 3), radius=0.1)
    assert not result.success
    assert result.trajectory is None
    assert result.termination_reason in {"open_exhausted", "CENSORED_MAX_EXPANSIONS"}
    assert result.expansions <= 1000


def test_space_time_constraint_blocks_direct_path_but_allows_delay() -> None:
    search = planner()
    start, goal = state(1, 3), state(3, 3)
    unconstrained = search.plan(start, goal, radius=0.1)
    constraint = (SpaceTimeConstraint(0, 2, 3, 0.2, 3, 3),)
    constrained = search.plan(start, goal, constraints=constraint, radius=0.1)
    assert_success_invariants(search, unconstrained, start, goal)
    assert_success_invariants(search, constrained, start, goal, constraint)
    assert constrained.solution_cost > unconstrained.solution_cost  # type: ignore[operator]
