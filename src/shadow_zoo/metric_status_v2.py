"""Explicit v2 reporting states, separate from metric calculation and evidence.

This Zoo-original metadata contract is opt-in. It does not catch a workflow
exception, write a seal, infer a missing value, assess independence or choose a
replacement estimator. Owners decide which public reason/next-condition codes
are appropriate; exception text is retained only in the private projection.
"""

from __future__ import annotations

import copy
import math
import re
from collections import Counter

VERSION = "shadow-zoo-metric-status-v2"
COMPUTATION_STATES = (
    "computed",
    "not_run",
    "not_applicable",
    "input_incompatible",
    "dependency_unavailable",
    "implementation_failure",
    "undefined_statistic",
    "numeric_failure",
)
EVIDENCE_STATES = (
    "sufficient",
    "insufficient_support",
    "insufficient_precision",
    "not_assessed",
)
FAILED_STATES = (
    "input_incompatible",
    "dependency_unavailable",
    "implementation_failure",
    "numeric_failure",
)
_NEXT_REQUIRED = frozenset(("not_run", *FAILED_STATES))
_STATUS_FIELDS = frozenset(
    ("computation", "evidence", "reason", "error_ref", "next_execution_condition")
)
_CODE = re.compile(r"[a-z][a-z0-9_]{0,127}\Z")
_ERROR_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}\Z")


class MetricStatusError(ValueError):
    """A fixed public reason; offending input values are never echoed."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def _condition(value: object) -> None:
    if value is not None and (
        type(value) is not str
        or not value.strip()
        or len(value) > 1024
        or any(ord(character) < 32 for character in value)
    ):
        raise MetricStatusError("invalid_next_execution_condition")


def validate_status(value: dict) -> dict:
    """Return a detached exact-key status with independent computation/evidence.

    Every one of the 8 x 4 state pairs is representable. Evidence status is an
    owner declaration, never inferred from a successful calculation. Reasons
    are fixed snake-case codes; error references are opaque sanitized IDs, not
    filesystem paths. Next conditions are explicitly owner-authored public text.
    """
    if type(value) is not dict or set(value) != _STATUS_FIELDS:
        raise MetricStatusError("invalid_status_fields")
    computation, evidence = value["computation"], value["evidence"]
    if type(computation) is not str or computation not in COMPUTATION_STATES:
        raise MetricStatusError("unknown_computation_state")
    if type(evidence) is not str or evidence not in EVIDENCE_STATES:
        raise MetricStatusError("unknown_evidence_state")
    reason = value["reason"]
    if reason is not None and (type(reason) is not str or not _CODE.fullmatch(reason)):
        raise MetricStatusError("invalid_reason_code")
    if computation != "computed" and reason is None:
        raise MetricStatusError("missing_state_reason")
    error_ref = value["error_ref"]
    if error_ref is not None and (
        type(error_ref) is not str or not _ERROR_ID.fullmatch(error_ref)
    ):
        raise MetricStatusError("invalid_sanitized_error_ref")
    if error_ref is not None and computation not in FAILED_STATES:
        raise MetricStatusError("error_ref_without_failure")
    _condition(value["next_execution_condition"])
    if computation in _NEXT_REQUIRED and value["next_execution_condition"] is None:
        raise MetricStatusError("missing_next_execution_condition")
    return copy.deepcopy(value)


def validate_metric_observation(
    value: float | int | None,
    support: int | None,
    status: dict,
    *,
    result_tag: str = "finite",
) -> dict:
    """Check supplied values without calculating or replacing the metric.

    Support is the explicitly selected statistic denominator count, not a typed
    support map or an independence claim. None means unknown. Defined positive
    infinity uses computed/null and an explicit tag, distinct from overflow.
    Other L06 result tags are mapped by its adapter, not redefined here.
    """
    checked = validate_status(status)
    if support is not None and (type(support) is not int or support < 0):
        raise MetricStatusError("invalid_support_count")
    if type(result_tag) is not str or result_tag not in {"finite", "positive_infinity", "none"}:
        raise MetricStatusError("unknown_result_tag")
    computation = checked["computation"]
    if support == 0 and computation != "undefined_statistic":
        raise MetricStatusError("zero_support_requires_undefined_statistic")
    if computation == "computed":
        if result_tag == "positive_infinity":
            if value is not None:
                raise MetricStatusError("infinite_result_requires_null_value")
        elif result_tag == "finite":
            try:
                finite = type(value) in (int, float) and math.isfinite(value)
            except OverflowError:
                finite = False
            if not finite:
                raise MetricStatusError("computed_requires_finite_value")
        else:
            raise MetricStatusError("computed_requires_defined_result")
    elif value is not None or result_tag != "none":
        raise MetricStatusError("uncomputed_requires_null_value_and_none_tag")
    return {"value": value, "support": support, "status": checked, "result_tag": result_tag}


def failure_projection(
    error: Exception,
    *,
    error_ref: str,
    next_execution_condition: str,
    evidence: str = "not_assessed",
    computation: str | None = None,
) -> dict:
    """Build separate public status/private details; never catch or suppress.

    The default mapping matches existing CLI exception classes. Numeric failure
    is selected explicitly by a numerical caller; a generic ValueError does not
    become a numerical failure. This function has no filesystem/seal side effects
    and neither changes CLI exits nor resumes a failed workflow.
    """
    from .input_contracts import InputContractError, MethodDependencyError

    if not isinstance(error, Exception):
        raise MetricStatusError("exception_required")
    default = (
        "input_incompatible"
        if isinstance(error, InputContractError)
        else "dependency_unavailable"
        if isinstance(error, (ImportError, MethodDependencyError))
        else "implementation_failure"
    )
    if computation is None:
        computation = default
    if computation not in FAILED_STATES or (
        computation != default
        and not (default == "implementation_failure" and computation == "numeric_failure")
    ):
        raise MetricStatusError("failure_computation_required")
    if error_ref is None:
        raise MetricStatusError("sanitized_error_ref_required")
    reasons = {
        "input_incompatible": "visible_input_contract_rejected",
        "dependency_unavailable": "required_dependency_unavailable",
        "implementation_failure": "unexpected_implementation_failure",
        "numeric_failure": "numerical_calculation_failed",
    }
    public = validate_status(
        {
            "computation": computation,
            "evidence": evidence,
            "reason": reasons[computation],
            "error_ref": error_ref,
            "next_execution_condition": next_execution_condition,
        }
    )
    # Message and traceback are private. No arbitrary .details object is copied
    # into public output or serialized without validation.
    import traceback

    private = {
        "error_ref": public["error_ref"],
        "exception_type": f"{type(error).__module__}.{type(error).__qualname__}",
        "message": str(error),
        "traceback": "".join(traceback.format_exception(error)),
    }
    return {"schema_version": VERSION, "public": public, "private": private}


def summarize_coverage(attempts: list[dict]) -> dict:
    """Count every explicitly requested setting/metric attempt, without a mean.

    Every item has exactly attempt_id/setting_id/status. IDs and error refs are
    private; public coverage contains fixed state/reason codes and counts only.
    Multiple retries remain distinct attempts and do not create new settings.
    Unknown or omitted attempts are not silently reconstructed as not_run.
    """
    if type(attempts) is not list:
        raise MetricStatusError("explicit_attempt_list_required")
    seen, settings, checked_attempts = set(), set(), []
    computation_counts = Counter({state: 0 for state in COMPUTATION_STATES})
    evidence_counts = Counter({state: 0 for state in EVIDENCE_STATES})
    reasons = Counter()
    for item in attempts:
        if type(item) is not dict or set(item) != {"attempt_id", "setting_id", "status"}:
            raise MetricStatusError("invalid_attempt_fields")
        for field in ("attempt_id", "setting_id"):
            if type(item[field]) is not str or not item[field].strip():
                raise MetricStatusError("invalid_attempt_identity")
        if item["attempt_id"] in seen:
            raise MetricStatusError("duplicate_attempt_identity")
        seen.add(item["attempt_id"])
        settings.add(item["setting_id"])
        status = validate_status(item["status"])
        computation_counts[status["computation"]] += 1
        evidence_counts[status["evidence"]] += 1
        if status["reason"] is not None:
            reasons[status["reason"]] += 1
        checked_attempts.append(
            {"attempt_id": item["attempt_id"], "setting_id": item["setting_id"], "status": status}
        )
    public = {
        "schema_version": VERSION,
        "requested": len(attempts),
        "requested_settings": len(settings),
        "computed": computation_counts["computed"],
        "failed": sum(computation_counts[state] for state in FAILED_STATES),
        "not_run": computation_counts["not_run"],
        "computation_counts": dict(computation_counts),
        "evidence_counts": dict(evidence_counts),
        "reason_counts": dict(sorted(reasons.items())),
        "counting_unit": "explicit_requested_attempt",
    }
    return {"public": public, "private": {"attempts": checked_attempts}}
