"""Independent literal and official-reference comparisons for L06-W02."""

import copy
import itertools
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.neighbors import KNeighborsClassifier

from shadow_zoo import artifacts, attribute
from shadow_zoo.aia_evaluation import (
    MetricResultV2,
    MetricSearchObservationError,
    categorical_raw_log_loss_v2,
    display_metric_result,
    metric_to_search_observation,
)
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.methods.aia.categorical import (
    marginal_probability,
    neighbor_probability,
    point_from_probability,
)


@pytest.mark.parametrize("alpha,expected", [(0, [1, 0]), (.5, [.75, .25]), (1, [2/3, 1/3])])
def test_literal_count_smoothing(alpha, expected):
    result = marginal_probability(["a"], ["a", "b"], alpha=alpha)
    assert result["counts"] == [1, 0]
    assert result["probability"] == pytest.approx(expected)
    assert result["reference_support"] == 1


def test_class_order_typed_labels_and_argmax_type_repr_ties():
    result = marginal_probability(["a"], ["b", "a"], alpha=1)
    assert result["probability"] == pytest.approx([1/3, 2/3])
    assert point_from_probability([[.5, .5]], ["b", "a"]) == ["a"]
    assert point_from_probability([[.5, .5]], ["1", 1]) == [1]
    typed = marginal_probability([0, 0.0, "0"], ["0", 0.0, 0], alpha=0)
    assert typed["counts"] == [1, 1, 1]
    assert typed["probability"] == pytest.approx([1/3]*3)


@pytest.mark.parametrize("alpha", [0, .5, 1, 1e308])
@pytest.mark.parametrize("k", [1, 2, 3])
def test_neighbor_counts_manual_and_all_reference_permutations(alpha, k):
    x = [[-1.0], [1.0], [4.0]]
    y = ["b", "a", "a"]
    expected_counts = {1: [[0, 1]], 2: [[1, 1]], 3: [[2, 1]]}[k]
    result = neighbor_probability(x, y, [[0.0]], ["a", "b"], neighbors=k, alpha=alpha)
    assert result["counts"] == expected_counts
    for order in itertools.permutations(range(3)):
        shuffled = neighbor_probability([x[i] for i in order], [y[i] for i in order],
                                        [[0.0]], ["a", "b"], neighbors=k, alpha=alpha)
        assert shuffled == result


def test_duplicate_donor_ties_and_zero_feature_width():
    result = neighbor_probability([[], [], []], ["b", "a", "a"], [[]], ["b", "a"],
                                  neighbors=1, alpha=0)
    assert result["counts"] == [[0, 1]]
    assert result["probability"] == [[0, 1]]
    result = neighbor_probability([[0], [0], [0]], ["a", "a", "b"], [[0]], ["a", "b"],
                                  neighbors=2, alpha=0)
    assert result["counts"] == [[2, 0]]


def test_exact_large_distance_order_and_tiny_positive_mass_failure():
    result = neighbor_probability([[1e308], [.9e308]], ["a", "b"], [[-1e308]], ["a", "b"],
                                  neighbors=1, alpha=0)
    assert result["probability"] == [[0, 1]]
    with pytest.raises(FloatingPointError, match="positive_probability_not_representable"):
        marginal_probability(["a", "a"], ["a", "b"], alpha=5e-324)
    assert marginal_probability(["a"], ["a", "b"], alpha=1e308)["probability"] == [.5, .5]


@pytest.mark.parametrize("case", ["negative_alpha", "bool_alpha", "inf_alpha", "nan_alpha",
    "unknown_reference", "unknown_policy", "duplicate_class", "bool_class", "empty_reference",
    "zero_neighbors", "bool_neighbors", "too_many_neighbors", "row_alignment", "width",
    "feature_nan", "feature_inf", "feature_bool", "bad_probability"])
def test_invalid_settings_reject_without_fallback(case):
    if case in {"negative_alpha", "bool_alpha", "inf_alpha", "nan_alpha"}:
        alpha = {"negative_alpha": -1, "bool_alpha": True,
                 "inf_alpha": math.inf, "nan_alpha": math.nan}[case]
        with pytest.raises(ValueError):
            marginal_probability(["a"], ["a", "b"], alpha=alpha)
    elif case in {"unknown_reference", "unknown_policy", "duplicate_class", "bool_class",
                  "empty_reference"}:
        values = ["outside"] if case == "unknown_reference" else [] if (
            case == "empty_reference") else ["a"]
        classes = ["a", "a"] if case == "duplicate_class" else [True, "a"] if (
            case == "bool_class") else ["a", "b"]
        with pytest.raises(ValueError):
            marginal_probability(values, classes, alpha=1,
                                  unknown_policy="drop" if case == "unknown_policy" else "reject")
    elif case == "bad_probability":
        with pytest.raises(ValueError):
            point_from_probability([[.5, .6]], ["a", "b"])
    else:
        x, y, q = [[0.0], [1.0]], ["a", "b"], [[0.5]]
        k = {"zero_neighbors": 0, "bool_neighbors": True, "too_many_neighbors": 3}.get(case, 1)
        if case == "row_alignment":
            y.pop()
        elif case == "width":
            q = [[0.5, 1]]
        elif case.startswith("feature_"):
            q = [[{"feature_nan": math.nan, "feature_inf": math.inf, "feature_bool": True}[case]]]
        with pytest.raises(ValueError):
            neighbor_probability(x, y, q, ["a", "b"], neighbors=k, alpha=0)


@pytest.mark.parametrize("k", [1, 2, 3])
def test_official_sklearn_uniform_alpha0_no_boundary_tie_reference(k):
    x = [[0.0], [2.0], [7.0]]
    y = ["a", "b", "b"]
    q = [[.1], [6.7]]
    reference = KNeighborsClassifier(n_neighbors=k, weights="uniform", algorithm="brute", n_jobs=1)
    reference.fit(x, y)
    result = neighbor_probability(x, y, q, ["a", "b"], neighbors=k, alpha=0)
    assert np.array_equal(result["probability"], reference.predict_proba(q))
    assert point_from_probability(result["probability"], ["a", "b"]) == list(reference.predict(q))


def facade_fixture(method="neighbor_probability", role="background", alpha=1, neighbors=1):
    schema = TableSchema(("x", "y"), ("x",), ("y",))
    task = AttributeTask("y", ("x",))
    b = pd.DataFrame({"x": [-1.0, 1.0, 4.0], "y": ["b", "a", "a"]})
    c = pd.DataFrame({"x": [-2.0, 2.0], "y": ["a", "b"]})
    q = pd.DataFrame({"x": [0.0, 2.0]})
    params = {"method": method, "reference_role": role, "alpha": alpha,
              "neighbors": None if method == "marginal_probability" else neighbors,
              "unknown_policy": "reject", "ontology_provenance": {
                  "kind": "public_schema_metadata", "source_sha256": "a"*64}}
    expected = {"target": "y", "known_columns": ["x"], "unit": "category",
                "domain": {"kind": "category", "values": ["a", "b"]},
                "output_scale": "probability", "class_order": ["A", "B"],
                "ontology_sha256": "b"*64}
    return c, b, q, schema, task, params, expected


@pytest.mark.parametrize("method", ["marginal_probability", "neighbor_probability"])
@pytest.mark.parametrize("role", ["background", "release"])
@pytest.mark.parametrize("alpha", [0, 1])
def test_explicit_facade_frozen_B_fit_C_B_query_permutation_and_ids(method, role, alpha):
    c, b, q, schema, task, params, expected = facade_fixture(method, role, alpha)
    original_params = copy.deepcopy(params)
    answers, metadata = attribute.predict_attribute_probability_v2(
        c, b, q, schema, task, params=params, query_ids=["q0", "q1"], expected=expected)
    assert params == original_params
    assert answers["probability"].as_dict()["tag"] == "categorical_probability"
    assert answers["point"].as_dict()["tag"] == "point"
    swapped, swapped_metadata = attribute.predict_attribute_probability_v2(
        c.iloc[::-1].reset_index(drop=True), b.iloc[::-1].reset_index(drop=True),
        q.iloc[::-1].reset_index(drop=True), schema, task, params=params,
        query_ids=["q1", "q0"], expected=expected)
    assert answers["probability"].align(["q0", "q1"]) == swapped["probability"].align(["q0", "q1"])
    assert answers["point"].align(["q0", "q1"]) == swapped["point"].align(["q0", "q1"])
    assert metadata["preprocessing"] == swapped_metadata["preprocessing"]
    assert metadata["query_target_visible"] is False
    assert metadata["calibrated_classifier_used"] is False
    params["ontology_provenance"]["kind"] = "changed-after-return"
    assert metadata["setting"] == original_params


def test_raw_p0_unknown_truth_and_GP_guard_with_actual_probability_batch(tmp_path):
    c, b, q, schema, task, params, expected = facade_fixture("marginal_probability", alpha=0)
    b = b.iloc[[1]].reset_index(drop=True)  # One observed A, fixed ontology includes B.
    answers, _ = attribute.predict_attribute_probability_v2(
        c, b, q, schema, task, params=params, query_ids=["q0", "q1"], expected=expected)
    assert answers["probability"].as_dict()["payload"] == [[1, 0], [1, 0]]
    results = categorical_raw_log_loss_v2(answers["probability"], {"q0": "b", "q1": "outside"})
    assert results[0].as_dict() == {"status": "positive_infinity", "value": None,
        "reason": "zero_probability_for_truth", "support": 1, "finite_count": 0,
        "infinite_count": 1, "unknown_count": 0}
    assert results[1].status == "unknown_class"
    assert display_metric_result(results[0]) == "+∞（真値に確率0）"
    artifacts.publish_json(tmp_path/"loss.json", results[0].as_dict())
    assert MetricResultV2.from_dict(artifacts.read_json(tmp_path/"loss.json")).status == (
        "positive_infinity")
    calls = 0
    with pytest.raises(MetricSearchObservationError):
        metric_to_search_observation(results[0], output_root=tmp_path/"search", plan_sha256="d"*64)
        calls += 1
    assert calls == 0
    with pytest.raises(ValueError):
        categorical_raw_log_loss_v2(answers["probability"], {"q0": "b", "q1": "b"},
                                    policy="clipped_logloss_eps_1e-15")


@pytest.mark.parametrize("case", ["query_truth", "duplicate_ID", "wrong_K", "wrong_unit",
                                 "unknown_class", "calibrator_substitution", "truth_ontology",
                                 "invalid_ontology_hash", "marginal_k"])
def test_facade_guards_and_no_calibrator_fallback(case):
    c, b, q, schema, task, params, expected = facade_fixture()
    ids = ["q0", "q1"]
    if case == "query_truth":
        q["y"] = ["a", "b"]
    elif case == "duplicate_ID":
        ids = ["q0", "q0"]
    elif case == "wrong_K":
        expected["known_columns"] = ["other"]
    elif case == "wrong_unit":
        expected["unit"] = ""
    elif case == "unknown_class":
        b.loc[0, "y"] = "outside"
    elif case == "calibrator_substitution":
        params["method"] = "unprovided_trained_calibrator"
    elif case == "truth_ontology":
        params["ontology_provenance"]["kind"] = "confirmation_truth"
    elif case == "invalid_ontology_hash":
        expected["ontology_sha256"] = "invalid"
    else:
        params["method"] = "marginal_probability"
    with pytest.raises(ValueError):
        attribute.predict_attribute_probability_v2(c, b, q, schema, task, params=params,
                                                    query_ids=ids, expected=expected)


def test_legacy_mode_and_point_bank_literals_unchanged():
    assert attribute._mode(np.array(["b", "a"], dtype=object)) == "a"
    assert attribute._mode(np.array(["1", 1], dtype=object)) == 1
    c, b, q, schema, task, _, _ = facade_fixture()
    answers, metadata = attribute.predict_attribute_bank(
        c, b, q, schema, task,
        {"methods": ["background_constant", "background_knn", "release_knn"], "neighbors": 1})
    assert answers["background_constant"].tolist() == ["a", "a"]
    assert metadata["distance_ties"] == "canonical_encoded_donor_then_target_type_repr"


def test_new_array_kernel_import_path_has_no_Cup_or_trained_model_substitution():
    import shadow_zoo.methods.aia.categorical as implementation

    source = Path(implementation.__file__).read_text()
    assert "pwscup" not in source
    assert "KNeighborsClassifier" not in source
