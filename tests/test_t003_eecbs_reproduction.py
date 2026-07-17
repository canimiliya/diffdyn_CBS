import json
from pathlib import Path

from scripts.verify_t003_eecbs_reproduction import load_status, validate_status


ROOT = Path(__file__).resolve().parents[1]
STATUS_PATH = ROOT / "artifacts/reproduction/eecbs/reproduction_status.json"


def test_committed_t003_status_is_valid() -> None:
    assert validate_status(load_status(STATUS_PATH), ROOT) == []


def test_t003_status_rejects_unsolved_result() -> None:
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    status["solved"] = False

    errors = validate_status(status, ROOT)

    assert "solved must be true" in errors
