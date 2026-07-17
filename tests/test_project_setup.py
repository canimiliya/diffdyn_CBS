from pathlib import Path

import diffguide_cbs


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_package_is_importable() -> None:
    assert diffguide_cbs.__version__ == "0.0.0"


def test_base_directories_exist() -> None:
    expected_directories = (
        "artifacts",
        "configs",
        "docs",
        "references",
        "runs",
        "scripts",
        "src",
        "tests",
        "third_party",
    )

    missing = [
        name for name in expected_directories if not (PROJECT_ROOT / name).is_dir()
    ]
    assert not missing, f"Missing base directories: {missing}"
