"""Deterministic non-learning choices inside a valid FOCAL set."""

from __future__ import annotations

import random
from enum import Enum
import math
from collections.abc import Sequence

from diffguide_cbs.core import SpaceTimeConstraint, State2D
from diffguide_cbs.search.contracts import SearchContractError
from diffguide_cbs.search.focal import FocalCandidate, FocalSnapshot


class SearchMode(str, Enum):
    ANCHOR = "anchor"
    FOCAL = "focal"


class FocalStrategy(str, Enum):
    FIFO = "fifo"
    RANDOM = "random"
    GEOMETRY = "geometry"
    CONSTRAINT_RISK = "constraint_risk"
    ANCHOR_COMPATIBLE = "anchor_compatible"


def _as_strategy(value: FocalStrategy | str) -> FocalStrategy:
    if isinstance(value, FocalStrategy):
        return value
    if isinstance(value, str):
        try:
            return FocalStrategy(value)
        except ValueError as error:
            raise ValueError(f"unsupported focal_strategy: {value!r}") from error
    raise TypeError("focal_strategy must be a FocalStrategy or exact strategy string")


def select_focal_candidate(
    snapshot: FocalSnapshot,
    *,
    strategy: FocalStrategy | str,
    rng: random.Random | None = None,
) -> tuple[FocalCandidate, float]:
    """Select one candidate; this function never changes membership."""
    strategy = _as_strategy(strategy)
    candidates = snapshot.focal
    if strategy is FocalStrategy.FIFO:
        selected = min(candidates, key=lambda item: (item.insertion_sequence, item.node_id))
        return selected, float(selected.insertion_sequence)
    if strategy is FocalStrategy.RANDOM:
        if rng is None:
            raise ValueError("Random FOCAL selection requires a local random generator")
        stable = sorted(
            candidates,
            key=lambda item: (item.state_key, item.g, item.conflict_path, item.node_id),
        )
        selected = rng.choice(stable)
        return selected, 0.0
    if strategy is FocalStrategy.GEOMETRY:
        selected = min(
            candidates,
            key=lambda item: (
                item.geometry_score, item.h, item.insertion_sequence, item.node_id
            ),
        )
        return selected, selected.geometry_score
    if strategy is FocalStrategy.CONSTRAINT_RISK:
        selected = min(
            candidates,
            key=lambda item: (
                item.constraint_risk_score,
                item.h,
                item.insertion_sequence,
                item.node_id,
            ),
        )
        return selected, selected.constraint_risk_score
    selected = min(
        candidates,
        key=lambda item: (item.anchor_score, item.h, item.g, item.node_id),
    )
    return selected, selected.anchor_score


def constraint_risk_score(
    state: State2D,
    constraints: Sequence[SpaceTimeConstraint],
    *,
    edge_horizon: int,
    tolerance: float = 1e-12,
) -> float:
    """Return negative minimum circular clearance for the current edge window."""
    if not isinstance(state, State2D):
        raise TypeError("state must be a State2D")
    if isinstance(edge_horizon, bool) or not isinstance(edge_horizon, int) or edge_horizon < 1:
        raise ValueError("edge_horizon must be a positive integer")
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)):
        raise TypeError("tolerance must be a finite non-negative real number")
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be a finite non-negative real number")
    active = tuple(
        constraint
        for constraint in constraints
        if not isinstance(constraint, SpaceTimeConstraint)
        or constraint.end_step >= state.t and constraint.start_step <= state.t + edge_horizon
    )
    if any(not isinstance(item, SpaceTimeConstraint) for item in active):
        raise TypeError("constraints must contain only SpaceTimeConstraint values")
    if not active:
        return 0.0
    min_clearance = min(
        math.hypot(state.px - item.center_x, state.py - item.center_y) - item.radius
        for item in active
    )
    if min_clearance < -tolerance:
        raise SearchContractError(
            "valid OPEN node has negative hard-constraint clearance: "
            f"state={state!r}, clearance={min_clearance!r}"
        )
    return -min_clearance
