import json
from pathlib import Path

from scripts.verify_t004_apg_reproduction import load_status, validate_status


ROOT = Path(__file__).resolve().parents[1]
STATUS_PATH = ROOT / "artifacts/reproduction/apg/reproduction_status.json"


def test_committed_t004_status_is_valid() -> None:
    assert validate_status(load_status(STATUS_PATH), ROOT) == []


def test_t004_status_rejects_zero_gradient() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    status["gradient_norm"] = 0.0

    assert "gradient_norm must be positive" in validate_status(status, ROOT)
