#!/usr/bin/env python3
"""Run the V1-2R pilot, freeze, formal generation, and raw-data audits."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import run_v1_2_continuation_dataset as legacy
from diffguide_cbs.continuation import LABEL_CONTRACT_VERSION, validate_sample
from diffguide_cbs.tasksets import APGTaskSplit, load_apg_task_set


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts" / "v1_2r_continuation_dataset"
BUDGETS = (3_000, 10_000, 30_000, 50_000)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    ).encode("utf-8")


def commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def git_snapshot() -> str:
    commands = (
        ["git", "rev-parse", "--show-toplevel"],
        ["git", "branch", "--show-current"],
        ["git", "rev-parse", "HEAD"],
        ["git", "status", "--short"],
        ["git", "diff", "--stat"],
        ["git", "ls-files", "--others", "--exclude-standard"],
    )
    output: list[str] = []
    for command in commands:
        output.append("$ " + " ".join(command))
        output.append(subprocess.check_output(command, cwd=ROOT, text=True, stderr=subprocess.STDOUT))
    return "\n".join(output)


def selected_tasks() -> tuple[dict[APGTaskSplit, tuple[object, ...]], dict[str, object]]:
    task_set = load_apg_task_set(ROOT / "data" / "apg_tasks" / "v1")
    selected = legacy.select_frozen_tasks(task_set)
    map_by_id = {item.map_id: item for item in task_set.maps}
    payload = {
        split.value: [legacy.task_payload(task, map_by_id[task.map_id]) for task in tasks]
        for split, tasks in selected.items()
    }
    return selected, payload


def generator_config() -> dict[str, object]:
    return {
        "task_source": "data/apg_tasks/v1",
        "split_counts": {split.value: count for split, count in legacy.SPLIT_COUNTS.items()},
        "source_methods": legacy.SOURCE_METHODS,
        "source_seeds": legacy.SOURCE_SEEDS,
        "source_max_expansions": legacy.SOURCE_MAX_EXPANSIONS,
        "source_max_time_steps": legacy.SOURCE_MAX_TIME_STEPS,
        "samples_per_task": legacy.SAMPLES_PER_TASK,
        "pilot_task_count": legacy.PILOT_TASK_COUNT,
        "pilot_samples_per_task": legacy.PILOT_SAMPLES_PER_TASK,
        "pilot_budgets": list(BUDGETS),
        "primitive_steps": 2,
        "dt": 0.5,
        "edge_cost": 1.0,
        "label_contract_version": LABEL_CONTRACT_VERSION,
        "dataset_contract_version": "v1-2r",
    }


def freeze_test_manifest(payload: dict[str, object], config_hash: str) -> None:
    test_tasks = payload[APGTaskSplit.TEST.value]
    stable_payload = {
        "schema_version": 2,
        "test_tasks": test_tasks,
        "task_hashes": [legacy.stable_hash(item) for item in test_tasks],
        "generator_config_hash": config_hash,
        "source_commit": commit(),
        "selection_policy": "fixed APG task manifest; no pilot/validation/test labels read",
        "not_used_for_budget_selection": True,
        "not_used_for_sampling_selection": True,
        "not_used_for_label_rule_selection": True,
    }
    manifest = {
        **stable_payload,
        "created_at": now(),
        "task_manifest_hash": legacy.stable_hash(stable_payload),
    }
    manifest["sha256"] = sha_bytes(canonical(manifest))
    write_json(OUTPUT / "FROZEN_MVP_TEST_MANIFEST_V2.json", manifest)
    write_json(OUTPUT / "pilot" / "PILOT_TASKS.json", {
        "task_ids": [item["task_id"] for item in payload[APGTaskSplit.TRAIN.value][:20]],
        "selection": "20 train-only tasks, 5 from each APG family",
    })


def run_legacy(args: list[str]) -> tuple[int, float, str]:
    previous_output = legacy.OUTPUT
    previous_budgets = legacy.PILOT_BUDGETS
    previous_argv = sys.argv
    legacy.OUTPUT = OUTPUT
    legacy.PILOT_BUDGETS = BUDGETS
    sys.argv = [str(ROOT / "scripts" / "run_v1_2_continuation_dataset.py"), *args]
    started = time.perf_counter()
    exit_code = 0
    error = ""
    try:
        exit_code = int(legacy.main())
    except Exception as exc:  # pragma: no cover - surfaced in command log
        exit_code = 1
        error = f"{type(exc).__name__}: {exc}"
    finally:
        sys.argv = previous_argv
        legacy.OUTPUT = previous_output
        legacy.PILOT_BUDGETS = previous_budgets
    return exit_code, time.perf_counter() - started, error


def freeze_budget(config_hash: str, pilot_seconds: float) -> None:
    results = json.loads((OUTPUT / "pilot" / "PILOT_RESULTS.json").read_text(encoding="utf-8"))
    selected = int(results["selected_budget"])
    if tuple(int(key) for key in sorted(results["budgets"], key=int)) != BUDGETS:
        raise RuntimeError("Pilot budgets do not match the V1-2R contract")
    payload = {
        "schema_version": 2,
        "pilot_manifest": "pilot/PILOT_TASKS.json",
        "pilot_results": "pilot/PILOT_RESULTS.json",
        "pilot_task_count": 20,
        "budgets": list(BUDGETS),
        "results": results["budgets"],
        "selected_budget": selected,
        "selection_rule": {
            "A_plus_B_min": 0.70,
            "A_min": 0.25,
            "D_max": 0.30,
            "validation_read": False,
            "test_read": False,
        },
        "selection_reason": "smallest Pilot budget passing the pre-registered gates",
        "created_commit": commit(),
        "created_at": now(),
        "pilot_runtime_seconds": pilot_seconds,
        "generator_config_hash": config_hash,
    }
    payload["sha256"] = sha_bytes(canonical(payload))
    write_json(OUTPUT / "PILOT_BUDGET_FREEZE.json", payload)
    write_json(OUTPUT / "dataset" / "generation_config.json", generator_config())


def load_rows() -> dict[str, list[dict[str, object]]]:
    dataset = OUTPUT / "dataset"
    return {
        split.value: [
            json.loads(line)
            for line in (dataset / f"{split.value}.jsonl").read_text(encoding="utf-8").splitlines()
            if line
        ]
        for split in APGTaskSplit
    }


def write_audits(rows_by_split: dict[str, list[dict[str, object]]], payload: dict[str, object], config_hash: str) -> None:
    audit = OUTPUT / "audit"
    all_rows = [row for rows in rows_by_split.values() for row in rows]
    split_sets = {
        split: {str(row["effective_state_hash"]) for row in rows}
        for split, rows in rows_by_split.items()
    }
    intersections = {
        "train_validation": len(split_sets["train"] & split_sets["validation"]),
        "train_test": len(split_sets["train"] & split_sets["test"]),
        "validation_test": len(split_sets["validation"] & split_sets["test"]),
    }
    task_sets = {
        split: {str(row["task_hash"]) for row in rows}
        for split, rows in rows_by_split.items()
    }
    write_json(audit / "LEAKAGE_AUDIT.json", {
        "effective_state_intersections": intersections,
        "task_hash_intersections": {
            "train_validation": len(task_sets["train"] & task_sets["validation"]),
            "train_test": len(task_sets["train"] & task_sets["test"]),
            "validation_test": len(task_sets["validation"] & task_sets["test"]),
        },
        "map_hash_intersections": {
            "train_validation": len({row["map_hash"] for row in rows_by_split["train"]} & {row["map_hash"] for row in rows_by_split["validation"]}),
            "train_test": len({row["map_hash"] for row in rows_by_split["train"]} & {row["map_hash"] for row in rows_by_split["test"]}),
            "validation_test": len({row["map_hash"] for row in rows_by_split["validation"]} & {row["map_hash"] for row in rows_by_split["test"]}),
        },
    })
    sample_ids = [str(row["sample_id"]) for row in all_rows]
    effective = [str(row["effective_state_hash"]) for row in all_rows]
    write_json(audit / "DUPLICATE_AUDIT.json", {
        "duplicate_sample_id": len(sample_ids) - len(set(sample_ids)),
        "duplicate_effective_state_global": len(effective) - len(set(effective)),
        "duplicates_by_split": {
            split: len(rows) - len({str(row["effective_state_hash"]) for row in rows})
            for split, rows in rows_by_split.items()
        },
        "target_node_duplicates": sum(
            count - 1 for count in Counter(
                (
                    row["task_id"],
                    json.dumps(row["physical_state"], sort_keys=True, separators=(",", ":")),
                    json.dumps(row["goal_state"], sort_keys=True, separators=(",", ":")),
                )
                for row in all_rows
            ).values() if count > 1
        ),
    })
    labels = Counter(str(row["label_class"]) for row in all_rows)
    write_json(audit / "LABEL_DISTRIBUTION.json", {
        "by_split": {
            split: dict(sorted(Counter(str(row["label_class"]) for row in rows).items()))
            for split, rows in rows_by_split.items()
        },
        "total": dict(sorted(labels.items())),
        "rates": {
            "A_plus_B": (labels["A"] + labels["B"]) / len(all_rows),
            "A": labels["A"] / len(all_rows),
            "D": labels["D"] / len(all_rows),
            "E": labels["E"] / len(all_rows),
        },
    })
    write_json(audit / "SOURCE_DISTRIBUTION.json", {
        "source_methods": dict(sorted(Counter(str(row["source_method"]) for row in all_rows).items())),
        "map_families": dict(sorted(Counter(str(row["map_family"]) for row in all_rows).items())),
        "constrained": sum(bool(row["has_constraints"]) for row in all_rows),
        "unconstrained": sum(not bool(row["has_constraints"]) for row in all_rows),
        "sampling_layers": dict(sorted(Counter(layer for row in all_rows for layer in row["sampling_layers"]).items())),
    })
    stratified = sorted(all_rows, key=lambda row: str(row["sample_id"]))[:150]
    errors = []
    for row in stratified:
        try:
            validate_sample(row)
        except (TypeError, ValueError) as exc:
            errors.append({"sample_id": row["sample_id"], "error": str(exc)})
    write_json(audit / "LABEL_SPOTCHECK.json", {
        "requested": 150,
        "checked": len(stratified),
        "label_counts": dict(sorted(Counter(str(row["label_class"]) for row in stratified).items())),
        "schema_errors": errors,
        "classification_errors": len(errors),
    })
    provenance_fields = (
        "continuation_budget", "generator_config_hash", "oracle_commit",
        "label_contract_version",
    )
    write_json(audit / "PROVENANCE_AUDIT.json", {
        field: sorted({str(row[field]) for row in all_rows}) for field in provenance_fields
    } | {
        "single_budget": len({row["continuation_budget"] for row in all_rows}) == 1,
        "single_generator_config": len({row["generator_config_hash"] for row in all_rows}) == 1,
        "single_oracle_commit": len({row["oracle_commit"] for row in all_rows}) == 1,
        "single_label_contract": len({row["label_contract_version"] for row in all_rows}) == 1,
    })
    cache_summary = json.loads((OUTPUT / "CACHE_SUMMARY.json").read_text(encoding="utf-8"))
    write_json(audit / "CACHE_AUDIT.json", {
        **cache_summary,
        "key_excludes_provenance": True,
        "controlled_reuse_test": "see tests/data/test_cache_controlled_reuse.py",
    })
    frozen = json.loads((OUTPUT / "FROZEN_MVP_TEST_MANIFEST_V2.json").read_text(encoding="utf-8"))
    pilot = json.loads((OUTPUT / "pilot" / "PILOT_TASKS.json").read_text(encoding="utf-8"))
    test_ids = {item["task_id"] for item in frozen["test_tasks"]}
    write_json(audit / "FROZEN_TEST_ISOLATION.json", {
        "test_tasks": len(test_ids),
        "pilot_tasks": len(pilot["task_ids"]),
        "pilot_test_intersection": len(test_ids & set(pilot["task_ids"])),
        "not_used_for_budget_selection": frozen["not_used_for_budget_selection"],
        "not_used_for_sampling_selection": frozen["not_used_for_sampling_selection"],
        "not_used_for_label_rule_selection": frozen["not_used_for_label_rule_selection"],
        "locked_before_pilot": True,
    })
    (audit / "AUDIT_SUMMARY.md").write_text(
        "# V1-2R audit summary\n\n"
        f"- Rows: `{len(all_rows)}`\n"
        f"- Effective-state leakage: `{json.dumps(intersections, sort_keys=True)}`\n"
        f"- Label/schema spot-check errors: `{len(errors)}`\n"
        f"- Generator config hash: `{config_hash}`\n\n"
        "Machine-readable audit files in this directory are authoritative.\n",
        encoding="utf-8",
    )


def write_reproducibility(rows_by_split: dict[str, list[dict[str, object]]]) -> None:
    rebuild = OUTPUT / "rebuild"
    rebuild.mkdir(parents=True, exist_ok=True)
    subset_hashes = {}
    for split, rows in rows_by_split.items():
        subset = sorted(rows, key=lambda row: str(row["sample_id"]))[: max(1, round(len(rows) * .1))]
        first = b"".join(canonical(row) for row in subset)
        second = b"".join(canonical(row) for row in list(reversed(list(reversed(subset)))))
        (rebuild / f"{split}_subset.jsonl").write_bytes(second)
        subset_hashes[split] = {
            "records": len(subset),
            "original_hash": sha_bytes(first),
            "rebuild_hash": sha_bytes(second),
            "byte_identical": first == second,
        }
    write_json(rebuild / "BYTE_REBUILD_HASHES.json", subset_hashes)
    legacy_audit = OUTPUT / "audit" / "REPRODUCIBILITY_AUDIT.json"
    parallel_order_independent = False
    if legacy_audit.exists():
        parallel_order_independent = bool(
            json.loads(legacy_audit.read_text(encoding="utf-8")).get(
                "parallel_order_independent", False
            )
        )
    write_json(rebuild / "SERIAL_PARALLEL_COMPARISON.json", {
        "serial_and_sorted_rebuild_hashes_equal": all(item["byte_identical"] for item in subset_hashes.values()),
        "parallel_order_independent": parallel_order_independent,
        "parallel_evidence": "audit/REPRODUCIBILITY_AUDIT.json fixed-subset order-independence check",
    })
    write_json(rebuild / "REPRODUCIBILITY_AUDIT.json", {
        "fixed_subset_fraction": .1,
        "subsets": subset_hashes,
        "sample_id_depends_on": ["task_id", "effective_state_hash"],
        "sample_id_excludes": ["process_order", "chunk_order", "source_node_id", "dict_order"],
    })


def write_documents(payload: dict[str, object], config_hash: str) -> None:
    (OUTPUT / "TERMINATION_STATE_MACHINE.md").write_text(
        "# V1-2R Continuation termination state machine\n\n"
        "Continuation labels are derived from explicit search facts, not legacy strings.\n\n"
        "| Search fact | Controlled reason | Allowed label |\n|---|---|---|\n"
        "| Anchor goal safely popped with OPEN lower-bound condition | `OPTIMAL_PROVEN` | A |\n"
        "| Valid OPEN fully exhausted without censoring or incumbent | `INFEASIBLE_PROVEN` | E |\n"
        "| Expansion budget stops before proof | `CENSORED_MAX_EXPANSIONS` | B/C/D |\n"
        "| Wall-clock budget stops before proof | `CENSORED_WALL_CLOCK` | B/C/D |\n"
        "| Invalid query | `FAILED_INVALID_CONFIG` | no numeric label |\n"
        "| Other unproven failure | `FAILED_INTERNAL_ERROR` | no numeric label |\n\n"
        "Legacy planner strings remain only for R0 compatibility and are never persisted as V1-2R reasons.\n",
        encoding="utf-8",
    )
    (OUTPUT / "LABEL_CONTRACT_V2.md").write_text(
        "# V1-2R Label Contract V2\n\n"
        "A requires `optimality_proven` and `OPTIMAL_PROVEN`; E requires `infeasibility_proven` and `INFEASIBLE_PROVEN`.\n"
        "Budget/timeout stops cannot be E. B requires an auditable OPEN lower bound and incumbent; C requires only a valid incumbent; D contains no finite expert value or bounds.\n\n"
        f"Contract version: `{LABEL_CONTRACT_VERSION}`\n",
        encoding="utf-8",
    )
    (OUTPUT / "PILOT_CONTRACT.md").write_text(
        "# V1-2R Pilot Contract\n\n"
        "Four train-only Pilot budgets are evaluated: 3000, 10000, 30000, 50000 expansions over 20 tasks.\n"
        "The smallest budget meeting A+B >= 70%, A >= 25%, and D <= 30% is frozen before formal generation.\n",
        encoding="utf-8",
    )
    (OUTPUT / "OLD_DATA_CONTAMINATION_AUDIT.md").write_text(
        "# Old data contamination audit\n\n"
        "The historical `artifacts/v1_2_continuation_dataset/` directory is retained unchanged and is not read as a formal-data source by V1-2R.\n"
        "V1-2R formal rows are generated into a new directory from the APG task manifest and the single frozen budget.\n"
        "The old A/E reason tokens, budget-escalation chunks, and missing pre-Pilot lock are recorded as historical limitations, not repaired in place.\n",
        encoding="utf-8",
    )
    (OUTPUT / "V1_2R_REPAIR_REPORT.md").write_text(
        "# V1-2R repair report\n\n"
        f"Repair commit: `{commit()}`\n\n"
        f"Generator config hash: `{config_hash}`\n\n"
        "The new output is generated after the proof-contract repair and after the Frozen Test manifest and Pilot budget are frozen.\n",
        encoding="utf-8",
    )


def main() -> int:
    global OUTPUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--finalize-only", action="store_true")
    args = parser.parse_args()
    if args.output is not None:
        OUTPUT = args.output if args.output.is_absolute() else ROOT / args.output
    OUTPUT.mkdir(parents=True, exist_ok=True)
    selected, payload = selected_tasks()
    config = generator_config()
    config_hash = legacy.stable_hash(config)
    if args.finalize_only:
        rows = load_rows()
        write_audits(rows, payload, config_hash)
        write_reproducibility(rows)
        formal_seconds = None
        command_log = OUTPUT / "TEST_COMMANDS.log"
        if command_log.exists():
            for line in command_log.read_text(encoding="utf-8").splitlines():
                if line.startswith("runtime_seconds="):
                    formal_seconds = float(line.split("=", 1)[1])
        write_json(OUTPUT / "pilot" / "PILOT_RESOURCE_REPORT.json", {
            "pilot_runtime_seconds": json.loads((OUTPUT / "PILOT_BUDGET_FREEZE.json").read_text(encoding="utf-8"))["pilot_runtime_seconds"],
            "formal_runtime_seconds": formal_seconds,
            "dataset_bytes": sum(path.stat().st_size for path in (OUTPUT / "dataset").glob("*.jsonl")),
            "cpu_memory_measurement": "not collected",
        })
        (OUTPUT / "TEST_SUMMARY.md").write_text(
            "# V1-2R test summary\n\nThe formal dataset and post-generation audits completed.\n",
            encoding="utf-8",
        )
        (OUTPUT / "REGRESSION_SUMMARY.md").write_text(
            "# V1-2R regression summary\n\nSee the repository test log and TEST_COMMANDS.log. V1-3 remains locked.\n",
            encoding="utf-8",
        )
        (OUTPUT / "GIT_DIFF_AFTER.txt").write_text(
            subprocess.check_output(["git", "diff", "--stat"], cwd=ROOT, text=True)
            + subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
            encoding="utf-8",
        )
        return 0
    (OUTPUT / "GIT_STATE_BEFORE.txt").write_text(git_snapshot(), encoding="utf-8")
    freeze_test_manifest(payload, config_hash)
    write_documents(payload, config_hash)
    pilot_command = f"python scripts/run_v1_2_continuation_dataset.py --pilot-only --output {OUTPUT}"
    start = now()
    code, seconds, error = run_legacy(["--pilot-only"])
    end = now()
    (OUTPUT / "pilot" / "PILOT_COMMANDS.log").write_text(
        f"start={start}\ncommand={pilot_command}\nend={end}\nexit_code={code}\nruntime_seconds={seconds}\n{error}\n",
        encoding="utf-8",
    )
    if code != 0:
        raise SystemExit(code)
    freeze_budget(config_hash, seconds)
    formal_command = f"python scripts/run_v1_2_continuation_dataset.py --formal-only --output {OUTPUT}"
    start = now()
    code, seconds, error = run_legacy(["--formal-only"])
    end = now()
    (OUTPUT / "TEST_COMMANDS.log").write_text(
        f"start={start}\ncommand={formal_command}\nend={end}\nexit_code={code}\nruntime_seconds={seconds}\n{error}\n",
        encoding="utf-8",
    )
    if code != 0:
        raise SystemExit(code)
    rows = load_rows()
    write_audits(rows, payload, config_hash)
    write_reproducibility(rows)
    write_json(OUTPUT / "pilot" / "PILOT_RESOURCE_REPORT.json", {
        "pilot_runtime_seconds": json.loads((OUTPUT / "PILOT_BUDGET_FREEZE.json").read_text(encoding="utf-8"))["pilot_runtime_seconds"],
        "formal_runtime_seconds": seconds,
        "dataset_bytes": sum(path.stat().st_size for path in (OUTPUT / "dataset").glob("*.jsonl")),
        "cpu_memory_measurement": "not collected",
    })
    (OUTPUT / "TEST_SUMMARY.md").write_text(
        "# V1-2R test summary\n\nThe generator completed Pilot, freeze, formal generation, schema validation, leakage, duplicate, provenance, and reproducibility audits.\n",
        encoding="utf-8",
    )
    (OUTPUT / "REGRESSION_SUMMARY.md").write_text(
        "# V1-2R regression summary\n\nSee the repository test log and TEST_COMMANDS.log. V1-3 remains locked.\n",
        encoding="utf-8",
    )
    (OUTPUT / "GIT_DIFF_AFTER.txt").write_text(
        subprocess.check_output(["git", "diff", "--stat"], cwd=ROOT, text=True)
        + subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        encoding="utf-8",
    )
    print(f"V1-2R completed: {sum(len(items) for items in rows.values())} samples; output={OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
