"""Verify the copied project, installed wheel and frozen built-in runner outside its host repo."""

from __future__ import annotations

import argparse
import ast
import json
import os
import shutil
import subprocess
from pathlib import Path


def verify(output: Path, python: Path, cache: Path, require_isolation: bool = False) -> dict:
    project = Path(__file__).resolve().parents[1]
    if output.exists():
        raise ValueError("Use a fresh distribution verification directory")
    output.mkdir(parents=True)
    copied = output / "project"
    shutil.copytree(
        project,
        copied,
        ignore=shutil.ignore_patterns(
            ".git", ".local", ".venv", "*.egg-info", "__pycache__", ".pytest_cache",
            ".ruff_cache", "build", "dist"
        ),
    )
    for source in (copied / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text())):
            modules = (
                [n.name for n in node.names]
                if isinstance(node, ast.Import)
                else ([node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            )
            if any(m == "pwscup" or m.startswith("pwscup.") for m in modules):
                raise ValueError("Public source imports its competition host")
    base = ["uv", "--cache-dir", str(cache)]
    env = {
        **os.environ,
        "PYTHONPATH": "",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
    }
    commands = []

    def execute(args: list[str], cwd: Path = copied, environment: dict | None = None) -> str:
        result = subprocess.run(
            base + args, cwd=cwd, env=environment or env, text=True, capture_output=True
        )
        commands.append({"arguments": args, "stdout": result.stdout, "stderr": result.stderr})
        if result.returncode:
            (output / "failed-command.json").write_text(json.dumps(commands[-1], indent=2) + "\n")
            raise RuntimeError(f"uv command failed: {result.stderr}")
        return result.stdout

    execute(
        [
            "sync",
            "--offline",
            "--locked",
            "--group",
            "dev",
            "--python",
            str(python),
            "--python-preference",
            "managed",
        ]
    )
    locked_runner = ["run", "--offline", "--locked", "--python-preference", "managed"]
    isolation_probe = json.loads(execute(
        locked_runner + ["python", "-c",
                         "import json; from shadow_zoo.isolation import probe; "
                         "print(json.dumps(probe()))"]
    ))
    if require_isolation and not isolation_probe["available"]:
        raise RuntimeError(f"Required isolation unavailable: {isolation_probe}")
    execute(locked_runner + ["pytest", "-q", "-rs"])
    examples = ["synthetic_mia", "synthetic_aia_numeric", "synthetic_aia_categorical",
                "synthetic_mia_group", "synthetic_aia_group", "synthetic_mia_parallel"]
    if isolation_probe["available"]:
        examples.append("synthetic_mia_isolated")
    anchors = {}
    for example in examples:
        run_root = output / f"{example}-run"
        config = copied / "examples" / f"{example}.json"
        execute(
            locked_runner
            + ["shadow-zoo", "run", "--config", str(config), "--output", str(run_root),
               "--until", "generate" if example in {"synthetic_mia_parallel",
                                                     "synthetic_mia_isolated"} else "predict"]
        )
        anchor = json.loads((run_root / "plan.anchor.json").read_text())["sha256"]
        anchors[example] = anchor
        snapshot_env = {**env, "PYTHONPATH": str(run_root / "source_snapshot")}
        loaded = execute(
            locked_runner + ["python", "-c", "import shadow_zoo; print(shadow_zoo.__file__)"],
            environment=snapshot_env,
        )
        if not Path(loaded.strip()).is_relative_to(run_root / "source_snapshot"):
            raise ValueError("Frozen execution did not import the captured source")
        execute(
            locked_runner
            + ["python", "-m", "shadow_zoo", "run", "--config", str(config),
               "--output", str(run_root), "--anchor", anchor],
            environment=snapshot_env,
        )
    wheel_dir = output / "wheels"
    execute(["build", "--offline", "--wheel", "--out-dir", str(wheel_dir), "--python", str(python)])
    wheels = list(wheel_dir.glob("*.whl"))
    if len(wheels) != 1:
        raise ValueError("Expected one independent wheel")
    wheel_env = output / "wheel-env"
    execute(["venv", "--python", str(python), str(wheel_env)])
    wheel_python = wheel_env / "bin/python"
    # Resolve dependencies from the project lock; offline index metadata may be incomplete.
    execute(
        [
            "sync",
            "--active",
            "--offline",
            "--locked",
            "--group",
            "dev",
            "--no-install-project",
            "--python-preference",
            "managed",
            "--python",
            str(python),
        ],
        environment={**env, "VIRTUAL_ENV": str(wheel_env)},
    )
    execute(
        [
            "pip",
            "install",
            "--offline",
            "--python",
            str(wheel_python),
            "--no-deps",
            str(wheels[0]),
        ]
    )
    execute(["pip", "check", "--python", str(wheel_python)])
    neutral = output / "wheel-cwd"
    neutral.mkdir()
    runner = ["run", "--offline", "--no-project", "--python", str(wheel_python)]
    installed = execute(
        runner + ["python", "-c", "import shadow_zoo; print(shadow_zoo.__file__)"], cwd=neutral
    )
    if not Path(installed.strip()).is_relative_to(wheel_env):
        raise ValueError("Wheel smoke imported source outside its fresh environment")
    execute(
        runner + ["python", "-m", "pytest", str(copied / "tests"), "-q", "--import-mode=importlib"],
        cwd=neutral,
    )
    for example in examples:
        execute(
            runner
            + ["python", "-m", "shadow_zoo", "run", "--config",
               str(copied / "examples" / f"{example}.json"), "--output",
               str(output / f"{example}-wheel-run")],
            cwd=neutral,
        )
    public_audit = json.loads(execute(
        runner + ["python", "-m", "shadow_zoo", "release-audit", "--project", str(copied),
                  "--wheel", str(wheels[0])], cwd=neutral,
    ))
    receipt = {
        "public_tree_audit": {k: v for k, v in public_audit.items()
                              if k not in {"source_inventory", "wheel_inventory"}},
        "isolation_probe": isolation_probe,
        "require_isolation": require_isolation,
        "copied_project_tests": "passed",
        "installed_wheel_tests": "passed",
        "copied_project_synthetic_run": "passed",
        "installed_wheel_synthetic_run": "passed",
        "frozen_source_resume": "passed",
        "competition_imports": False,
        "plan_sha256": anchors["synthetic_mia"],
        "example_plan_anchors": anchors,
        "verified_tasks": [
            "release_mia_row", "release_aia_row_numeric", "release_aia_row_categorical",
            "release_mia_group", "release_aia_group", "measured_parallel",
        ],
        "commands": commands,
        "scope": "distribution_and_execution_paths_not_empirical_privacy_evidence",
    }
    (output / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def verify_runtime_snapshot(root: Path, reference: dict, *, check_loaded: bool = False) -> dict:
    """Opt-in T04 verification only; the legacy distribution workflow is unchanged."""
    from shadow_zoo.runtime_manifest import (
        RuntimeManifest,
        verify_loaded_runtime,
        verify_runtime_manifest,
    )

    manifest = RuntimeManifest.read(root, reference)
    if check_loaded:
        return verify_loaded_runtime(manifest, root)
    return verify_runtime_manifest(manifest, root)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--python", type=Path)
    parser.add_argument("--cache", type=Path, default=Path("/tmp/uv-cache"))
    parser.add_argument("--require-isolation", action="store_true")
    parser.add_argument("--runtime-snapshot-root", type=Path)
    parser.add_argument(
        "--runtime-manifest-ref", help="Exact ArtifactRef JSON for existing manifest"
    )
    args = parser.parse_args()
    if args.runtime_snapshot_root is not None or args.runtime_manifest_ref is not None:
        if (args.runtime_snapshot_root is None or args.runtime_manifest_ref is None or
                args.output is not None or args.python is not None or args.require_isolation):
            parser.error("Runtime verification needs only an explicit root/reference pair")
        from shadow_zoo.artifacts import parse_checked_json

        reference = parse_checked_json(args.runtime_manifest_ref.encode())
        print(json.dumps(verify_runtime_snapshot(args.runtime_snapshot_root, reference), indent=2))
        return
    if args.output is None or args.python is None:
        parser.error("Distribution verification requires --output and --python")
    receipt = verify(
        args.output.resolve(), args.python.resolve(), args.cache.resolve(), args.require_isolation
    )
    print(json.dumps({k: v for k, v in receipt.items() if k != "commands"}, indent=2))


if __name__ == "__main__":
    main()
