"""Single-robot PPO environment over existing task and collision contracts."""

from __future__ import annotations

import math
from dataclasses import dataclass

import torch

from diffguide_cbs.collision import SpaceTimeCollisionChecker, StaticCollisionChecker
from diffguide_cbs.core import Control2D, State2D, Trajectory
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import PolicyObservationBuilder, PolicyObservationSpec
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.tasksets import APGMapSpec, APGTask


@dataclass(frozen=True)
class PPORewardConfig:
    position_progress_weight: float = 2.
    velocity_progress_weight: float = .5
    goal_bonus: float = 10.
    static_collision_penalty: float = 10.
    spacetime_collision_penalty: float = 10.
    control_penalty_weight: float = .01
    step_penalty: float = .01
    dynamics_violation_penalty: float = 10.

    def __post_init__(self):
        if any(not math.isfinite(value) or value < 0 for value in self.__dict__.values()):
            raise ValueError("reward values must be finite and non-negative")


class PPOPrimitiveEnv:
    def __init__(self, map_spec: APGMapSpec, task: APGTask, *,
                 max_decisions=16, reward_config=PPORewardConfig()):
        self.map_spec = map_spec; self.task = task
        self.max_decisions = max_decisions; self.reward_config = reward_config
        self.dynamics = DifferentiableDoubleIntegrator(.5, vmax=1.5, amax=1.)
        self.library = FixedMotionPrimitiveLibrary(
            amax=1., acceleration_levels=1, primitive_steps=2)
        sdf = OccupancyGridSDF(map_spec.occupancy_tensor(), map_spec.resolution,
            origin_x=map_spec.origin_x, origin_y=map_spec.origin_y)
        self.builder = PolicyObservationBuilder(
            map_sdf=sdf, spec=PolicyObservationSpec(2, .5))
        self.static = StaticCollisionChecker(sdf)
        self.spacetime = SpaceTimeCollisionChecker()
        self.reset(task)

    def reset(self, task=None):
        if task is not None:
            if task.map_id != self.map_spec.map_id:
                raise ValueError("task map mismatch")
            self.task = task
        self.state = self.task.start; self.decisions = 0
        self.states = [self.state]; self.controls = []
        self.initial_position_error = max(math.hypot(
            self.state.px-self.task.goal.px, self.state.py-self.task.goal.py), 1.)
        return self.observation()

    def observation(self):
        return self.builder.build(
            (self.state,), (self.task.goal,), (self.task.constraints,),
            robot_radius=self.task.robot_radius,
            safety_margin=self.task.safety_margin).flatten()[0]

    def step(self, action: int):
        if isinstance(action, bool) or not isinstance(action, int) or not 0 <= action < 5:
            raise ValueError("action outside [0,4]")
        controls_t = self.library.to_action_tensor()[action]
        current = torch.tensor([[self.state.px, self.state.py,
                                 self.state.vx, self.state.vy]])
        propagated = self.dynamics.rollout(current, controls_t.unsqueeze(0))[0]
        local_states = tuple(State2D(*values, self.state.t + index)
                             for index, values in enumerate(propagated.tolist()))
        controls = tuple(Control2D(*values) for values in controls_t.tolist())
        local = Trajectory(local_states, controls, 2 * self.dynamics.dt)
        static_bad = not self.static.trajectory_static_valid(
            local, radius=self.task.robot_radius,
            safety_margin=self.task.safety_margin)
        spacetime_bad = not all(
            self.spacetime.segment_constraints_valid(start, end, self.task.constraints)
            for start, end in zip(local.states, local.states[1:]))
        finite = bool(torch.isfinite(propagated).all())
        dynamics_bad = not finite or any(
            math.hypot(state.vx, state.vy) > 1.5 + 1e-6 for state in local_states)
        old_p = math.hypot(self.state.px-self.task.goal.px,
                           self.state.py-self.task.goal.py)
        old_v = math.hypot(self.state.vx-self.task.goal.vx,
                           self.state.vy-self.task.goal.vy)
        self.state = local_states[-1]; self.decisions += 1
        self.states.extend(local_states[1:]); self.controls.extend(controls)
        new_p = math.hypot(self.state.px-self.task.goal.px,
                           self.state.py-self.task.goal.py)
        new_v = math.hypot(self.state.vx-self.task.goal.vx,
                           self.state.vy-self.task.goal.vy)
        goal = new_p <= .250001 and new_v <= .250001
        if goal and not (static_bad or spacetime_bad or dynamics_bad):
            full = Trajectory(tuple(self.states), tuple(self.controls),
                              len(self.controls)*self.dynamics.dt)
            spacetime_bad = not self.spacetime.trajectory_constraints_valid(
                full, self.task.constraints)
            goal = not spacetime_bad
        control_cost = float(controls_t.square().sum(dim=-1).mean())
        reward = (self.reward_config.position_progress_weight *
                  (old_p-new_p)/self.initial_position_error
                  + self.reward_config.velocity_progress_weight *
                  (old_v-new_v)/1.5
                  - self.reward_config.control_penalty_weight*control_cost
                  - self.reward_config.step_penalty)
        reason = "continue"
        if dynamics_bad:
            reward -= self.reward_config.dynamics_violation_penalty; reason = "dynamics"
        elif static_bad:
            reward -= self.reward_config.static_collision_penalty; reason = "static"
        elif spacetime_bad:
            reward -= self.reward_config.spacetime_collision_penalty; reason = "spacetime"
        elif goal:
            reward += self.reward_config.goal_bonus; reason = "goal"
        terminated = reason != "continue"
        truncated = self.decisions >= self.max_decisions and not terminated
        return self.observation(), reward, terminated, truncated, {
            "reason": reason, "goal_reached": goal, "static_violation": static_bad,
            "spacetime_violation": spacetime_bad,
            "dynamics_violation": dynamics_bad,
            "position_error": new_p, "velocity_error": new_v,
            "trajectory": Trajectory(tuple(self.states), tuple(self.controls),
                                     len(self.controls)*self.dynamics.dt)}
