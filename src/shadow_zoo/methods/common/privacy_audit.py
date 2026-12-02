"""Exact-binomial privacy lower bounds for declared fixed mechanism trials.

The statistical construction adapts Jagielski et al. (2020), Algorithm 2,
and the two event inequalities in Dong et al. (2019v3), Proposition 2.5.
It neither runs a mechanism nor authenticates the supplied trial declaration.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from scipy.special import (
    SpecialFunctionError,
    SpecialFunctionWarning,
    betainc,
    betaincc,
    betainccinv,
    betaincinv,
)

VERSION = "zoo-privacy-audit-bounds-v1"
_SCOPE = {
    "schema_version": "dp-independent-trials-v1",
    "unit": "mechanism_execution",
    "sampling": "independent_fixed_count",
    "confirmation": "event_fixed_before_confirmation",
}
_HASHES = {"pair_sha256", "event_sha256", "trial_roster_sha256"}
_SHA = re.compile(r"[0-9a-f]{64}\Z")


class PrivacyAuditInputError(ValueError):
    """Invalid domains are rejected before computing any privacy estimate."""

    def __init__(self, field: str):
        self.details = {"status": "rejected", "reason": "invalid_input", "field": field}
        super().__init__(f"Invalid privacy audit input: {field}")


def _probability(value: object, field: str, *, open_interval: bool = False) -> float:
    if type(value) not in (int, float):
        raise PrivacyAuditInputError(field)
    try:
        number = float(value)
    except OverflowError as error:
        raise PrivacyAuditInputError(field) from error
    if not math.isfinite(number) or not (0 < number < 1 if open_interval else 0 <= number <= 1):
        raise PrivacyAuditInputError(field)
    return number


def _counts(successes: int, support: int) -> None:
    if type(successes) is not int or type(support) is not int or not 0 <= successes <= support:
        raise PrivacyAuditInputError("count/support")


def _scope(value: dict) -> dict:
    if not isinstance(value, dict) or set(value) != set(_SCOPE) | _HASHES:
        raise PrivacyAuditInputError("trial_scope.fields")
    for key, constant in _SCOPE.items():
        if value[key] != constant or not isinstance(value[key], str):
            raise PrivacyAuditInputError("trial_scope." + key)
    for key in _HASHES:
        if not isinstance(value[key], str) or not _SHA.fullmatch(value[key]):
            raise PrivacyAuditInputError("trial_scope." + key)
    return dict(value)


def _sum(values: list[float]) -> Fraction:
    # Sum the actual binary64 probabilities exactly, without a tolerance that
    # could silently authorize a failure budget greater than the input alpha.
    return sum((Fraction(v) for v in values), start=Fraction(0))


def exact_binomial_limits(
    successes: int,
    support: int,
    *,
    lower_tail: float | None = None,
    upper_tail: float | None = None,
    trial_scope: dict,
) -> dict:
    """One-sided Clopper--Pearson limits with explicit failure probabilities.

    At least one tail must be requested. A two-endpoint call reserves the sum
    of its tails. ``exact`` denotes binomial inversion, not exact float arithmetic.
    Within a side, trials must be independent Bernoulli executions of the fixed
    mechanism/event. Validating the scope dictionary does not establish this.
    """
    _counts(successes, support)
    scope = _scope(trial_scope)
    lower_tail = (
        _probability(lower_tail, "lower_tail", open_interval=True)
        if lower_tail is not None
        else None
    )
    upper_tail = (
        _probability(upper_tail, "upper_tail", open_interval=True)
        if upper_tail is not None
        else None
    )
    tails = [t for t in (lower_tail, upper_tail) if t is not None]
    if not tails or _sum(tails) >= 1:
        raise PrivacyAuditInputError("tail_allocation")
    result = {
        "schema_version": VERSION,
        "status": "finite",
        "successes": successes,
        "support": support,
        "lower_tail": lower_tail,
        "upper_tail": upper_tail,
        "lower": None,
        "upper": None,
        "trial_scope": scope,
        "scope_verification": "caller_declaration_not_execution_attestation",
        "reason": None,
    }
    if support == 0:
        return {**result, "status": "insufficient_support", "reason": "zero_mechanism_trials"}
    if support > 2**53:
        return {**result, "status": "numerical_failure", "reason": "binary64_count_precision"}
    try:
        lower, upper = None, None
        if lower_tail is not None:
            lower = (
                0.0
                if successes == 0
                else math.exp(math.log(lower_tail) / support)
                if successes == support
                else float(betaincinv(successes, support - successes + 1, lower_tail))
            )
        if upper_tail is not None:
            upper = (
                1.0
                if successes == support
                else -math.expm1(math.log(upper_tail) / support)
                if successes == 0
                else float(betainccinv(successes + 1, support - successes, upper_tail))
            )
        for bound, tail, side in ((lower, lower_tail, "lower"), (upper, upper_tail, "upper")):
            if tail is None:
                continue
            if not math.isfinite(bound) or not 0 <= bound <= 1:
                raise ArithmeticError("invalid_inverse")
            # These endpoints are strictly interior for positive finite tails;
            # an inverse rounded to zero/one is not an analytic probability fact.
            interior = successes > 0 if side == "lower" else successes < support
            if interior and not 0 < bound < 1:
                raise ArithmeticError("rounded_inverse_endpoint")
            if 0 < successes < support:
                residual = float(
                    betainc(successes, support - successes + 1, bound)
                    if side == "lower"
                    else betaincc(successes + 1, support - successes, bound)
                )
                if not math.isfinite(residual) or not math.isclose(
                    residual, tail, rel_tol=5e-9, abs_tol=0.0
                ):
                    raise ArithmeticError("inverse_tail_residual")
        if lower is not None and upper is not None and lower > upper:
            raise ArithmeticError("inconsistent_inverse_limits")
    except (
        ArithmeticError,
        ValueError,
        TypeError,
        SpecialFunctionError,
        SpecialFunctionWarning,
    ) as error:
        return {**result, "status": "numerical_failure", "reason": str(error)}
    return {**result, "lower": lower, "upper": upper}


def _empty(status: str, reason: str) -> dict:
    return {
        "schema_version": VERSION,
        "status": status,
        "epsilon_value": None,
        "bound_kind": "unknown",
        "terms": [
            {
                "id": name,
                "status": "numerical_failure" if status == "numerical_failure" else "not_evaluated",
                "numerator": None,
                "denominator": None,
                "epsilon_value": None,
            }
            for name in ("event", "complement")
        ],
        "dominant_terms": [],
        "reason": reason,
    }


def invert_probability_limits(t_lower: float, f_upper: float, *, delta: float) -> dict:
    """Invert certified analytic probability limits; not a confidence procedure.

    Exact zero/one limits are permitted here. Finite-sample CP roundoff must be
    handled by ``epsilon_lower_bound`` before entering this algebraic kernel.
    This function does not supply confidence or certify its inputs' provenance.
    """
    t_lower = _probability(t_lower, "t_lower")
    f_upper = _probability(f_upper, "f_upper")
    delta = _probability(delta, "delta")
    if delta == 1:
        raise PrivacyAuditInputError("delta")
    terms = []
    for name, numerator, denominator in (
        ("event", math.fsum((t_lower, -delta)), f_upper),
        ("complement", math.fsum((1.0, -f_upper, -delta)), 1.0 - t_lower),
    ):
        if numerator <= 0:
            status, contribution = "inactive_nonpositive_numerator", 0.0
        elif denominator == 0:
            status, contribution = "infinite_term", None
        else:
            status = "finite_term"
            contribution = max(0.0, math.log(numerator) - math.log(denominator))
        terms.append(
            {
                "id": name,
                "numerator": numerator,
                "denominator": denominator,
                "status": status,
                "epsilon_value": contribution,
            }
        )
    infinite = [term["id"] for term in terms if term["status"] == "infinite_term"]
    if infinite:
        status, kind, value, dominant = "infinite_lower_bound", "positive_infinity", None, infinite
    else:
        value = max(term["epsilon_value"] for term in terms)
        status = "finite_lower_bound" if value > 0 else "no_positive_lower_bound"
        kind = "finite"
        dominant = [term["id"] for term in terms if value > 0 and term["epsilon_value"] == value]
    return {
        "schema_version": VERSION,
        "inference_kind": "algebraic_probability_limits",
        "status": status,
        "bound_kind": kind,
        "epsilon_value": value,
        "terms": terms,
        "dominant_terms": dominant,
        "delta": delta,
        "limits": {"numerator_lower": t_lower, "denominator_upper": f_upper},
        "reason": None,
    }


def epsilon_lower_bound(
    t_successes: int,
    t_support: int,
    f_successes: int,
    f_support: int,
    *,
    alpha: float,
    delta: float,
    trial_scope: dict,
    tails: dict | None = None,
    event_direction: str = "D1_over_D0",
) -> dict:
    """A fixed-direction lower bound from simultaneous one-sided CP limits.

    ``t`` counts event successes under D1 and ``f`` under D0. The predeclared
    reverse direction swaps their roles; selecting a direction after seeing the
    data or adding further endpoints requires a separate allocated budget.
    This is a lower bound conditional on valid neighboring trials, not a DP
    upper guarantee. Pair/trial validity belongs to the owner/workflow.
    """
    _counts(t_successes, t_support)
    _counts(f_successes, f_support)
    alpha = _probability(alpha, "alpha", open_interval=True)
    delta = _probability(delta, "delta")
    if delta == 1:
        raise PrivacyAuditInputError("delta")
    scope = _scope(trial_scope)
    if not isinstance(event_direction, str) or event_direction not in {"D1_over_D0", "D0_over_D1"}:
        raise PrivacyAuditInputError("event_direction")
    automatic_allocation = tails is None
    if tails is None:
        tails = {"numerator_lower": alpha / 2, "denominator_upper": alpha / 2}
    elif not isinstance(tails, dict) or set(tails) != {"numerator_lower", "denominator_upper"}:
        raise PrivacyAuditInputError("tail_allocation.fields")
    else:
        tails = {
            k: _probability(v, "tail_allocation." + k, open_interval=True) for k, v in tails.items()
        }
    over_budget = _sum(list(tails.values())) > Fraction(alpha)
    automatic_failure = automatic_allocation and (alpha / 2 == 0 or over_budget)
    if over_budget and not automatic_allocation:
        raise PrivacyAuditInputError("tail_allocation.budget")
    metadata = {
        "inference_kind": "fixed_event_binomial_lower_bound",
        "alpha": alpha,
        "delta": delta,
        "tail_allocation": dict(tails),
        "counts": {
            "D1": {"successes": t_successes, "support": t_support},
            "D0": {"successes": f_successes, "support": f_support},
        },
        "limits": {"numerator_lower": None, "denominator_upper": None},
        "trial_scope": scope,
        "scope_verification": "caller_declaration_not_execution_attestation",
        "event_direction": event_direction,
    }
    if t_support == 0 or f_support == 0:
        return {**_empty("insufficient_support", "zero_mechanism_trials"), **metadata}
    if automatic_failure:
        return {**_empty("numerical_failure", "tail_allocation_precision"), **metadata}
    numerator = (t_successes, t_support)
    denominator = (f_successes, f_support)
    if event_direction == "D0_over_D1":
        numerator, denominator = denominator, numerator
    lower = exact_binomial_limits(
        *numerator,
        lower_tail=tails["numerator_lower"],
        trial_scope=scope,
    )
    upper = exact_binomial_limits(
        *denominator,
        upper_tail=tails["denominator_upper"],
        trial_scope=scope,
    )
    if lower["status"] != "finite" or upper["status"] != "finite":
        reasons = sorted({r["reason"] for r in (lower, upper) if r["status"] != "finite"})
        return {**_empty("numerical_failure", ";".join(reasons)), **metadata}
    t_lower, f_upper = lower["lower"], upper["upper"]
    # Defensive guard against a broken backend/wrapper returning exact endpoint
    # facts for positive finite-sample confidence tails.
    if not math.isfinite(t_lower) or not math.isfinite(f_upper) or t_lower >= 1 or f_upper <= 0:
        return {**_empty("numerical_failure", "rounded_inverse_endpoint"), **metadata}
    result = invert_probability_limits(t_lower, f_upper, delta=delta)
    return {**result, **metadata, "limits": result["limits"]}
