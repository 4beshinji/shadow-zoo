"""Finite metadata fixtures; no model, registry, producer or workflow executes."""

import copy
import itertools
import json

import pytest
from shadow_zoo import artifacts
from shadow_zoo import metric_status_v2 as ms
from shadow_zoo.input_contracts import InputContractError, MethodDependencyError

STATES = (
    "computed", "not_run", "not_applicable", "input_incompatible",
    "dependency_unavailable", "implementation_failure", "undefined_statistic", "numeric_failure",
)
EVIDENCE = ("sufficient", "insufficient_support", "insufficient_precision", "not_assessed")


def state(computation="computed", evidence="not_assessed"):
    return {
        "computation": computation,
        "evidence": evidence,
        "reason": None if computation == "computed" else "fixture_state_reason",
        "error_ref": None,
        "next_execution_condition": None if computation == "computed" else "fixture_input_ready",
    }


@pytest.mark.parametrize("computation,evidence", itertools.product(STATES, EVIDENCE))
def test_all32_axis_pairs_remain_distinct_and_detached(computation, evidence):
    supplied = state(computation, evidence)
    checked = ms.validate_status(supplied)
    assert checked == supplied and checked is not supplied
    supplied["reason"] = "changed_later"
    assert checked["reason"] != supplied["reason"]


@pytest.mark.parametrize(
    "change",
    [
        {"computation": "completed"}, {"computation": []}, {"evidence": "proved"},
        {"evidence": False}, {"reason": "private message /home/secret"},
        {"reason": []}, {"error_ref": "/private/error.json"}, {"error_ref": "../error"},
        {"error_ref": 1}, {"next_execution_condition": ""},
        {"next_execution_condition": "new\nline"}, {"extra_private": "secret"},
    ],
)
def test_invalid_status_fields_and_public_shapes_fail_without_echo(change):
    supplied = state("not_run") | change
    with pytest.raises(ms.MetricStatusError) as caught:
        ms.validate_status(supplied)
    assert "secret" not in str(caught.value) and "/home" not in str(caught.value)


@pytest.mark.parametrize("missing", ["computation", "evidence", "reason", "error_ref",
                                    "next_execution_condition"])
def test_status_keys_are_exact(missing):
    supplied = state()
    del supplied[missing]
    with pytest.raises(ms.MetricStatusError, match="invalid_status_fields"):
        ms.validate_status(supplied)


@pytest.mark.parametrize("computation", STATES[1:])
def test_every_uncomputed_state_requires_its_own_reason(computation):
    supplied = state(computation) | {"reason": None}
    with pytest.raises(ms.MetricStatusError, match="missing_state_reason"):
        ms.validate_status(supplied)


@pytest.mark.parametrize("computation", ["not_run", "input_incompatible", "dependency_unavailable",
                                       "implementation_failure", "numeric_failure"])
def test_unevaluated_setting_retains_next_execution_condition(computation):
    supplied = state(computation) | {"next_execution_condition": None}
    with pytest.raises(ms.MetricStatusError, match="missing_next_execution_condition"):
        ms.validate_status(supplied)


def test_error_reference_cannot_appear_on_computed_value():
    with pytest.raises(ms.MetricStatusError, match="error_ref_without_failure"):
        ms.validate_status(state() | {"error_ref": "error-1"})


@pytest.mark.parametrize(
    "value,support,computation,tag",
    [
        (0, 10, "computed", "finite"), (0.0, 10, "computed", "finite"),
        (0.5, None, "computed", "finite"), (None, 0, "undefined_statistic", "none"),
        (None, 10, "undefined_statistic", "none"), (None, None, "not_run", "none"),
        (None, 5, "not_applicable", "none"), (None, 5, "input_incompatible", "none"),
        (None, 5, "dependency_unavailable", "none"),
        (None, 5, "implementation_failure", "none"), (None, 5, "numeric_failure", "none"),
        (None, 5, "computed", "positive_infinity"),
    ],
)
def test_supplied_values_states_and_tagged_infinity_are_lossless(value, support, computation, tag):
    checked = ms.validate_metric_observation(value, support, state(computation), result_tag=tag)
    assert checked == {
        "value": value, "support": support, "status": state(computation), "result_tag": tag,
    }
    assert json.loads(artifacts.json_bytes(checked)) == checked


@pytest.mark.parametrize(
    "value,support,computation,tag",
    [
        (0, 0, "computed", "finite"), (None, 0, "not_run", "none"),
        (None, 1, "computed", "finite"), (float("nan"), 1, "computed", "finite"),
        (float("inf"), 1, "computed", "finite"), (True, 1, "computed", "finite"),
        (10**1000, 1, "computed", "finite"), (0, True, "computed", "finite"),
        (0, -1, "computed", "finite"), (0, 1.5, "computed", "finite"),
        (0, 1, "not_run", "none"), (None, 1, "not_run", "finite"),
        (None, 1, "computed", "none"), (3, 1, "computed", "positive_infinity"),
        (None, 0, "computed", "positive_infinity"),
        (None, 1, "numeric_failure", "positive_infinity"),
        (None, 1, "not_run", "inferred_result"),
    ],
)
def test_inconsistent_value_state_support_and_nonfinite_numbers_are_rejected(
    value, support, computation, tag
):
    with pytest.raises(ms.MetricStatusError):
        ms.validate_metric_observation(value, support, state(computation), result_tag=tag)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_existing_serializer_rejects_nonfinite_without_zero_replacement(value, tmp_path):
    with pytest.raises(ValueError):
        artifacts.json_bytes({"value": value})
    path = tmp_path / "input.json"
    path.write_text(json.dumps({"value": value}))
    with pytest.raises(ValueError, match="Nonfinite"):
        artifacts.read_json(path)


@pytest.mark.parametrize(
    "error,computation,reason",
    [
        (InputContractError("PRIVATE", "PRIVATE", "secret private values"),
         "input_incompatible", "visible_input_contract_rejected"),
        (MethodDependencyError("PRIVATE", "secret path"),
         "dependency_unavailable", "required_dependency_unavailable"),
        (ModuleNotFoundError("secret path"),
         "dependency_unavailable", "required_dependency_unavailable"),
        (RuntimeError("secret record 991"),
         "implementation_failure", "unexpected_implementation_failure"),
    ],
)
def test_failure_projection_allowlists_public_and_keeps_private_details(error, computation, reason):
    result = ms.failure_projection(error, error_ref="error-1",
                                   next_execution_condition="provider_ready")
    assert result["public"] == {
        "computation": computation, "evidence": "not_assessed", "reason": reason,
        "error_ref": "error-1", "next_execution_condition": "provider_ready",
    }
    assert "secret" not in json.dumps(result["public"])
    assert "secret" in result["private"]["message"]
    assert result["private"]["error_ref"] == "error-1"
    assert set(result["private"]) == {"error_ref", "message", "traceback", "exception_type"}
    assert json.loads(artifacts.json_bytes(result)) == result


def test_explicit_numeric_failure_is_separate_from_a_defined_infinite_result():
    result = ms.failure_projection(OverflowError("PRIVATE"), error_ref="error-2",
                                   next_execution_condition="arithmetic_reviewed",
                                   computation="numeric_failure")
    assert result["public"]["computation"] == "numeric_failure"
    assert ms.validate_metric_observation(
        None, 4, result["public"], result_tag="none"
    )["status"]["computation"] == "numeric_failure"


@pytest.mark.parametrize(
    "error,computation,error_ref",
    [
        (InputContractError("p", "r", "x"), "numeric_failure", "error-1"),
        (MethodDependencyError("p", "r"), "implementation_failure", "error-1"),
        (RuntimeError("x"), "not_run", "error-1"),
        (RuntimeError("x"), None, None), (RuntimeError("x"), None, "/private/error"),
    ],
)
def test_failure_projection_does_not_reclassify_known_error_or_publish_path(
    error, computation, error_ref
):
    with pytest.raises(ms.MetricStatusError):
        ms.failure_projection(error, computation=computation, error_ref=error_ref,
                              next_execution_condition="provider_ready")


def test_coverage_counts_all_states_retries_and_preserves_every_next_condition():
    supplied = [
        {"attempt_id": f"private-{i}", "setting_id": "private-setting",
         "status": state(computation)}
        for i, computation in enumerate(STATES)
    ]
    original = copy.deepcopy(supplied)
    result = ms.summarize_coverage(supplied)
    public = result["public"]
    assert public["requested"] == 8 and public["requested_settings"] == 1
    assert public["computed"] == 1 and public["failed"] == 4 and public["not_run"] == 1
    assert public["computation_counts"] == dict.fromkeys(STATES, 1)
    assert public["evidence_counts"] == dict.fromkeys(EVIDENCE, 0) | {"not_assessed": 8}
    assert public["reason_counts"] == {"fixture_state_reason": 7}
    assert "private-" not in json.dumps(public)
    assert "attempts" not in public and "mean" not in public
    assert result["private"]["attempts"] == original
    supplied[1]["status"]["next_execution_condition"] = "changed"
    assert result["private"]["attempts"][1]["status"] == original[1]["status"]


def test_empty_coverage_is_explicit_and_does_not_invent_missing_attempts():
    public = ms.summarize_coverage([])["public"]
    assert public["requested"] == public["computed"] == public["failed"] == 0
    assert all(count == 0 for count in public["computation_counts"].values())


@pytest.mark.parametrize("change", ["duplicate", "extra", "missing", "bad_identity"])
def test_coverage_refuses_ambiguous_attempt_records(change):
    supplied = [{"attempt_id": "a", "setting_id": "s", "status": state()}]
    if change == "duplicate":
        supplied.append(copy.deepcopy(supplied[0]))
    elif change == "extra":
        supplied[0]["raw_error"] = "private"
    elif change == "missing":
        del supplied[0]["status"]
    else:
        supplied[0]["attempt_id"] = False
    with pytest.raises(ms.MetricStatusError):
        ms.summarize_coverage(supplied)
