import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts" / "v1_2_continuation_dataset"
DATASET = ARTIFACTS / "dataset"


def test_frozen_v1_2_dataset_contract_and_hashes():
    manifest = json.loads((DATASET / "dataset_manifest.json").read_text(encoding="utf-8"))
    stats = json.loads((DATASET / "dataset_statistics.json").read_text(encoding="utf-8"))
    hashes = json.loads((DATASET / "dataset_hashes.json").read_text(encoding="utf-8"))

    assert manifest["selected_budget"] == 30_000
    assert manifest["budget_policy"] == "budget_escalation"
    assert manifest["cache"]["cache_entries"] == 846
    assert manifest["cache"]["cache_hits"] == 0
    assert manifest["task_counts"] == {"train": 180, "validation": 60, "test": 120}
    assert stats["sample_counts"] == {"train": 1611, "validation": 537, "test": 1074}
    assert stats["total_samples"] == 3222
    assert stats["unique_effective_states"] == 3222
    assert stats["label_counts"] == {"A": 2484, "D": 522, "E": 216}

    for filename, expected in hashes["files"].items():
        digest = hashlib.sha256((DATASET / filename).read_bytes()).hexdigest()
        assert digest == expected


def test_v1_2_audit_gates_are_zero_or_pass():
    leakage = json.loads((ARTIFACTS / "audit" / "LEAKAGE_AUDIT.json").read_text(encoding="utf-8"))
    duplicate = json.loads((ARTIFACTS / "audit" / "DUPLICATE_AUDIT.json").read_text(encoding="utf-8"))
    label = json.loads((ARTIFACTS / "audit" / "LABEL_AUDIT.json").read_text(encoding="utf-8"))
    residual = json.loads((ARTIFACTS / "audit" / "RESIDUAL_AUDIT.json").read_text(encoding="utf-8"))

    assert all(value == 0 for value in leakage.values())
    assert all(value == 0 for value in duplicate["duplicates_by_split"].values())
    assert label["A_label_errors"] == 0
    assert label["classification_errors"] == 0
    assert residual["negative_count"] == 0
