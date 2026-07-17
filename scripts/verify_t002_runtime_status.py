"""Validate the recorded T002 third-party runtime status."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_KEYS = {
    "name",
    "directory",
    "origin",
    "commit",
    "license",
    "license_files",
    "probe_status",
    "probe_command",
    "probe_result",
    "log_files",
    "reproduction_status",
}
VALID_PROBE_STATUSES = {"runnable", "blocked", "not_probed"}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def manifest_by_directory(manifest: dict) -> dict[str, dict]:
    return {repository["directory"]: repository for repository in manifest["repositories"]}


def validate_status(status: dict, manifest: dict, root: Path) -> list[str]:
    errors: list[str] = []
    repositories = status.get("repositories")
    if not isinstance(repositories, list):
        return ["repositories must be a list"]

    manifest_repositories = manifest_by_directory(manifest)
    directories = [repository.get("directory") for repository in repositories]
    if len(directories) != len(set(directories)):
        errors.append("runtime status contains duplicate directories")
    if set(directories) != set(manifest_repositories):
        errors.append("runtime status directories do not match the manifest")

    for repository in repositories:
        missing = REQUIRED_KEYS - repository.keys()
        if missing:
            errors.append(f"{repository.get('directory', '<unknown>')}: missing {sorted(missing)}")
            continue
        directory = repository["directory"]
        manifest_repository = manifest_repositories.get(directory)
        if manifest_repository is None:
            continue
        for key in ("commit", "origin", "license"):
            manifest_key = "locked_commit" if key == "commit" else key
            if repository[key] != manifest_repository[manifest_key]:
                errors.append(f"{directory}: {key} differs from manifest")
        if repository["probe_status"] not in VALID_PROBE_STATUSES:
            errors.append(f"{directory}: invalid probe_status")
        if not repository["probe_command"].strip():
            errors.append(f"{directory}: probe_command is empty")
        if not repository["probe_result"].strip():
            errors.append(f"{directory}: probe_result is empty")
        for log_file in repository["log_files"]:
            if not (root / log_file).is_file():
                errors.append(f"{directory}: missing log file {log_file}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--status", type=Path, default=Path("third_party/THIRD_PARTY_RUNTIME_STATUS.json"))
    parser.add_argument("--manifest", type=Path, default=Path("third_party/THIRD_PARTY_MANIFEST.json"))
    args = parser.parse_args()
    root = Path.cwd()
    errors = validate_status(load_json(args.status), load_json(args.manifest), root)
    if errors:
        print("T002 runtime status validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("T002 runtime status validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
