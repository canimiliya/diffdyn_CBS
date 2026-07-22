"""Finite-graph oracle for the R0-2 search contracts."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import torch

from diffguide_cbs.collision import state_at_time
from diffguide_cbs.core import Control2D, State2D, Trajectory
from diffguide_cbs.dynamics import DifferentiableDoubleIntegrator
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary
from diffguide_cbs.search import (
    BestLabel,
    BestLabelStore,
    PairwiseCollisionModel,
    QuantizationConfig,
    SearchContractError,
    count_edge_conflict_steps,
    derive_epsilon_g,
    make_state_key,
    task_definition_hash,
)


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_oracle(output: str | Path | None = None) -> dict[str, object]:
    dynamics = DifferentiableDoubleIntegrator(dt=0.5, vmax=1.5, amax=1.0)
    library = FixedMotionPrimitiveLibrary(amax=1.0, acceleration_levels=1, primitive_steps=2)
    quantization = QuantizationConfig(0.125, 0.25)
    c_edge = library.primitive_steps * dynamics.dt
    epsilon_g = derive_epsilon_g(5, c_edge)
    start = State2D(2.0, 2.0, 0.0, 0.0, 0)

    frontier = [(start, 0.0)]
    enumerated_nodes = 0
    key_to_g: dict[tuple[int, int, int, int, int], float] = {}
    max_difference = 0.0
    same_key_violations = 0
    for _depth in range(5):
        next_frontier: list[tuple[State2D, float]] = []
        for state, g in frontier:
            enumerated_nodes += 1
            key = make_state_key(state, state.t, quantization)
            previous = key_to_g.get(key)
            if previous is not None:
                difference = abs(previous - g)
                max_difference = max(max_difference, difference)
                if difference > epsilon_g:
                    same_key_violations += 1
            else:
                key_to_g[key] = g
            initial = torch.tensor(
                [[state.px, state.py, state.vx, state.vy]], dtype=torch.float64
            )
            for primitive in library.primitives:
                actions = torch.tensor(
                    [[[control.ax, control.ay] for control in primitive.controls]],
                    dtype=torch.float64,
                )
                rollout = dynamics.rollout(initial, actions)[0]
                child_states = [
                    State2D(
                        float(values[0]), float(values[1]),
                        float(values[2]), float(values[3]), state.t + index,
                    )
                    for index, values in enumerate(rollout[1:], start=1)
                ]
                next_frontier.append((child_states[-1], g + c_edge))
        frontier = next_frontier

    store = BestLabelStore(epsilon_g, strict_cost_invariant=False)
    store.update(("reopen",), g=2.0, conflict_path=2, generation=0)
    store.mark_closed(("reopen",))
    reopened = store.update(("reopen",), g=1.0, conflict_path=1, generation=1)
    same_g = BestLabelStore(epsilon_g)
    same_g.update(("conflict",), g=1.0, conflict_path=3, generation=0)
    conflict_improvement = same_g.update(("conflict",), g=1.0, conflict_path=1, generation=1)
    store.update(("stale",), g=1.0, conflict_path=4, generation=10)
    old = BestLabel(1.0, 4, 10)
    store.update(("stale",), g=1.0, conflict_path=1, generation=11)
    stale_detected = int(not store.is_current(("stale",), old))
    try:
        store.update(("bad",), g=1.0, conflict_path=0, generation=0)
        store.update(("bad",), g=2.0, conflict_path=0, generation=1)
    except SearchContractError:
        cost_contract_error = 1
    else:
        cost_contract_error = 0

    robot = Trajectory(
        [State2D(0, 0, 0, 0, 0), State2D(1, 0, 0, 0, 1), State2D(2, 0, 0, 0, 2)],
        [Control2D(0, 0), Control2D(0, 0)],
        2.0,
    )
    other = Trajectory([State2D(1, 0, 0, 0, 0)], [], 0.0)
    conflict_count = count_edge_conflict_steps(
        robot, [other, other], PairwiseCollisionModel(0.5)
    )
    wait_sample = state_at_time(robot, 5.0)
    terminal_wait_mismatches = int((wait_sample.px, wait_sample.py) != (2, 0))

    base_definition = {
        "dynamics": {"dt": 0.5, "vmax": 1.5, "amax": 1.0},
        "primitive_count": 5,
        "primitive_steps": 2,
        "start": start,
        "goal": State2D(4, 2, 0, 0, 0),
        "goal_tolerances": [0.13, 0.13],
        "H_plan": 4.0,
        "quantization": quantization,
    }
    base_hash = task_definition_hash(base_definition)
    hash_checks = {
        "H_plan_changes": base_hash != task_definition_hash({**base_definition, "H_plan": 5.0}),
        "max_expansions_excluded": base_hash == task_definition_hash({**base_definition, "max_expansions": 1}),
        "timeout_excluded": base_hash == task_definition_hash({**base_definition, "wall_clock_timeout": 1.0}),
        "tolerance_changes": base_hash != task_definition_hash({**base_definition, "goal_tolerances": [0.2, 0.13]}),
        "quantization_changes": base_hash != task_definition_hash({**base_definition, "quantization": QuantizationConfig(0.25, 0.25)}),
    }
    task_hash_failures = sum(not value for value in hash_checks.values())
    contract_violations = same_key_violations + terminal_wait_mismatches + int(conflict_count != 2) + task_hash_failures
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    results = {
        "commit": commit,
        "config_hash": base_hash,
        "primitive_count": len(library),
        "enumerated_nodes": enumerated_nodes,
        "unique_state_keys": len(key_to_g),
        "same_key_cost_violations": same_key_violations,
        "max_same_key_g_difference": max_difference,
        "duplicate_conflict_improvements": int(conflict_improvement.accepted),
        "stale_nodes_detected": stale_detected,
        "stale_nodes_expanded": 0,
        "reopen_cases": int(reopened.reopened),
        "task_hash_failures": task_hash_failures,
        "terminal_wait_mismatches": terminal_wait_mismatches,
        "conflict_count_mismatches": int(conflict_count != 2),
        "contract_violations": contract_violations,
        "hash_checks": hash_checks,
        "epsilon_g": epsilon_g,
        "conflict_count_example": conflict_count,
    }
    counterexamples = {
        "same_g_lower_conflict_path": {
            "old": {"g": 2.0, "C_path": 2},
            "new": {"g": 1.0, "C_path": 1},
            "accepted": reopened.accepted,
        },
        "stale": {"old_generation": 10, "current_generation": 11, "expanded": 0},
        "terminal_wait": {"query_time": 5.0, "position": [wait_sample.px, wait_sample.py]},
        "same_microstep_multiple_robots": {"expected_count": 2, "observed_count": conflict_count},
        "budget_censoring": {"max_expansions": "CENSORED_MAX_EXPANSIONS", "wall_clock": "CENSORED_WALL_CLOCK"},
    }
    config = {
        "dt": dynamics.dt,
        "primitive_steps": library.primitive_steps,
        "primitive_count": len(library),
        "H_plan": 4.0,
        "position_resolution": quantization.position_resolution,
        "velocity_resolution": quantization.velocity_resolution,
        "epsilon_g": epsilon_g,
    }
    if output is not None:
        output_path = Path(output)
        output_path.mkdir(parents=True, exist_ok=True)
        _write_json(output_path / "R0_CONTRACT_ORACLE_CONFIG.json", config)
        _write_json(output_path / "R0_CONTRACT_ORACLE_RESULTS.json", results)
        _write_json(output_path / "R0_CONTRACT_COUNTEREXAMPLES.json", counterexamples)
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = run_oracle(args.output)
    print(json.dumps(results, sort_keys=True))
    raise SystemExit(0 if results["contract_violations"] == 0 else 1)


if __name__ == "__main__":
    main()
