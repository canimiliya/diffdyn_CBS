"""Validate persisted T004 APG CartPole reproduction evidence."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path


COMMIT = "76fd27ac08450c4ea3c01cb633a58a892129469c"
MODES = {"official_cartpole_training", "minimal_forward_backward"}


def load_status(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_status(status: dict, root: Path) -> list[str]:
    errors: list[str] = []
    required = {"task", "project", "commit", "license", "mode", "python_version", "torch_version", "casadi_version", "command", "exit_code", "forward_success", "loss", "loss_is_finite", "stdout_log", "stderr_log", "environment_file", "pip_freeze_file"}
    if missing := required - status.keys():
        return [f"missing keys: {sorted(missing)}"]
    if status["task"] != "T004" or status["project"] != "apg_trajectory_tracking":
        errors.append("task or project is invalid")
    if status["commit"] != COMMIT or status["license"] != "NO_LICENSE_FILE_FOUND":
        errors.append("commit or license is invalid")
    if status["mode"] not in MODES or not status["command"].strip() or status["exit_code"] != 0:
        errors.append("mode, command, or exit code is invalid")
    if not status["forward_success"] or not status["loss_is_finite"]:
        errors.append("forward success or finite loss is missing")
    if not isinstance(status["loss"], (int, float)) or not math.isfinite(status["loss"]):
        errors.append("loss is not finite")
    for key in ("stdout_log", "stderr_log", "environment_file", "pip_freeze_file"):
        if not (root / status[key]).is_file():
            errors.append(f"missing {key}")
    if status["mode"] == "minimal_forward_backward":
        for key in ("backward_success", "all_gradients_finite", "optimizer_step_changed_parameters"):
            if status.get(key) is not True:
                errors.append(f"{key} must be true")
        if not isinstance(status.get("gradient_norm"), (int, float)) or status["gradient_norm"] <= 0:
            errors.append("gradient_norm must be positive")
        if status.get("nonzero_gradient_parameter_count", 0) < 1:
            errors.append("nonzero_gradient_parameter_count must be positive")
    result = subprocess.run(["git", "-C", str(root / "third_party/apg_trajectory_tracking"), "status", "--short"], capture_output=True, text=True, check=False)
    if result.returncode or result.stdout.strip():
        errors.append("APG third-party repository is not clean")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--status", type=Path, default=Path("artifacts/reproduction/apg/reproduction_status.json"))
    args = parser.parse_args()
    errors = validate_status(load_status(args.status), Path.cwd())
    if errors:
        print("T004 APG reproduction validation failed:\n" + "\n".join(f"- {error}" for error in errors))
        return 1
    print("T004 APG reproduction validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
