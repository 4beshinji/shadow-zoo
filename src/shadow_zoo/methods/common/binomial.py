"""Scope-free zero-event binomial arithmetic, not a trial-independence claim.

For zero events in n independent Bernoulli trials, the one-sided tail alpha
endpoint solves (1-U)**n = alpha.  No general interval or power API is supplied.
"""

from __future__ import annotations

import math
from decimal import (
    ROUND_CEILING,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    localcontext,
)
from fractions import Fraction


class BinomialInputError(ValueError):
    """Reject unsupported count or open-probability domains."""

    def __init__(self, field: str):
        self.details = {"status": "rejected", "reason": "invalid_input", "field": field}
        super().__init__(f"Invalid binomial input: {field}")


class BinomialNumericalError(ArithmeticError):
    """A finite mathematical quantity could not be safely represented."""

    def __init__(self, reason: str):
        self.details = {"status": "numerical_failure", "reason": reason}
        super().__init__(reason)


def _probability(value: object, field: str) -> float:
    if type(value) not in (float, int):
        raise BinomialInputError(field)
    try:
        number = float(value)
    except OverflowError as error:
        raise BinomialInputError(field) from error
    if not math.isfinite(number) or not 0 < number < 1:
        raise BinomialInputError(field)
    return number


def _zero_count_support(fp_count: int, support: int) -> None:
    if type(support) is not int or support < 1:
        raise BinomialInputError("support")
    if type(fp_count) is not int or fp_count != 0:
        raise BinomialInputError("fp_count_zero_required")


def zero_fp_upper(fp_count: int, support: int, alpha: float) -> float:
    """One-sided Clopper--Pearson zero-event endpoint; alpha is one tail.

    ``fp_count`` must be zero and ``support`` positive.  Binary64 output must
    remain strictly interior: a rounded zero/one is a numerical failure, never
    a claim that the population probability equals that endpoint.
    """
    _zero_count_support(fp_count, support)
    alpha = _probability(alpha, "alpha")
    try:
        log_alpha = math.log(alpha)
        try:
            ratio = log_alpha / support
        except OverflowError:
            # A huge integer denominator can overflow conversion even when the
            # quotient is representable. Divide the exact binary64 numerator
            # by the actual integer before rounding the quotient to binary64.
            ratio = float(Fraction.from_float(log_alpha) / support)
        upper = -math.expm1(ratio)
    except (OverflowError, ValueError) as error:
        raise BinomialNumericalError("binary64_endpoint_unrepresentable") from error
    if not math.isfinite(upper) or not 0 < upper < 1:
        raise BinomialNumericalError("rounded_zero_or_one_endpoint")
    return upper


def _equal_probability_power(target: float, alpha: float, support: int) -> bool:
    """Exact dyadic equality without raising huge integers to huge powers."""
    q_num, q_den = target.as_integer_ratio()
    a_num, a_den = alpha.as_integer_ratio()
    # 1-q has an odd numerator and power-of-two denominator in lowest terms.
    # Matching denominator exponents is necessary; alpha's exponent <=1074.
    q_exponent = q_den.bit_length() - 1
    a_exponent = a_den.bit_length() - 1
    return q_exponent * support == a_exponent and (q_den - q_num) ** support == a_num


def required_zero_fp_support(target: float, alpha: float) -> int:
    """Least integer n with zero-event endpoint <= target, equality included.

    The stable binary64 log/log1p formula gives an initial candidate. Correctly
    rounded Decimal log enclosures then certify its integer ceiling, including
    large results and near-integer boundaries. Exact dyadic ties use integer
    equality. If the enclosures cannot resolve the ceiling, fail explicitly.
    Inputs mean their actual binary64 values, not their printed decimal text.
    """
    target = _probability(target, "target")
    alpha = _probability(alpha, "alpha")
    ratio = math.log(alpha) / math.log1p(-target)
    candidate = math.ceil(ratio) if math.isfinite(ratio) else None
    q, a = Decimal.from_float(target), Decimal.from_float(alpha)
    # Preserve 1-q exactly before taking its logarithm, also for subnormals.
    initial_precision = max(80, -q.as_tuple().exponent + 2)
    for precision in (initial_precision, initial_precision * 2, initial_precision * 4):
        with localcontext(
            Context(
                prec=precision,
                rounding=ROUND_HALF_EVEN,
                Emin=-999999,
                Emax=999999,
                capitals=1,
                clamp=0,
                flags=[],
                traps=[InvalidOperation, DivisionByZero, Overflow],
            )
        ) as context:
            if not getattr(context, "_allcr", True):
                raise BinomialNumericalError("decimal_correct_rounding_disabled")
            log_a = a.ln().copy_negate()
            log_b = (Decimal(1) - q).ln().copy_negate()
            a_low, a_high = log_a.next_minus(), log_a.next_plus()
            b_low, b_high = log_b.next_minus(), log_b.next_plus()
            context.rounding = ROUND_FLOOR
            lower = a_low / b_high
            context.rounding = ROUND_CEILING
            upper = a_high / b_low
            low_n = int(lower.to_integral_value(rounding=ROUND_CEILING))
            high_n = int(upper.to_integral_value(rounding=ROUND_CEILING))
        if low_n == high_n:
            return candidate if candidate == low_n else low_n
        if high_n == low_n + 1 and _equal_probability_power(target, alpha, low_n):
            return low_n
    raise BinomialNumericalError("integer_ceiling_not_resolved")
