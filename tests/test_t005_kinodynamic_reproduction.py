from scripts.verify_t005_kinodynamic_reproduction import load_and_validate


def test_saved_t005_evidence_is_structurally_valid() -> None:
    assert load_and_validate() == []


def test_t005_does_not_claim_success_while_blocked() -> None:
    errors = load_and_validate(require_success=True)
    assert "T005 尚未成功复现，不能作为 Gate G0 通过证据" in errors
