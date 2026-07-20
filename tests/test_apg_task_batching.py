import pytest
import torch

from diffguide_cbs.tasksets import (
    APGTaskBatchSampler, APGTaskSetConfig, APGTaskSplit, collate_apg_tasks,
    generate_apg_task_set,
)


def task_set():
    return generate_apg_task_set(
        APGTaskSetConfig(train_size=8, validation_size=4, test_size=4))[0]


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_collation_shapes_padding_dtype_and_input_preservation(dtype) -> None:
    values = task_set().train
    same_map = tuple(task for task in values if task.map_id == "open")
    before = tuple(same_map)
    batch = collate_apg_tasks(same_map, max_constraints=2, dtype=dtype)
    size = len(same_map)
    assert batch.rollout_batch.initial_states.shape == (size, 4)
    assert batch.rollout_batch.goals.shape == (size, 4)
    assert batch.rollout_batch.constraint_geometry.shape == (size, 2, 3)
    assert batch.rollout_batch.constraint_time_bounds.shape == (size, 2, 2)
    assert batch.rollout_batch.constraint_mask.shape == (size, 2)
    assert batch.rollout_batch.initial_states.dtype == dtype
    assert tuple(same_map) == before
    single = collate_apg_tasks(same_map[:1], max_constraints=0)
    assert single.rollout_batch.constraint_mask.shape == (1, 0)


def test_collation_rejections_and_sampler_completeness_determinism() -> None:
    data = task_set()
    with pytest.raises(ValueError):
        collate_apg_tasks((), max_constraints=2)
    with pytest.raises(ValueError, match="maps"):
        collate_apg_tasks((data.train[0], data.train[2]), max_constraints=2)
    sampler = APGTaskBatchSampler(data, batch_size=3, seed=7)
    first = sampler.batches(APGTaskSplit.TRAIN, epoch=0, shuffle=True)
    assert first == sampler.batches(APGTaskSplit.TRAIN, epoch=0, shuffle=True)
    assert first != sampler.batches(APGTaskSplit.TRAIN, epoch=1, shuffle=True)
    flat = sum(first, ())
    assert len(flat) == len(set(flat)) == len(data.train)
    stable = sampler.batches(APGTaskSplit.TEST, epoch=0, shuffle=False)
    assert stable == sampler.batches(APGTaskSplit.TEST, epoch=99, shuffle=False)
    assert set(sum(stable, ())) == {task.task_id for task in data.test}
    map_by_task = {task.task_id: task.map_id for task in data.test}
    assert all(len({map_by_task[item] for item in batch}) == 1 for batch in stable)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA unavailable")
def test_collator_cuda() -> None:
    value = task_set().train[:1]
    assert collate_apg_tasks(value, max_constraints=2, device="cuda").rollout_batch.initial_states.is_cuda
