import math

import pytest
import torch

from scripts.run_r0_1_anchor_oracle import (
    STRATA,
    _state_key,
    run_oracle,
)
from diffguide_cbs.core import State2D
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary

from test_r0_1_anchor_heuristic import make_planner


def test_one_step_l2_bounds_cover_boundary_velocity_enumeration() -> None:
    planner = make_planner()
    vmax = planner.dynamics.vmax
    acceleration_bound = planner.primitive_library.amax
    assert vmax is not None
    position_bound = vmax + 0.5 * acceleration_bound * planner.dynamics.dt
    velocity_bound = acceleration_bound
    maximum_position_rate = 0.0
    maximum_velocity_rate = 0.0
    velocities = [(0.0, 0.0)]
    velocities.extend(
        (
            vmax * math.cos(index * math.pi / 32),
            vmax * math.sin(index * math.pi / 32),
        )
        for index in range(64)
    )
    for vx, vy in velocities:
        state = torch.tensor([[0.0, 0.0, vx, vy]], dtype=torch.float64)
        for primitive in planner.primitive_library.primitives:
            actions = torch.tensor(
                [[[control.ax, control.ay] for control in primitive.controls]],
                dtype=torch.float64,
            )
            endpoint = planner.dynamics.rollout(state, actions)[0, 1]
            position_rate = math.hypot(float(endpoint[0]), float(endpoint[1])) / planner.dynamics.dt
            velocity_rate = math.hypot(
                float(endpoint[2]) - vx, float(endpoint[3]) - vy
            ) / planner.dynamics.dt
            maximum_position_rate = max(maximum_position_rate, position_rate)
            maximum_velocity_rate = max(maximum_velocity_rate, velocity_rate)
    assert maximum_position_rate <= position_bound + 1e-12
    assert maximum_velocity_rate <= velocity_bound + 1e-12
    assert maximum_position_rate == pytest.approx(position_bound)
    assert maximum_velocity_rate == pytest.approx(velocity_bound)


def test_diagonal_controls_use_euclidean_acceleration_norm() -> None:
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=2, primitive_steps=2
    )
    diagonal_controls = [
        control
        for primitive in library.primitives
        for control in primitive.controls
        if control.ax != 0.0 and control.ay != 0.0
    ]
    assert diagonal_controls
    assert all(math.hypot(control.ax, control.ay) <= library.amax + 1e-12 for control in diagonal_controls)
    assert any(math.hypot(control.ax, control.ay) < abs(control.ax) + abs(control.ay) for control in diagonal_controls)


def test_velocity_clipping_occurs_after_position_integration() -> None:
    planner = make_planner()
    state = torch.tensor([[0.0, 0.0, 1.5, 0.0]], dtype=torch.float64)
    action = torch.tensor([[[1.0, 0.0], [1.0, 0.0]]], dtype=torch.float64)
    endpoint = planner.dynamics.rollout(state, action)[0, 1]
    assert endpoint.tolist() == pytest.approx([0.875, 0.0, 1.5, 0.0])
    assert math.hypot(float(endpoint[0]), float(endpoint[1])) / 0.5 <= 1.75 + 1e-12


def test_quantization_boundary_does_not_change_raw_goal_semantics() -> None:
    planner = make_planner()
    goal = State2D(2.0, 2.0, 0.0, 0.0, 0)
    inside = State2D(2.13, 2.0, 0.0, 0.0, 0)
    outside = State2D(2.131, 2.0, 0.0, 0.0, 0)
    boundary_positive = State2D(0.0625, 0.0, 0.0, 0.0, 0)
    boundary_negative = State2D(-0.0625, 0.0, 0.0, 0.0, 0)
    assert planner._goal_reached(inside, goal)
    assert not planner._goal_reached(outside, goal)
    assert planner._heuristic(inside, goal) == pytest.approx(0.0)
    assert planner._heuristic(outside, goal) > 0.0
    assert planner._key(boundary_positive) == _state_key(boundary_positive)
    assert planner._key(boundary_negative) == _state_key(boundary_negative)
    assert planner._key(boundary_positive)[0] == 1
    assert planner._key(boundary_negative)[0] == -1


def test_initial_speed_outside_limit_keeps_anchor_conservative() -> None:
    planner = make_planner()
    start = State2D(0.0, 2.0, 10.0, 0.0, 0)
    goal = State2D(5.75, 2.0, 1.5, 0.0, 0)
    assert planner._heuristic(start, goal) <= 1.0


def test_expanded_oracle_coverage_and_full_finite_state_admissibility() -> None:
    summary, failures = run_oracle()
    assert summary["finite_cost_states"] >= 500
    assert summary["finite_non_goal_states"] >= 500
    assert all(summary["coverage_by_stratum"][name] >= 20 for name in STRATA)
    assert summary["violations"] == 0
    assert summary["max_overestimate"] <= summary["tolerance"]
    assert summary["min_slack"] >= -summary["tolerance"]
    assert failures == []
