#!/usr/bin/env python3
"""Verify persisted T108 scenario results without rerunning the planner."""

from __future__ import annotations

import json
from pathlib import Path

from diffguide_cbs.search import MotionPrimitiveAStar


ROOT = Path(__file__).resolve().parents[1]
RESULT_ROOT = ROOT / "artifacts" / "t108" / "scenarios"


def _read_json(path: Path) -> object:
    if not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"missing or empty result file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate() -> None:
    required_successes = {
        "open_map", "single_obstacle", "narrow_passage", "time_forbidden"
    }
    required = required_successes | {
        "narrow_passage_blocked_control", "time_forbidden_baseline"
    }
    summary = _read_json(RESULT_ROOT / "summary.json")
    assert isinstance(summary, list)
    indexed = {item["scenario"]: item for item in summary}
    assert set(indexed) == required
    for name in required:
        scenario_dir = RESULT_ROOT / name
        _read_json(scenario_dir / "scenario.json")
        determinism = _read_json(scenario_dir / "determinism.json")
        assert determinism == {"repeat_count": 3, "deterministic": True}
        for run_index in range(1, 4):
            run_dir = scenario_dir / f"run_{run_index:02d}"
            result = _read_json(run_dir / "result.json")
            trajectory = _read_json(run_dir / "trajectory.json")
            metrics = _read_json(run_dir / "metrics.json")
            validation = _read_json(run_dir / "validation.json")
            assert (run_dir / "stdout.log").stat().st_size > 0
            assert metrics["expansions"] <= 50_000
            if name in required_successes or name == "time_forbidden_baseline":
                assert result["success"]
                assert trajectory["trajectory"] is not None
                assert validation["dynamics_replay_valid"]
                assert validation["static_valid"]
                assert validation["space_time_valid"]
            else:
                assert not result["success"]
                assert trajectory == {"trajectory": None}
                assert validation["expected_failure"]
                assert validation["finite_termination"]

    assert indexed["open_map"]["actual_success"]
    assert indexed["single_obstacle"]["actual_success"]
    assert indexed["single_obstacle"]["direct_path_static_valid"] is False
    assert indexed["narrow_passage"]["actual_success"]
    assert indexed["narrow_passage"]["minimum_sampled_clearance"] > 0
    assert not indexed["narrow_passage_blocked_control"]["actual_success"]
    assert indexed["time_forbidden_baseline"]["actual_success"]
    assert indexed["time_forbidden"]["baseline_violates_added_constraint"]
    assert indexed["time_forbidden"]["actual_success"]
    assert indexed["time_forbidden"]["avoidance_mode"] == "temporal_delay"
    assert not any(
        hasattr(MotionPrimitiveAStar, name)
        for name in ("apg", "ppo", "top_k", "rank_primitives", "cbs")
    )


def main() -> int:
    validate()
    print("T108 four-scenario validation suite passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
