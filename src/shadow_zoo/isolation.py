"""Minimal bubblewrap filesystem and network/PID namespaces for visible-input workers."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import artifacts as store

SCOPE = "bubblewrap_readonly_allowlist_network_pid_namespaces"


def backend_contract() -> dict:
    executable = shutil.which("bwrap")
    if executable is None:
        raise RuntimeError("bubblewrap isolation requested but bwrap is unavailable")
    path = Path(executable).resolve()
    result = subprocess.run([str(path), "--version"], capture_output=True, text=True, check=True)
    return {"executable": str(path), "version": result.stdout.strip(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "scope": SCOPE}


def command(
    payload: dict, input_path: Path, output_directory: Path, run_root: Path,
    environment: dict, program: list[str],
) -> list[str]:
    contract = backend_contract()
    if payload.get("isolation_backend", contract) != contract:
        raise ValueError("Isolation backend differs from the prepared environment")
    roots = [Path(sys.base_prefix), Path(sys.prefix), Path(__file__).resolve().parent]
    roots += [Path(p) for p in ("/usr/lib", "/lib", "/lib64") if Path(p).exists()]
    files = [Path(payload["adapter"]["file"]), *(Path(p) for p in payload.get("helper_files", []))]
    files += [Path(p) for p in ("/etc/ld.so.cache", "/etc/localtime") if Path(p).exists()]
    root = run_root.resolve()
    args = [contract["executable"], "--die-with-parent", "--unshare-all", "--new-session",
            "--cap-drop", "ALL", "--clearenv", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--dir", "/input"]
    mounted = []
    for path in roots:
        resolved = path.resolve()
        if resolved == Path("/") or root.is_relative_to(resolved):
            raise ValueError("Isolation dependency directory would expose the private run")
        if resolved.is_relative_to(root) and not resolved.is_relative_to(root / "source_snapshot"):
            raise ValueError("Isolation code directory overlaps private runtime")
        if path not in mounted:
            args += ["--ro-bind", str(path), str(path)]
            mounted.append(path)
    for path in files:
        resolved = path.resolve()
        if resolved.is_relative_to(root) and not resolved.is_relative_to(root / "source_snapshot"):
            raise ValueError("Isolation source declaration overlaps private runtime")
        if not path.is_file():
            raise ValueError("Isolation source must be a regular file")
        if not any(resolved.is_relative_to(p.resolve()) for p in mounted):
            args += ["--ro-bind", str(path), str(path)]
            mounted.append(path)
    args += ["--ro-bind", str(input_path), "/input/task.json", "--bind",
             str(output_directory), "/output", "--chdir", "/output"]
    allowed = {"PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE",
               "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"}
    for key in sorted(allowed & set(environment)):
        args += ["--setenv", key, environment[key]]
    args += ["--setenv", "PATH", str(Path(sys.prefix) / "bin"),
             "--setenv", "LC_ALL", "C.UTF-8", "--", *program]
    return args


def probe() -> dict:
    """Test actual namespace access, rather than equating tool presence with isolation."""
    with tempfile.TemporaryDirectory(prefix="shadow-zoo-isolation-probe-") as directory:
        root = Path(directory)
        input_path = root / "input.json"
        output = root / "output"
        output.mkdir()
        store.publish_json(input_path, {})
        payload = {"adapter": {"file": str(Path(__file__).resolve())}}
        try:
            args = command(payload, input_path, output, root, {}, [sys.executable, "-c", "pass"])
            result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True)
            return {"available": result.returncode == 0, "stderr": result.stderr.strip(),
                    "backend": backend_contract()}
        except (RuntimeError, ValueError, subprocess.CalledProcessError) as error:
            return {"available": False, "reason": str(error)}
