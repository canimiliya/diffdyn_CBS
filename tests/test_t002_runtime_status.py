import json
from pathlib import Path

from scripts.verify_t002_runtime_status import load_json, validate_status


ROOT = Path(__file__).resolve().parents[1]


def test_committed_runtime_status_matches_manifest_and_logs() -> None:
    errors = validate_status(
        load_json(ROOT / "third_party/THIRD_PARTY_RUNTIME_STATUS.json"),
        load_json(ROOT / "third_party/THIRD_PARTY_MANIFEST.json"),
        ROOT,
    )

    assert errors == []


def test_runtime_status_rejects_commit_mismatch() -> None:
    status = load_json(ROOT / "third_party/THIRD_PARTY_RUNTIME_STATUS.json")
    status = json.loads(json.dumps(status))
    status["repositories"][0]["commit"] = "0" * 40

    errors = validate_status(status, load_json(ROOT / "third_party/THIRD_PARTY_MANIFEST.json"), ROOT)

    assert any("commit differs from manifest" in error for error in errors)
