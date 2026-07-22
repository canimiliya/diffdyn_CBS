"""Evidence checks for the V1-2R frozen output."""

from __future__ import annotations

import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "artifacts" / "v1_2r_continuation_dataset"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(split: str) -> list[dict]:
    return [
        json.loads(line)
        for line in (OUTPUT / "dataset" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]


@pytest.fixture(scope="module", autouse=True)
def require_frozen_output():
    if not (
        (OUTPUT / "PILOT_BUDGET_FREEZE.json").exists()
        and (OUTPUT / "dataset" / "train.jsonl").exists()
        and (OUTPUT / "audit" / "CACHE_AUDIT.json").exists()
    ):
        pytest.skip("V1-2R generated artifacts are not present")


def test_pilot_budget_freeze_is_exact_and_train_only():
    freeze = read_json(OUTPUT / "PILOT_BUDGET_FREEZE.json")
    pilot = read_json(OUTPUT / "pilot" / "PILOT_RESULTS.json")
    assert freeze["budgets"] == [3000, 10000, 30000, 50000]
    assert sorted(map(int, pilot["budgets"])) == freeze["budgets"]
    assert len(pilot["pilot_tasks"]) == 20
    assert pilot["test_tasks_used_for_selection"] is False
    assert freeze["selected_budget"] == 30000


def test_formal_split_counts_and_single_provenance():
    rows = {split: read_rows(split) for split in ("train", "validation", "test")}
    assert {split: len(items) for split, items in rows.items()} == {
        "train": 1611,
        "validation": 537,
        "test": 1074,
    }
    all_rows = [row for items in rows.values() for row in items]
    assert {row["continuation_budget"] for row in all_rows} == {30000}
    assert len({row["generator_config_hash"] for row in all_rows}) == 1
    assert len({row["oracle_commit"] for row in all_rows}) == 1
    assert {row["label_contract_version"] for row in all_rows} == {"continuation-label-v2"}


def test_frozen_test_isolation_and_repaired_label_proofs():
    rows = {split: read_rows(split) for split in ("train", "validation", "test")}
    for left, right in (("train", "validation"), ("train", "test"), ("validation", "test")):
        assert {row["sample_id"] for row in rows[left]}.isdisjoint(row["sample_id"] for row in rows[right])
        assert {row["effective_state_hash"] for row in rows[left]}.isdisjoint(
            row["effective_state_hash"] for row in rows[right]
        )
    for row in [item for items in rows.values() for item in items]:
        if row["label_class"] == "A":
            assert row["termination_reason"] == "OPTIMAL_PROVEN"
        elif row["label_class"] == "E":
            assert row["termination_reason"] == "INFEASIBLE_PROVEN"
        elif row["label_class"] == "D":
            assert row["termination_reason"] in {"CENSORED_MAX_EXPANSIONS", "CENSORED_WALL_CLOCK"}
            assert row["J_expert"] is None
            assert row["lower_bound"] is None
            assert row["upper_bound"] is None


def test_cache_and_reproducibility_audits_pass():
    cache = read_json(OUTPUT / "audit" / "CACHE_AUDIT.json")
    rebuild = read_json(OUTPUT / "rebuild" / "BYTE_REBUILD_HASHES.json")
    comparison = read_json(OUTPUT / "rebuild" / "SERIAL_PARALLEL_COMPARISON.json")
    assert cache["key_excludes_provenance"] is True
    assert all(item["byte_identical"] for item in rebuild.values())
    assert comparison["parallel_order_independent"] is True
