"""On-policy rollout storage and generalized advantage estimation."""

from __future__ import annotations

from dataclasses import dataclass, field

import torch


def compute_gae(rewards, values, next_values, terminated, truncated,
                gamma=.99, gae_lambda=.95):
    tensors = (rewards, values, next_values, terminated, truncated)
    if len({len(value) for value in tensors}) != 1:
        raise ValueError("GAE fields must have equal lengths")
    advantages = torch.zeros_like(rewards)
    following = rewards.new_zeros(())
    for index in range(len(rewards) - 1, -1, -1):
        bootstrap = 1. - terminated[index].float()
        delta = rewards[index] + gamma * bootstrap * next_values[index] - values[index]
        recurse = 1. - (terminated[index] | truncated[index]).float()
        following = delta + gamma * gae_lambda * recurse * following
        advantages[index] = following
    return advantages, advantages + values


@dataclass
class PPORolloutBuffer:
    observations: list[torch.Tensor] = field(default_factory=list)
    actions: list[int] = field(default_factory=list)
    old_log_probs: list[float] = field(default_factory=list)
    rewards: list[float] = field(default_factory=list)
    old_values: list[float] = field(default_factory=list)
    next_values: list[float] = field(default_factory=list)
    terminated: list[bool] = field(default_factory=list)
    truncated: list[bool] = field(default_factory=list)
    task_ids: list[str] = field(default_factory=list)
    families: list[str] = field(default_factory=list)
    episode_ids: list[int] = field(default_factory=list)

    def add(self, observation, action, log_prob, reward, value, next_value,
            terminated, truncated, task_id, family, episode_id):
        if observation.shape != (29,) or not torch.isfinite(observation).all():
            raise ValueError("buffer observation must be finite [29]")
        numbers = (log_prob, reward, value, next_value)
        if not torch.isfinite(torch.tensor(numbers)).all():
            raise ValueError("buffer scalars must be finite")
        if action < 0 or action >= 5:
            raise ValueError("action outside [0,4]")
        self.observations.append(observation.detach().cpu())
        self.actions.append(int(action)); self.old_log_probs.append(float(log_prob))
        self.rewards.append(float(reward)); self.old_values.append(float(value))
        self.next_values.append(float(next_value)); self.terminated.append(bool(terminated))
        self.truncated.append(bool(truncated)); self.task_ids.append(task_id)
        self.families.append(family); self.episode_ids.append(int(episode_id))

    def tensors(self, gamma=.99, gae_lambda=.95):
        if not self.observations:
            raise ValueError("buffer is empty")
        rewards = torch.tensor(self.rewards)
        values = torch.tensor(self.old_values)
        advantages, returns = compute_gae(
            rewards, values, torch.tensor(self.next_values),
            torch.tensor(self.terminated), torch.tensor(self.truncated),
            gamma, gae_lambda)
        std = advantages.std(unbiased=False)
        normalized = (advantages - advantages.mean()) / max(float(std), 1e-8)
        return {"observations": torch.stack(self.observations),
                "actions": torch.tensor(self.actions, dtype=torch.int64),
                "old_log_probs": torch.tensor(self.old_log_probs),
                "old_values": values, "advantages": normalized, "returns": returns}

    def clear(self):
        for value in self.__dict__.values():
            value.clear()
