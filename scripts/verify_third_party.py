"""Verify downloaded third-party repositories and emit a machine-readable manifest."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class RepoSpec:
    name: str
    directory: str
    origin: str


REPOSITORIES = (
    RepoSpec("EECBS", "EECBS", "https://github.com/Jiaoyang-Li/EECBS.git"),
    RepoSpec("db-CBS", "db-CBS", "https://github.com/IMRCLab/db-CBS.git"),
    RepoSpec("db-LaCAM", "db-lacam", "https://github.com/IMRCLab/db-lacam.git"),
    RepoSpec(
        "APG trajectory tracking",
        "apg_trajectory_tracking",
        "https://github.com/lis-epfl/apg_trajectory_tracking.git",
    ),
    RepoSpec(
        "K-CBS",
        "Kinodynamic-Conflict-Based-Search",
        "https://github.com/IMRCLab/Kinodynamic-Conflict-Based-Search.git",
    ),
    RepoSpec(
        "mapf-visualizer",
        "mapf-visualizer",
        "https://github.com/Kei18/mapf-visualizer.git",
    ),
)


def run_git(path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(path), *args],
        check=False,
        capture_output=True,
        text=True,
    )


def normalize_origin(origin: str) -> str:
    return origin.strip().removesuffix("/").removesuffix(".git")


def detect_license(path: Path) -> tuple[str, list[str], list[str]]:
    candidates = (
        "LICENSE",
        "LICENSE.txt",
        "LICENCE.txt",
        "license.md",
        "COPYING",
        "COPYRIGHT",
        "docs/LICENSE.txt",
        "README.md",
        "setup.py",
        "pyproject.toml",
        "package.xml",
    )
    checked_files = [relative for relative in candidates if (path / relative).is_file()]
    license_files = [
        relative
        for relative in checked_files
        if Path(relative).name.lower().startswith(("license", "licence", "copying", "copyright"))
    ]
    text = "\n".join(
        (path / relative).read_text(encoding="utf-8", errors="replace").lower()
        for relative in license_files
    )
    if "mit license" in text:
        kind = "MIT"
    elif "permission is hereby granted, free of charge" in text:
        kind = "MIT"
    elif "university of southern california" in text and "research" in text:
        kind = "USC Research License"
    elif "research license" in text:
        kind = "Research-only license"
    elif "apache license" in text:
        kind = "Apache"
    elif "gnu general public license" in text:
        kind = "GPL"
    elif "bsd" in text and "redistribution and use" in text:
        kind = "BSD-3-Clause"
    elif not license_files:
        kind = "NO_LICENSE_FILE_FOUND"
    else:
        kind = "UNCONFIRMED"
    return kind, license_files, checked_files


def inspect_repository(
    third_party: Path, spec: RepoSpec, expected_commit: str | None = None
) -> dict[str, object]:
    path = third_party / spec.directory
    result: dict[str, object] = {
        **asdict(spec),
        "status": "failure",
        "errors": [],
        "locked_commit": expected_commit or "",
    }
    errors = result["errors"]
    assert isinstance(errors, list)

    if not path.is_dir():
        errors.append("directory_missing")
        result.update(
            license="NOT_CHECKED_DOWNLOAD_FAILED",
            license_files=[],
            license_checked_files=[],
        )
        return result
    if not (path / ".git").exists():
        errors.append("not_a_git_repository")
        result.update(
            license="NOT_CHECKED_DOWNLOAD_FAILED",
            license_files=[],
            license_checked_files=[],
        )
        return result

    commit = run_git(path, "rev-parse", "HEAD")
    origin = run_git(path, "remote", "get-url", "origin")
    branch = run_git(path, "branch", "--show-current")
    tag = run_git(path, "describe", "--tags", "--exact-match")
    worktree = run_git(path, "status", "--porcelain")
    submodules = run_git(path, "submodule", "status", "--recursive")

    if commit.returncode != 0 or len(commit.stdout.strip()) != 40:
        errors.append("commit_unreadable")
    elif expected_commit and commit.stdout.strip() != expected_commit:
        errors.append("commit_mismatch")
    if origin.returncode != 0:
        errors.append("origin_unreadable")
    elif normalize_origin(origin.stdout) != normalize_origin(spec.origin):
        errors.append("origin_mismatch")
    if worktree.returncode != 0 or worktree.stdout.strip():
        errors.append("worktree_not_clean")

    readmes = sorted(
        file.name for file in path.iterdir() if file.name.lower().startswith("readme")
    )
    if not readmes:
        errors.append("readme_missing")
    else:
        try:
            (path / readmes[0]).read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeError):
            errors.append("readme_unreadable")

    submodule_lines = [line for line in submodules.stdout.splitlines() if line.strip()]
    submodules_initialized = submodules.returncode == 0 and all(
        not line.startswith("-") for line in submodule_lines
    )
    if not submodules_initialized:
        errors.append("submodule_uninitialized")

    license_type, license_files, license_checked_files = detect_license(path)
    result.update(
        commit=commit.stdout.strip(),
        current_branch=branch.stdout.strip(),
        exact_tag=tag.stdout.strip() if tag.returncode == 0 else "",
        actual_origin=origin.stdout.strip(),
        license=license_type,
        license_files=license_files,
        license_checked_files=license_checked_files,
        readme_files=readmes,
        submodules=[line[1:].strip() for line in submodule_lines],
        submodules_initialized=submodules_initialized,
    )
    if not errors:
        result["status"] = "success"
    return result


def read_lock_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8", newline="") as stream:
        return {
            row["name"]: row["commit"]
            for row in csv.DictReader(stream, delimiter="\t")
            if row.get("name") and row.get("commit")
        }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--third-party", type=Path, default=Path("third_party"))
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--lock", type=Path, default=Path("third_party/THIRD_PARTY_COMMITS.txt")
    )
    args = parser.parse_args()

    locked_commits = read_lock_file(args.lock)
    results = [
        inspect_repository(args.third_party, spec, locked_commits.get(spec.directory))
        for spec in REPOSITORIES
    ]
    for result in results:
        if not result["locked_commit"]:
            result["errors"].append("lock_entry_missing")
            result["status"] = "failure"
    payload = {"repositories": results}
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if all(item["status"] == "success" for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
