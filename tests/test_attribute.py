"""Attribute information boundaries, role scoring, deterministic banks and recovery."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import runner
from shadow_zoo.attribute import attribute_metrics, predict_attribute_bank
from shadow_zoo.contracts import Adapter, AttributeTask, TableSchema
from shadow_zoo.registry import default_registry


@pytest.fixture
def aia_config(config):
    config.update(
        schema_version="shadow-zoo-aia-v1", task="release_aia_row",
        attribute={"target": "age", "known_columns": ["amount"]},
        background_source="episode", baseline="background_constant",
    )
    config.pop("target_fpr")
    config["attack"] = {
        "adapter": "tabular_aia",
        "outputs": ["background_constant", "background_knn", "release_knn"],
        "params": {
            "methods": ["background_constant", "background_knn", "release_knn"],
            "neighbors": 1,
        },
    }
    return config


def inspected_attack(release, background, query, schema, task, params):
    assert list(query) == list(task.known_columns)
    assert task.target not in query
    assert "region" not in query  # Undeclared columns also stay hidden.
    assert list(release) == list(schema.columns)
    assert list(background) == list(schema.columns)
    return predict_attribute_bank(release, background, query, schema, task, params)


def interrupted_attack(release, background, query, schema, task, params):
    interrupted_attack.calls += 1
    if interrupted_attack.calls == 2 and interrupted_attack.interrupt:
        raise RuntimeError("attribute interruption")
    return predict_attribute_bank(release, background, query, schema, task, params)


interrupted_attack.calls, interrupted_attack.interrupt = 0, True


def invalid_attack(release, background, query, schema, task, params):
    return {"invalid": invalid_attack.values(len(query))}, {}


@pytest.mark.parametrize("target", ["age", "region"])
def test_attribute_truth_order_identity_and_utility(aia_config, tmp_path, monkeypatch, target):
    aia_config["attribute"] = {"target": target, "known_columns": ["amount"]}
    root = tmp_path / "run"
    original = store.verified_json
    truth_reads = []

    def track(directory, ref):
        if ref["path"].endswith("truth.json"):
            assert (root / "predict-seal.json.anchor.json").is_file()
            if "evaluation-" in ref["path"]:
                assert (root / "calibration-seal.json.anchor.json").is_file()
            truth_reads.append(ref["path"])
        return original(directory, ref)

    monkeypatch.setattr(store, "verified_json", track)
    report = runner.run(aia_config, root)["result"]
    loss = "mae" if target == "age" else "error"
    identity = next(
        s for s in report["summaries"] if s["family"] == "identity" and s["method"] == "release_knn"
    )
    assert identity["mean_loss"] == 0
    assert identity["support"] == aia_config["member_count"]
    assert report["fit_selected"] in aia_config["attack"]["outputs"]
    assert report["information_budget"]["query_columns"] == ["amount"]
    assert not report["information_budget"]["query_target_visible"]
    assert report["utility"]["scope"] == "same_known_columns_target_prediction_on_nonmembers"
    assert all(s["query_role"] == "nonmember" for s in report["utility"]["summaries"])
    assert all(s["primary_loss"] == loss for s in report["summaries"])
    assert truth_reads
    rows = store.verified_json(root, report["metrics"])
    assert all(r["member"]["support"] == r["nonmember"]["support"] for r in rows)
    for leaf in root.glob("episodes/*/query.json"):
        assert all(set(row) == {"amount"} for row in store.read_json(leaf))


def test_custom_attack_receives_only_declared_query_columns(aia_config, tmp_path):
    registry = default_registry()
    registry.register("attack", Adapter("inspected", "1", inspected_attack))
    aia_config["attack"]["adapter"] = "inspected"
    runner.run(aia_config, tmp_path / "run", registry=registry)


def test_runner_rejects_query_target_injected_before_custom_attack(
    aia_config, tmp_path, monkeypatch
):
    original = runner._table

    def inject(root, ref, schema):
        frame = original(root, ref, schema)
        if ref["path"].endswith("query.json"):
            frame["age"] = 40
        return frame

    monkeypatch.setattr(runner, "_table", inject)
    with pytest.raises(ValueError, match="extra columns"):
        runner.run(aia_config, tmp_path / "run")


@pytest.mark.parametrize("boundary", ["prediction.json", "calibration-seal.json", "report.json"])
def test_attribute_crash_after_leaf_resumes(aia_config, tmp_path, monkeypatch, boundary):
    root = tmp_path / "run"
    original = runner._save
    interrupted = False

    def save(directory, name, value):
        nonlocal interrupted
        ref = original(directory, name, value)
        if not interrupted and name.endswith(boundary):
            interrupted = True
            raise RuntimeError("attribute leaf interruption")
        return ref

    monkeypatch.setattr(runner, "_save", save)
    with pytest.raises(RuntimeError, match="leaf interruption"):
        runner.run(aia_config, root)
    existing = {p: p.read_bytes() for p in root.rglob("*.json")}
    monkeypatch.setattr(runner, "_save", original)
    runner.run(aia_config, root)
    assert all(p.read_bytes() == content for p, content in existing.items())


def test_attribute_resume_reuses_receipts_without_truth_reads(aia_config, tmp_path, monkeypatch):
    registry = default_registry()
    registry.register("attack", Adapter("interrupted_aia", "1", interrupted_attack))
    aia_config["attack"]["adapter"] = "interrupted_aia"
    root = tmp_path / "run"
    interrupted_attack.calls, interrupted_attack.interrupt = 0, True
    with pytest.raises(RuntimeError, match="attribute interruption"):
        runner.run(aia_config, root, registry=registry)
    receipts = {p: p.read_bytes() for p in root.glob("tasks/*/receipt.json")}
    interrupted_attack.interrupt = False
    first = runner.run(aia_config, root, registry=registry)
    assert interrupted_attack.calls == 7
    assert all(p.read_bytes() == content for p, content in receipts.items())
    original = store.verified_json

    def forbid_truth(directory, ref):
        assert not ref["path"].endswith("truth.json")
        return original(directory, ref)

    monkeypatch.setattr(store, "verified_json", forbid_truth)
    assert runner.run(aia_config, root, registry=registry)["result"] == first["result"]
    assert interrupted_attack.calls == 7


@pytest.mark.parametrize("leaf", ["prediction", "calibration", "metrics"])
def test_attribute_tampering_is_rejected(aia_config, tmp_path, leaf):
    root = tmp_path / "run"
    result = runner.run(aia_config, root)
    paths = {
        "prediction": next(root.glob("tasks/*/prediction.json")),
        "calibration": root / "calibration-seal.json",
        "metrics": root / "evaluation-metrics.json",
    }
    paths[leaf].write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        runner.run(aia_config, root, anchor=result["plan_sha256"])


@pytest.mark.parametrize("invalid", ["target_visible", "unknown_column", "no_known", "duplicate"])
def test_attribute_information_budget_rejects_invalid_columns(aia_config, tmp_path, invalid):
    known = {
        "target_visible": ["age"], "unknown_column": ["absent"],
        "no_known": [], "duplicate": ["amount", "amount"],
    }[invalid]
    aia_config["attribute"]["known_columns"] = known
    with pytest.raises(ValueError, match="Attribute|attribute"):
        runner.run(aia_config, tmp_path / "run")


@pytest.mark.parametrize("bad", ["shape", "nonfinite", "numeric_strings"])
def test_attribute_invalid_predictions_rejected(aia_config, tmp_path, bad):
    registry = default_registry()
    registry.register("attack", Adapter("invalid", "1", invalid_attack))
    aia_config["attack"]["adapter"] = "invalid"
    aia_config["attack"]["outputs"] = ["invalid"]
    aia_config["baseline"] = "invalid"
    invalid_attack.values = {
        "shape": lambda n: np.zeros((n, 1)),
        "nonfinite": lambda n: np.full(n, np.nan),
        "numeric_strings": lambda n: ["1"] * n,
    }[bad]
    with pytest.raises(ValueError, match="shape|Nonfinite|numeric values|extra columns"):
        runner.run(aia_config, tmp_path / "run", registry=registry)


def test_bank_unknown_category_distance_ties_and_donor_order():
    schema = TableSchema(("x", "target"), (), ("x", "target"))
    task = AttributeTask("target", ("x",))
    frame = pd.DataFrame({"x": ["a", "a", "b", "b"], "target": ["z", "a", "z", "a"]})
    query = pd.DataFrame({"x": ["unseen", "a"]})
    params = {"methods": ["release_knn"], "neighbors": 2}
    first, _ = predict_attribute_bank(frame, frame, query, schema, task, params)
    second, _ = predict_attribute_bank(frame.iloc[::-1], frame, query, schema, task, params)
    assert first["release_knn"].tolist() == ["a", "a"]
    np.testing.assert_array_equal(first["release_knn"], second["release_knn"])
    params["neighbors"] = 5
    with pytest.raises(ValueError, match="exceeds reference"):
        predict_attribute_bank(frame, frame, query, schema, task, params)


def test_metric_arithmetic_and_empty_support():
    assert attribute_metrics([1, 4], [2, 2], True) == {
        "support": 2, "mae": 1.5, "rmse": np.sqrt(2.5),
    }
    assert attribute_metrics(["a", "z"], ["a", "b"], False) == {
        "support": 2, "correct": 1, "accuracy": 0.5, "error": 0.5,
    }
    assert attribute_metrics([], [], True) == {"support": 0, "mae": None, "rmse": None}


def test_attribute_full_example_bank_runs(tmp_path):
    config = store.read_json(Path(__file__).parents[1] / "examples/synthetic_aia_numeric.json")
    result = runner.run(config, tmp_path / "run")["result"]
    assert result["episode_count"] == 42
    assert result["method_count"] == 3


# Z01-W01: hand-calculated point-loss and prediction-publication boundaries.
def z01_identity_generator(member, background, schema, seed, params):
    """Copy finite fixture rows; no estimator or preprocessing fit is performed."""
    return {"identity": member.copy()}, {"fixture": "z01_identity_no_fit"}


def z01_boundary_attack(release, background, query, schema, task, params):
    """Return declared adversarial fixture values without fitting a method."""
    assert list(query) == list(task.known_columns)
    assert task.target not in query
    n = len(query)
    values = {
        "shape": lambda: np.zeros((n, 1)),
        "numeric_strings": lambda: ["1"] * n,
        "bool": lambda: [True] * n,
        "complex": lambda: [1 + 2j] * n,
        "nan": lambda: [float("nan")] * n,
        "positive_infinity": lambda: [float("inf")] * n,
        "negative_infinity": lambda: [float("-inf")] * n,
        "unknown_category": lambda: ["z01_unseen_category"] * n,
    }[params["case"]]()
    return {"boundary": values}, {"fixture": "z01_declared_values_no_fit"}


def z01_boundary_configuration(aia_config, case):
    """Small existing row game with only synthetic rows and fixture adapters."""
    aia_config["dataset"]["params"].update(train_rows=32, test_rows=16)
    aia_config["member_count"] = 2
    aia_config["background_count"] = 2
    aia_config["generator"] = {
        "adapter": "z01_identity", "outputs": ["identity"], "params": {},
    }
    aia_config["attack"] = {
        "adapter": "z01_boundary", "outputs": ["boundary"], "params": {"case": case},
    }
    aia_config["baseline"] = "boundary"
    registry = default_registry()
    registry.register("generator", Adapter("z01_identity", "fixture-v1", z01_identity_generator))
    registry.register("attack", Adapter("z01_boundary", "fixture-v1", z01_boundary_attack))
    return registry


@pytest.mark.parametrize("case", [
    "shape", "numeric_strings", "bool", "complex", "nan",
    "positive_infinity", "negative_infinity",
])
def test_z01_invalid_values_fail_before_prediction_receipt_or_seal(aia_config, tmp_path, case):
    registry = z01_boundary_configuration(aia_config, case)
    root = tmp_path / "invalid"
    with pytest.raises(ValueError, match="shape|numeric values|real numeric dtype|Nonfinite"):
        runner.run(aia_config, root, registry=registry, until="predict")
    # Generation legitimately completed. Every surviving task receipt is generation-only.
    assert (root / "generate-seal.json.anchor.json").is_file()
    receipts = [store.read_json(p) for p in root.glob("tasks/*/receipt.json")]
    assert len(receipts) == 3
    assert {r["key"]["stage"] for r in receipts} == {"generate"}
    assert not list(root.glob("tasks/*/prediction.json"))
    for name in (
        "predict-seal.json", "predict-seal.json.anchor.json",
        "calibration-seal.json", "calibration-seal.json.anchor.json",
        "report.json", "report.json.anchor.json",
    ):
        assert not (root / name).exists(), name


def test_z01_row_errors_one_three_have_independent_hand_values():
    # Absolute errors [1, 3]: (1 + 3)/2 = 2; sqrt((1 + 9)/2) = sqrt(5).
    assert attribute_metrics([1, 3], [0, 0], True) == {
        "support": 2, "mae": 2.0, "rmse": 5 ** 0.5,
    }


@pytest.mark.parametrize("prediction,truth", [
    ([0, 99], [0, 1]),
    (["known", "not-in-donor-vocabulary"], ["known", "other"]),
])
def test_z01_numeric_and_string_categories_keep_legacy_unknown_wrong_answer(prediction, truth):
    from shadow_zoo.attribute import validate_predictions

    schema = TableSchema(("x", "target"), ("x",), ("target",))
    task = AttributeTask("target", ("x",))
    # Legacy point targets declare scalar validity, not a global class vocabulary.
    validate_predictions(prediction, 2, schema, task)
    assert attribute_metrics(prediction, truth, False) == {
        "support": 2, "correct": 1, "accuracy": 0.5, "error": 0.5,
    }


def test_z01_empty_categorical_rare_roles_and_unknown_predictions_in_real_pipeline(
    aia_config, tmp_path,
):
    registry = z01_boundary_configuration(aia_config, "unknown_category")
    aia_config["attribute"] = {"target": "region", "known_columns": ["amount"]}
    aia_config["rare"] = {"column": "region", "equals": "z01_no_matching_rare_records"}
    root = tmp_path / "categorical"
    report = runner.run(aia_config, root, registry=registry)["result"]
    assert (root / "predict-seal.json.anchor.json").is_file()
    rows = store.verified_json(root, report["metrics"])
    assert len(rows) == 1
    for role in ("member", "nonmember"):
        assert rows[0][role] == {
            "support": 2, "correct": 0, "accuracy": 0.0, "error": 1.0,
        }
    for role in ("rare_member", "rare_nonmember"):
        assert rows[0][role] == {
            "support": 0, "correct": 0, "accuracy": None, "error": None,
        }
    assert attribute_metrics([], [], False) == {
        "support": 0, "correct": 0, "accuracy": None, "error": None,
    }
