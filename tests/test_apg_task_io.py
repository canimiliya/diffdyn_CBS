import json

import pytest

from diffguide_cbs.tasksets import (
    APGTaskSetConfig, generate_apg_task_set, load_apg_task_set, save_apg_task_set,
)


def test_canonical_round_trip_hashes_and_overwrite_policy(tmp_path) -> None:
    config = APGTaskSetConfig(train_size=4, validation_size=4, test_size=4)
    task_set, _, _ = generate_apg_task_set(config)
    first = tmp_path / "first"
    manifest = save_apg_task_set(task_set, first, config=config)
    assert load_apg_task_set(first) == task_set
    assert len(manifest.dataset_sha256) == 64
    data = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
    assert data["total_count"] == 12
    assert all((first / f"{name}.jsonl").read_bytes().endswith(b"\n")
               for name in ("train", "validation", "test"))
    with pytest.raises(FileExistsError):
        save_apg_task_set(task_set, first, config=config)
    unknown = first / "user.txt"
    unknown.write_text("keep", encoding="utf-8")
    save_apg_task_set(task_set, first, overwrite=True, config=config)
    assert unknown.read_text(encoding="utf-8") == "keep"
    second = tmp_path / "second"
    save_apg_task_set(task_set, second, config=config)
    for name in ("manifest.json", "maps.json", "train.jsonl",
                 "validation.jsonl", "test.jsonl"):
        assert (first / name).read_bytes() == (second / name).read_bytes()


def test_tampering_and_schema_errors_are_detected(tmp_path) -> None:
    config = APGTaskSetConfig(train_size=4, validation_size=4, test_size=4)
    task_set, _, _ = generate_apg_task_set(config)
    save_apg_task_set(task_set, tmp_path, config=config)
    path = tmp_path / "train.jsonl"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="SHA"):
        load_apg_task_set(tmp_path)
    save_apg_task_set(task_set, tmp_path, overwrite=True, config=config)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    manifest["schema_version"] = 2
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        load_apg_task_set(tmp_path)
