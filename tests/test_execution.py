"""Measured process concurrency, bank order, task reuse and resource refusal."""

import copy

import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import execution, runner
from shadow_zoo.contracts import Adapter
from shadow_zoo.registry import default_registry

SPEC = {"backend": "process", "max_workers": 3, "memory_reserve_gib": 8, "rss_safety_factor": 1.5}


def failing_attack(release, background, query, schema, params):
    raise RuntimeError("intentional worker execution failure")


@pytest.mark.parametrize("bad", [{**SPEC, "max_workers": 31}, {**SPEC, "max_workers": True},
                                 {**SPEC, "memory_reserve_gib": 7},
                                 {**SPEC, "rss_safety_factor": 1},
                                 {**SPEC, "rss_safety_factor": float("nan")}])
def test_execution_contract_refuses_invalid_resources(bad):
    with pytest.raises(ValueError, match="CPU workers"):
        execution.validate(bad)


def test_worker_capacity_reserves_memory_and_bounds_cpu_tasks(monkeypatch):
    monkeypatch.setattr(execution.os, "cpu_count", lambda: 32)
    assert execution.worker_capacity(SPEC, 1024, 20, 11 * 1024) == 2
    assert execution.worker_capacity(SPEC, 1024, 1, 40 * 1024) == 1
    assert execution.worker_capacity(SPEC, 1024, 20, 8 * 1024) == 0
    assert execution.worker_capacity(SPEC, 1024, 20, 40 * 1024) == 3
    with pytest.raises(ValueError, match="RSS estimate"):
        execution.worker_capacity(SPEC, float("nan"), 20, 40 * 1024)


def test_parallel_outputs_match_serial_order_and_receipts_resume(config, tmp_path):
    config["attack"]["outputs"].reverse()
    config["attack"]["params"]["methods"].reverse()
    serial = runner.run(config, tmp_path / "serial")["result"]
    parallel = copy.deepcopy(config)
    parallel["execution"] = SPEC
    root = tmp_path / "parallel"
    first = runner.run(parallel, root)
    assert first["result"]["summaries"] == serial["summaries"]
    assert first["result"]["fit_selected"] == serial["fit_selected"]
    assert store.read_json(root / "calibration-seal.json")["thresholds"] == store.read_json(
        tmp_path / "serial/calibration-seal.json"
    )["thresholds"]
    statuses = [store.read_json(p) for p in root.glob("execution_status/*.json")]
    assert len(statuses) == 2
    assert all(s["completed"] for s in statuses)
    assert max(s["peak_concurrent_workers"] for s in statuses) == 3
    assert all(s["measured_peak_rss_mib"] > 0 for s in statuses)
    assert all(s["threads_per_worker"] == 1 for s in statuses)
    assert all(r["cpu_seconds"] >= 0 for s in statuses for r in s["profiles"])
    receipts = {p: p.read_bytes() for p in root.glob("tasks/*/receipt.json")}
    assert runner.run(parallel, root, anchor=first["plan_sha256"])["result"] == first["result"]
    assert all(p.read_bytes() == value for p, value in receipts.items())
    assert len(list(root.glob("execution_status/*.json"))) == 2
    for stage in ("generate", "predict"):
        seal = store.read_json(root / f"{stage}-seal.json")
        assert [r["episode"] for r in seal["records"]] == [
            f"{split}-0" for split in ("fit", "calibration", "evaluation")
            for _ in range(2 if stage == "predict" else 2)
        ]


def test_process_failure_leaves_no_prediction_seal_or_truth_opening(config, tmp_path):
    config["execution"] = SPEC
    registry = default_registry()
    registry.register("attack", Adapter("failing_worker", "1", failing_attack))
    config["attack"]["adapter"] = "failing_worker"
    root = tmp_path / "failed"
    with pytest.raises(RuntimeError, match="Worker failed"):
        runner.run(config, root, registry=registry)
    assert not (root / "predict-seal.json").exists()
    assert not (root / "calibration-seal.json").exists()
    assert any(not store.read_json(p)["completed"] for p in root.glob("execution_status/*.json"))


def test_invalid_builtin_setting_fails_preflight_before_worker_launch(config, tmp_path):
    config["execution"] = SPEC
    config["attack"]["params"]["methods"] = ["unregistered"]
    root = tmp_path / "failed-preflight"
    with pytest.raises(ValueError, match="Unknown or duplicate MIA estimator"):
        runner.run(config, root)
    assert not list(root.glob("execution_status/*.json"))
    assert not (root / "predict-seal.json").exists()
    assert not (root / "calibration-seal.json").exists()


def test_memory_breach_aborts_before_worker_launch(tmp_path, monkeypatch):
    root = tmp_path / "run"
    root.mkdir()
    monkeypatch.setattr(execution, "available_memory_mib", lambda: 7 * 1024)
    job = {"weight": 1, "index": 0, "key": {"stage": "generate"}}
    with pytest.raises(RuntimeError, match="memory reserve breached"):
        execution.process_tasks([job], root, SPEC, lambda _: pytest.fail("worker launched"), None)
    status = store.read_json(next(root.glob("execution_status/*.json")))
    assert status["peak_concurrent_workers"] == 0
    assert not status["completed"]


def test_same_run_cannot_have_two_controllers(tmp_path):
    root = tmp_path / "run"
    with execution.exclusive_run(root):
        with pytest.raises(RuntimeError, match="Another invocation"):
            with execution.exclusive_run(root):
                pytest.fail("second controller acquired lock")


def test_parallel_crash_after_prediction_leaf_resumes_completed_receipts(
    config, tmp_path, monkeypatch
):
    config["execution"] = SPEC
    root = tmp_path / "run"
    original = runner._save
    interrupted = False

    def save(directory, name, value):
        nonlocal interrupted
        ref = original(directory, name, value)
        if not interrupted and name.endswith("prediction.json"):
            interrupted = True
            raise RuntimeError("interrupted parallel publication")
        return ref

    monkeypatch.setattr(runner, "_save", save)
    with pytest.raises(RuntimeError, match="parallel publication"):
        runner.run(config, root)
    existing = {p: p.read_bytes() for p in root.rglob("*.json")}
    monkeypatch.setattr(runner, "_save", original)
    runner.run(config, root)
    assert all(p.read_bytes() == content for p, content in existing.items())
