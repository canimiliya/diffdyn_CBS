import pytest
import torch

from scripts.run_r0_1_anchor_oracle import build_scenarios, run_oracle
from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import State2D
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import MotionPrimitiveAStar, MotionPrimitiveAStarConfig


def make_planner(
    *, dt: float = 0.5, vmax: float | None = 1.5, amax: float | None = 1.0
) -> MotionPrimitiveAStar:
    dynamics = DifferentiableDoubleIntegrator(dt, vmax=vmax, amax=amax)
    return MotionPrimitiveAStar(
        dynamics=dynamics,
        primitive_library=FixedMotionPrimitiveLibrary(
            amax=1.0, acceleration_levels=1, primitive_steps=2
        ),
        static_collision_checker=StaticCollisionChecker(
            OccupancyGridSDF(torch.zeros((12, 20), dtype=torch.bool), 0.5)
        ),
        space_time_collision_checker=SpaceTimeCollisionChecker(),
        config=MotionPrimitiveAStarConfig(
            position_resolution=0.125,
            velocity_resolution=0.25,
            goal_position_tolerance=0.13,
            goal_velocity_tolerance=0.13,
            max_expansions=100,
            max_time_steps=8,
        ),
    )


@pytest.mark.parametrize(
    "current",
    [
        State2D(2.13, 2.0, 0.0, 0.0, 0),
        State2D(2.0, 2.0, 0.13, 0.0, 0),
        State2D(2.09, 2.09, 0.09, 0.09, 0),
    ],
)
def test_anchor_is_zero_inside_goal_region(current: State2D) -> None:
    planner = make_planner()
    goal = State2D(2.0, 2.0, 0.0, 0.0, 0)

    assert planner._goal_reached(current, goal)
    assert planner._heuristic(current, goal) == pytest.approx(0.0)


def test_anchor_uses_residual_position_and_velocity_distances() -> None:
    planner = make_planner()
    goal = State2D(2.0, 2.0, 0.0, 0.0, 0)
    current = State2D(2.5, 2.0, 0.5, 0.0, 0)

    expected = max((0.5 - 0.13) / 1.5, (0.5 - 0.13) / 1.0)
    assert planner._heuristic(current, goal) == pytest.approx(expected)


def test_anchor_time_units_do_not_depend_on_dynamics_dt() -> None:
    goal = State2D(2.0, 2.0, 0.0, 0.0, 0)
    current = State2D(2.5, 2.0, 0.5, 0.0, 0)

    assert make_planner(dt=0.25)._heuristic(current, goal) == pytest.approx(
        make_planner(dt=0.5)._heuristic(current, goal)
    )


def test_position_bound_matches_discrete_unclipped_position_update() -> None:
    planner = make_planner()
    start = State2D(2.0, 2.0, 1.4, 0.0, 0)
    goal = State2D(3.7, 2.0, 1.5, 0.0, 0)
    action = planner.primitive_library.primitives[-1]
    state0 = torch.tensor([[start.px, start.py, start.vx, start.vy]], dtype=torch.float64)
    actions = torch.tensor(
        [[[control.ax, control.ay] for control in action.controls]], dtype=torch.float64
    )
    endpoint = planner.dynamics.rollout(state0, actions)[0, -1]

    assert endpoint.tolist() == pytest.approx([3.7, 2.0, 1.5, 0.0])
    assert planner._goal_reached(
        State2D(*[float(value) for value in endpoint], t=2), goal
    )
    assert planner._heuristic(start, goal) <= planner.primitive_library.primitive_steps * planner.dynamics.dt


def test_anchor_is_finite_and_conservative_without_finite_dynamics_bounds() -> None:
    planner = make_planner(vmax=None, amax=None)
    state = State2D(5.0, 2.0, 1.0, 0.0, 0)
    goal = State2D(2.0, 2.0, 0.0, 0.0, 0)

    assert planner._heuristic(state, goal) == pytest.approx(0.87)


def test_frozen_five_primitive_oracle_has_no_anchor_overestimate() -> None:
    summary, failures = run_oracle()

    assert len(build_scenarios()) == 16
    assert summary["primitive_count"] == 5
    assert summary["checked_states"] > 0
    assert summary["finite_cost_states"] > 0
    assert summary["infeasible_states"] > 0
    assert summary["violations"] == 0
    assert summary["max_overestimate"] <= summary["tolerance"]
    assert failures == []
