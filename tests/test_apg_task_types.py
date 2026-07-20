import pytest
import torch

from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.tasksets import (
    APGMapSpec, APGTask, APGTaskFamily, APGTaskSet, APGTaskSplit,
    map_content_hash, task_content_signature,
)


def map_spec(name: str = "map") -> APGMapSpec:
    return APGMapSpec(name, 4, 3, .5, 0., 0., ((1, 2),))


def task(identifier: str = "task", split: APGTaskSplit = APGTaskSplit.TRAIN) -> APGTask:
    return APGTask(identifier, split, APGTaskFamily.OPEN_SPACE, "map",
                   State2D(.5, .5, 0, 0, 0), State2D(1.5, .5, 0, 0, 0),
                   .25, 0., ())


def test_enums_map_tensor_orientation_and_safe_copy() -> None:
    assert APGTaskSplit.TEST.value == "test"
    assert APGTaskFamily.MIXED_HIGH_CONFLICT.value == "mixed_high_conflict"
    spec = map_spec()
    first = spec.occupancy_tensor()
    assert first.shape == (3, 4) and first.dtype == torch.bool and first[1, 2]
    first.zero_()
    assert spec.occupancy_tensor()[1, 2]
    assert len(map_content_hash(spec)) == 64


@pytest.mark.parametrize("kwargs", [
    {"map_id": ""}, {"width": 0}, {"height": True}, {"resolution": 0},
    {"occupied_cells": ((3, 0),)}, {"occupied_cells": ((1, 1), (1, 1))},
])
def test_map_rejects_invalid_values(kwargs: dict[str, object]) -> None:
    values = dict(map_id="m", width=4, height=3, resolution=.5,
                  origin_x=0., origin_y=0., occupied_cells=())
    with pytest.raises((TypeError, ValueError)):
        APGMapSpec(**{**values, **kwargs})  # type: ignore[arg-type]


def test_task_validation_and_signature_excludes_id_and_split() -> None:
    spec = map_spec()
    first = task("a")
    second = APGTask("b", APGTaskSplit.TEST, first.family, first.map_id, first.start,
                     first.goal, first.robot_radius, first.safety_margin, ())
    assert task_content_signature(first, spec) == task_content_signature(second, spec)
    constraint = SpaceTimeConstraint(0, 1, 1, .2, 1, 2)
    assert APGTask("c", APGTaskSplit.TRAIN, APGTaskFamily.TIME_FORBIDDEN, "map",
                   first.start, first.goal, .25, 0., (constraint,)).constraints
    for change in ({"task_id": ""}, {"map_id": ""}, {"robot_radius": 0},
                   {"safety_margin": -1}, {"constraints": []}):
        values = {name: getattr(first, name) for name in first.__dataclass_fields__}
        with pytest.raises((TypeError, ValueError)):
            APGTask(**{**values, **change})  # type: ignore[arg-type]


def test_task_set_rejects_duplicate_map_task_unknown_split_and_leakage() -> None:
    spec = map_spec()
    first = task()
    assert APGTaskSet(1, (spec,), (first,), (), ()).train == (first,)
    with pytest.raises(ValueError, match="map IDs"):
        APGTaskSet(1, (spec, spec), (first,), (), ())
    with pytest.raises(ValueError, match="task IDs"):
        APGTaskSet(1, (spec,), (first, first), (), ())
    unknown = APGTask("u", APGTaskSplit.TRAIN, first.family, "unknown",
                      first.start, first.goal, .25, 0., ())
    with pytest.raises(ValueError, match="unknown"):
        APGTaskSet(1, (spec,), (unknown,), (), ())
    wrong = APGTask("w", APGTaskSplit.TEST, first.family, "map",
                    first.start, State2D(1.75, .5, 0, 0, 0), .25, 0., ())
    with pytest.raises(ValueError, match="split"):
        APGTaskSet(1, (spec,), (wrong,), (), ())
    leaked = APGTask("l", APGTaskSplit.TEST, first.family, "map",
                     first.start, first.goal, .25, 0., ())
    with pytest.raises(ValueError, match="signatures"):
        APGTaskSet(1, (spec,), (first,), (), (leaked,))
