"""Independent zero-event CDF and exact integer-boundary oracles.

These fixtures manipulate synthetic counts only: no generator/attack is run.
"""

import json
import math
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, DefaultContext, Inexact, localcontext
from fractions import Fraction

import pytest

from shadow_zoo.methods.common import binomial, privacy_audit, privacy_power

SCOPE = {
    "schema_version": "dp-independent-trials-v1",
    "unit": "mechanism_execution",
    "pair_sha256": "a" * 64,
    "event_sha256": "b" * 64,
    "trial_roster_sha256": "c" * 64,
    "sampling": "independent_fixed_count",
    "confirmation": "event_fixed_before_confirmation",
}
DECLARATION = {"trial_unit": "mechanism_execution", "independence_scope": "independent_fixed_count"}


def _upper(n=100, alpha=0.05, fp_count=0, **kwargs):
    return privacy_power.zero_fp_upper_bound(fp_count, n, alpha=alpha, **(DECLARATION | kwargs))


def _minimum(target=0.001, n=100, alpha=0.05, **kwargs):
    return privacy_power.minimum_zero_fp_support(
        target, alpha=alpha, support=n, **(DECLARATION | kwargs)
    )


def _cdf_bisection(n, alpha):
    """Invert Pr[X=0]=(1-u)**n without log, exp, beta or production helpers."""
    with localcontext() as context:
        context.prec = 110
        a, b, tail = Decimal(0), Decimal(1), Decimal.from_float(alpha)
        for _ in range(300):
            middle = (a + b) / 2
            if (1 - middle) ** n > tail:
                a = middle
            else:
                b = middle
        return (a + b) / 2


def _exact_target_satisfied(target, alpha, n):
    """Exact dyadic probability of zero FP at the target, no log ratio."""
    base, tail = 1 - Fraction(target), Fraction(alpha)
    return base.numerator**n * tail.denominator <= tail.numerator * base.denominator**n


def _directed_multiplication_power(base, exponent, rounding):
    """Integer power by directed multiplication, without Decimal power/log/exp."""
    with localcontext() as context:
        context.prec = 1500
        context.rounding = rounding
        product = Decimal(1)
        while exponent:
            if exponent & 1:
                product *= base
            exponent //= 2
            if exponent:
                base *= base
        return product


@pytest.mark.parametrize("n", [1, 2, 5, 20, 100, 2995, 100_000])
@pytest.mark.parametrize("alpha", [0.05, 0.5, 0.9, 1e-12])
def test_zero_limit_independent_cdf_inverse(n, alpha):
    result = _upper(n, alpha)
    assert result["status"] == "applicable_under_declared_assumptions"
    assert result["upper"] == pytest.approx(float(_cdf_bisection(n, alpha)), rel=4e-15)
    assert result["population_fpr_status"] == "not_known_zero"
    json.dumps(result, allow_nan=False)


def test_acceptance_values_and_actual_denominator():
    assert _upper()["upper"] == pytest.approx(0.029513049607039932, rel=1e-15)
    result = _minimum()
    assert result["required_support"] == 2995
    assert result["support"] == 100
    assert not result["support_sufficient_if_zero_fp"]
    assert _minimum(n=2995)["support_sufficient_if_zero_fp"]
    assert not _minimum(n=2994)["support_sufficient_if_zero_fp"]
    assert result["condition"] == "zero_fp_at_the_declared_fixed_count"
    assert result["scope_verification"] == "caller_declaration_not_execution_attestation"


@pytest.mark.parametrize("target,expected", [(0.01, 299), (0.001, 2995), (0.0001, 29956)])
def test_required_support_exact_integer_probability_boundary(target, expected):
    required = binomial.required_zero_fp_support(target, 0.05)
    assert required == expected
    assert _exact_target_satisfied(target, 0.05, required)
    assert not _exact_target_satisfied(target, 0.05, required - 1)


@pytest.mark.parametrize("target", [0.125, 0.25, 0.5, 0.75])
@pytest.mark.parametrize("alpha", [0.125, 0.25, 0.5, 0.75, 0.9375])
def test_minimum_matches_small_integer_enumeration(target, alpha):
    expected = next(n for n in range(1, 100) if _exact_target_satisfied(target, alpha, n))
    assert binomial.required_zero_fp_support(target, alpha) == expected


@pytest.mark.parametrize("n", [1, 2, 3, 10, 100, 1000])
def test_exact_ceil_tie_and_adjacent_binary64_targets(n):
    # q=.5 and alpha=2**-n produce an exact integer tie in the log ratio.
    alpha = math.ldexp(1.0, -n)
    assert binomial.required_zero_fp_support(0.5, alpha) == n
    assert binomial.required_zero_fp_support(math.nextafter(0.5, 0.0), alpha) == n + 1
    assert binomial.required_zero_fp_support(math.nextafter(0.5, 1.0), alpha) == n


@pytest.mark.parametrize("alpha", [5e-324, 1e-300, 1e-12, 0.05, math.nextafter(1.0, 0.0)])
def test_minimum_extreme_target_is_finite_integer_with_high_precision_boundary(alpha):
    target = 5e-324
    n = binomial.required_zero_fp_support(target, alpha)
    assert type(n) is int and n > 0
    # Independent directed-multiplication CDF, without log, exp or Decimal power.
    with localcontext() as context:
        context.prec = 1500
        q = Decimal.from_float(target)
        tail = Decimal.from_float(alpha)
        base = Decimal(1) - q
        assert _directed_multiplication_power(base, n, ROUND_CEILING) <= tail
        assert _directed_multiplication_power(base, n - 1, ROUND_FLOOR) > tail
    json.dumps({"support": n}, allow_nan=False)


@pytest.mark.parametrize("n", [100, 2**53, 10**100])
@pytest.mark.parametrize("alpha", [5e-324, 1e-300, math.nextafter(1.0, 0.0)])
def test_extreme_upper_has_no_unjustified_zero(n, alpha):
    actual = binomial.zero_fp_upper(0, n, alpha)
    with localcontext() as context:
        context.prec = 450
        expected = Decimal(1) - (Decimal.from_float(alpha).ln() / Decimal(n)).exp()
    assert 0 < actual < 1
    assert actual == pytest.approx(float(expected), rel=5e-15, abs=0)


@pytest.mark.parametrize("n,alpha", [(1, 5e-324), (10**400, 0.05), (10**400, 5e-324)])
def test_unrepresentable_float_endpoint_is_failure_never_population_zero(n, alpha):
    with pytest.raises(binomial.BinomialNumericalError):
        binomial.zero_fp_upper(0, n, alpha)
    result = _upper(n, alpha)
    assert result["status"] == "numerical_failure"
    assert "upper" not in result
    json.dumps(result, allow_nan=False)


def test_upper_decreases_with_support_and_increases_with_confidence():
    values = [binomial.zero_fp_upper(0, n, 0.05) for n in (1, 2, 10, 100, 1000, 10000)]
    assert all(a > b for a, b in zip(values, values[1:]))
    assert binomial.zero_fp_upper(0, 100, 0.01) > binomial.zero_fp_upper(0, 100, 0.05)


@pytest.mark.parametrize("n", [1, 5, 100, 1_000_000])
@pytest.mark.parametrize("alpha", [0.01, 0.05, 0.5, math.nextafter(1.0, 0.0)])
def test_p02_one_sided_endpoint_consistency_is_not_sole_oracle(n, alpha):
    prior = privacy_audit.exact_binomial_limits(0, n, upper_tail=alpha, trial_scope=SCOPE)
    assert prior["status"] == "finite"
    assert binomial.zero_fp_upper(0, n, alpha) == prior["upper"]


@pytest.mark.parametrize("unit", sorted(privacy_power._UNITS))
@pytest.mark.parametrize("scope", sorted(privacy_power._SCOPES))
def test_every_scope_setting_has_explicit_boundary(unit, scope):
    upper = _upper(trial_unit=unit, independence_scope=scope)
    minimum = _minimum(trial_unit=unit, independence_scope=scope)
    if (unit, scope) == ("mechanism_execution", "independent_fixed_count"):
        assert upper["upper"] > 0 and minimum["required_support"] == 2995
    else:
        for result in (upper, minimum):
            assert result["status"] == "not_applicable"
            assert result["required_evidence"]
            bound_fields = {"upper", "required_support", "confidence", "epsilon_value"}
            assert not bound_fields.intersection(result)
            assert result["support"] == 100
    for result in (upper, minimum):
        json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    "bad", [0, -1, True, False, 1.0, 0.5, float("nan"), float("inf"), "100", None]
)
def test_invalid_support_rejected_in_both_adapters_and_kernel(bad):
    for call in (
        lambda: _upper(bad),
        lambda: _minimum(n=bad),
        lambda: binomial.zero_fp_upper(0, bad, 0.05),
    ):
        with pytest.raises(binomial.BinomialInputError):
            call()


@pytest.mark.parametrize("bad", [1, -1, True, False, 0.0, float("nan"), float("inf"), "0", None])
def test_nonzero_or_noninteger_fp_rejected_without_general_interval_fallback(bad):
    with pytest.raises(binomial.BinomialInputError):
        _upper(fp_count=bad)
    with pytest.raises(binomial.BinomialInputError):
        binomial.zero_fp_upper(bad, 100, 0.05)


@pytest.mark.parametrize(
    "bad",
    [
        0, 1, -0.05, 1.1, True, False, float("nan"), float("inf"),
        -float("inf"), "0.05", None, 10**400,
    ],
)
def test_invalid_alpha_rejected_even_for_not_applicable_scope(bad):
    for call in (
        lambda: _upper(alpha=bad),
        lambda: _minimum(alpha=bad),
        lambda: _upper(alpha=bad, independence_scope="unknown"),
        lambda: binomial.required_zero_fp_support(0.001, bad),
    ):
        with pytest.raises(binomial.BinomialInputError):
            call()


@pytest.mark.parametrize(
    "bad",
    [
        0, 1, -0.05, 1.1, True, False, float("nan"), float("inf"),
        -float("inf"), "0.001", None, 10**400,
    ],
)
def test_invalid_target_rejected(bad):
    with pytest.raises(binomial.BinomialInputError):
        _minimum(target=bad)
    if bad is not None:
        with pytest.raises(binomial.BinomialInputError):
            _upper(target=bad)
    with pytest.raises(binomial.BinomialInputError):
        binomial.required_zero_fp_support(bad, 0.05)


@pytest.mark.parametrize("field", ["trial_unit", "independence_scope"])
@pytest.mark.parametrize("bad", ["typo", "", None, [], {}, 1, True])
def test_invalid_scope_labels_rejected(field, bad):
    with pytest.raises(binomial.BinomialInputError):
        _upper(**{field: bad})
    with pytest.raises(binomial.BinomialInputError):
        _minimum(**{field: bad})


def test_decimal_external_context_does_not_change_integer_rounding():
    with localcontext() as context:
        context.prec = 2
        context.traps[Inexact] = True
        assert binomial.required_zero_fp_support(0.001, 0.05) == 2995
        assert context.prec == 2 and context.traps[Inexact]


def test_optional_target_is_preserved_without_float_upper_comparison_shortcut():
    result = _upper(target=0.001)
    assert result["target"] == 0.001
    assert "support_sufficient_if_zero_fp" not in result
    assert "epsilon_value" not in result
    assert "power" not in result


def test_decimal_default_context_mutation_does_not_change_kernel():
    previous = DefaultContext.traps[Inexact]
    try:
        DefaultContext.traps[Inexact] = True
        assert binomial.required_zero_fp_support(0.001, 0.05) == 2995
    finally:
        DefaultContext.traps[Inexact] = previous


def test_disabled_decimal_correct_rounding_is_explicit_numerical_failure():
    if not hasattr(DefaultContext, "_allcr"):
        assert binomial.required_zero_fp_support(0.001, 0.05) == 2995
        return
    previous = DefaultContext._allcr
    try:
        DefaultContext._allcr = 0
        with pytest.raises(binomial.BinomialNumericalError) as caught:
            binomial.required_zero_fp_support(0.001, 0.05)
        assert caught.value.details["reason"] == "decimal_correct_rounding_disabled"
        assert _minimum()["status"] == "numerical_failure"
    finally:
        DefaultContext._allcr = previous


@pytest.mark.parametrize(
    "n,alpha",
    [(10**309, 5e-324), (10**309, 0.05), (10**309, 1e-300), (10**325, 5e-324)],
)
def test_huge_integer_denominator_does_not_hide_representable_endpoint(n, alpha):
    with localcontext() as context:
        context.prec = 900
        expected = float(Decimal(1) - (Decimal.from_float(alpha).ln() / Decimal(n)).exp())
    actual = binomial.zero_fp_upper(0, n, alpha)
    assert 0 < actual < 1
    assert math.isclose(actual, expected, rel_tol=5e-15, abs_tol=math.ulp(expected))
    assert _upper(n, alpha)["upper"] == actual


def test_huge_denominator_with_unrepresentable_actual_quotient_still_fails():
    result = _upper(10**309, math.nextafter(1.0, 0.0))
    assert result["status"] == "numerical_failure"
    assert result["reason"] == "rounded_zero_or_one_endpoint"
    assert "upper" not in result
