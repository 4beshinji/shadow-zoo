"""A standalone distribution copy excludes Git metadata and private runtime output."""

import importlib.util
import sys
from pathlib import Path

import pytest


def test_distribution_copy_excludes_git_and_private_runtime(tmp_path, monkeypatch):
    script = Path(__file__).parents[1] / "scripts/verify_distribution.py"
    spec = importlib.util.spec_from_file_location("verify_distribution_export", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = tmp_path / "source"
    (source / "scripts").mkdir(parents=True)
    for directory in (".git", ".local", ".venv", "build", "dist"):
        (source / directory).mkdir()
        (source / directory / "excluded.txt").write_text("synthetic fixture")
    (source / "src").mkdir()
    (source / "src/kept.py").write_text('"""Synthetic source fixture."""\n')
    monkeypatch.setattr(module, "__file__", str(source / "scripts/verify_distribution.py"))

    class StopBeforeEnvironmentSetup(Exception):
        pass

    def stop(*args, **kwargs):
        raise StopBeforeEnvironmentSetup

    monkeypatch.setattr(module.subprocess, "run", stop)
    output = tmp_path / "verification"
    with pytest.raises(StopBeforeEnvironmentSetup):
        module.verify(output, Path(sys.executable), tmp_path / "cache")
    copied = output / "project"
    assert (copied / "src/kept.py").read_bytes() == (source / "src/kept.py").read_bytes()
    assert all(not (copied / directory).exists()
               for directory in (".git", ".local", ".venv", "build", "dist"))
