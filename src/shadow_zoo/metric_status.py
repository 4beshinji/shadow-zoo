"""Opt-in computation/evidence products, separate from numerical evaluators.

No metric formula, source permission, causal claim or scientific approval is
inferred. The actual L06 MetricResultV2 remains owned by aia_evaluation.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

VERSION = "shadow-zoo-metric-status-v1"
COMPUTATION_STATUSES = (
    "computed",
    "not_run",
    "not_applicable",
    "input_incompatible",
    "dependency_unavailable",
    "implementation_failure",
    "undefined_statistic",
    "numeric_failure",
)
EVIDENCE_REASONS = {
    "sufficient": "declared_sufficient",
    "insufficient_support": "support_below_declared_minimum",
    "insufficient_precision": "precision_threshold_not_met",
    "not_assessed": "not_assessed",
}
REASONS = {
    "computed": {None, "defined_positive_infinity"},
    "not_run": {
        "not_requested",
        "resource_deferred",
        "review_pending",
        "source_unavailable",
        "prior_stage_incomplete",
        "provider_not_evaluated",
        "required_component_no_support",
    },
    "not_applicable": {
        "probability_not_emitted",
        "target_kind_not_applicable",
        "metric_not_applicable",
    },
    "input_incompatible": {"input_contract_violation"},
    "dependency_unavailable": {"required_dependency_unavailable"},
    "implementation_failure": {
        "unexpected_implementation_exception",
        "provider_implementation_error",
    },
    "undefined_statistic": {
        "support_zero",
        "unknown_truth_class",
        "insufficient_classes",
        "statistic_undefined",
        "no_positive_weight",
        "no_effective_support",
    },
    "numeric_failure": {"arithmetic_overflow", "nonfinite_result"},
}
STAGES = (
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
)
FAILED = {
    "input_incompatible",
    "dependency_unavailable",
    "implementation_failure",
    "numeric_failure",
}
_FIELDS = {
    "schema_version",
    "context",
    "computation_status",
    "evidence_status",
    "evidence_reason",
    "value",
    "value_kind",
    "support",
    "reason_code",
    "next_condition",
    "sanitized_error_ref",
    "provider_result",
    "provider_sha256",
}


class MetricStatusError(ValueError):
    """Stable rejection without echoing caller data."""

    def __init__(self, code: str, field: str):
        self.code, self.field = code, field
        super().__init__(f"{code}: {field}")


def _fail(code, field):
    raise MetricStatusError(code, field)


def _fields(value, names, field):
    if type(value) is not dict or set(value) != set(names):
        _fail("fields_differ", field)


def _text(value, field):
    if type(value) is not str or not value.strip() or "\x00" in value:
        _fail("invalid_text", field)


def _sha(value, field):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        _fail("invalid_sha256", field)


def _plain(value, ancestors=frozenset()):
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            _fail("nonfinite_json", "snapshot")
        return value
    if type(value) not in (dict, list) or id(value) in ancestors:
        _fail("not_native_json", "snapshot")
    ancestors = ancestors | {id(value)}
    if type(value) is list:
        return [_plain(v, ancestors) for v in value]
    if any(type(k) is not str for k in value):
        _fail("nonstring_key", "snapshot")
    return {k: _plain(v, ancestors) for k, v in value.items()}


def _bytes(value):
    try:
        return json.dumps(
            _plain(value),
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    except (UnicodeError, RecursionError, ValueError) as error:
        if isinstance(error, MetricStatusError):
            raise
        _fail("invalid_json", "snapshot")


def _context(value):
    _fields(
        value,
        {
            "setting_id",
            "attempt_id",
            "stage",
            "task",
            "target_kind",
            "unit",
            "role",
            "definition_sha256",
        },
        "context",
    )
    for field in ("setting_id", "role"):
        _text(value[field], "context." + field)
    _sha(value["attempt_id"], "context.attempt_id")
    _sha(value["definition_sha256"], "context.definition_sha256")
    for key, allowed in (
        ("stage", STAGES),
        ("task", ("MIA", "AIA", "utility", "workflow")),
        ("target_kind", ("numeric", "categorical", "not_applicable")),
        ("unit", ("record", "group", "population", "query_pair", "component")),
    ):
        if value[key] not in allowed:
            _fail("invalid_context", "context." + key)


def _provider_mapping(result):
    status = result.status
    if status == "finite":
        return "computed", "finite", None
    if status == "positive_infinity":
        return "computed", "positive_infinity", "defined_positive_infinity"
    if status == "no_support":
        return (
            "undefined_statistic",
            "absent",
            result.reason
            if result.reason in ("no_positive_weight", "no_effective_support")
            else "support_zero",
        )
    if status == "unknown_class":
        return "undefined_statistic", "absent", "unknown_truth_class"
    if status == "not_evaluated":
        reason = (
            "required_component_no_support"
            if result.reason == "required_component_no_support"
            else "provider_not_evaluated"
        )
        return "not_run", "absent", reason
    if status == "implementation_error":
        return (
            ("numeric_failure", "absent", "arithmetic_overflow")
            if result.reason == "numeric_overflow"
            else ("implementation_failure", "absent", "provider_implementation_error")
        )
    _fail("unsupported_provider_status", "provider_result")


def _validate(value):
    _fields(value, _FIELDS, "status")
    if value["schema_version"] != VERSION:
        _fail("unsupported_version", "schema_version")
    _context(value["context"])
    state = value["computation_status"]
    evidence = value["evidence_status"]
    if type(state) is not str or state not in COMPUTATION_STATUSES:
        _fail("unknown_computation_status", "computation_status")
    if type(evidence) is not str or evidence not in EVIDENCE_REASONS:
        _fail("unknown_evidence_status", "evidence_status")
    if value["evidence_reason"] != EVIDENCE_REASONS[evidence]:
        _fail("evidence_reason_differs", "evidence_reason")
    reason = value["reason_code"]
    if reason is not None and type(reason) is not str:
        _fail("invalid_reason", "reason_code")
    if reason not in REASONS[state]:
        _fail("invalid_reason", "reason_code")
    support = value["support"]
    if support is not None and (type(support) is not int or support < 0):
        _fail("invalid_support", "support")
    number = value["value"]
    kind = value["value_kind"]
    if state == "computed":
        if type(support) is not int or support == 0:
            _fail("computed_support_required", "support")
        if kind == "finite":
            try:
                finite = type(number) in (int, float) and math.isfinite(number)
            except OverflowError:
                finite = False
            if not finite or reason is not None:
                _fail("computed_value_differs", "value")
        elif kind == "positive_infinity":
            if number is not None or reason != "defined_positive_infinity":
                _fail("infinite_tag_differs", "value")
        else:
            _fail("computed_kind_required", "value_kind")
    elif number is not None or kind != "absent":
        _fail("noncomputed_value_present", "value")
    if reason == "support_zero" and support != 0:
        _fail("zero_support_differs", "support")
    if value["next_condition"] is not None:
        _text(value["next_condition"], "next_condition")
    if state == "not_run" and value["next_condition"] is None:
        _fail("next_condition_required", "next_condition")
    reference = value["sanitized_error_ref"]
    if reference is not None:
        _fields(reference, {"kind", "sha256", "bytes"}, "sanitized_error_ref")
        if reference["kind"] != "sanitized_error":
            _fail("invalid_error_ref", "sanitized_error_ref")
        _sha(reference["sha256"], "sanitized_error_ref.sha256")
        if type(reference["bytes"]) is not int or reference["bytes"] <= 0:
            _fail("invalid_error_ref", "sanitized_error_ref.bytes")
        if state not in FAILED:
            _fail("unexpected_error_ref", "sanitized_error_ref")
    if value["provider_result"] is None:
        if value["provider_sha256"] is not None:
            _fail("unexpected_provider_digest", "provider_sha256")
    else:
        from .aia_evaluation import MetricResultV2

        restored = MetricResultV2.from_dict(value["provider_result"])
        if value["provider_sha256"] != restored.sha256:
            _fail("provider_digest_differs", "provider_sha256")
        mapped = _provider_mapping(restored)
        if (
            (state, kind, reason) != mapped
            or _bytes(number) != _bytes(restored.value)
            or support != restored.support
        ):
            _fail("provider_mapping_differs", "provider_result")


@dataclass(frozen=True, init=False)
class MetricStatus:
    """Canonical computation × evidence metadata. No claim acceptance inferred."""

    _raw: bytes

    def __init__(self, value: dict):
        raw = _bytes(value)
        _validate(json.loads(raw))
        object.__setattr__(self, "_raw", raw)

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()


def status(
    *,
    context: dict,
    computation_status: str,
    value: int | float | None = None,
    value_kind: str = "absent",
    support: int | None = None,
    reason_code: str | None = None,
    evidence_status: str = "not_assessed",
    next_condition: str | None = None,
    sanitized_error_ref: dict | None = None,
) -> MetricStatus:
    """Create one explicit native status; never infer an absence from a value."""
    if type(evidence_status) is not str or evidence_status not in EVIDENCE_REASONS:
        _fail("unknown_evidence_status", "evidence_status")
    return MetricStatus(
        {
            "schema_version": VERSION,
            "context": context,
            "computation_status": computation_status,
            "evidence_status": evidence_status,
            "evidence_reason": EVIDENCE_REASONS[evidence_status],
            "value": value,
            "value_kind": value_kind,
            "support": support,
            "reason_code": reason_code,
            "next_condition": next_condition,
            "sanitized_error_ref": sanitized_error_ref,
            "provider_result": None,
            "provider_sha256": None,
        }
    )


def from_metric_result(
    result: object,
    *,
    context: dict,
    evidence_status: str = "not_assessed",
    next_condition: str | None = None,
) -> MetricStatus:
    """Losslessly wrap the actual L06 evaluator type; no duck-typed substitute."""
    from .aia_evaluation import MetricResultV2

    if type(result) is not MetricResultV2:
        _fail("typed_metric_result_required", "result")
    state, kind, reason = _provider_mapping(result)
    native = status(
        context=context,
        computation_status=state,
        value=result.value,
        value_kind=kind,
        support=result.support,
        reason_code=reason,
        evidence_status=evidence_status,
        next_condition=next_condition,
    ).as_dict()
    native.update(provider_result=result.as_dict(), provider_sha256=result.sha256)
    return MetricStatus(native)


def coverage(records: list[MetricStatus]) -> dict:
    """Count requested observations, never silently drop a missing or failed one."""
    if type(records) is not list or any(type(r) is not MetricStatus for r in records):
        _fail("typed_status_list_required", "coverage")
    rows = [r.as_dict() for r in records]
    identities = [_bytes(r["context"]) for r in rows]
    if len(set(identities)) != len(identities):
        _fail("duplicate_observation", "coverage")
    counts = Counter(r["computation_status"] for r in rows)
    count = len(rows)
    return {
        "schema_version": VERSION,
        "requested": count,
        "computed": counts["computed"],
        "failed": sum(counts[x] for x in FAILED),
        "not_run": counts["not_run"],
        "not_applicable": counts["not_applicable"],
        "undefined_statistic": counts["undefined_statistic"],
        "computation_counts": {x: counts[x] for x in COMPUTATION_STATUSES},
        "evidence_counts": {
            x: sum(r["evidence_status"] == x for r in rows) for x in EVIDENCE_REASONS
        },
        "reason_counts": dict(
            sorted(Counter(r["reason_code"] or "computed_finite" for r in rows).items())
        ),
        "finite_computed": sum(r["value_kind"] == "finite" for r in rows),
        "defined_infinite_computed": sum(r["value_kind"] == "positive_infinity" for r in rows),
        "completion_fraction": counts["computed"] / count if count else None,
        "coverage_reason": None if count else "no_requested_observations",
        "next_conditions": [
            {
                "setting_id": r["context"]["setting_id"],
                "attempt_id": r["context"]["attempt_id"],
                "condition": r["next_condition"],
            }
            for r in rows
            if r["next_condition"] is not None
        ],
    }


class NumericMetricError(ArithmeticError):
    """A source-reviewed evaluator reports numeric failure without raw values."""

    def __init__(self, operation: str):
        if operation not in ("subtract", "square", "reduction", "other"):
            _fail("unknown_numeric_operation", "operation")
        self.operation = operation
        super().__init__("numeric_failure")


@dataclass(frozen=True)
class AttemptFailure:
    """Public allowlisted bytes plus actual private exception for owner retention."""

    metric_status: MetricStatus
    sanitized_error_bytes: bytes
    private_exception: Exception


def run_attempt(
    operation: Callable,
    *,
    context: dict,
    on_failure: Callable[[AttemptFailure], None],
    next_condition: str,
):
    """Return exact success results; record failure separately and re-raise.

    No success publisher/seal is provided or invoked by this module. The owner
    supplies a nonpublishing calculation and a failure-only sink. Prior successful
    artifacts are not opened or changed. Legacy CLI errors/exits remain untouched.
    """
    context = json.loads(_bytes(context))
    _context(context)
    _text(next_condition, "next_condition")
    _bytes(next_condition)
    from .input_contracts import InputContractError, MethodDependencyError

    if not callable(operation) or not callable(on_failure):
        _fail("callbacks_required", "run_attempt")
    try:
        return operation()
    except Exception as error:
        if isinstance(error, InputContractError):
            state, reason = "input_incompatible", "input_contract_violation"
        elif isinstance(error, (ImportError, MethodDependencyError)):
            state, reason = "dependency_unavailable", "required_dependency_unavailable"
        elif isinstance(error, NumericMetricError):
            state, reason = "numeric_failure", "arithmetic_overflow"
        else:
            state, reason = "implementation_failure", "unexpected_implementation_exception"
        # Never use str(error), args, type names, observed values or traceback here.
        public = _bytes(
            {
                "schema_version": "shadow-zoo-sanitized-error-v1",
                "stage": context["stage"],
                "computation_status": state,
                "reason_code": reason,
            }
        )
        reference = {
            "kind": "sanitized_error",
            "sha256": hashlib.sha256(public).hexdigest(),
            "bytes": len(public),
        }
        reported = status(
            context=context,
            computation_status=state,
            reason_code=reason,
            next_condition=next_condition,
            sanitized_error_ref=reference,
        )
        failure = AttemptFailure(reported, public, error)
        try:
            on_failure(failure)
        except Exception:
            BaseException.add_note(
                error, "Failure sink failed; original exception and traceback preserved."
            )
        raise
