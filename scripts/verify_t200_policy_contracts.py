"""Independent acceptance checks for the T200 policy contracts."""

from __future__ import annotations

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
from diffguide_cbs.search import MotionPrimitiveAStar


def verify() -> None:
    spec = PolicyObservationSpec(max_constraints=1, sdf_sample_distance=0.5)
    library = FixedMotionPrimitiveLibrary(
        amax=1.0, acceleration_levels=1, primitive_steps=2
    )
    action_spec = PrimitiveActionSpec.from_library(library)
    assert action_spec.num_primitives == len(library) == 5

    sdf = OccupancyGridSDF(torch.zeros((8, 8), dtype=torch.bool), 1.0)
    builder = PolicyObservationBuilder(map_sdf=sdf, spec=spec)
    states = [State2D(2.5, 2.5, 0, 0, 1), State2D(4.5, 3.5, 1, 0, 2)]
    goals = [State2D(6.5, 5.5, 0, 0, 8), State2D(1.5, 6.5, 0, 0, 8)]
    constraints = [
        [
            SpaceTimeConstraint(2, 5.5, 2.5, 0.4, 3, 4),
            SpaceTimeConstraint(1, 3.5, 2.5, 0.3, 2, 5),
        ],
        [],
    ]
    snapshot = tuple(tuple(items) for items in constraints)
    observation = builder.build(
        states, goals, constraints, robot_radius=0.2, safety_margin=0.1
    )
    assert tuple(tuple(items) for items in constraints) == snapshot
    assert observation.ego_state.shape == (2, 4)
    assert observation.goal_delta.tolist()[0] == [4.0, 3.0, 0.0, 0.0]
    assert observation.local_sdf.shape == (2, 9)
    assert observation.constraint_features.shape == (2, 1, 5)
    assert observation.constraint_mask.tolist() == [[True], [False]]
    assert torch.count_nonzero(observation.constraint_features[1]) == 0
    assert observation.flatten().shape == (2, observation.flat_feature_dim)

    scores = torch.tensor([[1.0, -1.0e30, 1.0, 0.0, -2.0],
                           [0.0, 0.0, 0.0, 0.0, 0.0]])
    saved_scores = scores.clone()
    action = PrimitiveScoreAction(scores)
    action_spec.validate_action(action)
    ranking = action.full_ranking()
    assert torch.equal(scores, saved_scores)
    assert ranking.tolist() == [[0, 2, 3, 4, 1], [0, 1, 2, 3, 4]]
    assert ranking.dtype == torch.long
    assert all(sorted(row) == list(range(len(library))) for row in ranking.tolist())
    assert ranking[0, -1].item() == 1
    assert not hasattr(action, "topk")
    assert not hasattr(action, "legal_mask")

    policy_files = tuple((ROOT / "src" / "diffguide_cbs" / "policy").glob("*.py"))
    policy_text = "\n".join(path.read_text(encoding="utf-8").lower() for path in policy_files)
    assert "class apg" not in policy_text
    assert "class ppo" not in policy_text
    assert "topk(" not in policy_text
    assert not any("policy" in name for name in MotionPrimitiveAStar.__dict__)


def main() -> None:
    verify()
    print("T200 policy observation and action contracts validation passed")


if __name__ == "__main__":
    main()
