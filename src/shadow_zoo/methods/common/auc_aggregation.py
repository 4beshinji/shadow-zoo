"""Zoo-original exact win/half-tie AUC and declared outer-weight arithmetic.

This pure body neither infers a score scale nor fits or calibrates a model.
"""

from __future__ import annotations

import bisect
import math
from fractions import Fraction


class AggregationError(ValueError):
    """A fixed machine-readable input refusal reason."""


def numeric(value: object, reason: str) -> int | float:
    try:
        valid = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        valid = False
    if not valid:
        raise AggregationError(reason)
    return value


def ratio(value: Fraction) -> dict:
    return {"numerator": value.numerator, "denominator": value.denominator}


def normalized_weights(units: list[str], weights: dict | None) -> tuple[list[Fraction], dict]:
    """Normalize a positive finite total; a literal unit sum is not required."""
    if (
        type(units) is not list
        or not units
        or any(type(u) is not str or not u for u in units)
        or len(set(units)) != len(units)
    ):
        raise AggregationError("invalid_weight_units")
    if weights is None:
        raw = [1 for _ in units]
    elif type(weights) is dict and set(weights) == set(units):
        raw = [weights[unit] for unit in units]
    else:
        raise AggregationError("weight_roster_mismatch")
    for value in raw:
        if numeric(value, "invalid_weight") < 0:
            raise AggregationError("negative_weight")
    total = sum((Fraction(value) for value in raw), Fraction())
    if total <= 0:
        raise AggregationError("zero_weight_total")
    try:
        total_float = float(total)
    except OverflowError as error:
        raise AggregationError("nonfinite_weight_total") from error
    if not math.isfinite(total_float):
        raise AggregationError("nonfinite_weight_total")
    normalized = [Fraction(value) / total for value in raw]
    return normalized, {
        "input_weight_total": total_float,
        "input_weight_total_exact": ratio(total),
        "normalization": "divide_by_positive_finite_input_total",
        "units": [
            {
                "id": unit,
                "input_weight": value,
                "normalized_weight": float(weight),
                "normalized_weight_exact": ratio(weight),
            }
            for unit, value, weight in zip(units, raw, normalized, strict=True)
        ],
        "positive_weight_units": sum(weight > 0 for weight in normalized),
    }


def weighted_mean_exact(values: list, weights: list[Fraction]) -> Fraction:
    """Retain exact inner means until the final displayed float conversion."""
    if (
        type(values) is not list
        or type(weights) is not list
        or not values
        or len(values) != len(weights)
        or any(type(w) is not Fraction or w < 0 for w in weights)
        or sum(weights, Fraction()) != 1
    ):
        raise AggregationError("invalid_mean_weights")
    for value in values:
        if type(value) is not Fraction:
            numeric(value, "invalid_auc")
        if not 0 <= value <= 1:
            raise AggregationError("invalid_auc")
    return sum((Fraction(v) * w for v, w in zip(values, weights, strict=True)), Fraction())


def weighted_mean(values: list, weights: list[Fraction]) -> float:
    return float(weighted_mean_exact(values, weights))


def pair_count_auc(
    labels: list[int], scores: list[int | float], *, weights: list[Fraction] | None = None
) -> dict:
    """Compute raw counts and exact weighted P(win)+half P(tie).

    Query weights are already defined by the evaluator. Sorted negative-score
    prefix masses avoid a quadratic pair allocation. Python numeric comparisons
    retain finite native integer/float ordering without score subtraction.
    """
    if type(labels) is not list or type(scores) is not list or not labels:
        raise AggregationError("empty_or_missing_raw_scores")
    if len(labels) != len(scores):
        raise AggregationError("raw_length_mismatch")
    if any(type(label) is not int or label not in (0, 1) for label in labels):
        raise AggregationError("invalid_binary_labels")
    for score in scores:
        numeric(score, "nonfinite_or_nonnumeric_score")
    if weights is not None and type(weights) is not list:
        raise AggregationError("invalid_query_weights")
    masses = [Fraction(1) for _ in labels] if weights is None else weights
    if len(masses) != len(labels) or any(type(w) is not Fraction or w < 0 for w in masses):
        raise AggregationError("invalid_query_weights")
    negative = sorted((s, w) for y, s, w in zip(labels, scores, masses, strict=True) if y == 0)
    negative_scores = [score for score, _ in negative]
    prefix = [Fraction()]
    for _, weight in negative:
        prefix.append(prefix[-1] + weight)
    wins = ties = 0
    weighted_wins = weighted_ties = Fraction()
    positive_mass = Fraction()
    for label, score, weight in zip(labels, scores, masses, strict=True):
        if label == 1:
            left, right = (
                bisect.bisect_left(negative_scores, score),
                bisect.bisect_right(negative_scores, score),
            )
            wins += left
            ties += right - left
            positive_mass += weight
            weighted_wins += weight * prefix[left]
            weighted_ties += weight * (prefix[right] - prefix[left])
    positive_count, negative_count = sum(labels), len(negative)
    count, pair_mass = positive_count * negative_count, positive_mass * prefix[-1]
    exact_auc = (weighted_wins + weighted_ties / 2) / pair_mass if pair_mass else None
    return {
        "score_representation": "native_python_int_or_binary64",
        "integer_supported_range": "math_isfinite_without_overflow_no_comparison_coercion",
        "positive_count": positive_count,
        "negative_count": negative_count,
        "raw_pair_count": count,
        "raw_win_count": wins,
        "raw_tie_count": ties,
        "raw_loss_count": count - wins - ties,
        "tie_credit": "one_half",
        "positive_weight_exact": ratio(positive_mass),
        "negative_weight_exact": ratio(prefix[-1]),
        "pair_weight_denominator_exact": ratio(pair_mass),
        "weighted_win_exact": ratio(weighted_wins),
        "weighted_tie_exact": ratio(weighted_ties),
        "weighted_loss_exact": ratio(pair_mass - weighted_wins - weighted_ties),
        "auc": float(exact_auc) if exact_auc is not None else None,
        "auc_exact": ratio(exact_auc) if exact_auc is not None else None,
        "reason": None if exact_auc is not None else "requires_two_positive_weight_classes",
    }


SUMMARY_ROUNDING_ULPS = 4


def summary_consistency(summary: int | float | None, pair_auc: float | None) -> dict:
    """Check an explicit four-ULP contract, not a universal ROC error theorem."""
    if summary is None:
        return {"status": "summary_not_supplied"}
    numeric(summary, "invalid_auc")
    if pair_auc is None:
        raise AggregationError("summary_raw_auc_mismatch")
    numeric(pair_auc, "invalid_pair_auc")
    if not 0 <= summary <= 1 or not 0 <= pair_auc <= 1:
        raise AggregationError("invalid_auc")
    difference = abs(Fraction(summary) - Fraction(pair_auc))
    bound = SUMMARY_ROUNDING_ULPS * max(
        Fraction(math.ulp(float(summary))), Fraction(math.ulp(pair_auc))
    )
    if difference > bound:
        raise AggregationError("summary_raw_auc_mismatch")
    return {
        "status": "exact" if not difference else "within_declared_rounding_tolerance",
        "policy": "B03-summary-pair-binary64-max-ulp-v1",
        "max_ulps": SUMMARY_ROUNDING_ULPS,
        "difference_exact": ratio(difference),
        "tolerance_exact": ratio(bound),
        "scope": "admission_policy_not_universal_legacy_roundoff_bound",
    }
