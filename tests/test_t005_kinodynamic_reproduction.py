import json

from scripts.verify_t005_kinodynamic_reproduction import (
    STATUS_PATH,
    load_and_validate,
    validate_status,
)


def test_saved_t005_success_evidence_is_valid() -> None:
    assert load_and_validate(require_success=True) == []


def test_success_requires_official_multirobot_instance() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    status["official_instance"] = "swap1_double_integrator.yaml"

    assert "db-CBS 成功证据必须使用 swap2_double_integrator.yaml" in validate_status(status)


def test_success_requires_nonempty_results() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    status["result_files"] = []

    assert "成功状态必须记录三个非空结果文件" in validate_status(status)


def test_failed_checker_cannot_be_reported_as_success() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    status["checker_exit_code"] = 1

    assert "checker_exit_code 必须为 0" in validate_status(status)
