"""PPO clipped objective."""

from __future__ import annotations

import torch


def ppo_objective(new_log_prob, old_log_prob, advantage, values, returns,
                  entropy, *, clip_range=.2, value_coef=.5, entropy_coef=.01):
    ratio = torch.exp(new_log_prob - old_log_prob)
    unclipped = ratio * advantage
    clipped = ratio.clamp(1 - clip_range, 1 + clip_range) * advantage
    policy_loss = -torch.minimum(unclipped, clipped).mean()
    value_loss = .5 * (values - returns).square().mean()
    entropy_mean = entropy.mean()
    total = policy_loss + value_coef * value_loss - entropy_coef * entropy_mean
    return total, {"policy_loss": float(policy_loss.detach()),
        "value_loss": float(value_loss.detach()), "entropy": float(entropy_mean.detach()),
        "ratio_mean": float(ratio.mean().detach()),
        "ratio_std": float(ratio.std(unbiased=False).detach()),
        "clip_fraction": float(((ratio - 1).abs() > clip_range).float().mean().detach()),
        "approx_kl": float((old_log_prob - new_log_prob).mean().detach()),
        "total_loss": float(total.detach())}
