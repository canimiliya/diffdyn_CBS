"""Checkpoint persistence and validation-only selection helpers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

import torch

from .training import APGValidationMetrics, validation_key


def save_checkpoint(
    path: Path,
    *,
    policy_state: dict[str, torch.Tensor],
    optimizer_state: dict[str, object] | None,
    metadata: dict[str, object],
) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "policy_state": policy_state,
        "optimizer_state": optimizer_state,
        "metadata": metadata,
    }, path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_checkpoint(path: Path) -> dict[str, object]:
    return torch.load(path, map_location="cpu", weights_only=False)


def choose_best_validation(
    values: Iterable[APGValidationMetrics],
) -> APGValidationMetrics:
    frozen = tuple(values)
    if not frozen:
        raise ValueError("validation metrics must not be empty")
    return min(frozen, key=validation_key)


def selection_sha256(data: dict[str, object]) -> str:
    payload = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def write_frozen_selection(path: Path, data: dict[str, object]) -> str:
    if path.exists():
        raise FileExistsError("frozen selection already exists")
    digest = selection_sha256(data)
    payload = {**data, "selection_sha256": digest, "test_evaluated": False}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    return digest
