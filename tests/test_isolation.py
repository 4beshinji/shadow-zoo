"""Actual filesystem, environment, network and PID refusal in isolated workers."""

import os
import socket
import sys
from pathlib import Path

import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import isolation, runner
from shadow_zoo.contracts import Adapter
from shadow_zoo.registry import default_registry

ISOLATED = {"backend": "process", "max_workers": 2, "memory_reserve_gib": 8,
            "rss_safety_factor": 1.5, "isolation": "bubblewrap"}


def probing_generator(member, background, schema, seed, params):
    import shadow_zoo

    reads, writes = {}, {}
    for name, path in params["forbidden"].items():
        try:
            Path(path).read_bytes()
            reads[name] = True
        except OSError:
            reads[name] = False
        try:
            with Path(path).open("a"):
                writes[name] = True
        except OSError:
            writes[name] = False
    try:
        with Path(shadow_zoo.__file__).open("a"):
            code_writeable = True
    except OSError:
        code_writeable = False
    with socket.socket() as connection:
        connection.settimeout(0.5)
        host_network_visible = connection.connect_ex(("127.0.0.1", params["port"])) == 0
    return {"identity": member.copy()}, {
        "reads": reads, "writes": writes, "code_writeable": code_writeable,
        "host_network_visible": host_network_visible,
        "secret_env_visible": os.getenv("ZOO_ISOLATION_TEST_SECRET") is not None,
        "host_pid_visible": Path(f'/proc/{params["host_pid"]}/cmdline').exists(),
        "cwd": os.getcwd(),
    }


@pytest.fixture
def require_isolation():
    result = isolation.probe()
    if not result["available"]:
        pytest.skip(f"bubblewrap namespaces unavailable: {result}")


def test_minimal_mounts_refuse_hidden_inputs_and_host_state(config, tmp_path, monkeypatch,
                                                           require_isolation):
    root = tmp_path / "run"
    marker = tmp_path / "host-private.txt"
    marker.write_text("private fixture")
    registry = default_registry()
    registry.register("generator", Adapter("probe", "1", probing_generator))
    config["generator"] = {
        "adapter": "probe", "outputs": ["identity"],
        "params": {"forbidden": {
            "host_private": str(marker), "truth": str(root / "episodes/evaluation-0/truth.json"),
            "plan": str(root / "plan.lock.json"),
            "member": str(root / "episodes/evaluation-0/member.json"),
        }, "host_pid": os.getpid(), "port": 0},
    }
    config["execution"] = ISOLATED
    monkeypatch.setenv("ZOO_ISOLATION_TEST_SECRET", "test-only-hidden-value")
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        config["generator"]["params"]["port"] = server.getsockname()[1]
        first = runner.run(config, root, registry=registry)
    plan = store.read_json(root / "plan.lock.json")
    assert plan["isolation"] == isolation.SCOPE
    assert first["result"]["OS_isolation"]
    assert "isolation_backend" in plan["environment"]
    seal = store.read_json(root / "generate-seal.json")
    for ref in seal["receipts"]:
        receipt = store.verified_json(root, ref)
        metadata = receipt["metadata"]
        assert not any(metadata["reads"].values())
        assert not any(metadata["writes"].values())
        assert not metadata["code_writeable"]
        assert not metadata["secret_env_visible"]
        assert not metadata["host_network_visible"]
        assert not metadata["host_pid_visible"]
        assert metadata["cwd"] == "/output"
        assert receipt["resources"]["isolation"] == isolation.SCOPE
    assert marker.read_text() == "private fixture"
    assert runner.run(config, root, registry=registry)["result"] == first["result"]


@pytest.mark.parametrize("example", ["synthetic_aia_categorical", "synthetic_mia_group"])
def test_isolated_builtin_tasks_and_resume(example, tmp_path, require_isolation):
    config = store.read_json(Path(__file__).parents[1] / f"examples/{example}.json")
    config["fold_counts"] = {"fit": 1, "calibration": 1, "evaluation": 1}
    config["generator"]["outputs"] = ["identity", "background_null"]
    config["generator"]["params"]["families"] = config["generator"]["outputs"]
    config["execution"] = ISOLATED
    root = tmp_path / "run"
    first = runner.run(config, root, until="predict")
    assert not (root / "calibration-seal.json").exists()
    report = runner.run(config, root, anchor=first["plan_sha256"])["result"]
    assert report["OS_isolation"]


def test_private_run_cannot_be_inside_readable_code_directory(tmp_path):
    package = Path(isolation.__file__).resolve().parent
    root = package / "private-run"
    payload = {"adapter": {"file": str(isolation.__file__)}}
    with pytest.raises(ValueError, match="expose the private run"):
        isolation.command(payload, tmp_path / "input.json", tmp_path, root, {}, [sys.executable])


def test_declared_helper_cannot_expose_private_runtime(tmp_path):
    secret = tmp_path / "secret.py"
    secret.write_text("SECRET = 1\n")
    payload = {"adapter": {"file": str(isolation.__file__)}, "helper_files": [str(secret)]}
    with pytest.raises(ValueError, match="overlaps private runtime"):
        isolation.command(
            payload, tmp_path / "input.json", tmp_path, tmp_path, {}, [sys.executable]
        )


def test_missing_isolation_backend_has_no_serial_fallback(config, tmp_path, monkeypatch):
    config["execution"] = ISOLATED
    monkeypatch.setattr(isolation.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="bwrap is unavailable"):
        runner.run(config, tmp_path / "run")
    assert not (tmp_path / "run/predict-seal.json").exists()
