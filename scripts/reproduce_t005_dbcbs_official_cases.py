#!/usr/bin/env python3
"""Run one locked db-CBS benchmark case without modifying third-party files."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import shlex
import subprocess
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = ROOT / "artifacts/t005/msgpack_attempt/db_cbs_build"
CONFIG_SOURCE = ROOT / "third_party/db-CBS/example/algorithms.yaml"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def wsl_path(path: Path) -> str:
    resolved = path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    relative = resolved.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{relative}"


def merged_config(instance_name: str) -> dict[str, object]:
    source = yaml.safe_load(CONFIG_SOURCE.read_text(encoding="utf-8"))["db-cbs"]
    config = dict(source["default"])
    stem = Path(instance_name).stem
    for pattern, override in source.items():
        if pattern != "default" and fnmatch.fnmatch(stem, pattern):
            config.update(override)
    return config


def run_case(instance_name: str, output_dir: Path, timeout_seconds: int) -> int:
    instance = ROOT / "third_party/db-CBS/example" / instance_name
    output_dir.mkdir(parents=True, exist_ok=True)
    config_path = output_dir / "config.yaml"
    config_path.write_text(
        yaml.safe_dump(merged_config(instance_name), sort_keys=False), encoding="utf-8"
    )

    result = output_dir / "result_dbcbs.yaml"
    joint = output_dir / "dbcbs_joint.yaml"
    optimized = output_dir / "result_dbcbs_opt.yaml"
    binary = BUILD_DIR / "db_cbs"
    args = [
        "./db_cbs", "-i", wsl_path(instance), "-o", wsl_path(result),
        "--joint", wsl_path(joint), "--opt", wsl_path(optimized),
        "-c", wsl_path(config_path),
    ]
    command = "timeout " + str(timeout_seconds) + " " + shlex.join(args)
    (output_dir / "command.txt").write_text(command + "\n", encoding="utf-8")

    environment = {
        "BASE_PREFIX": "/home/xianyang/.t005-mamba-home/env-crocoddyl",
        "OMPL_PREFIX": "/home/xianyang/.t005-mamba-home/ompl-1.6-prefix",
        "LIBXCRYPT_PREFIX": "/home/xianyang/.t005-mamba-home/libxcrypt-prefix",
        "IPOPT_PREFIX": "/home/xianyang/.t005-mamba-home/ipopt-prefix",
        "input_sha256": sha256(instance),
        "algorithms_yaml_sha256": sha256(CONFIG_SOURCE),
        "motion_sha256": sha256(ROOT / "artifacts/t005/runtime_assets/extracted/motions/double_integrator_0_sorted.msgpack"),
        "random_seed": "not exposed by db_cbs CLI",
    }
    (output_dir / "environment.txt").write_text(
        "\n".join(f"{key}={value}" for key, value in environment.items()) + "\n",
        encoding="utf-8",
    )

    ld_path = ":".join([
        wsl_path(BUILD_DIR / "k_cbs/Kinodynamic-Conflict-Based-Search/lib"),
        environment["OMPL_PREFIX"] + "/lib",
        environment["BASE_PREFIX"] + "/lib",
        environment["LIBXCRYPT_PREFIX"] + "/lib",
        environment["IPOPT_PREFIX"] + "/lib",
    ])
    shell_command = (
        f"cd {shlex.quote(wsl_path(BUILD_DIR))} && "
        f"export LD_LIBRARY_PATH={shlex.quote(ld_path)} && {command}"
    )
    completed = subprocess.run(
        ["wsl", "bash", "-lc", shell_command], capture_output=True, text=True
    )
    (output_dir / "stdout.log").write_text(completed.stdout, encoding="utf-8")
    (output_dir / "stderr.log").write_text(completed.stderr, encoding="utf-8")
    (output_dir / "exit_code.txt").write_text(f"{completed.returncode}\n", encoding="utf-8")
    (output_dir / "run_status.json").write_text(
        json.dumps(
            {
                "instance": instance_name,
                "exit_code": completed.returncode,
                "timeout_seconds": timeout_seconds,
                "result_files": {
                    path.name: path.stat().st_size if path.exists() else None
                    for path in (result, joint, optimized)
                },
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    return completed.returncode


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("instance", choices=["swap1_double_integrator.yaml", "swap2_double_integrator.yaml"])
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, required=True)
    args = parser.parse_args()
    return run_case(args.instance, args.output_dir.resolve(), args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
