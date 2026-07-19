#!/usr/bin/env python3
"""Validate saved T005 kinodynamic reproduction evidence without rerunning planners."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
STATUS_PATH = ROOT / "artifacts/reproduction/kinodynamic/reproduction_status.json"
LOCKED_COMMITS = {
    "db-CBS": "220fc05c8f9dfe41ce02fa0d6bffea9eb71886a6",
    "db-LaCAM": "91dbf49239179280fc85789509811eac04a3d1a7",
}


def _inside_root(path_text: str) -> Path:
    path = (ROOT / path_text).resolve()
    path.relative_to(ROOT)
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_status(repo: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT / "third_party" / repo), "status", "--short"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def validate_status(status: dict[str, Any], *, require_success: bool = False) -> list[str]:
    errors: list[str] = []
    if status.get("task") != "T005":
        errors.append("task 必须为 T005")
    if status.get("status") not in {"success", "blocked"}:
        errors.append("status 必须为 success 或 blocked")
    if require_success and status.get("status") != "success":
        errors.append("T005 尚未成功，不能作为 Gate G0 通过证据")

    if status.get("status") == "success":
        if status.get("reproduction_mode") not in {
            "db_cbs_official_example", "db_lacam_official_2d_example"
        }:
            errors.append("成功状态的 reproduction_mode 无效")
        project = status.get("project")
        if status.get("repository_commit") != LOCKED_COMMITS.get(project):
            errors.append("成功项目的锁定 commit 不匹配")
        if not all(status.get(key) is True for key in (
            "real_planner_execution", "official_example", "two_dimensional", "solution_success"
        )):
            errors.append("成功状态必须确认真实执行、官方二维输入和求解成功")
        for key in ("configure_exit_code", "build_exit_code", "run_exit_code", "checker_exit_code"):
            if status.get(key) != 0:
                errors.append(f"{key} 必须为 0")

        instance_text = status.get("official_instance")
        if project == "db-CBS" and instance_text != "swap2_double_integrator.yaml":
            errors.append("db-CBS 成功证据必须使用 swap2_double_integrator.yaml")
        try:
            instance = _inside_root(status["input_file"])
            if not instance.is_file() or _sha256(instance) != status.get("input_sha256"):
                errors.append("正式输入文件或 SHA256 不匹配")
        except (KeyError, TypeError, ValueError):
            errors.append("正式输入文件路径无效")

        for key in ("stdout_log", "stderr_log", "checker_stdout_log"):
            try:
                path = _inside_root(status[key])
                if not path.is_file():
                    errors.append(f"{key} 不存在")
                if key == "stdout_log" and (path.stat().st_size == 0 or "Final solution!" not in path.read_text(encoding="utf-8")):
                    errors.append("stdout 未证明找到最终解")
            except (KeyError, TypeError, ValueError):
                errors.append(f"{key} 路径无效")

        result_files = status.get("result_files")
        if not isinstance(result_files, list) or len(result_files) < 3:
            errors.append("成功状态必须记录三个非空结果文件")
        else:
            for item in result_files:
                try:
                    path = _inside_root(item)
                    if not path.is_file() or path.stat().st_size == 0:
                        errors.append(f"结果文件不存在或为空：{item}")
                except (TypeError, ValueError):
                    errors.append("结果文件路径无效")

        metrics = status.get("metrics", {})
        cost = metrics.get("solution_cost") if isinstance(metrics, dict) else None
        if not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost < 0:
            errors.append("solution_cost 必须是非负有限数")
    elif not status.get("blocking_reason"):
        errors.append("blocked 状态必须记录 blocking_reason")

    for repo in LOCKED_COMMITS:
        if _git_status(repo):
            errors.append(f"第三方仓库 {repo} 工作区不干净")
    return errors


def load_and_validate(path: Path = STATUS_PATH, *, require_success: bool = False) -> list[str]:
    try:
        status = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"无法读取状态文件：{exc}"]
    return validate_status(status, require_success=require_success)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-success", action="store_true")
    args = parser.parse_args()
    errors = load_and_validate(require_success=args.require_success)
    if errors:
        print("T005 evidence validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("T005 evidence validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
