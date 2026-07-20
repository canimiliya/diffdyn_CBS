import random

from diffguide_cbs.collision import StaticCollisionChecker
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.tasksets import (
    APGTaskFamily, APGTaskSetConfig, generate_apg_task_set, task_content_signature,
)


SMALL = APGTaskSetConfig(train_size=4, validation_size=4, test_size=4)


def test_generation_is_deterministic_seeded_and_preserves_global_rng() -> None:
    random.seed(77)
    before = random.getstate()
    first, audits, _ = generate_apg_task_set(SMALL)
    assert random.getstate() == before
    second, _, _ = generate_apg_task_set(SMALL)
    assert first == second
    changed, _, _ = generate_apg_task_set(
        APGTaskSetConfig(train_size=4, validation_size=4, test_size=4,
                         train_seed=999))
    assert first.train != changed.train


def test_all_families_are_audited_and_challenges_are_real() -> None:
    task_set, audits, _ = generate_apg_task_set(SMALL)
    assert len(audits) == 12 and all(item.success for item in audits)
    assert {task.family for task in task_set.train} == set(APGTaskFamily)
    map_by_id = {item.map_id: item for item in task_set.maps}
    signatures = [task_content_signature(task, map_by_id[task.map_id])
                  for task in task_set.train + task_set.validation + task_set.test]
    assert len(signatures) == len(set(signatures))
    for task, audit in zip(task_set.train + task_set.validation + task_set.test, audits):
        assert audit.decision_steps_required <= 32 and audit.number_of_controls <= 64
        if task.family is APGTaskFamily.OPEN_SPACE:
            assert not task.constraints
        if task.family is APGTaskFamily.STATIC_OBSTACLE:
            checker = StaticCollisionChecker(OccupancyGridSDF(
                map_by_id[task.map_id].occupancy_tensor(), .25))
            assert not checker.segment_static_valid(task.start, task.goal, radius=.25)
        if task.family in (APGTaskFamily.TIME_FORBIDDEN,
                           APGTaskFamily.MIXED_HIGH_CONFLICT):
            assert task.constraints and audit.baseline_violates_constraint
