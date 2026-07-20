"""Canonical JSON persistence for APG Task Set v1."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from diffguide_cbs.core import SpaceTimeConstraint, State2D

from .apg_tasks import (
    APGMapSpec,
    APGTask,
    APGTaskFamily,
    APGTaskSet,
    APGTaskSetConfig,
    APGTaskSplit,
    map_content_hash,
)


FILES = ("maps.json", "train.jsonl", "validation.jsonl", "test.jsonl")


def _bytes(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            + "\n").encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _map_data(item: APGMapSpec) -> dict[str, object]:
    return {
        "map_id": item.map_id, "width": item.width, "height": item.height,
        "resolution": item.resolution, "origin_x": item.origin_x,
        "origin_y": item.origin_y, "occupied_cells": item.occupied_cells,
        "content_sha256": map_content_hash(item),
    }


def _task_data(item: APGTask) -> dict[str, object]:
    state = lambda value: {
        "px": value.px, "py": value.py, "vx": value.vx, "vy": value.vy, "t": value.t}
    constraint = lambda value: {
        "agent_id": value.agent_id, "center_x": value.center_x,
        "center_y": value.center_y, "radius": value.radius,
        "start_step": value.start_step, "end_step": value.end_step}
    return {
        "task_id": item.task_id, "split": item.split.value, "family": item.family.value,
        "map_id": item.map_id, "start": state(item.start), "goal": state(item.goal),
        "robot_radius": item.robot_radius, "safety_margin": item.safety_margin,
        "constraints": [constraint(value) for value in item.constraints],
    }


@dataclass(frozen=True, slots=True)
class APGTaskSetManifest:
    data: dict[str, object]

    @property
    def dataset_sha256(self) -> str:
        return str(self.data["dataset_sha256"])


def save_apg_task_set(
    task_set: APGTaskSet,
    output_directory: Path,
    *,
    overwrite: bool = False,
    config: APGTaskSetConfig = APGTaskSetConfig(),
) -> APGTaskSetManifest:
    if not isinstance(task_set, APGTaskSet):
        raise TypeError("task_set must be APGTaskSet")
    directory = Path(output_directory)
    directory.mkdir(parents=True, exist_ok=True)
    known = ("manifest.json", *FILES)
    existing = [name for name in known if (directory / name).exists()]
    if existing and not overwrite:
        raise FileExistsError("canonical APG task set files already exist")
    payloads: dict[str, bytes] = {
        "maps.json": _bytes([_map_data(item) for item in task_set.maps]),
    }
    for split in APGTaskSplit:
        payloads[f"{split.value}.jsonl"] = b"".join(
            _bytes(_task_data(item)) for item in task_set.tasks_for_split(split))
    hashes = {name.replace(".", "_").replace("jsonl", "sha256").replace("json", "sha256"):
              _sha(data) for name, data in payloads.items()}
    counts = {split.value: len(task_set.tasks_for_split(split)) for split in APGTaskSplit}
    family_counts = {
        split.value: {
            family.value: sum(task.family is family
                              for task in task_set.tasks_for_split(split))
            for family in APGTaskFamily}
        for split in APGTaskSplit}
    combined = "".join(_sha(payloads[name]) for name in FILES).encode("ascii")
    manifest = {
        "schema_version": 1, "dataset_name": "APG Task Set v1",
        "generator_version": 1,
        "train_seed": config.train_seed, "validation_seed": config.validation_seed,
        "test_seed": config.test_seed,
        "train_count": counts["train"], "validation_count": counts["validation"],
        "test_count": counts["test"], "total_count": sum(counts.values()),
        "family_counts_by_split": family_counts,
        "map_ids": [item.map_id for item in task_set.maps],
        "max_constraints": config.max_constraints,
        "robot_radius": config.robot_radius, "safety_margin": config.safety_margin,
        "dynamics": {"dt": .5, "vmax": 1.5, "amax": 1.},
        "primitive_library": {"acceleration_levels": 1, "primitive_steps": 2,
                              "num_primitives": 5},
        "planner_audit_config": {"heuristic_weight": 1., "maximum_decision_horizon": 32},
        **hashes, "dataset_sha256": _sha(combined),
    }
    for name, data in payloads.items():
        (directory / name).write_bytes(data)
    (directory / "manifest.json").write_bytes(_bytes(manifest))
    return APGTaskSetManifest(manifest)


def _state(data: dict[str, object]) -> State2D:
    return State2D(data["px"], data["py"], data["vx"], data["vy"], data["t"])  # type: ignore[arg-type]


def load_apg_task_set(directory: Path, *, verify_hashes: bool = True) -> APGTaskSet:
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        raise ValueError("unsupported APG task set schema")
    payloads = {name: (directory / name).read_bytes() for name in FILES}
    if verify_hashes:
        for name, data in payloads.items():
            key = name.replace(".", "_").replace("jsonl", "sha256").replace("json", "sha256")
            if manifest.get(key) != _sha(data):
                raise ValueError(f"{name} SHA-256 mismatch")
        combined = "".join(_sha(payloads[name]) for name in FILES).encode("ascii")
        if manifest.get("dataset_sha256") != _sha(combined):
            raise ValueError("dataset SHA-256 mismatch")
    maps = tuple(APGMapSpec(
        item["map_id"], item["width"], item["height"], item["resolution"],
        item["origin_x"], item["origin_y"],
        tuple(tuple(cell) for cell in item["occupied_cells"]),
    ) for item in json.loads(payloads["maps.json"]))
    splits: dict[APGTaskSplit, tuple[APGTask, ...]] = {}
    for split in APGTaskSplit:
        rows = [json.loads(line) for line in
                payloads[f"{split.value}.jsonl"].decode("utf-8").splitlines()]
        tasks = []
        for row in rows:
            constraints = tuple(SpaceTimeConstraint(**item) for item in row["constraints"])
            tasks.append(APGTask(
                row["task_id"], APGTaskSplit(row["split"]), APGTaskFamily(row["family"]),
                row["map_id"], _state(row["start"]), _state(row["goal"]),
                row["robot_radius"], row["safety_margin"], constraints))
        splits[split] = tuple(tasks)
    result = APGTaskSet(1, maps, splits[APGTaskSplit.TRAIN],
                        splits[APGTaskSplit.VALIDATION], splits[APGTaskSplit.TEST])
    if (len(result.train) != manifest["train_count"]
            or len(result.validation) != manifest["validation_count"]
            or len(result.test) != manifest["test_count"]):
        raise ValueError("manifest task counts mismatch")
    return result
