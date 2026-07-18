#!/usr/bin/env python3
"""Validate the saved T005 kinodynamic-planner reproduction evidence."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
STATUS_PATH = ROOT / "artifacts" / "reproduction" / "kinodynamic" / "reproduction_status.json"
LOCKED_COMMITS = {
    "db-CBS": "220fc05c8f9dfe41ce02fa0d6bffea9eb71886a6",
    "db-LaCAM": "91dbf49239179280fc85789509811eac04a3d1a7",
}
SUCCESS_MODES = {"db_cbs_official_example", "db_lacam_official_2d_example"}


def _inside_root(path_text: str) -> Path:
    path = (ROOT / path_text).resolve()
    path.relative_to(ROOT)
    return path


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
    if status.get("task_id") not in {None, "T005"}:
        errors.append("task_id 必须为 T005")
    outcome = status.get("outcome")
    if outcome not in {"succeeded", "blocked"}:
        errors.append("outcome 必须为 succeeded 或 blocked")
    if status.get("status") not in {None, "success", "blocked"}:
        errors.append("status 必须为 success 或 blocked")
    if outcome == "succeeded" and status.get("status") != "success":
        errors.append("成功复现必须记录 status=success")
    attempts = status.get("attempts")
    if not isinstance(attempts, list) or len(attempts) < 2:
        errors.append("必须保存 db-CBS 和 db-LaCAM 的构建尝试")
        return errors

    planners = {item.get("planner") for item in attempts if isinstance(item, dict)}
    if not {"db-CBS", "db-LaCAM"}.issubset(planners):
        errors.append("attempts 必须包含 db-CBS 与 db-LaCAM")
    for item in attempts:
        if not isinstance(item, dict):
            errors.append("attempts 项必须为对象")
            continue
        planner = item.get("planner")
        if planner not in LOCKED_COMMITS:
            errors.append("存在未知 planner")
            continue
        if item.get("commit") != LOCKED_COMMITS[planner]:
            errors.append(f"{planner} commit 不匹配")
        if item.get("license") != "MIT":
            errors.append(f"{planner} license 必须记录为 MIT")
        for field in ("command", "stdout_log", "stderr_log", "official_example"):
            if not item.get(field):
                errors.append(f"{planner} 缺少 {field}")
        for field in ("stdout_log", "stderr_log"):
            try:
                if not _inside_root(item[field]).is_file():
                    errors.append(f"{planner} 的 {field} 不存在")
            except (TypeError, ValueError):
                errors.append(f"{planner} 的 {field} 不在项目内")
        if planner == "db-LaCAM" and "2d" not in item.get("official_example", "").lower() and "unicycle" not in item.get("official_example", "").lower():
            errors.append("db-LaCAM 回退示例必须是官方 2D 示例")

    if outcome == "blocked":
        if not status.get("blocking_reason"):
            errors.append("blocked 状态必须记录 blocking_reason")
        msgpack = status.get("msgpack_source")
        if not isinstance(msgpack, dict):
            errors.append("blocked 状态缺少 MessagePack 来源证据")
        else:
            if msgpack.get("commit") != "6e7deb809120881634b3ca895e66b2a946084f34":
                errors.append("MessagePack commit 不匹配")
            if msgpack.get("license") != "BSL-1.0":
                errors.append("MessagePack license 必须记录为 BSL-1.0")
            if msgpack.get("probe_compile_exit_code") != 0 or msgpack.get("probe_run_exit_code") != 0:
                errors.append("MessagePack probe 必须编译并运行成功")
            try:
                if not _inside_root(msgpack["include_path"]).is_file():
                    errors.append("msgpack.hpp 证据文件不存在")
            except (KeyError, TypeError, ValueError):
                errors.append("msgpack.hpp 路径无效")
        if status.get("build_exit_code") == 0 and status.get("run_exit_code") is not None:
            if status.get("real_planner_execution") is not True:
                errors.append("已有运行退出码时必须记录真实 planner 执行")
            try:
                if not _inside_root(status["run_command"]).is_file():
                    errors.append("run_command 证据文件不存在")
            except (KeyError, TypeError, ValueError):
                errors.append("run_command 路径无效")
    if require_success and outcome != "succeeded":
        errors.append("T005 尚未成功复现，不能作为 Gate G0 通过证据")
    if outcome == "succeeded":
        required = {
            "reproduction_mode", "project", "repository_commit", "license", "platform",
            "compiler", "cmake_version", "dependency_prefix", "dependencies",
            "configure_command", "build_command", "run_command", "configure_exit_code",
            "build_exit_code", "run_exit_code", "real_planner_execution", "official_example",
            "two_dimensional", "solution_success", "result_files", "stdout_log", "stderr_log",
            "notes_file",
        }
        missing = required - status.keys()
        if missing:
            errors.append(f"成功状态缺少字段：{sorted(missing)}")
        if status.get("reproduction_mode") not in SUCCESS_MODES:
            errors.append("成功状态的 reproduction_mode 非法")
        project = status.get("project")
        if project not in LOCKED_COMMITS or status.get("repository_commit") != LOCKED_COMMITS.get(project):
            errors.append("成功状态的项目或 commit 非法")
        if status.get("license") != "MIT":
            errors.append("成功状态必须记录 MIT 许可证")
        if any(status.get(key) != 0 for key in ("configure_exit_code", "build_exit_code", "run_exit_code")):
            errors.append("成功状态的 configure/build/run 退出码必须均为 0")
        if not all(status.get(key) is True for key in ("real_planner_execution", "official_example", "solution_success")):
            errors.append("成功状态必须确认真实规划器、官方输入和求解成功")
        if project == "db-LaCAM" and status.get("two_dimensional") is not True:
            errors.append("db-LaCAM 成功状态必须确认二维示例")
        for key in ("configure_command", "build_command", "run_command", "stdout_log", "stderr_log", "notes_file"):
            if not status.get(key):
                errors.append(f"成功状态缺少非空 {key}")
        result_files = status.get("result_files")
        if not isinstance(result_files, list) or not result_files:
            errors.append("成功状态必须记录非空 result_files")
        else:
            for result in result_files:
                try:
                    if not _inside_root(result).is_file() or _inside_root(result).stat().st_size == 0:
                        errors.append("成功状态的结果文件必须存在且非空")
                except (TypeError, ValueError):
                    errors.append("成功状态的结果文件必须位于项目内")
        success = status.get("success")
        if not isinstance(success, dict):
            errors.append("成功状态缺少 success 对象")
        else:
            if success.get("planner") not in LOCKED_COMMITS:
                errors.append("成功记录的 planner 无效")
            if success.get("exit_code") != 0 or success.get("solved") is not True:
                errors.append("成功记录必须包含 exit_code=0 和 solved=true")
            for metric in ("runtime_seconds", "solution_cost"):
                value = success.get(metric)
                if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                    errors.append(f"成功记录的 {metric} 必须为非负有限数")
            result = success.get("result_file")
            try:
                if not result or not _inside_root(result).is_file() or _inside_root(result).stat().st_size == 0:
                    errors.append("成功记录的 result_file 必须为非空项目内文件")
            except (TypeError, ValueError):
                errors.append("成功记录的 result_file 不在项目内")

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
