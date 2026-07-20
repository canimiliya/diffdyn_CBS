"""Build and freeze APG Final Holdout v1 before repair training."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.tasksets import (
    APGTaskSet, APGTaskSetConfig, generate_apg_task_set, load_apg_task_set,
    save_apg_task_set, task_content_signature,
)


def main() -> None:
    output = ROOT / "data/apg_tasks/final_holdout_v1"
    if output.exists():
        loaded = load_apg_task_set(output)
        assert len(loaded.test) == 128
        print("T205 final holdout already frozen and verified")
        return
    config = APGTaskSetConfig(
        train_size=4, validation_size=4, test_size=128, test_seed=20599)
    generated, audits, _ = generate_apg_task_set(config)
    holdout = APGTaskSet(1, generated.maps, (), (), generated.test)
    save_apg_task_set(holdout, output, config=config)
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.update({
        "dataset_name": "APG Final Holdout v1",
        "holdout_seed": 20599,
        "train_count": 0, "validation_count": 0,
        "family_counts_by_split": {
            "train": {key: 0 for key in manifest["family_counts_by_split"]["test"]},
            "validation": {key: 0 for key in manifest["family_counts_by_split"]["test"]},
            "test": manifest["family_counts_by_split"]["test"],
        },
    })
    manifest_path.write_text(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8")
    original = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    maps_original = {item.map_id: item for item in original.maps}
    maps_holdout = {item.map_id: item for item in holdout.maps}
    original_signatures = {
        task_content_signature(task, maps_original[task.map_id])
        for task in original.train + original.validation + original.test}
    holdout_signatures = {
        task_content_signature(task, maps_holdout[task.map_id])
        for task in holdout.test}
    assert len(holdout_signatures) == 128
    assert original_signatures.isdisjoint(holdout_signatures)
    audit_by_id = {item.task_id: item for item in audits}
    selected = [audit_by_id[task.task_id] for task in holdout.test]
    assert all(item.success and item.decision_steps_required <= 32 for item in selected)
    assert all(
        item.baseline_violates_constraint is True
        for item in selected if item.family in ("time_forbidden", "mixed_high_conflict"))
    artifact = ROOT / "artifacts/t205_repair/holdout"
    artifact.mkdir(parents=True, exist_ok=True)
    (artifact / "oracle_audit.jsonl").write_text(
        "".join(json.dumps(asdict(item), sort_keys=True) + "\n" for item in selected),
        encoding="utf-8")
    (artifact / "freeze_status.json").write_text(json.dumps({
        "dataset_name": "APG Final Holdout v1", "seed": 20599, "count": 128,
        "dataset_sha256": manifest["dataset_sha256"],
        "no_leakage_with_original_splits": True,
        "oracle_success_rate": 1.0,
        "maximum_decision_steps": max(item.decision_steps_required for item in selected),
        "policy_evaluated": False,
        "frozen_before_repair_training": True,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("T205 APG Final Holdout v1 build completed")


if __name__ == "__main__":
    main()
