"""Immutable preregistration and validation-only repair selection."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def canonical_sha256(data: dict[str, object]) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def freeze_preregistration(path: Path, data: dict[str, object]) -> str:
    if path.exists():
        raise FileExistsError("repair candidate preregistration already exists")
    digest = canonical_sha256(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(
        {**data, "preregistration_sha256": digest}, indent=2, sort_keys=True
    ) + "\n", encoding="utf-8")
    return digest


def repair_validation_key(row: dict[str, float | int]) -> tuple[float, ...]:
    return (
        -float(row["success_rate"]), -float(row["goal_reach_rate"]),
        float(row["static_violation_rate"]),
        float(row["space_time_violation_rate"]),
        float(row["mean_terminal_position_error"]),
        float(row["total_loss"]), float(row["update_index"]),
    )
