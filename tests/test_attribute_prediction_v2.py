"""L06-W01 literal/rejection oracles; no fitted model or real experiment."""

import ast
import copy
import itertools
import json
import math
from pathlib import Path

import pytest

from shadow_zoo import artifacts
from shadow_zoo.aia_evaluation import (
    MetricResultV2,
    MetricSearchObservationError,
    aggregate_metric_results,
    categorical_raw_log_loss_v2,
    display_metric_result,
    metric_to_search_observation,
    metric_weight_plan,
)
from shadow_zoo.methods.common.attribute_prediction import (
    AttributePredictionBatchV2,
    prediction_digest,
    query_join_indices,
    typed_class_key,
    validate_prediction_batch,
)


def fixture(tag="categorical_probability"):
    domain = {"kind": "category", "values": ["a", "b"]} if tag != (
        "numeric_discrete_distribution"
    ) else {"kind": "real", "bounds": None}
    value = {"schema_version": "attribute-prediction-batch-v2", "tag": tag, "target": "y",
             "known_columns": ["x"], "query_ids": ["q0", "q1"], "unit": "target-unit",
             "domain": domain, "output_scale": "probability", "origin": {
                 "kind": "development_B", "source_sha256": "a" * 64,
                 "setting_sha256": "b" * 64}, "payload": [[1, 0], [.5, .5]]}
    if tag == "categorical_probability":
        value.update(ontology_sha256="c" * 64, class_order=["class-a", "class-b"])
    elif tag == "numeric_discrete_distribution":
        value.update(output_scale="probability_mass", payload=[
            {"support": [-1, 1], "probability": [.5, .5]},
            {"support": [2], "probability": [1]}])
    elif tag == "point":
        value.update(output_scale="target_value", payload=["a", "b"])
    fields = {"target", "known_columns", "unit", "domain", "output_scale"}
    if tag == "categorical_probability":
        fields |= {"ontology_sha256", "class_order"}
    return value, {field: copy.deepcopy(value[field]) for field in fields}


def batch(tag="categorical_probability"):
    value, expected = fixture(tag)
    return AttributePredictionBatchV2(value, expected=expected)


def metric(status):
    return {
        "finite": MetricResultV2("finite", 0, None, 1, 1, 0, 0),
        "positive_infinity": MetricResultV2("positive_infinity", None,
                                            "zero_probability_for_truth", 1, 0, 1, 0),
        "no_support": MetricResultV2("no_support", None, "empty_support", 0, 0, 0, 0),
        "unknown_class": MetricResultV2("unknown_class", None, "truth_outside_ontology",
                                        1, 0, 0, 1),
        "not_evaluated": MetricResultV2("not_evaluated", None, "not_evaluated", 1, 0, 0, 0),
        "implementation_error": MetricResultV2("implementation_error", None,
                                               "implementation_error", 1, 0, 0, 0),
    }[status]


def aggregate(results, weights=None, required=None):
    weights = [1] * len(results) if weights is None else weights
    required = [True] * len(results) if required is None else required
    plan = metric_weight_plan(weights, required)
    return aggregate_metric_results(results, weights=weights, required=required,
                                    weight_plan_sha256=artifacts.fingerprint(plan))


@pytest.mark.parametrize(
    "tag", ["point", "categorical_probability", "numeric_discrete_distribution"]
)
def test_explicit_union_roundtrip_hashes_and_input_detachment(tag):
    value, expected = fixture(tag)
    original = copy.deepcopy(value)
    result = validate_prediction_batch(value, expected=expected)
    saved = result.as_dict()
    assert saved["input_sha256"] == prediction_digest(original)
    assert AttributePredictionBatchV2.from_dict(saved, expected=expected,
                                               original_input=original).sha256 == result.sha256
    value["payload"].clear()
    saved["payload"].clear()
    assert len(result.as_dict()["payload"]) == 2
    assert result.align(["q1", "q0"]) == list(reversed(result.as_dict()["payload"]))
    with pytest.raises(ValueError):
        result.align(["q0", "unknown"])
    with pytest.raises(ValueError):
        AttributePredictionBatchV2.from_dict(result.as_dict(), expected=expected,
                                             original_input=value)


def test_numeric_mass_tolerance_normalizes_and_categorical_raw_remains_exact():
    value, expected = fixture("numeric_discrete_distribution")
    value["payload"][0] = {"support": [-1], "probability": [1 + 5e-13]}
    result = validate_prediction_batch(value, expected=expected).as_dict()
    assert result["payload"][0]["probability"] == [1]
    assert result["input_sha256"] == prediction_digest(value)
    value, expected = fixture()
    value["payload"][0] = [.5, .5 + 5e-13]
    result = validate_prediction_batch(value, expected=expected).as_dict()
    assert result["payload"][0] == value["payload"][0]
    assert sum(result["payload"][0]) > 1
    assert result["normalization_policy"] == "none_raw_payload_preserved"


@pytest.mark.parametrize(
    "tag", ["point", "categorical_probability", "numeric_discrete_distribution"]
)
def test_empty_query_batches_are_legitimate(tag):
    value, expected = fixture(tag)
    value["query_ids"] = []
    value["payload"] = []
    result = validate_prediction_batch(value, expected=expected)
    assert result.align([]) == []


@pytest.mark.parametrize("case", ["duplicate_ids", "unknown_tag", "target_in_K", "unit", "domain",
                                 "truth_origin", "row_shape", "extra_metric_result", "ontology",
                                 "duplicate_class", "missing_class", "prob_negative", "prob_gt1",
                                 "prob_nan", "prob_inf", "prob_sum", "support_duplicate",
                                 "support_descending", "support_nan", "support_inf", "support_bool",
                                 "empty_support", "mass_negative", "mass_sum", "mass_nan",
                                 "mass_gt1_outside", "mass_shape"])
def test_invalid_prediction_contracts_reject_before_use(case):
    numeric = case.startswith("support_") or case.startswith("mass_") or case == "empty_support"
    value, expected = fixture(
        "numeric_discrete_distribution" if numeric else "categorical_probability"
    )
    if case == "duplicate_ids":
        value["query_ids"] = ["q0", "q0"]
    elif case == "unknown_tag":
        value["tag"] = "raw_score"
    elif case == "target_in_K":
        value["known_columns"] = ["y"]
        expected["known_columns"] = ["y"]
    elif case == "unit":
        expected["unit"] = "other-unit"
    elif case == "domain":
        expected["domain"] = {"kind": "category", "values": ["a", "c"]}
    elif case == "truth_origin":
        value["origin"]["kind"] = "query_truth"
    elif case == "row_shape":
        value["payload"].pop()
    elif case == "extra_metric_result":
        value["metric_result"] = metric("finite").as_dict()
    elif case == "ontology":
        expected["ontology_sha256"] = "d" * 64
    elif case == "duplicate_class":
        value["class_order"] = expected["class_order"] = ["x", "x"]
    elif case == "missing_class":
        value["class_order"] = expected["class_order"] = ["x"]
    elif case.startswith("prob_"):
        value["payload"][0] = {"prob_negative": [-.1, 1.1], "prob_gt1": [1+5e-13, 0],
                                "prob_nan": [math.nan, 0], "prob_inf": [math.inf, 0],
                                "prob_sum": [.5, .5 + 2e-12]}[case]
    elif case.startswith("support_") or case == "empty_support":
        value["payload"][0]["support"] = {"support_duplicate": [1, 1],
            "support_descending": [1, -1], "support_nan": [math.nan, 1],
            "support_inf": [-1, math.inf], "support_bool": [False, 1],
            "empty_support": []}[case]
    else:
        value["payload"][0]["probability"] = {"mass_negative": [-.1, 1.1],
            "mass_sum": [.5, .5 + 2e-12], "mass_nan": [math.nan, .5],
            "mass_gt1_outside": [1.1, 0], "mass_shape": [1]}[case]
    with pytest.raises((ValueError, TypeError)):
        validate_prediction_batch(value, expected=expected)


def test_id_join_reorders_by_identity_not_shape_and_class_codec():
    assert query_join_indices(["a", "b"], ["b", "a"]) == [1, 0]
    with pytest.raises(ValueError):
        query_join_indices(["a", "b"], ["x", "y"])
    assert typed_class_key(0) != typed_class_key(0.0) != typed_class_key("0")
    assert typed_class_key(-0.0) == typed_class_key(0.0)
    assert typed_class_key(10**1000) != typed_class_key(str(10**1000))
    with pytest.raises(ValueError):
        typed_class_key(True)


def test_point_real_negative_and_domain_rejection():
    value, expected = fixture("point")
    value["domain"] = expected["domain"] = {"kind": "real", "bounds": [-2, 2]}
    value["payload"] = [-1, 1]
    assert validate_prediction_batch(value, expected=expected).as_dict()["payload"] == [-1, 1]
    value["payload"][0] = -3
    with pytest.raises(ValueError):
        validate_prediction_batch(value, expected=expected)


def test_raw_log_loss_known_zero_unknown_and_log2_are_separate():
    prediction = batch()
    results = categorical_raw_log_loss_v2(prediction, {"q1": "b", "q0": "b"})
    assert results[0].as_dict() == {"status": "positive_infinity", "value": None,
        "reason": "zero_probability_for_truth", "support": 1, "finite_count": 0,
        "infinite_count": 1, "unknown_count": 0}
    assert results[1].value == pytest.approx(math.log(2))
    unknown = categorical_raw_log_loss_v2(prediction, {"q0": "outside", "q1": "a"})[0]
    assert unknown.status == "unknown_class" and unknown.unknown_count == 1
    assert aggregate([metric("finite"), results[0]]).status == "positive_infinity"
    assert aggregate([results[0], unknown]).status == "unknown_class"
    for policy in ("two_sided_dtype_epsilon_no_renormalization", "clipped_logloss_eps_1e-15"):
        with pytest.raises(ValueError):
            categorical_raw_log_loss_v2(prediction, {"q0": "b", "q1": "b"}, policy=policy)
    with pytest.raises(ValueError):
        categorical_raw_log_loss_v2(batch("point"), {"q0": "a", "q1": "b"})
    with pytest.raises(ValueError):
        categorical_raw_log_loss_v2(prediction, {"unknown": "a", "q1": "b"})


STATUSES = ["finite", "positive_infinity", "no_support", "unknown_class", "not_evaluated",
            "implementation_error"]


@pytest.mark.parametrize("left,right", list(itertools.product(STATUSES, repeat=2)))
def test_all_status_pairs_required_priority_and_counts(left, right):
    results = [metric(left), metric(right)]
    result = aggregate(results)
    statuses = {left, right}
    if "implementation_error" in statuses:
        expected = "implementation_error"
    elif "no_support" in statuses or "not_evaluated" in statuses:
        expected = "not_evaluated"
    elif "unknown_class" in statuses:
        expected = "unknown_class"
    elif "positive_infinity" in statuses:
        expected = "positive_infinity"
    else:
        expected = "finite"
    assert result.status == expected
    if "no_support" in statuses and "implementation_error" not in statuses:
        assert result.reason == "required_component_no_support"
    for name in ("support", "finite_count", "infinite_count", "unknown_count"):
        assert getattr(result, name) == sum(getattr(r, name) for r in results)


def test_finite_weights_zero_components_and_required_missing():
    two = MetricResultV2("finite", 2, None, 1, 1, 0, 0)
    four = MetricResultV2("finite", 4, None, 1, 1, 0, 0)
    assert aggregate([two, four], [1, 3]).value == 3.5
    assert aggregate([two, four], [1e308, 1e308]).value == 3
    result = aggregate([two, metric("positive_infinity"), metric("unknown_class")], [1, 0, 0])
    assert result.value == 2 and result.support == 3
    assert result.infinite_count == result.unknown_count == 1
    result = aggregate([two, metric("positive_infinity")], [0, 0])
    assert result.status == "no_support" and result.reason == "no_positive_weight"
    assert result.support == 2 and result.finite_count == result.infinite_count == 1
    result = aggregate([two, metric("no_support")], [0, 1], [False, False])
    assert result.status == "no_support" and result.reason == "no_effective_support"
    assert result.support == 1 and result.finite_count == 1
    assert aggregate([]).status == "no_support"
    assert aggregate([metric("no_support")], [1], [False]).reason == "empty_support"


@pytest.mark.parametrize("weights", [[True], [-1], [math.nan], [math.inf], [10**1000]])
def test_invalid_weight_plan_and_hash_rejected(weights):
    with pytest.raises(ValueError):
        aggregate([metric("finite")], weights)


def test_undeclared_weight_hash_and_malformed_metric_payload_reject():
    with pytest.raises(ValueError):
        aggregate_metric_results([metric("finite")], weights=[0], required=[True],
                                 weight_plan_sha256="a" * 64)
    malformed = metric("finite").as_dict()
    for field, value in [("status", "mystery"), ("value", math.inf), ("value", math.nan),
                         ("value", None), ("reason", "private exception text"),
                         ("support", True), ("finite_count", 2)]:
        candidate = {**malformed, field: value}
        with pytest.raises(ValueError):
            MetricResultV2.from_dict(candidate)
    with pytest.raises(ValueError):
        MetricResultV2("no_support", None, "empty_support", 1, 1, 0, 0)
    with pytest.raises(AttributeError):
        metric("finite").status = "implementation_error"


@pytest.mark.parametrize("status", STATUSES)
def test_each_state_immutable_json_roundtrip_display_and_gp_gate(status, tmp_path):
    result = metric(status)
    path = tmp_path / "sealed.json"
    artifacts.publish_json(path, result.as_dict())
    restored = MetricResultV2.from_dict(artifacts.read_json(path))
    assert restored.as_dict() == result.as_dict() and restored.sha256 == result.sha256
    assert json.loads(json.dumps(result.as_dict(), allow_nan=False)) == result.as_dict()
    calls = {"fit": 0, "propose": 0}

    def gp_after_adapter():
        observation = metric_to_search_observation(result, output_root=tmp_path / "search",
                                                   plan_sha256="a" * 64)
        calls["fit"] += 1
        calls["propose"] += 1
        return observation

    if status == "finite":
        assert gp_after_adapter() == 0
        assert calls == {"fit": 1, "propose": 1}
    else:
        with pytest.raises(MetricSearchObservationError) as error:
            gp_after_adapter()
        assert error.value.code == "unusable_objective"
        assert calls == {"fit": 0, "propose": 0}
    receipt = artifacts.read_json(tmp_path / "search/metric-search-v2.json")
    assert receipt["metric_result"] == result.as_dict()
    if status == "positive_infinity":
        assert display_metric_result(result) == "+∞（真値に確率0）"
        assert receipt["evaluation_status"] == "completed_nonfinite_objective"
        assert receipt["metric_result"]["value"] is None
    elif status != "finite":
        assert result.reason in display_metric_result(result)
    assert result.as_dict() == restored.as_dict()


def test_log2_failure_and_required_missing_json_roundtrips_and_existing_guards(tmp_path):
    extra = [MetricResultV2("finite", math.log(2), None, 1, 1, 0, 0),
             MetricResultV2("implementation_error", None, "numeric_overflow", 1, 0, 0, 0),
             MetricResultV2("not_evaluated", None, "required_component_no_support", 1, 0, 0, 0)]
    for i, result in enumerate(extra):
        path = tmp_path / f"extra-{i}.json"
        artifacts.publish_json(path, result.as_dict())
        assert MetricResultV2.from_dict(artifacts.read_json(path)).as_dict() == result.as_dict()
    for raw in [math.inf, math.nan]:
        with pytest.raises(ValueError):
            artifacts.json_bytes({"value": raw})
    bad = tmp_path / "bad.json"
    bad.write_text('{"value": Infinity}')
    with pytest.raises(ValueError):
        artifacts.read_json(bad)


def test_search_requires_new_plan_dedicated_root_and_preserves_immutable_receipt(tmp_path):
    root = tmp_path / "search"
    result = metric("positive_infinity")
    for _ in range(2):
        with pytest.raises(MetricSearchObservationError):
            metric_to_search_observation(result, output_root=root, plan_sha256="a" * 64)
    with pytest.raises(ValueError):
        metric_to_search_observation(metric("finite"), output_root=root, plan_sha256="a" * 64)
    old = tmp_path / "old"
    old.mkdir()
    (old / "old-seal.json").write_text("{}")
    with pytest.raises(ValueError):
        metric_to_search_observation(result, output_root=old, plan_sha256="b" * 64)


def test_prediction_module_has_no_evaluator_import_or_truth_parameter():
    import shadow_zoo.methods.common.attribute_prediction as implementation

    tree = ast.parse(Path(implementation.__file__).read_text())
    imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    assert all("evaluation" not in (name or "") for name in imports)
    assert "aia_evaluation" not in Path(implementation.__file__).read_text()
