"""Run a minimal differentiable CartPole chain through official APG modules."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--command", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    official_root = root / "third_party" / "apg_trajectory_tracking"
    sys.path.insert(0, str(official_root))

    import casadi
    import numpy as np
    import torch
    from neural_control.dynamics.cartpole_dynamics import CartpoleDynamics
    from neural_control.models.simple_model import Net

    torch.manual_seed(7)
    np.random.seed(7)
    policy = Net(in_size=4, out_size=1)
    dynamics = CartpoleDynamics()
    optimizer = torch.optim.SGD(policy.parameters(), lr=1e-2)
    states = torch.tensor([[0.2, 0.0, 0.15, 0.0], [-0.1, 0.05, -0.2, 0.03]])
    initial_parameters = [parameter.detach().clone() for parameter in policy.parameters()]

    for _ in range(4):
        action = policy(states.clone())
        states = dynamics(states, action, dt=0.05)
    loss = (states.square()).mean()
    optimizer.zero_grad()
    loss.backward()
    loss_value = loss.item()
    gradients = [parameter.grad for parameter in policy.parameters() if parameter.grad is not None]
    gradient_norm = math.sqrt(sum(float(gradient.square().sum()) for gradient in gradients))
    all_gradients_finite = all(bool(torch.isfinite(gradient).all()) for gradient in gradients)
    nonzero_gradient_parameter_count = sum(bool(torch.count_nonzero(gradient)) for gradient in gradients)
    optimizer.step()
    changed_parameters = any(
        not torch.equal(before, after)
        for before, after in zip(initial_parameters, policy.parameters(), strict=True)
    )
    status = {
        "task": "T004",
        "project": "apg_trajectory_tracking",
        "repository": "https://github.com/lis-epfl/apg_trajectory_tracking.git",
        "commit": "76fd27ac08450c4ea3c01cb633a58a892129469c",
        "license": "NO_LICENSE_FILE_FOUND",
        "mode": "minimal_forward_backward",
        "python_version": sys.version.split()[0],
        "torch_version": torch.__version__,
        "casadi_version": casadi.__version__,
        "device": "cpu",
        "command": args.command,
        "exit_code": 0,
        "forward_success": True,
        "backward_success": True,
        "loss": loss_value,
        "loss_is_finite": bool(torch.isfinite(loss)),
        "gradient_norm": gradient_norm,
        "all_gradients_finite": all_gradients_finite,
        "nonzero_gradient_parameter_count": nonzero_gradient_parameter_count,
        "optimizer_step_changed_parameters": changed_parameters,
        "training_steps_completed": None,
        "result_files": [],
        "environment_file": "artifacts/reproduction/apg/environment.txt",
        "pip_freeze_file": "artifacts/reproduction/apg/pip_freeze.txt",
        "stdout_log": "artifacts/reproduction/apg/stdout.log",
        "stderr_log": "artifacts/reproduction/apg/stderr.log",
        "notes": "Uses only official CartpoleDynamics and Net imports; the scalar loss is computed from states produced by the official dynamics.",
    }
    args.output.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(status, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
