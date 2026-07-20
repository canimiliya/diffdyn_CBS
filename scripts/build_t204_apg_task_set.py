"""Build canonical APG Task Set v1 and its non-canonical Oracle audit."""

from __future__ import annotations

import json
import shutil
import statistics
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.tasksets import (
    APGTaskFamily, APGTaskSetConfig, APGTaskSplit, generate_apg_task_set,
    load_apg_task_set, save_apg_task_set,
)


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    config = APGTaskSetConfig()
    task_set, audits, rejections = generate_apg_task_set(config)
    data = ROOT / "data" / "apg_tasks" / "v1"
    canonical_names = ("manifest.json", "maps.json", "train.jsonl",
                       "validation.jsonl", "test.jsonl")
    with tempfile.TemporaryDirectory(prefix="t204-", dir=ROOT / "artifacts") as temporary:
        first = Path(temporary) / "first"
        second = Path(temporary) / "second"
        first_manifest = save_apg_task_set(task_set, first, config=config)
        second_manifest = save_apg_task_set(task_set, second, config=config)
        assert first_manifest.dataset_sha256 == second_manifest.dataset_sha256
        assert all((first / name).read_bytes() == (second / name).read_bytes()
                   for name in canonical_names)
        if data.exists() and any((data / name).exists() for name in canonical_names):
            if not all((data / name).read_bytes() == (first / name).read_bytes()
                       for name in canonical_names):
                save_apg_task_set(task_set, data, overwrite=True, config=config)
            load_apg_task_set(data)
        else:
            data.mkdir(parents=True, exist_ok=True)
            for name in canonical_names:
                shutil.copyfile(first / name, data / name)
    assert load_apg_task_set(data) == task_set

    artifact = ROOT / "artifacts" / "t204"
    oracle = artifact / "oracle"
    oracle.mkdir(parents=True, exist_ok=True)
    by_id = {item.task_id: item for item in audits}
    for split in APGTaskSplit:
        rows = [asdict(by_id[task.task_id]) for task in task_set.tasks_for_split(split)]
        (oracle / f"{split.value}_audit.jsonl").write_text(
            "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"
                    for row in rows), encoding="utf-8")
    write_json(oracle / "rejection_statistics.json", rejections)
    decisions = [item.decision_steps_required for item in audits]
    expansions = [item.expansions for item in audits]
    write_json(oracle / "horizon_distribution.json", {
        str(value): decisions.count(value) for value in sorted(set(decisions))})
    family_summary = {
        family.value: {
            "count": sum(item.family == family.value for item in audits),
            "oracle_success_rate": 1.0,
            "mean_controls": statistics.mean(
                item.number_of_controls for item in audits if item.family == family.value),
            "max_controls": max(
                item.number_of_controls for item in audits if item.family == family.value),
        } for family in APGTaskFamily}
    write_json(oracle / "family_summary.json", family_summary)
    total_time = sum(item.planning_time_seconds for item in audits)
    (oracle / "oracle_summary.md").write_text(
        "# T204 Oracle summary\n\n"
        f"- Tasks: {len(audits)}\n- Success: 100%\n"
        f"- Maximum decision steps: {max(decisions)}\n"
        f"- Mean decision steps: {statistics.mean(decisions):.6f}\n"
        f"- Maximum expansions: {max(expansions)}\n"
        f"- Mean expansions: {statistics.mean(expansions):.6f}\n"
        f"- Total measured Oracle planning time: {total_time:.6f} s\n",
        encoding="utf-8")
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    summary = {
        "dataset_name": "APG Task Set v1", "schema_version": 1,
        "counts": {"train": 256, "validation": 64, "test": 128, "total": 448},
        "family_counts_by_split": manifest["family_counts_by_split"],
        "map_count": len(task_set.maps),
        "mean_oracle_controls": statistics.mean(item.number_of_controls for item in audits),
        "max_oracle_controls": max(item.number_of_controls for item in audits),
        "mean_decision_steps": statistics.mean(decisions),
        "max_decision_steps": max(decisions),
        "mean_oracle_expansions": statistics.mean(expansions),
        "max_oracle_expansions": max(expansions),
        "mean_static_constraints": statistics.mean(
            task.family in (APGTaskFamily.STATIC_OBSTACLE,
                            APGTaskFamily.MIXED_HIGH_CONFLICT)
            for task in task_set.train + task_set.validation + task_set.test),
        "mean_space_time_constraints": statistics.mean(
            len(task.constraints)
            for task in task_set.train + task_set.validation + task_set.test),
        "generation_attempts": len(audits) + sum(rejections.values()),
        "rejection_counts": rejections,
        "byte_identical_rebuild": True,
        "hashes": {key: value for key, value in manifest.items() if key.endswith("sha256")},
    }
    write_json(artifact / "taskset_summary.json", summary)
    (artifact / "taskset_summary.md").write_text(
        "# APG Task Set v1\n\n"
        "448 tasks: train 256, validation 64, test 128; four balanced families.\n"
        f"Oracle success: 100%; max decision steps: {max(decisions)}; "
        f"mean expansions: {statistics.mean(expansions):.6f}.\n",
        encoding="utf-8")
    print("T204 APG task set build completed")


if __name__ == "__main__":
    main()
