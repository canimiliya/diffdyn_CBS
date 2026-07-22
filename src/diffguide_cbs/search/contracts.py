"""Frozen contracts shared by finite low-level search and its auditors."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from dataclasses import dataclass
from numbers import Real
from typing import Any, Mapping

from diffguide_cbs.core import State2D


class SearchContractError(RuntimeError):
    """A runtime violation of the frozen finite-search contract."""


@dataclass(frozen=True, slots=True)
class QuantizationConfig:
    position_resolution: float
    velocity_resolution: float
    version: str = "state-key-v1"

    def __post_init__(self) -> None:
        for name in ("position_resolution", "velocity_resolution"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite positive real number")
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be a finite positive real number")
        if not isinstance(self.version, str) or not self.version:
            raise ValueError("version must be a non-empty string")

    @property
    def config_hash(self) -> str:
        return _sha256(_canonical_json({
            "position_resolution": self.position_resolution,
            "velocity_resolution": self.velocity_resolution,
            "version": self.version,
        }))


def _quantize_half_away_from_zero(value: float, resolution: float) -> int:
    scaled = value / resolution
    return math.floor(scaled + 0.5) if scaled >= 0 else math.ceil(scaled - 0.5)


def _as_quantization_config(config: QuantizationConfig | Mapping[str, Any]) -> QuantizationConfig:
    if isinstance(config, QuantizationConfig):
        return config
    if isinstance(config, Mapping):
        return QuantizationConfig(
            position_resolution=config["position_resolution"],
            velocity_resolution=config["velocity_resolution"],
            version=config.get("version", "state-key-v1"),
        )
    raise TypeError("quantization_config must be a QuantizationConfig or mapping")


def make_state_key(
    state: State2D,
    time_index: int,
    quantization_config: QuantizationConfig | Mapping[str, Any],
) -> tuple[int, int, int, int, int]:
    """Return the sole public search-state key.

    Parent, node id, incoming primitive, scores, and resource budgets are
    deliberately absent.  ``time_index`` is retained even when the physical
    coordinates quantize to the same values.
    """
    if not isinstance(state, State2D):
        raise TypeError("state must be a State2D")
    if isinstance(time_index, bool) or not isinstance(time_index, int) or time_index < 0:
        raise TypeError("time_index must be a non-negative integer")
    config = _as_quantization_config(quantization_config)
    return (
        _quantize_half_away_from_zero(state.px, config.position_resolution),
        _quantize_half_away_from_zero(state.py, config.position_resolution),
        _quantize_half_away_from_zero(state.vx, config.velocity_resolution),
        _quantize_half_away_from_zero(state.vy, config.velocity_resolution),
        time_index,
    )


def derive_epsilon_g(max_edge_count: int, c_edge: float) -> float:
    """Derive the comparison tolerance from IEEE precision and path length."""
    if isinstance(max_edge_count, bool) or not isinstance(max_edge_count, int):
        raise TypeError("max_edge_count must be a positive integer")
    if max_edge_count < 1:
        raise ValueError("max_edge_count must be a positive integer")
    if isinstance(c_edge, bool) or not isinstance(c_edge, Real):
        raise TypeError("c_edge must be a finite positive real number")
    if not math.isfinite(c_edge) or c_edge <= 0:
        raise ValueError("c_edge must be a finite positive real number")
    return 8.0 * sys.float_info.epsilon * max_edge_count * float(c_edge)


@dataclass(frozen=True, slots=True)
class BestLabel:
    g: float
    conflict_path: int
    generation: int


@dataclass(frozen=True, slots=True)
class LabelUpdate:
    accepted: bool
    reopened: bool
    replaced: bool


class BestLabelStore:
    """One-label duplicate/stale/CLOSED/reopen manager.

    ``strict_cost_invariant`` is used by the fixed-edge planner and oracle.
    The relaxed mode exists only to exercise the explicit lower-g reopen rule
    on synthetic graph contracts.
    """

    def __init__(self, epsilon_g: float, *, strict_cost_invariant: bool = False) -> None:
        if isinstance(epsilon_g, bool) or not isinstance(epsilon_g, Real):
            raise TypeError("epsilon_g must be a finite non-negative real number")
        if not math.isfinite(epsilon_g) or epsilon_g < 0:
            raise ValueError("epsilon_g must be a finite non-negative real number")
        self.epsilon_g = float(epsilon_g)
        self.strict_cost_invariant = bool(strict_cost_invariant)
        self.best: dict[object, BestLabel] = {}
        self.closed: set[object] = set()

    def update(
        self,
        key: object,
        *,
        g: float,
        conflict_path: int,
        generation: int,
        raw_state: object = None,
        previous_raw_state: object = None,
        parent: object = None,
        incoming_primitive: object = None,
        config_hash: str = "",
    ) -> LabelUpdate:
        if isinstance(g, bool) or not isinstance(g, Real) or not math.isfinite(g) or g < 0:
            raise ValueError("g must be a finite non-negative real number")
        if isinstance(conflict_path, bool) or not isinstance(conflict_path, int) or conflict_path < 0:
            raise ValueError("conflict_path must be a non-negative integer")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation must be a non-negative integer")
        candidate = BestLabel(float(g), conflict_path, generation)
        old = self.best.get(key)
        if old is None:
            self.best[key] = candidate
            return LabelUpdate(True, False, True)

        difference = candidate.g - old.g
        if abs(difference) > self.epsilon_g:
            if difference < 0 and not self.strict_cost_invariant:
                reopened = key in self.closed
                self.best[key] = candidate
                self.closed.discard(key)
                return LabelUpdate(True, reopened, True)
            raise SearchContractError(
                "same state key has incompatible g values: "
                f"key={key!r}, raw_state={raw_state!r}, previous_raw_state={previous_raw_state!r}, "
                f"g={candidate.g!r}, previous_g={old.g!r}, parent={parent!r}, "
                f"incoming_primitive={incoming_primitive!r}, config_hash={config_hash!r}"
            )
        if candidate.conflict_path < old.conflict_path:
            reopened = key in self.closed
            self.best[key] = candidate
            self.closed.discard(key)
            return LabelUpdate(True, reopened, True)
        return LabelUpdate(False, False, False)

    def is_current(self, key: object, label: BestLabel) -> bool:
        current = self.best.get(key)
        return current is not None and current.g == label.g and current.conflict_path == label.conflict_path and current.generation == label.generation

    def mark_closed(self, key: object) -> None:
        if key not in self.best:
            raise SearchContractError(f"cannot close unknown state key: {key!r}")
        self.closed.add(key)


def compute_B(h_anchor_start: float, c_edge: float, eps_B: float) -> float:
    values = (h_anchor_start, c_edge, eps_B)
    if any(isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) for value in values):
        raise ValueError("h_anchor_start, c_edge, and eps_B must be finite real numbers")
    if c_edge <= 0 or eps_B <= 0:
        raise ValueError("c_edge and eps_B must be positive")
    if h_anchor_start < 0:
        raise ValueError("h_anchor_start must be non-negative")
    return max(float(h_anchor_start), float(c_edge), float(eps_B))


def compute_eta_F(rho_F: float, c_edge: float) -> float:
    if isinstance(rho_F, bool) or not isinstance(rho_F, Real) or not math.isfinite(rho_F) or rho_F < 0:
        raise ValueError("rho_F must be a finite non-negative real number")
    if isinstance(c_edge, bool) or not isinstance(c_edge, Real) or not math.isfinite(c_edge) or c_edge <= 0:
        raise ValueError("c_edge must be a finite positive real number")
    return float(rho_F) * float(c_edge)


def horizon_to_time_index(h_plan: float, dt: float) -> int:
    if isinstance(h_plan, bool) or not isinstance(h_plan, Real) or not math.isfinite(h_plan) or h_plan <= 0:
        raise ValueError("H_plan must be a finite positive real number")
    if isinstance(dt, bool) or not isinstance(dt, Real) or not math.isfinite(dt) or dt <= 0:
        raise ValueError("dt must be a finite positive real number")
    ratio = float(h_plan) / float(dt)
    epsilon_t = 8.0 * sys.float_info.epsilon * max(1.0, abs(ratio))
    return math.floor(ratio + epsilon_t)


_EXCLUDED_TASK_KEYS = {
    "max_expansions", "wall_clock_timeout", "timeout", "log_path", "machine",
    "machine_name", "threads", "thread_count", "random_log_id", "git_dirty",
}


def _normalize(value: Any) -> Any:
    if isinstance(value, State2D):
        return {"px": value.px, "py": value.py, "vx": value.vx, "vy": value.vy, "t": value.t}
    if isinstance(value, Mapping):
        return {str(key): _normalize(item) for key, item in sorted(value.items(), key=lambda pair: str(pair[0])) if str(key) not in _EXCLUDED_TASK_KEYS}
    if isinstance(value, (tuple, list)):
        return [_normalize(item) for item in value]
    if hasattr(value, "__dataclass_fields__"):
        return _normalize({name: getattr(value, name) for name in value.__dataclass_fields__})
    if hasattr(value, "tolist"):
        return _normalize(value.tolist())
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


def _canonical_json(value: Any) -> str:
    return json.dumps(_normalize(value), sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def task_definition_hash(task_definition: Mapping[str, Any]) -> str:
    if not isinstance(task_definition, Mapping):
        raise TypeError("task_definition must be a mapping")
    return _sha256(_canonical_json(task_definition))


compute_task_definition_hash = task_definition_hash
