"""Normalize the B05 numeric domain before unchanged zero-event arithmetic.

Counts mean exact non-boolean Integral values. Probabilities mean actual Real
values, rather than their printed decimal text. A valid open probability that
cannot be represented losslessly as binary64 raises BinomialNumericalError.
This boundary does not establish independent Bernoulli trials for a dataset.
"""

from __future__ import annotations

import math
from fractions import Fraction
from numbers import Integral, Rational, Real

from . import binomial


def normalize_count(value: object, field: str, allow_zero: bool = True) -> int:
    """Return a nonnegative exact integer, or a positive one if requested."""
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise binomial.BinomialInputError(field)
    # Bypass int-subclass conversion/comparison overrides when identifying the
    # actual stored integer. Other Integral values supply numeric comparisons.
    actual = int.__int__(value) if isinstance(value, int) else value
    if actual < (0 if allow_zero else 1):
        raise binomial.BinomialInputError(field)
    try:
        normalized = int(value)
    except (OverflowError, TypeError, ValueError) as error:
        raise binomial.BinomialInputError(field) from error
    if actual != normalized:
        raise binomial.BinomialInputError(field)
    return normalized


def normalize_probability(value: object, field: str) -> float:
    """Validate the actual Real domain, then require lossless binary64 transport.

    The domain comparison happens before float conversion, preserving the
    distinction between invalid values and valid tiny/wide values that cannot
    be transported to the arithmetic kernel. Rational and floating scalar
    integer ratios are compared exactly. Other Real implementations retain
    their declared numerical equality semantics.
    """
    if isinstance(value, bool) or not isinstance(value, Real) or not 0 < value < 1:
        raise binomial.BinomialInputError(field)
    reason = "binary64_probability_not_lossless"
    try:
        normalized = float(value)
    except (OverflowError, TypeError, ValueError) as error:
        raise binomial.BinomialNumericalError(reason) from error
    if not math.isfinite(normalized) or not 0 < normalized < 1:
        raise binomial.BinomialNumericalError(reason)
    if isinstance(value, Rational):
        actual = Fraction(int(value.numerator), int(value.denominator))
        exact = actual == Fraction.from_float(normalized)
    elif callable(getattr(value, "as_integer_ratio", None)):
        numerator, denominator = value.as_integer_ratio()
        actual = Fraction(int(numerator), int(denominator))
        exact = actual == Fraction.from_float(normalized)
    else:
        exact = value == normalized
    if not exact:
        raise binomial.BinomialNumericalError(reason)
    return normalized


def zero_fp_upper(fp_count: object, support: object, alpha: object) -> float:
    """Delegate the zero-event endpoint after exact input normalization."""
    count = normalize_count(fp_count, "fp_count_zero_required")
    denominator = normalize_count(support, "support", allow_zero=False)
    if count != 0:
        raise binomial.BinomialInputError("fp_count_zero_required")
    tail = normalize_probability(alpha, "alpha")
    return binomial.zero_fp_upper(count, denominator, tail)


def required_zero_fp_support(target: object, alpha: object) -> int:
    """Delegate the least zero-event support, including exact dyadic ties."""
    probability = normalize_probability(target, "target")
    tail = normalize_probability(alpha, "alpha")
    return binomial.required_zero_fp_support(probability, tail)
