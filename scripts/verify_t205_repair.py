"""Verify frozen T205-R1 evidence without rerunning training or holdout."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts/t205_repair"


def main() -> None:
    required = [
        ART / "initial_failure_summary.json",
        ART / "preregistered_candidates.json",
        ART / "diagnostics/diagnostic_summary.json",
        ART / "candidate_validation_summary.json",
        ART / "selected_candidate.json",
        ART / "selected_checkpoints.json",
        ART / "validation_gate.json",
        ART / "holdout/freeze_status.json",
        ART / "holdout/final_evaluation_status.json",
        ART / "holdout/final_comparison.json",
    ]
    if any(not path.is_file() for path in required):
        raise RuntimeError("required T205-R1 evidence is missing")
    prereg = json.loads(required[1].read_text())
    source = {key: value for key, value in prereg.items()
              if key != "preregistration_sha256"}
    digest = hashlib.sha256(json.dumps(
        source, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if digest != prereg["preregistration_sha256"]:
        raise RuntimeError("candidate preregistration hash mismatch")
    runs = list((ART / "checkpoints").glob("*/run_summary.json"))
    if len(runs) != 9:
        raise RuntimeError("all nine preregistered runs are required")
    if any(json.loads(path.read_text())["updates"] < 1000 for path in runs):
        raise RuntimeError("repair run budget is below 1000 updates")
    gate = json.loads((ART / "validation_gate.json").read_text())
    final = json.loads((ART / "holdout/final_comparison.json").read_text())
    if not gate["passed"] or not final["quality_gate"]["passed"]:
        raise RuntimeError("T205 repair quality gates did not pass")
    if not all(json.loads(path.read_text())["parameters_changed"] for path in runs):
        raise RuntimeError("a repair run did not update parameters")
    print("T205-R1 repair validation passed")


if __name__ == "__main__":
    main()
