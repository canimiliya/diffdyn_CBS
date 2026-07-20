import json
from pathlib import Path

from diffguide_cbs.tasksets import (APGTaskFamily, load_apg_task_set,
                                    task_content_signature)

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_final_holdout_is_complete_and_leak_free():
    original = load_apg_task_set(ROOT / "data/apg_tasks/v1")
    holdout = load_apg_task_set(ROOT / "data/apg_tasks/final_holdout_v1")
    old_maps = {item.map_id: item for item in original.maps}
    new_maps = {item.map_id: item for item in holdout.maps}
    old = {task_content_signature(task, old_maps[task.map_id])
           for task in original.train + original.validation + original.test}
    new = {task_content_signature(task, new_maps[task.map_id])
           for task in holdout.test}
    freeze = json.loads((ROOT / "artifacts/t205_repair/holdout/freeze_status.json").read_text())
    audit = [json.loads(line) for line in
             (ROOT / "artifacts/t205_repair/holdout/oracle_audit.jsonl").read_text().splitlines()]
    assert len(holdout.test) == 128
    assert not old & new
    assert all(row["success"] for row in audit)
    assert max(row["decision_steps_required"] for row in audit) <= 32
    assert {family: sum(task.family is family for task in holdout.test)
            for family in APGTaskFamily} == {family: 32 for family in APGTaskFamily}
    assert freeze["frozen_before_repair_training"]


def test_holdout_was_evaluated_once_without_parameter_updates():
    status = json.loads((ROOT / "artifacts/t205_repair/holdout/final_evaluation_status.json").read_text())
    comparison = json.loads((ROOT / "artifacts/t205_repair/holdout/final_comparison.json").read_text())
    assert status == {"completed_once": True, "parameter_updates": False,
                      "quality_gate_passed": True, "selected_candidate": "R3"}
    assert comparison["quality_gate"]["passed"]
