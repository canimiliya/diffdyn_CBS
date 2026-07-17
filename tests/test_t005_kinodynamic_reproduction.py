import json

from scripts.verify_t005_kinodynamic_reproduction import STATUS_PATH, load_and_validate, validate_status


def test_saved_t005_evidence_is_structurally_valid() -> None:
    assert load_and_validate() == []


def test_t005_does_not_claim_success_while_blocked() -> None:
    errors = load_and_validate(require_success=True)
    assert "T005 尚未成功复现，不能作为 Gate G0 通过证据" in errors


def test_success_status_requires_real_execution_evidence() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    status["outcome"] = "succeeded"
    status["status"] = "success"

    assert any("成功状态缺少字段" in error for error in validate_status(status))
