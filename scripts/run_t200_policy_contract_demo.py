"""Generate deterministic T200 policy-contract demonstration artifacts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.geometry import OccupancyGridSDF
from diffguide_cbs.policy import (
    PolicyObservationBuilder,
    PolicyObservationSpec,
    PrimitiveActionSpec,
    PrimitiveScoreAction,
)
from diffguide_cbs.primitives import FixedMotionPrimitiveLibrary


def tensor_record(tensor: torch.Tensor, description: str) -> dict[str, object]:
    return {
        "shape": list(tensor.shape),
        "dtype": str(tensor.dtype),
        "device": str(tensor.device),
        "values": tensor.tolist(),
        "description": description,
    }


def main() -> None:
    output = ROOT / "artifacts" / "t200" / "demo"
    output.mkdir(parents=True, exist_ok=True)
    occupancy = torch.zeros((10, 10), dtype=torch.bool)
    occupancy[4:6, 5] = True
    sdf = OccupancyGridSDF(occupancy, 1.0)
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=1, primitive_steps=2
    )
    states = [State2D(2.5, 2.5, 0, 0, 0), State2D(7.5, 2.5, 0.2, 0, 1)]
    goals = [State2D(8.5, 7.5, 0, 0, 10), State2D(1.5, 7.5, 0, 0, 10)]
    constraints = [
        [SpaceTimeConstraint(1, 4.5, 3.5, 0.5, 1, 3)],
        [
            SpaceTimeConstraint(0, 6.5, 3.5, 0.5, 2, 4),
            SpaceTimeConstraint(2, 5.5, 4.5, 0.4, 3, 5),
        ],
    ]
    observation = PolicyObservationBuilder(
        map_sdf=sdf,
        spec=PolicyObservationSpec(max_constraints=2, sdf_sample_distance=0.5),
    ).build(states, goals, constraints, robot_radius=0.25, safety_margin=0.05)
    controls = library.to_action_tensor()[:, 0, :]
    scores = observation.goal_delta[:, :2] @ controls.T
    action = PrimitiveScoreAction(scores)
    PrimitiveActionSpec.from_library(library).validate_action(action)
    ranking = action.full_ranking()
    expected = list(range(len(library)))
    assert all(sorted(row) == expected for row in ranking.tolist())

    observation_json = {
        "ego_state": tensor_record(observation.ego_state, "[px, py, vx, vy]"),
        "goal_delta": tensor_record(
            observation.goal_delta, "[goal_px-px, goal_py-py, goal_vx-vx, goal_vy-vy]"
        ),
        "local_sdf": tensor_record(
            observation.local_sdf, "9-point circle clearance samples"
        ),
        "constraint_features": tensor_record(
            observation.constraint_features,
            "[relative_x, relative_y, radius, relative_start, relative_end]",
        ),
        "constraint_mask": tensor_record(
            observation.constraint_mask, "true means a real constraint; false means padding"
        ),
        "flattened": tensor_record(observation.flatten(), "fixed-order flat observation"),
    }
    action_json = {
        "scores": tensor_record(
            action.scores,
            "one score per fixed primitive; higher means inspected earlier",
        )
    }
    ranking_json = {
        "ranking": tensor_record(
            ranking, "complete primitive_id permutation in descending score order"
        )
    }
    metadata = {
        "task": "T200",
        "batch_size": observation.batch_size,
        "num_primitives": len(library),
        "primitive_id_equals_score_column": True,
        "heuristic": "dot product of first acceleration and relative goal position",
        "search_integration": False,
        "shared_contract": "fixed heuristic, future APG, and future PPO all output [B,N] scores",
    }
    for name, payload in (
        ("observation.json", observation_json),
        ("action.json", action_json),
        ("ranking.json", ranking_json),
        ("metadata.json", metadata),
    ):
        (output / name).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    lines = [
        f"batch={observation.batch_size}, primitives={len(library)}",
        f"observation={tuple(observation.flatten().shape)}",
        f"scores={tuple(action.scores.shape)}, ranking={ranking.tolist()}",
        "T200 policy contract demo completed",
    ]
    text = "\n".join(lines) + "\n"
    (output / "stdout.log").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
