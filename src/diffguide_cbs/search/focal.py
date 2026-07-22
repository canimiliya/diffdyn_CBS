"""Small, auditable FOCAL membership primitives for low-level search."""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from numbers import Real
from typing import Any

from diffguide_cbs.core import State2D


def _positive_real(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a finite positive real number")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive real number")
    return float(value)


@dataclass(frozen=True, slots=True)
class FocalCandidate:
    """A current OPEN label exposed to FOCAL without search-side mutation."""

    node_id: int
    state_key: tuple[int, ...]
    state: State2D
    g: float
    h: float
    anchor_score: float
    insertion_sequence: int
    conflict_path: int = 0
    geometry_score: float = 0.0
    constraint_risk_score: float = 0.0

    def __post_init__(self) -> None:
        if isinstance(self.node_id, bool) or not isinstance(self.node_id, int) or self.node_id < 0:
            raise ValueError("node_id must be a non-negative integer")
        if not isinstance(self.state_key, tuple) or any(
            isinstance(item, bool) or not isinstance(item, int) for item in self.state_key
        ):
            raise TypeError("state_key must be a tuple of integers")
        if not isinstance(self.state, State2D):
            raise TypeError("state must be a State2D")
        for name in ("g", "h", "geometry_score", "constraint_risk_score"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite real number")
        if isinstance(self.anchor_score, bool) or not isinstance(self.anchor_score, Real):
            raise TypeError("anchor_score must be a real number")
        if self.g < 0 or self.h < 0:
            raise ValueError("g and h must be non-negative")
        if isinstance(self.insertion_sequence, bool) or not isinstance(self.insertion_sequence, int):
            raise TypeError("insertion_sequence must be an integer")
        if self.insertion_sequence < 0:
            raise ValueError("insertion_sequence must be non-negative")
        if isinstance(self.conflict_path, bool) or not isinstance(self.conflict_path, int):
            raise TypeError("conflict_path must be an integer")
        if self.conflict_path < 0:
            raise ValueError("conflict_path must be non-negative")


@dataclass(frozen=True, slots=True)
class FocalSnapshot:
    """The complete membership decision made immediately before one pop."""

    valid_open: tuple[FocalCandidate, ...]
    focal: tuple[FocalCandidate, ...]
    f_a_min: float
    threshold: float
    epsilon_f: float


def derive_focal_epsilon(f_a_min: float, threshold: float) -> float:
    """Use a scale-aware IEEE tolerance only for boundary comparison."""
    for name, value in (("f_a_min", f_a_min), ("threshold", threshold)):
        if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite real number")
    if f_a_min < 0 or threshold < 0:
        raise ValueError("f_a_min and threshold must be non-negative")
    return 8.0 * sys.float_info.epsilon * max(1.0, abs(f_a_min), abs(threshold))


def build_focal(
    candidates: tuple[FocalCandidate, ...] | list[FocalCandidate],
    *,
    weight: float,
) -> FocalSnapshot:
    """Rebuild FOCAL from valid candidates without retaining hidden state."""
    weight = _positive_real(weight, "weight")
    if weight < 1.0:
        raise ValueError("weight must be at least 1")
    ordered = tuple(sorted(candidates, key=lambda candidate: candidate.node_id))
    valid_open = tuple(
        candidate for candidate in ordered if math.isfinite(candidate.anchor_score)
    )
    if not valid_open:
        raise ValueError("cannot build FOCAL from an empty valid OPEN")
    f_a_min = min(candidate.anchor_score for candidate in valid_open)
    threshold = weight * f_a_min
    epsilon_f = derive_focal_epsilon(f_a_min, threshold)
    focal = tuple(
        candidate
        for candidate in valid_open
        if candidate.anchor_score <= threshold + epsilon_f
    )
    if not focal:
        raise RuntimeError("FOCAL must contain the minimum f_A candidate")
    return FocalSnapshot(valid_open, focal, f_a_min, threshold, epsilon_f)


def candidate_record(
    candidate: FocalCandidate,
    *,
    strategy_score: float,
) -> dict[str, Any]:
    """Return a JSON-ready debug record for one selected candidate."""
    return {
        "node_id": candidate.node_id,
        "state_key": list(candidate.state_key),
        "g": candidate.g,
        "h_A": candidate.h,
        "f_A": candidate.anchor_score,
        "strategy_score": strategy_score,
        "insertion_sequence": candidate.insertion_sequence,
    }
