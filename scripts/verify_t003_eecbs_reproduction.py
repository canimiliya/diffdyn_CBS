"""Validate the recorded T003 EECBS reproduction evidence."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


LOCKED_COMMIT = "06ec70585dc4ad73177580a4ef91138335fd4d24"
REQUIRED_KEYS = {
    "task", "project", "repository", "commit", "map", "scenario", "agents",
    "suboptimality", "timeout_seconds", "command", "exit_code", "solved",
    "runtime_seconds", "solution_cost", "makespan", "high_level_expanded",
    "low_level_expanded", "stdout_log", "stderr_log", "notes",
}


def load_status(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_status(status: dict, root: Path) -> list[str]:
    errors: list[str] = []
    missing = REQUIRED_KEYS - status.keys()
    if missing:
        return [f"missing keys: {sorted(missing)}"]
    if status["task"] != "T003":
        errors.append("task must be T003")
    if status["project"] != "EECBS":
        errors.append("project must be EECBS")
    if status["commit"] != LOCKED_COMMIT:
        errors.append("commit does not match the locked EECBS SHA")
    if "random-32-32-20" not in status["map"]:
        errors.append("map is not random-32-32-20")
    if not (root / status["scenario"]).is_file():
        errors.append("scenario file is missing")
    if status["agents"] < 2:
        errors.append("agents must be at least 2")
    if not status["command"].strip():
        errors.append("command is empty")
    if status["exit_code"] != 0:
        errors.append("exit_code must be 0")
    if status["solved"] is not True:
        errors.append("solved must be true")
    for key in ("runtime_seconds", "solution_cost", "high_level_expanded", "low_level_expanded"):
        value = status[key]
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            errors.append(f"{key} must be finite and non-negative")
    for key in ("stdout_log", "stderr_log"):
        log_path = root / status[key]
        if not log_path.is_file():
            errors.append(f"{key} is missing")
        elif key == "stdout_log" and log_path.stat().st_size == 0:
            errors.append("stdout_log is empty")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--status", type=Path, default=Path("artifacts/reproduction/eecbs/reproduction_status.json"))
    args = parser.parse_args()
    errors = validate_status(load_status(args.status), Path.cwd())
    if errors:
        print("T003 EECBS reproduction validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("T003 EECBS reproduction validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
