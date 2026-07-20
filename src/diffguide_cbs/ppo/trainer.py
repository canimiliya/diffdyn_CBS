"""Deterministic CPU PPO training and evaluation."""

from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass

import torch

from diffguide_cbs.tasksets import APGMapSpec, APGTask

from .buffer import PPORolloutBuffer
from .env import PPOPrimitiveEnv, PPORewardConfig
from .models import PPOActor, PPOCritic
from .objective import ppo_objective


@dataclass(frozen=True)
class PPOConfig:
    candidate_id: str
    learning_rate: float
    entropy_coef: float
    gamma: float = .99
    gae_lambda: float = .95
    clip_range: float = .2
    value_coef: float = .5
    update_epochs: int = 4
    minibatch_size: int = 64
    num_envs: int = 16
    rollout_decisions_per_env: int = 16
    max_grad_norm: float = 1.
    total_updates: int = 1000
    seed: int = 20601

    def __post_init__(self):
        if self.candidate_id not in ("p1", "p2", "p3"):
            raise ValueError("unknown candidate")
        if not (0 < self.gamma <= 1) or not (0 <= self.gae_lambda <= 1):
            raise ValueError("invalid gamma or gae_lambda")
        if any(value <= 0 for value in (
            self.learning_rate, self.clip_range, self.update_epochs,
            self.minibatch_size, self.num_envs, self.rollout_decisions_per_env,
            self.max_grad_norm, self.total_updates)):
            raise ValueError("positive PPO config value required")
        if self.entropy_coef < 0 or self.value_coef < 0:
            raise ValueError("loss coefficients must be non-negative")
        if self.rollout_size < self.minibatch_size or \
                self.rollout_size % self.minibatch_size:
            raise ValueError("rollout size must be divisible by minibatch size")

    @property
    def rollout_size(self):
        return self.num_envs * self.rollout_decisions_per_env

    def horizon(self, update):
        return 2 if update < 50 else 4 if update < 100 else 8 if update < 250 else 16


def _norm(parameters):
    values = [parameter.grad for parameter in parameters if parameter.grad is not None]
    return float(torch.linalg.vector_norm(torch.stack([
        torch.linalg.vector_norm(value) for value in values]))) if values else 0.


def evaluate_policy(actor, tasks, maps, *, horizon=16):
    rows = []
    actor.eval()
    with torch.no_grad():
        for task in tasks:
            env = PPOPrimitiveEnv(maps[task.map_id], task, max_decisions=horizon)
            observation = env.reset(); total = 0.; length = 0
            while True:
                action = int(actor.deterministic_action(observation[None])[0])
                observation, reward, terminated, truncated, info = env.step(action)
                total += reward; length += 1
                if terminated or truncated:
                    rows.append({"task_id": task.task_id, "family": task.family.value,
                        "success": info["reason"] == "goal",
                        "goal_reached": info["goal_reached"],
                        "static_violation": info["static_violation"],
                        "spacetime_violation": info["spacetime_violation"],
                        "dynamics_violation": info["dynamics_violation"],
                        "return": total, "episode_length": length,
                        "terminal_position_error": info["position_error"],
                        "terminal_velocity_error": info["velocity_error"]})
                    break
    count = len(rows)
    rate = lambda key: sum(bool(row[key]) for row in rows) / count
    families = sorted({row["family"] for row in rows})
    return {"count": count, "success_rate": rate("success"),
        "goal_reach_rate": rate("goal_reached"),
        "static_violation_rate": rate("static_violation"),
        "spacetime_violation_rate": rate("spacetime_violation"),
        "dynamics_violation_rate": rate("dynamics_violation"),
        "any_safety_violation_rate": sum(
            row["static_violation"] or row["spacetime_violation"]
            or row["dynamics_violation"] for row in rows)/count,
        "mean_return": sum(row["return"] for row in rows)/count,
        "mean_episode_length": sum(row["episode_length"] for row in rows)/count,
        "terminal_position_error_mean": sum(
            row["terminal_position_error"] for row in rows)/count,
        "terminal_velocity_error_mean": sum(
            row["terminal_velocity_error"] for row in rows)/count,
        "family_metrics": {family: {"success_rate": sum(
            row["success"] for row in rows if row["family"] == family) /
            sum(row["family"] == family for row in rows)}
            for family in families}, "rows": rows}


class PPOTrainer:
    def __init__(self, config, train_tasks, validation_tasks, maps,
                 reward_config=PPORewardConfig()):
        self.config = config; self.train_tasks = tuple(train_tasks)
        self.validation_tasks = tuple(validation_tasks); self.maps = maps
        self.reward_config = reward_config
        random.seed(config.seed); torch.manual_seed(config.seed)
        self.actor = PPOActor(); self.critic = PPOCritic()
        self.optimizer = torch.optim.Adam(
            (*self.actor.parameters(), *self.critic.parameters()),
            lr=config.learning_rate, eps=1e-5)
        self.rng = random.Random(config.seed)
        self.order = list(range(len(self.train_tasks))); self.rng.shuffle(self.order)
        self.cursor = 0; self.episode_id = 0
        self.envs = [self._new_env(config.horizon(0)) for _ in range(config.num_envs)]

    def _next_task(self):
        if self.cursor == len(self.order):
            self.rng.shuffle(self.order); self.cursor = 0
        task = self.train_tasks[self.order[self.cursor]]; self.cursor += 1
        return task

    def _new_env(self, horizon):
        task = self._next_task()
        return PPOPrimitiveEnv(self.maps[task.map_id], task,
            max_decisions=horizon, reward_config=self.reward_config)

    def update(self, update):
        horizon = self.config.horizon(update)
        for env in self.envs:
            env.max_decisions = horizon
        buffer = PPORolloutBuffer()
        for _ in range(self.config.rollout_decisions_per_env):
            observations = torch.stack([env.observation() for env in self.envs])
            with torch.no_grad():
                logits = self.actor(observations)
                distribution = torch.distributions.Categorical(logits=logits)
                actions = distribution.sample()
                log_probs = distribution.log_prob(actions)
                values = self.critic(observations)
            for index, env in enumerate(self.envs):
                task = env.task
                next_obs, reward, terminated, truncated, _ = env.step(int(actions[index]))
                with torch.no_grad():
                    next_value = float(self.critic(next_obs[None])[0])
                buffer.add(observations[index], int(actions[index]), log_probs[index],
                    reward, values[index], next_value, terminated, truncated,
                    task.task_id, task.family.value, self.episode_id)
                if terminated or truncated:
                    self.episode_id += 1
                    self.envs[index] = self._new_env(horizon)
        data = buffer.tensors(self.config.gamma, self.config.gae_lambda)
        metrics = []
        generator = torch.Generator().manual_seed(self.config.seed * 10000 + update)
        for _ in range(self.config.update_epochs):
            order = torch.randperm(self.config.rollout_size, generator=generator)
            for start in range(0, len(order), self.config.minibatch_size):
                ids = order[start:start+self.config.minibatch_size]
                distribution = torch.distributions.Categorical(
                    logits=self.actor(data["observations"][ids]))
                new_log = distribution.log_prob(data["actions"][ids])
                values = self.critic(data["observations"][ids])
                total, row = ppo_objective(new_log, data["old_log_probs"][ids],
                    data["advantages"][ids], values, data["returns"][ids],
                    distribution.entropy(), clip_range=self.config.clip_range,
                    value_coef=self.config.value_coef,
                    entropy_coef=self.config.entropy_coef)
                self.optimizer.zero_grad(); total.backward()
                actor_norm = _norm(self.actor.parameters())
                critic_norm = _norm(self.critic.parameters())
                combined = math.hypot(actor_norm, critic_norm)
                torch.nn.utils.clip_grad_norm_(
                    (*self.actor.parameters(), *self.critic.parameters()),
                    self.config.max_grad_norm)
                self.optimizer.step()
                metrics.append({**row, "actor_grad_norm": actor_norm,
                    "critic_grad_norm": critic_norm, "combined_grad_norm": combined,
                    "clip_coefficient": min(1., self.config.max_grad_norm/combined)
                    if combined else 1.})
        result = {key: sum(row[key] for row in metrics)/len(metrics)
                  for key in metrics[0]}
        result.update({"update": update+1, "horizon": horizon,
                       "environment_transitions": self.config.rollout_size,
                       "optimizer_steps": len(metrics)})
        buffer.clear()
        return result
