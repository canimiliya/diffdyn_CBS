import json

from scripts.verify_t005_kinodynamic_reproduction import (
    STATUS_PATH,
    load_and_validate,
    validate_status,
)


def test_saved_t005_evidence_is_structurally_valid() -> None:
    assert load_and_validate() == []


def test_t005_does_not_claim_success_while_blocked() -> None:
    assert load_and_validate(require_success=True)


def test_success_status_requires_real_execution_evidence() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    status["outcome"] = "succeeded"
    status["status"] = "success"

    assert validate_status(status)


def test_saved_t005_evidence_proves_msgpack_is_resolved() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    msgpack = status["msgpack_source"]

    assert msgpack["probe_compile_exit_code"] == 0
    assert msgpack["probe_run_exit_code"] == 0
    assert status["configure_exit_code"] == 0
    assert status["build_exit_code"] == 0


def test_failed_real_run_is_not_misreported_as_success() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))

    assert status["real_planner_execution"] is True
    assert status["run_exit_code"] != 0
    assert status["solution_success"] is False
    assert status["outcome"] == "blocked"
