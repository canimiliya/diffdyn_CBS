"""Verify T205 evidence and enforce the preregistered quality gate."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.apg import load_checkpoint


ARTIFACT = ROOT / "artifacts/t205"
DATASET_SHA = "8529cd69a45d24df66e97895b801fdb42c574c7359e911426593be574090d74f"


def verify() -> None:
    manifest = json.loads(
        (ROOT / "data/apg_tasks/v1/manifest.json").read_text(encoding="utf-8"))
    assert manifest["dataset_sha256"] == DATASET_SHA
    for config in ("apg_a", "apg_b"):
        for seed in (20501, 20502, 20503):
            directory = ARTIFACT / "checkpoints" / f"{config}_seed_{seed}"
            for kind in ("initial", "best", "final"):
                path = directory / f"{kind}.pt"
                metadata = json.loads(
                    (directory / f"{kind}_metadata.json").read_text(encoding="utf-8"))
                assert path.is_file() and len(metadata["checkpoint_sha256"]) == 64
                loaded = load_checkpoint(path)
                assert loaded["metadata"]["dataset_sha256"] == DATASET_SHA
            training = [json.loads(line) for line in
                        (directory / "training_metrics.jsonl").read_text().splitlines()]
            validation = [json.loads(line) for line in
                          (directory / "validation_metrics.jsonl").read_text().splitlines()]
            summary = json.loads((directory / "run_summary.json").read_text())
            assert len(training) == 80 and validation[0]["update_index"] == 0
            assert summary["parameters_changed"]
            assert any(row["gradient_clipped"] for row in training)
            assert all(math.isfinite(row["total_loss"]) for row in training)
            assert all(row["gradient_norm_after"] <= 1.000001 for row in training)
    frozen = json.loads(
        (ARTIFACT / "selection/frozen_selection.json").read_text(encoding="utf-8"))
    assert frozen["test_evaluated"] is False
    assert len(frozen["selected_checkpoint_paths"]) == 3
    status = json.loads((ARTIFACT / "test/test_status.json").read_text())
    assert status["completed"] and not status["parameter_updates_during_test"]
    trials = json.loads(
        (ARTIFACT / "summaries/random_test_trials.json").read_text())
    assert len(trials) == 10
    quality = json.loads((ARTIFACT / "summaries/quality_gate.json").read_text())
    unmet = [name for name, value in quality.items()
             if name != "passed" and value is not True]
    if not quality["passed"]:
        raise AssertionError("T205 model quality gate failed: " + ", ".join(unmet))


def main() -> None:
    verify()
    print("T205 APG training validation and random-control comparison passed")


if __name__ == "__main__":
    main()
