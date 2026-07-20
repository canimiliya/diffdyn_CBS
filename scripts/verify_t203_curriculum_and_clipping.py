"""Verify saved T203 curriculum and gradient-clipping evidence."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts" / "t203" / "demo"


def load(name: str) -> object:
    return json.loads((OUTPUT / name).read_text(encoding="utf-8"))


def verify() -> None:
    required = (
        "curriculum_config.json", "stage_boundaries.json",
        "per_update_metrics.json", "per_horizon_summary.json",
        "clipping_report.json", "parameter_immutability.json",
        "determinism.json", "metadata.json", "stdout.log",
    )
    assert all((OUTPUT / name).is_file() for name in required)
    config = load("curriculum_config.json")
    assert isinstance(config, dict)
    assert [stage["decision_horizon"] for stage in config["stages"]] == [4, 8, 16, 32]
    assert config["batch_size"] == 4 and config["temperature"] == .8
    rows = load("per_update_metrics.json")
    assert isinstance(rows, list) and len(rows) == 9
    assert [row["decision_horizon"] for row in rows] == [4, 4, 8, 8, 16, 16, 32, 32, 32]
    for row in rows:
        assert row["loss"] >= 0
        assert row["gradient_norm_before"] >= 0
        assert 0 <= row["gradient_norm_after"] <= 1.000001
        assert 0 <= row["clip_coefficient"] <= 1
        horizon = row["decision_horizon"]
        assert row["states_shape"] == [4, horizon * 2 + 1, 4]
        assert row["controls_shape"] == [4, horizon * 2, 2]
    clipping = load("clipping_report.json")
    assert clipping["any_clipped"] and clipping["all_after_within_limit"]
    immutability = load("parameter_immutability.json")
    assert immutability["unchanged_without_optimizer"]
    assert not immutability["optimizer_created"] and not immutability["optimizer_step_called"]
    assert load("determinism.json")["identical_repeated_run"]
    assert (OUTPUT / "stdout.log").stat().st_size > 0


def main() -> None:
    verify()
    print("T203 curriculum and gradient clipping validation passed")


if __name__ == "__main__":
    main()
