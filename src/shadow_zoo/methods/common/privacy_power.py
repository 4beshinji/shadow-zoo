"""Zero-FP support explanations for caller-declared fixed mechanism trials.

This Cup/Zoo-original scope adapter does not run a mechanism, authenticate
independence, calculate general statistical power, or certify differential
privacy.  Unknown/cluster/shared-query scopes have no confidence-bound fields.
"""

from __future__ import annotations

from .binomial import (
    BinomialInputError,
    BinomialNumericalError,
    _probability,
    _zero_count_support,
    required_zero_fp_support,
    zero_fp_upper,
)

VERSION = "zoo-privacy-zero-fp-support-v1"
_UNITS = {"mechanism_execution", "release_query", "nonmember_record", "cluster", "unknown"}
_SCOPES = {"independent_fixed_count", "shared_release", "clustered", "unknown"}


def _base(
    support: int,
    alpha: float,
    trial_unit: str,
    independence_scope: str,
    target: float | None,
) -> dict:
    _zero_count_support(0, support)
    alpha = _probability(alpha, "alpha")
    target = None if target is None else _probability(target, "target")
    if type(trial_unit) is not str or trial_unit not in _UNITS:
        raise BinomialInputError("trial_unit")
    if type(independence_scope) is not str or independence_scope not in _SCOPES:
        raise BinomialInputError("independence_scope")
    result = {
        "schema_version": VERSION,
        "support": support,
        "alpha": alpha,
        "target": target,
        "trial_unit": trial_unit,
        "independence_scope": independence_scope,
        "scope_verification": "caller_declaration_not_execution_attestation",
        "interpretation": "zero_event_binomial_support_not_general_power_or_dp_certification",
    }
    if trial_unit != "mechanism_execution" or independence_scope != "independent_fixed_count":
        return {
            **result,
            "status": "not_applicable",
            "reason": "independent_fixed_mechanism_trials_not_declared",
            "required_evidence": [
                "fixed_mechanism_pair_and_event_before_confirmation",
                "independent_mechanism_execution_roster_and_basis",
                "fixed_trial_count_and_stopping_rule",
            ],
        }
    return {**result, "status": "applicable_under_declared_assumptions"}


def zero_fp_upper_bound(
    fp_count: int,
    support: int,
    *,
    alpha: float,
    trial_unit: str,
    independence_scope: str,
    target: float | None = None,
) -> dict:
    """Explain one fixed event's one-sided upper limit after exactly zero FP.

    Alpha is the full one-sided failure probability, never halved here.  Actual
    zero observations do not establish true FPR zero. No count>0 fallback exists.
    """
    _zero_count_support(fp_count, support)
    result = {**_base(support, alpha, trial_unit, independence_scope, target), "fp_count": 0}
    if result["status"] == "not_applicable":
        return result
    try:
        upper = zero_fp_upper(fp_count, support, result["alpha"])
    except BinomialNumericalError as error:
        return {**result, **error.details}
    return {**result, "upper": upper, "population_fpr_status": "not_known_zero"}


def minimum_zero_fp_support(
    target: float,
    *,
    alpha: float,
    support: int,
    trial_unit: str,
    independence_scope: str,
) -> dict:
    """Least fixed-count support conditional on zero FP, with actual denominator.

    This planning calculation makes no observed-FP or general power assertion.
    ``support`` is retained independently from the calculated required count.
    """
    # A missing target is invalid here even though the upper-limit API permits it.
    target = _probability(target, "target")
    result = _base(support, alpha, trial_unit, independence_scope, target)
    if result["status"] == "not_applicable":
        return result
    try:
        required = required_zero_fp_support(result["target"], result["alpha"])
    except BinomialNumericalError as error:
        return {**result, **error.details}
    return {
        **result,
        "required_support": required,
        "support_sufficient_if_zero_fp": support >= required,
        "condition": "zero_fp_at_the_declared_fixed_count",
    }
