import subprocess
from pathlib import Path

from scripts.verify_third_party import RepoSpec, inspect_repository


def run_git(path: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)


def test_missing_repository_is_not_marked_success(tmp_path: Path) -> None:
    spec = RepoSpec("missing", "missing", "https://example.com/missing.git")

    result = inspect_repository(tmp_path, spec)

    assert result["status"] == "failure"
    assert "directory_missing" in result["errors"]
    assert result["license"] == "NOT_CHECKED_DOWNLOAD_FAILED"


def test_valid_repository_is_marked_success(tmp_path: Path) -> None:
    repository = tmp_path / "example"
    repository.mkdir()
    run_git(repository, "init")
    run_git(repository, "config", "user.name", "Test")
    run_git(repository, "config", "user.email", "test@example.com")
    run_git(repository, "remote", "add", "origin", "https://example.com/example.git")
    (repository / "README.md").write_text("# Example\n", encoding="utf-8")
    (repository / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    run_git(repository, "add", "README.md", "LICENSE")
    run_git(repository, "commit", "-m", "initial")
    spec = RepoSpec("example", "example", "https://example.com/example.git")

    result = inspect_repository(tmp_path, spec)

    assert result["status"] == "success"
    assert result["license"] == "MIT"
    assert len(result["commit"]) == 40


def test_repository_without_license_is_reported_explicitly(tmp_path: Path) -> None:
    repository = tmp_path / "example"
    repository.mkdir()
    run_git(repository, "init")
    run_git(repository, "config", "user.name", "Test")
    run_git(repository, "config", "user.email", "test@example.com")
    run_git(repository, "remote", "add", "origin", "https://example.com/example.git")
    (repository / "README.md").write_text("# Example\n", encoding="utf-8")
    run_git(repository, "add", "README.md")
    run_git(repository, "commit", "-m", "initial")
    spec = RepoSpec("example", "example", "https://example.com/example.git")

    result = inspect_repository(tmp_path, spec)

    assert result["status"] == "success"
    assert result["license"] == "NO_LICENSE_FILE_FOUND"
