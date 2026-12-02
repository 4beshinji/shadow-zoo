"""Exact pre-cast label safety for existing v1 APIs and version-2 attack adapters.

Boolean/string/nonbinary labels are deliberately rejected in a new package/run.
Frozen version-1 source and receipts remain separate, with no model schema migration.
"""

from __future__ import annotations

import copy
import inspect
from pathlib import Path

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import generalization, learning
from shadow_zoo.methods.label_contracts import binary_label_values

# These literal packets are also captured verbatim in the pre-execution settings.
INVALID_LABEL_CASES = [
    ("python_bool", "list", [False, True, False, True]),
    ("mixed_bool", "list", [False, 1, 0, 1]),
    ("strings", "list", ["0", "1", "0", "1"]),
    ("mixed_string", "list", [0, "1", 0, 1]),
    ("fractional", "list", [0.9, 1.9, 0, 1]),
    ("out_of_range", "list", [0, 1, 2, 0]),
    ("negative", "list", [0, 1, -1, 0]),
    ("nan", "special_float", [0, 1, "nan", 1]),
    ("positive_inf", "special_float", [0, 1, "inf", 1]),
    ("negative_inf", "special_float", [0, 1, "-inf", 1]),
    ("matrix", "list", [[0], [1], [0], [1]]),
    ("short", "list", [0, 1]),
    ("long", "list", [0, 1, 0, 1, 0]),
    ("scalar", "list", 1),
    ("complex", "complex", [0, 1, 0, 1]),
    ("numpy_bool", "bool_array", [False, True, False, True]),
    ("numpy_mixed_bool", "object_array", [False, 1, 0, 1]),
    ("numpy_string", "string_array", ["0", "1", "0", "1"]),
    ("numpy_matrix", "object_array", [[0], [1], [0], [1]]),
    ("numpy_scalar_bool", "numpy_bool_values", [False, True, False, True]),
]
VALID_LABEL_FORMS = ["int", "float", "int64", "float32", "float64", "object_numeric"]
FEATURES = [[-2.0, 1.0], [-0.5, -1.0], [0.5, 0.5], [2.0, -0.5]]
LABELS = [0, 0, 1, 1]
DESCRIPTOR = [0.25, 1.5]
PARAMS = {"regularization": 1.0}
SEED = 17


def label_packet(case):
    _, kind, values = case
    if kind == "special_float":
        return [float(x) if isinstance(x, str) else x for x in values]
    if kind == "complex":
        return [complex(x, 0) for x in values]
    if kind == "bool_array":
        return np.array(values, dtype=bool)
    if kind == "object_array":
        return np.array(values, dtype=object)
    if kind == "string_array":
        return np.array(values, dtype=str)
    if kind == "numpy_bool_values":
        return [np.bool_(x) for x in values]
    return copy.deepcopy(values)


def valid_labels(form):
    if form == "int":
        return list(LABELS)
    if form == "float":
        return [float(x) for x in LABELS]
    if form == "object_numeric":
        return np.array([np.int64(0), np.float64(0), 1.0, 1], dtype=object)
    return np.array(LABELS, dtype=form)


def example(labels):
    return {"features": copy.deepcopy(FEATURES), "labels": labels,
            "descriptor": list(DESCRIPTOR)}


@pytest.mark.parametrize("fit_name", ["fit_logistic", "fit_selector"])
@pytest.mark.parametrize("case", INVALID_LABEL_CASES, ids=[x[0] for x in INVALID_LABEL_CASES])
def test_labels_before_cast_invalid_labels_never_reach_auc_or_solver(
    fit_name, case, monkeypatch
):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("Invalid labels reached an estimator")

    monkeypatch.setattr(learning, "LogisticRegression", forbidden)
    monkeypatch.setattr(learning, "Ridge", forbidden)
    monkeypatch.setattr(learning, "roc_auc_score", forbidden)
    values = [example(list(LABELS)), example(label_packet(case))]
    with pytest.raises(ValueError, match="training examples|binary|selection world"):
        getattr(learning, fit_name)(values, SEED, PARAMS)
    assert calls == []


@pytest.mark.parametrize("fit_name", ["fit_logistic", "fit_selector"])
@pytest.mark.parametrize("form", VALID_LABEL_FORMS)
def test_labels_before_cast_exact_numeric_labels_preserve_model(fit_name, form):
    fit = getattr(learning, fit_name)
    expected = fit([example(list(LABELS))], SEED, PARAMS)
    actual = fit([example(valid_labels(form))], SEED, PARAMS)
    assert actual == expected
    predict = learning.predict_logistic if fit_name == "fit_logistic" else learning.predict_selector
    features, descriptor = np.array(FEATURES), np.array(DESCRIPTOR)
    np.testing.assert_array_equal(
        predict(actual, features, descriptor), predict(expected, features, descriptor)
    )


def test_labels_before_cast_logistic_combines_class_support_across_worlds():
    values = [example([0, 0, 0, 0]), example([1.0, 1.0, 1.0, 1.0])]
    model = learning.fit_logistic(values, SEED, PARAMS)
    assert model["training_worlds"] == 2 and model["training_rows"] == 8
    assert np.isfinite(learning.predict_logistic(
        model, np.array(FEATURES), np.array(DESCRIPTOR)
    )).all()


def test_labels_before_cast_selector_requires_both_classes_per_world(monkeypatch):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("Single-class world reached AUROC or Ridge")

    monkeypatch.setattr(learning, "Ridge", forbidden)
    monkeypatch.setattr(learning, "roc_auc_score", forbidden)
    with pytest.raises(ValueError, match="world requires both binary classes"):
        learning.fit_selector([example([0, 0, 0, 0]), example([1, 1, 1, 1])], SEED, PARAMS)
    assert calls == []


def test_labels_before_cast_single_global_class_rejected_before_logistic(monkeypatch):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("Single-class labels reached logistic")

    monkeypatch.setattr(learning, "LogisticRegression", forbidden)
    with pytest.raises(ValueError, match="training examples"):
        learning.fit_logistic([example([0, 0, 0, 0])], SEED, PARAMS)
    assert calls == []


def test_labels_before_cast_helper_returns_detached_original_values():
    labels = np.array([np.int64(0), 0.0, 1, np.float32(1)], dtype=object)
    result = binary_label_values(labels, row_count=4)
    assert result.dtype == object and result.tolist() == labels.tolist()
    labels[0] = False
    assert isinstance(result[0], np.int64)


def test_labels_before_cast_adapter_versions_keep_names_and_signatures():
    registry = learning.default_learning_registry()
    assert {k: v.version for k, v in registry.attacks.items()} == {
        "score_logistic": "2", "visible_selector": "2"
    }
    for fit in (learning.fit_logistic, learning.fit_selector):
        assert list(inspect.signature(fit).parameters) == ["examples", "seed", "params"]


def test_labels_before_cast_generalization_v1_new_root_uses_validated_truth(tmp_path, monkeypatch):
    config = store.read_json(Path(__file__).parents[1] / "examples/generalization_mia.json")
    assert config["schema_version"] == "shadow-zoo-generalization-v1"
    original = learning.binary_label_values
    seen = []

    def observe(labels, *, row_count):
        assert all(type(x) is int for x in labels)
        seen.append((tuple(labels), row_count))
        return original(labels, row_count=row_count)

    monkeypatch.setattr(learning, "binary_label_values", observe)
    result = generalization.run(config, tmp_path, until="attack_fit")
    assert result["stage"] == "attack_fit"
    assert len(seen) == 7
    assert all(len(labels) == rows and set(labels) == {0, 1} for labels, rows in seen)
    assert config["training_permission"] == {
        "fit": ["membership"], "selection": ["membership"],
        "calibration": ["nonmembership"], "confirmation": []
    }
