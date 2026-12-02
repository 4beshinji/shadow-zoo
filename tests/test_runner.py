"""Scientific stage boundaries, interrupt recovery and adapter extension regressions."""

import copy
from pathlib import Path

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import runner
from shadow_zoo.contracts import Adapter
from shadow_zoo.datasets import load_synthetic
from shadow_zoo.registry import default_registry
from shadow_zoo.tabular import generate_bank, predict_bank


def diagnostic_dataset(params):
    return load_synthetic(params)


def smaller_release(member, background, schema, seed, params):
    return {"identity": member.iloc[::2].copy()}, {"release_rows": "subsampled"}


def counted_generator(member, background, schema, seed, params):
    counted_generator.calls += 1
    return generate_bank(member, background, schema, seed, params)


counted_generator.calls = 0


def interrupted_attack(release, background, query, schema, params):
    interrupted_attack.calls += 1
    if interrupted_attack.calls == 2 and interrupted_attack.interrupt:
        raise RuntimeError("intentional interruption")
    return predict_bank(release, background, query, schema, params)


interrupted_attack.calls = 0
interrupted_attack.interrupt = True


def test_truth_reads_follow_prediction_and_calibration_seals(config, tmp_path, monkeypatch):
    root = tmp_path / "run"
    original = store.verified_json
    read_order = []

    def track(directory, record):
        read_order.append(record["path"])
        if record["path"].endswith("truth.json"):
            assert (root / "predict-seal.json").is_file()
            if "evaluation-" in record["path"]:
                assert (root / "calibration-seal.json").is_file()
        return original(directory, record)

    monkeypatch.setattr(store, "verified_json", track)
    report = runner.run(config, root)["result"]
    assert report["episode_count"] == 6
    assert report["method_count"] == 2
    assert report["unique_evaluation_query_source_records"] == 32
    assert not report["OS_isolation"]
    assert not report["independent_population_draws"]
    assert any(path.endswith("truth.json") for path in read_order)
    assert all(s["interval"] is None for s in report["summaries"])


def test_interruption_reuses_completed_tasks_and_finishes_pending_tasks(config, tmp_path):
    registry = default_registry()
    registry.register("generator", Adapter("counted", "1", counted_generator))
    registry.register("attack", Adapter("interrupted", "1", interrupted_attack))
    config["generator"]["adapter"] = "counted"
    config["attack"]["adapter"] = "interrupted"
    counted_generator.calls, interrupted_attack.calls, interrupted_attack.interrupt = 0, 0, True
    root = tmp_path / "run"
    with pytest.raises(RuntimeError, match="intentional interruption"):
        runner.run(config, root, registry=registry)
    assert counted_generator.calls == 3
    assert interrupted_attack.calls == 2
    existing = {p: p.read_bytes() for p in root.glob("tasks/*/receipt.json")}
    interrupted_attack.interrupt = False
    report = runner.run(config, root, registry=registry)
    assert report["result"]["episode_count"] == 6
    assert counted_generator.calls == 3
    assert interrupted_attack.calls == 7
    assert all(path.read_bytes() == content for path, content in existing.items())
    completed = interrupted_attack.calls
    runner.run(config, root, registry=registry, anchor=report["plan_sha256"])
    assert interrupted_attack.calls == completed


def test_completed_run_reuses_calibration_report_without_truth_read(config, tmp_path, monkeypatch):
    root = tmp_path / "run"
    first = runner.run(config, root)
    original = store.verified_json

    def forbid_truth(directory, record):
        assert not record["path"].endswith("truth.json")
        return original(directory, record)

    monkeypatch.setattr(store, "verified_json", forbid_truth)
    assert runner.run(config, root, anchor=first["plan_sha256"])["result"] == first["result"]


@pytest.mark.parametrize(
    "leaf",
    [
        "plan.lock.json",
        "predict-seal.json",
        "calibration-seal.json",
        "report.json",
        "evaluation-metrics.json",
    ],
)
def test_modified_stage_leaf_is_rejected(config, tmp_path, leaf):
    root = tmp_path / "run"
    first = runner.run(config, root)
    (root / leaf).write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch|differs"):
        runner.run(config, root, anchor=first["plan_sha256"])


def test_modified_prediction_is_rejected_before_truth_read(config, tmp_path, monkeypatch):
    root = tmp_path / "run"
    runner.run(config, root, until="predict")
    prediction = next(root.glob("tasks/*/prediction.json"))
    prediction.write_text("{}")
    original = store.verified_json

    def no_truth(directory, record):
        assert not record["path"].endswith("truth.json")
        return original(directory, record)

    monkeypatch.setattr(store, "verified_json", no_truth)
    with pytest.raises(ValueError, match="hash mismatch"):
        runner.run(config, root)


def test_changed_config_environment_or_anchor_requires_new_run(config, tmp_path, monkeypatch):
    root = tmp_path / "run"
    runner.run(config, root, until="prepare")
    changed = copy.deepcopy(config)
    changed["partition_seed"] += 1
    with pytest.raises(ValueError, match="changed"):
        runner.run(changed, root)
    with pytest.raises(ValueError, match="anchor differs"):
        runner.run(config, root, anchor="0" * 64)
    monkeypatch.setattr(runner, "environment", lambda: {"python": "changed"})
    with pytest.raises(ValueError, match="changed"):
        runner.run(config, root)


def test_new_dataset_adapter_and_schema_need_no_runner_changes(config, tmp_path):
    registry = default_registry()
    registry.register("dataset", Adapter("diagnostic_domain", "1", diagnostic_dataset))
    config["dataset"]["adapter"] = "diagnostic_domain"
    config["dataset"]["params"]["schema"] = {
        "columns": ["pressure", "clinic"],
        "numeric": ["pressure"],
        "categorical": ["clinic"],
    }
    config["rare"] = {"column": "clinic", "equals": "a"}
    config["generator"]["params"]["rounding"] = {}
    result = runner.run(config, tmp_path / "domain", registry=registry)
    assert result["result"]["episode_count"] == 6


def test_visible_truth_column_rejected(config, tmp_path, monkeypatch):
    original = runner._table

    def add_truth(root, ref, schema):
        table = original(root, ref, schema)
        if ref["path"].endswith("query.json"):
            table["membership_truth"] = np.ones(len(table))
        return table

    monkeypatch.setattr(runner, "_table", add_truth)
    with pytest.raises(ValueError, match="extra columns"):
        runner.run(config, tmp_path / "run")


def test_source_snapshot_modified_is_rejected(config, tmp_path):
    root = tmp_path / "run"
    runner.run(config, root, until="prepare")
    next(root.glob("source_snapshot/shadow_zoo/*.py")).write_text("# modified\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        runner.run(config, root)


def test_full_example_bank_runs(config, tmp_path):
    complete = store.read_json(Path(__file__).parents[1] / "examples/synthetic_mia.json")
    result = runner.run(complete, tmp_path / "full")["result"]
    assert result["episode_count"] == 42
    assert result["method_count"] == 7


@pytest.mark.parametrize("boundary", ["plan.lock.json", "prediction.json", "calibration-seal.json"])
def test_crash_after_leaf_before_receipt_can_resume(config, tmp_path, monkeypatch, boundary):
    root = tmp_path / "run"
    original = runner._save
    interrupted = False

    def save(directory, name, value):
        nonlocal interrupted
        ref = original(directory, name, value)
        if not interrupted and name.endswith(boundary):
            interrupted = True
            raise RuntimeError("interruption after atomic leaf")
        return ref

    monkeypatch.setattr(runner, "_save", save)
    with pytest.raises(RuntimeError, match="atomic leaf"):
        runner.run(config, root)
    before = {p: p.read_bytes() for p in root.rglob("*.json")}
    monkeypatch.setattr(runner, "_save", original)
    runner.run(config, root)
    assert all(p.read_bytes() == content for p, content in before.items())


def test_adapter_version_change_is_rejected(config, tmp_path):
    from shadow_zoo.contracts import Registry

    first, changed = default_registry(), Registry()
    for kind, catalog in first.catalogs.items():
        for adapter in catalog.values():
            version = "2" if kind == "dataset" and adapter.name == "synthetic" else adapter.version
            changed.register(kind, Adapter(adapter.name, version, adapter.function))
    runner.run(config, tmp_path / "run", until="prepare", registry=first)
    with pytest.raises(ValueError, match="changed"):
        runner.run(config, tmp_path / "run", registry=changed)


def test_declared_helper_source_change_is_rejected(config, tmp_path):
    registry = default_registry()
    helper = tmp_path / "helper.py"
    helper.write_text("SETTING = 1\n")
    registry.register("dataset", Adapter("custom", "1", diagnostic_dataset, (helper,)))
    config["dataset"]["adapter"] = "custom"
    runner.run(config, tmp_path / "run", until="prepare", registry=registry)
    helper.write_text("SETTING = 2\n")
    with pytest.raises(ValueError, match="changed"):
        runner.run(config, tmp_path / "run", registry=registry)


def test_release_row_count_and_large_seeds_are_independent_contracts(config, tmp_path):
    registry = default_registry()
    registry.register("generator", Adapter("subsample", "1", smaller_release))
    config["generator"]["adapter"] = "subsample"
    config["generator"]["outputs"] = ["identity"]
    config["partition_seed"], config["processing_seed"] = 26100731000, 26100732000
    result = runner.run(config, tmp_path / "run", registry=registry)
    assert result["result"]["episode_count"] == 3
