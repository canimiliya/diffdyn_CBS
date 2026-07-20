"""Independent acceptance checks for APG Task Set v1."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.tasksets import (
    APGTaskBatchSampler, APGTaskFamily, APGTaskSplit, collate_apg_tasks,
    load_apg_task_set, map_content_hash, task_content_signature,
)


def verify() -> None:
    directory = ROOT / "data" / "apg_tasks" / "v1"
    task_set = load_apg_task_set(directory)
    expected = {"train": 256, "validation": 64, "test": 128}
    assert {split.value: len(task_set.tasks_for_split(split))
            for split in APGTaskSplit} == expected
    maps = {item.map_id: item for item in task_set.maps}
    tasks = task_set.train + task_set.validation + task_set.test
    assert len(tasks) == 448
    assert len({task.task_id for task in tasks}) == 448
    assert len({task_content_signature(task, maps[task.map_id]) for task in tasks}) == 448
    for split in APGTaskSplit:
        values = task_set.tasks_for_split(split)
        assert {family: sum(task.family is family for task in values)
                for family in APGTaskFamily} == {
                    family: expected[split.value] // 4 for family in APGTaskFamily}
    for prefix in ("static", "mixed"):
        assert len({map_content_hash(maps[f"{prefix}_{split.value}"])
                    for split in APGTaskSplit}) == 3
    audit_by_id = {}
    for split in APGTaskSplit:
        path = ROOT / "artifacts" / "t204" / "oracle" / f"{split.value}_audit.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        assert len(rows) == expected[split.value]
        audit_by_id.update({row["task_id"]: row for row in rows})
    assert len(audit_by_id) == 448
    assert all(row["success"] and row["decision_steps_required"] <= 32
               and row["static_valid"] and row["space_time_valid"]
               and row["dynamics_replay_valid"] for row in audit_by_id.values())
    for task in tasks:
        row = audit_by_id[task.task_id]
        if task.family in (APGTaskFamily.TIME_FORBIDDEN,
                           APGTaskFamily.MIXED_HIGH_CONFLICT):
            assert row["baseline_violates_constraint"] is True
    sample = tuple(task for task in task_set.train if task.map_id == "open")[:4]
    assert collate_apg_tasks(sample, max_constraints=2).rollout_batch.initial_states.shape == (4, 4)
    sampler = APGTaskBatchSampler(task_set, batch_size=13, seed=204)
    batches = sampler.batches(APGTaskSplit.TEST, epoch=0, shuffle=False)
    assert len(sum(batches, ())) == len(set(sum(batches, ()))) == 128
    immutable = json.loads(
        (ROOT / "artifacts" / "t204" / "demo" /
         "parameter_immutability.json").read_text(encoding="utf-8"))
    assert immutable == {
        "backward_called": False, "maximum_absolute_parameter_change": 0.0,
        "num_parameters_changed": 0, "optimizer_created": False,
        "optimizer_step_called": False}
    assert not (ROOT / "src" / "diffguide_cbs" / "apg" / "trainer.py").exists()


def main() -> None:
    verify()
    print("T204 APG train validation test task set validation passed")


if __name__ == "__main__":
    main()
