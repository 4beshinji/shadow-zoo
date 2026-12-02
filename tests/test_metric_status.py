"""Literal status products, actual L06 binding and no-success failure fixtures."""

import copy
import hashlib
import json

import pytest

from shadow_zoo import artifacts
from shadow_zoo.input_contracts import InputContractError, MethodDependencyError
from shadow_zoo.metric_status import (
    COMPUTATION_STATUSES,
    EVIDENCE_REASONS,
    MetricStatus,
    MetricStatusError,
    NumericMetricError,
    coverage,
    from_metric_result,
    run_attempt,
    status,
)

HASH = "a" * 64


def context(**changes):
    return {
        "setting_id": "fixture",
        "attempt_id": HASH,
        "stage": "score",
        "task": "AIA",
        "target_kind": "categorical",
        "unit": "record",
        "role": "confirmation",
        "definition_sha256": HASH,
        **changes,
    }


def native(state="computed", *, evidence="not_assessed", **changes):
    values = {
        "context": context(),
        "computation_status": state,
        "evidence_status": evidence,
        "support": 3,
        "value": None,
        "value_kind": "absent",
    }
    reasons = {
        "not_run": "resource_deferred",
        "not_applicable": "probability_not_emitted",
        "input_incompatible": "input_contract_violation",
        "dependency_unavailable": "required_dependency_unavailable",
        "implementation_failure": "unexpected_implementation_exception",
        "undefined_statistic": "support_zero",
        "numeric_failure": "arithmetic_overflow",
    }
    if state == "computed":
        values.update(value=0.0, value_kind="finite")
    else:
        values["reason_code"] = reasons[state]
    if state == "undefined_statistic":
        values["support"] = 0
    if state == "not_run":
        values["next_condition"] = "Measured memory admits this setting"
    values.update(changes)
    return status(**values)


@pytest.mark.parametrize("state", COMPUTATION_STATUSES)
@pytest.mark.parametrize("evidence", tuple(EVIDENCE_REASONS))
def test_exact_eight_by_four_product_and_roundtrip(state, evidence):
    result = native(state, evidence=evidence)
    observed = result.as_dict()
    assert observed["computation_status"] == state
    assert observed["evidence_status"] == evidence
    assert observed["evidence_reason"] == EVIDENCE_REASONS[evidence]
    assert MetricStatus(json.loads(json.dumps(observed, allow_nan=False))).as_dict() == observed
    assert MetricStatus(observed).sha256 == result.sha256
    assert observed["value"] == (0.0 if state == "computed" else None)


def test_detached_context_and_computed_zero_are_not_absence():
    value = context()
    result = native(context=value)
    value["role"] = "changed"
    snapshot = result.as_dict()
    snapshot["context"]["role"] = "other"
    assert result.as_dict()["context"]["role"] == "confirmation"
    assert result.as_dict()["value"] == 0.0
    assert result.as_dict()["value_kind"] == "finite"
    assert native("undefined_statistic").as_dict()["value"] is None


@pytest.mark.parametrize(
    "bad", [None, True, "0", float("nan"), float("inf"), -float("inf"), 10**1000]
)
def test_computed_requires_actual_finite_number(bad):
    with pytest.raises(MetricStatusError):
        native(value=bad)


@pytest.mark.parametrize("state", COMPUTATION_STATUSES[1:])
def test_noncomputed_does_not_accept_zero_or_positive_infinity(state):
    for changes in ({"value": 0}, {"value_kind": "positive_infinity"}):
        with pytest.raises(MetricStatusError, match="noncomputed_value_present"):
            native(state, **changes)


def test_defined_infinite_loss_is_computed_tag_not_numeric_failure(tmp_path):
    result = native(
        value=None, value_kind="positive_infinity", reason_code="defined_positive_infinity"
    )
    assert result.as_dict()["computation_status"] == "computed"
    assert result.as_dict()["value"] is None
    path = tmp_path / "tagged.json"
    artifacts.publish_json(path, result.as_dict())
    assert MetricStatus(artifacts.read_json(path)).as_dict() == result.as_dict()
    assert b"Infinity" not in path.read_bytes()
    assert native("numeric_failure").as_dict()["value_kind"] == "absent"


@pytest.mark.parametrize("support", [0, None, True, -1, 1.5])
def test_computed_support_must_be_positive_known_integer(support):
    with pytest.raises(MetricStatusError):
        native(support=support)


def test_zero_support_not_run_probability_absent_failure_remain_distinct():
    result = [native(s).as_dict() for s in COMPUTATION_STATUSES]
    assert len({(r["computation_status"], r["value_kind"], r["reason_code"]) for r in result}) == 8
    assert result[1]["next_condition"] == "Measured memory admits this setting"
    with pytest.raises(MetricStatusError, match="next_condition_required"):
        native("not_run", next_condition=None)
    with pytest.raises(MetricStatusError, match="zero_support_differs"):
        native("undefined_statistic", support=1)


def test_coverage_preserves_all_reasons_and_requested_denominator():
    rows = [native(s, context=context(setting_id=s)) for s in COMPUTATION_STATUSES]
    tagged = native(
        context=context(setting_id="defined-infinity"),
        value=None,
        value_kind="positive_infinity",
        reason_code="defined_positive_infinity",
    )
    result = coverage(rows + [tagged])
    assert result["requested"] == 9
    assert result["computed"] == 2 and result["failed"] == 4
    assert result["not_run"] == result["not_applicable"] == result["undefined_statistic"] == 1
    assert result["finite_computed"] == result["defined_infinite_computed"] == 1
    assert result["completion_fraction"] == 2 / 9
    assert sum(result["computation_counts"].values()) == 9
    assert sum(result["reason_counts"].values()) == 9
    assert sum(result["evidence_counts"].values()) == 9
    assert result["next_conditions"][0]["setting_id"] == "not_run"
    assert result["reason_counts"]["support_zero"] == 1
    assert coverage([])["completion_fraction"] is None
    assert coverage([])["coverage_reason"] == "no_requested_observations"


def test_coverage_identity_includes_role_and_definition_in_same_attempt():
    a = native()
    b = native(context=context(role="nonmember"))
    c = native(context=context(definition_sha256="b" * 64))
    assert coverage([a, b, c])["requested"] == 3
    with pytest.raises(MetricStatusError, match="duplicate_observation"):
        coverage([a, MetricStatus(a.as_dict())])
    with pytest.raises(MetricStatusError, match="typed_status_list_required"):
        coverage([a.as_dict()])


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_existing_json_guards_unchanged_no_zero_substitution(tmp_path, bad):
    with pytest.raises(ValueError):
        artifacts.json_bytes({"value": bad})
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"value": bad}))
    with pytest.raises(ValueError, match="Nonfinite"):
        artifacts.read_json(path)


@pytest.mark.parametrize("kind", ["input", "import", "dependency", "implementation", "numeric"])
def test_failures_have_actual_safe_ref_and_private_exception_and_preserve_success(tmp_path, kind):
    errors = {
        "input": InputContractError("PRIVATE_METHOD", "PRIVATE_ROLE", "PRIVATE_QUERY", x="PRIVATE"),
        "import": ModuleNotFoundError("PRIVATE_CREDENTIAL"),
        "dependency": MethodDependencyError("PRIVATE_MODEL", "PRIVATE_PATH"),
        "implementation": IndexError("PRIVATE_RAW_TARGET"),
        "numeric": NumericMetricError("square"),
    }
    expected = {
        "input": "input_incompatible",
        "import": "dependency_unavailable",
        "dependency": "dependency_unavailable",
        "implementation": "implementation_failure",
        "numeric": "numeric_failure",
    }
    for leaf in ("plan.json", "predict-seal.json", "calibration-seal.json"):
        artifacts.publish_json(tmp_path / leaf, {"existing": leaf})
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    captured = []
    original = errors[kind]

    def operation():
        raise original

    def failure_sink(report):
        assert report.private_exception is original
        captured.append(report)
        artifacts.publish_json(tmp_path / "failure-attempt.json", report.metric_status.as_dict())
        artifacts.publish(tmp_path / "sanitized-error.json", report.sanitized_error_bytes)

    with pytest.raises(type(original)) as caught:
        run_attempt(
            operation,
            context=context(),
            on_failure=failure_sink,
            next_condition="Repair the exact failing implementation/input/dependency",
        )
    assert caught.value is original
    assert len(captured) == 1
    report = captured[0]
    status_data = report.metric_status.as_dict()
    assert status_data["computation_status"] == expected[kind]
    public = json.loads(report.sanitized_error_bytes)
    assert set(public) == {"schema_version", "stage", "computation_status", "reason_code"}
    assert b"PRIVATE" not in report.sanitized_error_bytes
    assert b"error_type" not in report.sanitized_error_bytes
    ref = status_data["sanitized_error_ref"]
    assert ref == {
        "kind": "sanitized_error",
        "sha256": hashlib.sha256(report.sanitized_error_bytes).hexdigest(),
        "bytes": len(report.sanitized_error_bytes),
    }
    assert not (tmp_path / "report.json").exists()
    for leaf, value in before.items():
        assert (tmp_path / leaf).read_bytes() == value


def test_success_returns_identical_result_never_invokes_failure_sink():
    value = object()
    seen = []
    assert (
        run_attempt(
            lambda: value,
            context=context(),
            on_failure=seen.append,
            next_condition="retry if a failure occurs",
        )
        is value
    )
    assert seen == []


def test_failure_sink_error_preserves_original_exception_and_traceback():
    original = IndexError("private origin")

    def operation():
        raise original

    def sink(_):
        raise OSError("private sink path")

    with pytest.raises(IndexError) as caught:
        run_attempt(operation, context=context(), on_failure=sink, next_condition="repair sink")
    assert caught.value is original
    assert caught.value.__notes__ == [
        "Failure sink failed; original exception and traceback preserved."
    ]
    tb = caught.value.__traceback__
    names = []
    while tb:
        names.append(tb.tb_frame.f_code.co_name)
        tb = tb.tb_next
    assert "operation" in names


def test_operation_cannot_mutate_captured_public_stage_or_context():
    ctx = context()
    caught_reports = []

    def operation():
        ctx["stage"] = "PRIVATE_PAYLOAD"
        raise ValueError("PRIVATE_ERROR")

    with pytest.raises(ValueError):
        run_attempt(
            operation,
            context=ctx,
            on_failure=caught_reports.append,
            next_condition="repair operation",
        )
    assert json.loads(caught_reports[0].sanitized_error_bytes)["stage"] == "score"
    assert caught_reports[0].metric_status.as_dict()["context"]["stage"] == "score"


@pytest.mark.parametrize("signal", [KeyboardInterrupt, SystemExit])
def test_control_exits_not_converted_to_normal_metric_failure(signal):
    reports = []

    def operation():
        raise signal()

    with pytest.raises(signal):
        run_attempt(
            operation, context=context(), on_failure=reports.append, next_condition="owner resumes"
        )
    assert reports == []


@pytest.mark.parametrize(
    "mutation,code",
    [
        (lambda v: v.update(extra=1), "fields_differ"),
        (lambda v: v.update(schema_version="v999"), "unsupported_version"),
        (lambda v: v.update(computation_status="unknown"), "unknown_computation_status"),
        (lambda v: v.update(evidence_status="supported"), "unknown_evidence_status"),
        (lambda v: v.update(evidence_reason="raw private reason"), "evidence_reason_differs"),
        (lambda v: v.update(reason_code="arbitrary private error"), "invalid_reason"),
        (lambda v: v["context"].update(attempt_id="../PRIVATE"), "invalid_sha256"),
        (lambda v: v["context"].update(stage="raw exception text"), "invalid_context"),
        (lambda v: v.update(provider_sha256=HASH), "unexpected_provider_digest"),
        (lambda v: v.update(sanitized_error_ref={"path": "/PRIVATE"}), "fields_differ"),
    ],
)
def test_closed_fields_versions_and_public_error_allowlist(mutation, code):
    value = native().as_dict()
    mutation(value)
    with pytest.raises(MetricStatusError, match=code):
        MetricStatus(value)


def test_actual_provider_roundtrip_all_six_states_lossless():
    from shadow_zoo.aia_evaluation import MetricResultV2

    fixtures = [
        ("finite", 0.0, None, 1, 1, 0, 0, "computed", "finite"),
        (
            "positive_infinity",
            None,
            "zero_probability_for_truth",
            1,
            0,
            1,
            0,
            "computed",
            "positive_infinity",
        ),
        ("no_support", None, "empty_support", 0, 0, 0, 0, "undefined_statistic", "absent"),
        (
            "unknown_class",
            None,
            "truth_outside_ontology",
            1,
            0,
            0,
            1,
            "undefined_statistic",
            "absent",
        ),
        ("not_evaluated", None, "required_component_no_support", 1, 0, 0, 0, "not_run", "absent"),
        ("implementation_error", None, "numeric_overflow", 1, 0, 0, 0, "numeric_failure", "absent"),
        (
            "implementation_error",
            None,
            "implementation_error",
            1,
            0,
            0,
            0,
            "implementation_failure",
            "absent",
        ),
        ("not_evaluated", None, "not_evaluated", 1, 0, 0, 0, "not_run", "absent"),
        ("no_support", None, "no_positive_weight", 2, 1, 1, 0, "undefined_statistic", "absent"),
        ("no_support", None, "no_effective_support", 2, 1, 1, 0, "undefined_statistic", "absent"),
        ("finite", 0.0, None, 3, 1, 1, 1, "computed", "finite"),
    ]
    for *parameters, expected, kind in fixtures:
        source = MetricResultV2(*parameters)
        wrapped = from_metric_result(
            source, context=context(), next_condition="Exact provider requirement"
        )
        result = wrapped.as_dict()
        assert result["provider_result"] == source.as_dict()
        assert result["provider_sha256"] == source.sha256
        assert result["computation_status"] == expected and result["value_kind"] == kind
        assert MetricStatus(result).as_dict() == result
        changed = copy.deepcopy(result)
        changed["provider_sha256"] = "c" * 64
        with pytest.raises(MetricStatusError, match="provider_digest_differs"):
            MetricStatus(changed)
    with pytest.raises(MetricStatusError, match="typed_metric_result_required"):
        from_metric_result(source.as_dict(), context=context())


@pytest.mark.parametrize("task", ["MIA", "AIA", "utility", "workflow"])
@pytest.mark.parametrize("target", ["numeric", "categorical", "not_applicable"])
@pytest.mark.parametrize("unit", ["record", "group", "population", "query_pair", "component"])
def test_context_settings_preserve_explicit_task_target_unit(task, target, unit):
    result = native(context=context(task=task, target_kind=target, unit=unit)).as_dict()
    assert result["context"]["task"] == task
    assert result["context"]["target_kind"] == target
    assert result["context"]["unit"] == unit
    assert result["evidence_status"] == "not_assessed"


@pytest.mark.parametrize(
    "stage",
    [
        "prepare",
        "generate",
        "predict",
        "calibrate",
        "score",
        "search",
        "selection",
        "confirm",
        "report",
        "validation",
    ],
)
def test_failure_stage_is_explicit_and_allowlisted(stage):
    seen = []

    def fail():
        raise IndexError("PRIVATE")

    with pytest.raises(IndexError):
        run_attempt(
            fail,
            context=context(stage=stage),
            on_failure=seen.append,
            next_condition="repair this exact stage",
        )
    assert json.loads(seen[0].sanitized_error_bytes)["stage"] == stage


def test_invalid_next_condition_is_rejected_before_operation():
    calls = []
    with pytest.raises(MetricStatusError):
        run_attempt(
            lambda: calls.append(1),
            context=context(),
            on_failure=calls.append,
            next_condition="\ud800",
        )
    assert calls == []


@pytest.mark.parametrize("stage", ["calibrate", "score"])
def test_failed_stage_never_creates_its_success_seal(tmp_path, stage):
    leaves = ["plan.json", "predict-seal.json"]
    if stage == "score":
        leaves.append("calibration-seal.json")
    for leaf in leaves:
        artifacts.publish_json(tmp_path / leaf, {"preserved_success": leaf})
    before = {leaf: (tmp_path / leaf).read_bytes() for leaf in leaves}
    original = IndexError("PRIVATE_VALUE")

    def fail():
        raise original

    def sink(report):
        artifacts.publish_json(
            tmp_path / (stage + "-failure-attempt.json"), report.metric_status.as_dict()
        )

    with pytest.raises(IndexError) as caught:
        run_attempt(
            fail,
            context=context(stage=stage),
            on_failure=sink,
            next_condition="Repair only the failed stage with exact source/input",
        )
    assert caught.value is original
    assert all((tmp_path / leaf).read_bytes() == raw for leaf, raw in before.items())
    assert not (tmp_path / "report.json").exists()
    assert stage == "score" or not (tmp_path / "calibration-seal.json").exists()
    attempt = artifacts.read_json(tmp_path / (stage + "-failure-attempt.json"))
    assert attempt["context"]["stage"] == stage
    assert attempt["computation_status"] == "implementation_failure"


def test_huge_json_integer_limit_is_stable_rejection():
    with pytest.raises(MetricStatusError):
        native(value=10**10000)


def test_provider_finite_value_exact_representation_is_not_coerced():
    from shadow_zoo.aia_evaluation import MetricResultV2

    source = MetricResultV2("finite", 0.0, None, 1, 1, 0, 0)
    wrapped = from_metric_result(source, context=context()).as_dict()
    wrapped["value"] = 0
    with pytest.raises(MetricStatusError, match="provider_mapping_differs"):
        MetricStatus(wrapped)


def test_decoded_exponent_overflow_rejected_by_new_status_no_zero_substitution():
    decoded = json.loads("1e400")
    with pytest.raises(MetricStatusError, match="nonfinite_json"):
        native(value=decoded)


@pytest.mark.parametrize(
    "raw", ["1e400", "-1e400", '{"nested":[1,1e400]}', '{"nested":{"negative":-1e400}}']
)
def test_json_reader_rejects_exponent_overflow_without_zero_replacement(tmp_path, raw):
    path = tmp_path / "overflow.json"
    path.write_text(raw)
    with pytest.raises(ValueError, match="Nonfinite JSON number"):
        artifacts.read_json(path)


@pytest.mark.parametrize(
    "raw",
    [
        "0",
        "9007199254740993",
        "-0.0",
        "0.0",
        "0.125",
        "1e308",
        "-1e308",
        "1.7976931348623157e308",
        "-1.7976931348623157e308",
        "1e-400",
        "-1e-400",
    ],
)
def test_json_reader_finite_type_value_signedzero_preserved(tmp_path, raw):
    path = tmp_path / "finite.json"
    path.write_text(raw)
    actual, expected = artifacts.read_json(path), json.loads(raw)
    assert type(actual) is type(expected)
    assert actual == expected
    if type(actual) is float:
        assert actual.hex() == expected.hex()


def test_json_reader_duplicate_key_last_wins_and_normal_errors_unchanged(tmp_path):
    path = tmp_path / "normal.json"
    path.write_text('{"x":1,"x":2,"nested":[-0.0,1.5]}')
    assert artifacts.read_json(path) == {"x": 2, "nested": [-0.0, 1.5]}
    for bad in ('{"x":', "not json", "01", "[1,]"):
        path.write_text(bad)
        with pytest.raises(json.JSONDecodeError):
            artifacts.read_json(path)
