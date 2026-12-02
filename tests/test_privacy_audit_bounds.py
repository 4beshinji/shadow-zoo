"""Independent finite-binomial and hand-derived DP-inversion oracles.

The Decimal oracle sums the binomial polynomial and inverts it by bisection.
It does not call SciPy, the production beta quantile, or another CP helper.
All trials below are synthetic counts, not executions of a connected method.
"""

import copy
import json
import math
import warnings
from decimal import Decimal, localcontext
from fractions import Fraction

import pytest
from scipy import special

from shadow_zoo.methods.common import privacy_audit as audit

SCOPE = {
    "schema_version": "dp-independent-trials-v1",
    "unit": "mechanism_execution",
    "pair_sha256": "a" * 64,
    "event_sha256": "b" * 64,
    "trial_roster_sha256": "c" * 64,
    "sampling": "independent_fixed_count",
    "confirmation": "event_fixed_before_confirmation",
}


def _epsilon(t=20, n_t=20, f=0, n_f=20, **kwargs):
    return audit.epsilon_lower_bound(
        t,
        n_t,
        f,
        n_f,
        alpha=kwargs.pop("alpha", 0.1),
        delta=kwargs.pop("delta", 0.0),
        trial_scope=kwargs.pop("trial_scope", SCOPE),
        **kwargs,
    )


def _limits(k, n, **kwargs):
    return audit.exact_binomial_limits(k, n, trial_scope=kwargs.pop("trial_scope", SCOPE), **kwargs)


def _assert_rejected(call):
    with pytest.raises(audit.PrivacyAuditInputError) as caught:
        call()
    details = caught.value.details
    assert details["status"] == "rejected"
    assert details["reason"] == "invalid_input"
    assert "epsilon_value" not in details
    json.dumps(details, allow_nan=False)


def _terms(result):
    return {item["id"]: item for item in result["terms"]}


def _binomial_tail(k, n, p, *, upper):
    """Exact polynomial at Decimal p; upper means Pr[X >= k]."""
    indices = range(k, n + 1) if upper else range(k + 1)
    return sum(
        (Decimal(math.comb(n, j)) * p**j * (1 - p) ** (n - j) for j in indices),
        Decimal(0),
    )


def _decimal_cp(k, n, tail, *, lower):
    """Invert a monotone binomial tail, with exact endpoint conventions."""
    if lower and k == 0:
        return Decimal(0)
    if not lower and k == n:
        return Decimal(1)
    with localcontext() as ctx:
        ctx.prec = 70
        a, b, target = Decimal(0), Decimal(1), Decimal(str(tail))
        for _ in range(180):
            p = (a + b) / 2
            probability = _binomial_tail(k, n, p, upper=lower)
            if (probability < target) == lower:
                a = p
            else:
                b = p
        return +(a + b) / 2


@pytest.mark.parametrize("n", range(1, 13))
@pytest.mark.parametrize("tail", [0.01, 0.05, 0.2])
def test_every_small_binomial_count_matches_independent_polynomial_inverse(n, tail):
    for k in range(n + 1):
        result = _limits(k, n, lower_tail=tail, upper_tail=tail)
        assert result["status"] == "finite"
        assert result["successes"] == k
        assert result["support"] == n
        assert result["lower_tail"] == tail
        assert result["upper_tail"] == tail
        assert result["trial_scope"] == SCOPE
        assert result["lower"] == pytest.approx(
            float(_decimal_cp(k, n, tail, lower=True)), rel=3e-12, abs=2e-15
        )
        assert result["upper"] == pytest.approx(
            float(_decimal_cp(k, n, tail, lower=False)), rel=3e-12, abs=2e-15
        )


@pytest.mark.parametrize("n", range(1, 13))
@pytest.mark.parametrize("tail", [0.01, 0.05, 0.2])
def test_exact_enumerated_one_sided_coverage_does_not_exceed_tail_budget(n, tail):
    intervals = [_limits(k, n, lower_tail=tail, upper_tail=tail) for k in range(n + 1)]
    for p_num in range(21):
        p = Fraction(p_num, 20)
        pmf = [Fraction(math.comb(n, k)) * p**k * (1 - p) ** (n - k) for k in range(n + 1)]
        lower_failure = sum(
            (
                mass
                for mass, interval in zip(pmf, intervals)
                if interval["lower"] > float(p) + 1e-14
            ),
            Fraction(0),
        )
        upper_failure = sum(
            (
                mass
                for mass, interval in zip(pmf, intervals)
                if interval["upper"] < float(p) - 1e-14
            ),
            Fraction(0),
        )
        assert float(lower_failure) <= tail + 1e-13
        assert float(upper_failure) <= tail + 1e-13


@pytest.mark.parametrize("n", [5, 12])
@pytest.mark.parametrize(
    "t_probability,f_probability,true_lower_bound",
    [
        (Fraction(3, 4), Fraction(1, 4), math.log(3)),
        (Fraction(1, 2), Fraction(1, 2), 0.0),
        (Fraction(1, 4), Fraction(1, 2), 0.0),
    ],
)
def test_joint_count_enumeration_respects_the_familywise_alpha(
    n, t_probability, f_probability, true_lower_bound
):
    """Sum every pair of independent binomial outcomes, with no random sampling."""
    failure_probability = Fraction(0)
    for t in range(n + 1):
        t_mass = math.comb(n, t) * t_probability**t * (1 - t_probability) ** (n - t)
        for f in range(n + 1):
            f_mass = math.comb(n, f) * f_probability**f * (1 - f_probability) ** (n - f)
            result = _epsilon(t, n, f, n)
            assert result["bound_kind"] == "finite"
            if result["epsilon_value"] > true_lower_bound + 1e-12:
                failure_probability += t_mass * f_mass
    assert float(failure_probability) <= 0.1 + 1e-13


def test_zero_false_positives_is_a_positive_probability_upper_limit():
    result = _limits(0, 100, upper_tail=0.05)
    expected = 1 - 0.05 ** (1 / 100)
    assert result["upper"] == pytest.approx(expected, rel=1e-13)
    assert result["upper"] == pytest.approx(0.029513049607039932)
    assert 0 < result["upper"] < 1
    assert result["lower"] is None
    assert result["lower_tail"] is None


def test_twenty_all_successes_versus_twenty_failures_closed_form():
    result = _epsilon()
    a = 0.05 ** (1 / 20)
    expected = math.log(a / (1 - a))
    assert result["status"] == "finite_lower_bound"
    assert result["bound_kind"] == "finite"
    assert result["epsilon_value"] == pytest.approx(expected, rel=1e-13)
    assert expected > 0
    assert result["limits"]["numerator_lower"] == pytest.approx(a)
    assert result["limits"]["denominator_upper"] == pytest.approx(1 - a)
    assert result["tail_allocation"] == {"numerator_lower": 0.05, "denominator_upper": 0.05}
    assert result["alpha"] == 0.1
    assert result["delta"] == 0.0
    assert result["event_direction"] == "D1_over_D0"
    assert result["trial_scope"] == SCOPE
    assert result["counts"] == {
        "D1": {"successes": 20, "support": 20},
        "D0": {"successes": 0, "support": 20},
    }
    assert result["inference_kind"] == "fixed_event_binomial_lower_bound"
    assert result["scope_verification"] == "caller_declaration_not_execution_attestation"
    # The closed-form limits may cease to be exact complements after binary64
    # rounding. Keep the independent real-valued oracle below for both terms;
    # dominance records the exact maximum of the actually returned floats.
    actual_max = max(term["epsilon_value"] for term in result["terms"])
    assert set(result["dominant_terms"]) == {
        term["id"] for term in result["terms"] if term["epsilon_value"] == actual_max
    }
    for term in _terms(result).values():
        assert term["status"] == "finite_term"
        assert term["epsilon_value"] == pytest.approx(expected)
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    "t,f,delta,event,complement,dominant",
    [
        (4 / 5, 1 / 10, 0, math.log(8), math.log(9 / 2), "event"),
        (19 / 20, 1 / 5, 0, math.log(19 / 4), math.log(16), "complement"),
        (4 / 5, 1 / 10, 1 / 10, math.log(7), math.log(4), "event"),
    ],
)
def test_rational_probability_inversion_uses_both_dp_inequalities(
    t, f, delta, event, complement, dominant
):
    result = audit.invert_probability_limits(t, f, delta=delta)
    assert result["status"] == "finite_lower_bound"
    assert result["bound_kind"] == "finite"
    assert result["epsilon_value"] == pytest.approx(max(event, complement))
    assert result["dominant_terms"] == [dominant]
    terms = _terms(result)
    assert terms["event"]["epsilon_value"] == pytest.approx(event)
    assert terms["complement"]["epsilon_value"] == pytest.approx(complement)
    assert terms["event"]["numerator"] == pytest.approx(t - delta)
    assert terms["event"]["denominator"] == pytest.approx(f)
    assert terms["complement"]["numerator"] == pytest.approx(1 - f - delta)
    assert terms["complement"]["denominator"] == pytest.approx(1 - t)
    json.dumps(result, allow_nan=False)


def test_binary_exact_complementary_probability_limits_preserve_both_dominant_terms():
    result = audit.invert_probability_limits(0.75, 0.25, delta=0)
    assert result["status"] == "finite_lower_bound"
    assert result["epsilon_value"] == pytest.approx(math.log(3))
    assert set(result["dominant_terms"]) == {"event", "complement"}
    assert _terms(result)["event"]["epsilon_value"] == _terms(result)["complement"]["epsilon_value"]


def test_algebraic_probability_ratio_can_exceed_float_range_without_overflow():
    tiny = math.nextafter(0, 1)
    with localcontext() as ctx:
        ctx.prec = 70
        expected = float((Decimal("0.5") / Decimal.from_float(tiny)).ln())
    result = audit.invert_probability_limits(0.5, tiny, delta=0)
    assert result["status"] == "finite_lower_bound"
    assert result["bound_kind"] == "finite"
    assert result["epsilon_value"] == pytest.approx(expected)
    assert result["dominant_terms"] == ["event"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("t,f", [(0.8, 0.1), (0.95, 0.2), (0.1, 0.8), (1.0, 0.0)])
def test_delta_increase_cannot_strengthen_fixed_probability_lower_bound(t, f):
    previous = math.inf
    for delta in [0.0, 0.001, 0.05, 0.1, 0.4, 0.8, 0.999]:
        result = audit.invert_probability_limits(t, f, delta=delta)
        value = math.inf if result["bound_kind"] == "positive_infinity" else result["epsilon_value"]
        assert value <= previous
        previous = value


def test_nonpositive_numerator_is_inactive_and_zero_does_not_assert_privacy():
    result = audit.invert_probability_limits(0.8, 0.1, delta=0.8)
    assert result["status"] == "no_positive_lower_bound"
    assert result["epsilon_value"] == 0
    assert result["bound_kind"] == "finite"
    terms = _terms(result)
    assert terms["event"]["status"] == "inactive_nonpositive_numerator"
    assert terms["event"]["epsilon_value"] == 0
    assert terms["complement"]["status"] == "finite_term"
    assert terms["complement"]["epsilon_value"] == 0
    assert "privacy_upper_bound" not in result


@pytest.mark.parametrize("t,f,term", [(0.8, 0.0, "event"), (1.0, 0.2, "complement")])
def test_only_analytically_exact_probability_endpoints_can_produce_infinity(t, f, term):
    result = audit.invert_probability_limits(t, f, delta=0)
    assert result["status"] == "infinite_lower_bound"
    assert result["epsilon_value"] is None
    assert result["bound_kind"] == "positive_infinity"
    assert _terms(result)[term]["status"] == "infinite_term"
    assert _terms(result)[term]["epsilon_value"] is None
    assert term in result["dominant_terms"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("t,f,inactive", [(0.0, 0.0, "event"), (1.0, 1.0, "complement")])
def test_zero_over_zero_is_inactive_before_division(t, f, inactive):
    result = audit.invert_probability_limits(t, f, delta=0)
    assert result["status"] == "no_positive_lower_bound"
    assert result["epsilon_value"] == 0
    assert result["bound_kind"] == "finite"
    assert _terms(result)[inactive]["status"] == "inactive_nonpositive_numerator"
    assert all(term["epsilon_value"] == 0 for term in result["terms"])


@pytest.mark.parametrize("t,n_t,f,n_f", [(0, 0, 0, 20), (1, 20, 0, 0), (0, 0, 0, 0)])
def test_missing_either_side_support_does_not_compute_a_bound(t, n_t, f, n_f):
    result = _epsilon(t, n_t, f, n_f)
    assert result["status"] == "insufficient_support"
    assert result["epsilon_value"] is None
    assert result["bound_kind"] == "unknown"
    assert all(term["status"] == "not_evaluated" for term in result["terms"])
    json.dumps(result, allow_nan=False)


def test_support_zero_precedes_quantile_backend_calls(monkeypatch):
    def forbidden(*args):
        pytest.fail("A zero-support bound must not evaluate a beta quantile")

    monkeypatch.setattr(audit, "betaincinv", forbidden)
    monkeypatch.setattr(audit, "betainccinv", forbidden)
    assert _epsilon(0, 0, 4, 10)["status"] == "insufficient_support"
    assert _limits(0, 0, lower_tail=0.05)["status"] == "insufficient_support"


def test_binomial_zero_support_is_not_an_endpoint_observation():
    result = _limits(0, 0, lower_tail=0.05, upper_tail=0.05)
    assert result["status"] == "insufficient_support"
    assert result["lower"] is None and result["upper"] is None


@pytest.mark.parametrize(
    "k,n",
    [
        (-1, 10),
        (11, 10),
        (0, -1),
        (1.0, 10),
        (1, 10.0),
        (True, 10),
        (1, False),
        ("1", 10),
        (1, "10"),
    ],
)
def test_binomial_counts_are_nonboolean_integers_in_domain(k, n):
    _assert_rejected(lambda: _limits(k, n, lower_tail=0.05))


@pytest.mark.parametrize("bad", [0, 1, -0.1, 1.1, math.nan, math.inf, -math.inf, True, "0.05"])
@pytest.mark.parametrize("tail_name", ["lower_tail", "upper_tail"])
def test_each_requested_binomial_tail_is_a_finite_probability(bad, tail_name):
    _assert_rejected(lambda: _limits(1, 10, **{tail_name: bad}))


def test_at_least_one_binomial_tail_is_required():
    _assert_rejected(lambda: _limits(1, 10))


@pytest.mark.parametrize("tails", [(0.5, 0.5), (0.6, 0.5), (0.8, 0.8)])
def test_two_sided_probability_budget_cannot_create_an_inverted_interval(tails):
    _assert_rejected(lambda: _limits(3, 10, lower_tail=tails[0], upper_tail=tails[1]))


@pytest.mark.parametrize(
    "backend,value",
    [
        ("betaincinv", 1.0),
        ("betaincinv", 0.0),
        ("betainccinv", 0.0),
        ("betainccinv", 1.0),
        ("betaincinv", math.nan),
        ("betainccinv", math.nan),
    ],
)
def test_interior_quantile_backend_fault_is_numerical_failure_not_infinity(
    monkeypatch, backend, value
):
    monkeypatch.setattr(audit, backend, lambda *args: value)
    result = _epsilon(7, 10, 2, 10)
    assert result["status"] == "numerical_failure"
    assert result["bound_kind"] == "unknown"
    assert result["epsilon_value"] is None
    assert all(term["status"] == "numerical_failure" for term in result["terms"])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("backend,value", [("betaincinv", 0.25), ("betainccinv", 0.75)])
def test_plausible_but_incorrect_interior_quantile_is_rejected_by_tail_equation(
    monkeypatch, backend, value
):
    monkeypatch.setattr(audit, backend, lambda *args: value)
    result = _epsilon(7, 10, 2, 10)
    assert result["status"] == "numerical_failure"
    assert result["bound_kind"] == "unknown"
    assert result["epsilon_value"] is None
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("backend", ["betaincinv", "betainccinv"])
@pytest.mark.parametrize(
    "error",
    [
        ValueError,
        ArithmeticError,
        TypeError,
        special.SpecialFunctionError,
        special.SpecialFunctionWarning,
    ],
)
def test_quantile_backend_exception_is_an_explicit_numerical_failure(monkeypatch, backend, error):
    def broken(*args):
        raise error("synthetic_backend_failure")

    monkeypatch.setattr(audit, backend, broken)
    result = _epsilon(7, 10, 2, 10)
    assert result["status"] == "numerical_failure"
    assert result["bound_kind"] == "unknown"
    assert result["epsilon_value"] is None
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    "k,n,kwargs",
    [
        (1, 20, {"lower_tail": math.nextafter(0.0, 1.0)}),
        (1, 20, {"upper_tail": math.nextafter(0.0, 1.0)}),
        (5815, 7065, {"upper_tail": 0.00015077208154072057}),
    ],
)
def test_scipy_strict_error_state_does_not_escape_the_numerical_failure_contract(k, n, kwargs):
    with special.errstate(all="raise"):
        result = _limits(k, n, **kwargs)
    assert result["status"] == "numerical_failure"
    assert result["lower"] is None and result["upper"] is None
    json.dumps(result, allow_nan=False)


def test_epsilon_extreme_tail_with_scipy_strict_error_state_is_numerical_failure():
    with special.errstate(all="raise"):
        result = _epsilon(50, 100, 50, 100, alpha=2e-300)
    assert result["status"] == "numerical_failure"
    assert result["bound_kind"] == "unknown"
    assert result["epsilon_value"] is None
    assert all(term["status"] == "numerical_failure" for term in result["terms"])
    json.dumps(result, allow_nan=False)


def test_scipy_warning_promoted_to_error_remains_a_numerical_failure():
    tiny = math.nextafter(0.0, 1.0)
    with special.errstate(underflow="warn"), warnings.catch_warnings():
        warnings.simplefilter("error", special.SpecialFunctionWarning)
        # Establish that this pinned backend really emits the promoted warning;
        # the audit boundary must contain it without changing global errstate.
        with pytest.raises(special.SpecialFunctionWarning):
            special.betaincinv(1, 20, tiny)
        result = _limits(1, 20, lower_tail=tiny)
    assert result["status"] == "numerical_failure"
    assert result["lower"] is None and result["upper"] is None
    json.dumps(result, allow_nan=False)


def test_valid_large_integer_support_is_not_silently_rounded_in_beta_parameters():
    result = _limits(1, 2**53 + 1, upper_tail=0.05)
    assert result["status"] == "numerical_failure"
    assert result["lower"] is None and result["upper"] is None
    epsilon = _epsilon(1, 2**53 + 1, 1, 20)
    assert epsilon["status"] == "numerical_failure"
    assert epsilon["epsilon_value"] is None


@pytest.mark.parametrize("alpha", [math.nextafter(0, 1), 3 * math.nextafter(0, 1)])
def test_positive_alpha_default_split_rounding_is_a_numerical_failure(alpha):
    result = _epsilon(alpha=alpha)
    assert result["status"] == "numerical_failure"
    assert result["bound_kind"] == "unknown"
    assert result["epsilon_value"] is None
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    "k,n,kwargs",
    [
        (100, 100, {"lower_tail": math.nextafter(1.0, 0.0)}),
        (1, 20, {"lower_tail": math.nextafter(0.0, 1.0)}),
        (19, 20, {"upper_tail": math.nextafter(0.0, 1.0)}),
    ],
)
def test_unrepresentable_extreme_tail_quantiles_are_reported_as_numerical_failures(k, n, kwargs):
    result = _limits(k, n, **kwargs)
    assert result["status"] == "numerical_failure"
    assert result["lower"] is None and result["upper"] is None
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("bad", [0, 1, -0.1, 1.1, math.nan, math.inf, True, "0.1"])
def test_invalid_alpha_rejects_before_generating_epsilon(bad):
    _assert_rejected(lambda: _epsilon(alpha=bad))


@pytest.mark.parametrize("bad", [-0.1, 1, math.nan, math.inf, -math.inf, True, "0"])
def test_invalid_delta_rejects_even_when_support_is_zero(bad):
    _assert_rejected(lambda: _epsilon(0, 0, 0, 0, delta=bad))


@pytest.mark.parametrize(
    "t,n_t,f,n_f",
    [
        (-1, 20, 0, 20),
        (21, 20, 0, 20),
        (1, 20, -1, 20),
        (1, 20, 21, 20),
        (True, 20, 0, 20),
        (1, 20.0, 0, 20),
    ],
)
def test_invalid_counts_reject_before_support_or_cp_evaluation(t, n_t, f, n_f):
    _assert_rejected(lambda: _epsilon(t, n_t, f, n_f))


@pytest.mark.parametrize(
    "t,f,delta",
    [
        (-0.1, 0.1, 0),
        (1.1, 0.1, 0),
        (0.8, -0.1, 0),
        (0.8, 1.1, 0),
        (math.nan, 0.1, 0),
        (0.8, math.inf, 0),
        (0.8, 0.1, -0.1),
        (0.8, 0.1, 1),
        (True, 0.1, 0),
        (0.8, 0.1, math.nan),
    ],
)
def test_analytic_inversion_rejects_invalid_probability_domain(t, f, delta):
    _assert_rejected(lambda: audit.invert_probability_limits(t, f, delta=delta))


@pytest.mark.parametrize("field", list(SCOPE))
def test_trial_scope_requires_every_declared_field(field):
    scope = {k: v for k, v in SCOPE.items() if k != field}
    _assert_rejected(lambda: _epsilon(trial_scope=scope))
    _assert_rejected(lambda: _limits(1, 20, upper_tail=0.05, trial_scope=scope))


@pytest.mark.parametrize(
    "updates",
    [
        {"unit": "query"},
        {"unit": "person"},
        {"unit": "release"},
        {"sampling": "shared_release_queries"},
        {"sampling": "optional_stopping"},
        {"confirmation": "event_chosen_from_confirmation"},
        {"schema_version": "dp-independent-trials-v0"},
        {"pair_sha256": "a" * 63},
        {"event_sha256": "g" * 64},
        {"trial_roster_sha256": ""},
        {"unexpected": "field"},
    ],
)
def test_query_denominators_and_incompatible_trial_scope_are_not_reinterpreted(updates):
    scope = {**SCOPE, **updates}
    _assert_rejected(lambda: _epsilon(trial_scope=scope))


@pytest.mark.parametrize("scope", [None, "independent", [], 1])
def test_trial_scope_cannot_be_replaced_with_a_label(scope):
    _assert_rejected(lambda: _epsilon(trial_scope=scope))


def test_scope_is_returned_as_metadata_without_mutating_callers_declaration():
    scope = copy.deepcopy(SCOPE)
    before = copy.deepcopy(scope)
    result = _epsilon(trial_scope=scope)
    assert scope == before
    assert result["trial_scope"] == before
    assert "independence_attested" not in result
    assert "formal_privacy_guarantee" not in result
    result["trial_scope"]["pair_sha256"] = "d" * 64
    assert scope == before


@pytest.mark.parametrize(
    "tails",
    [
        {},
        {"numerator_lower": 0.05},
        {"numerator_lower": 0.05, "denominator_upper": 0.05, "extra": 0},
        {"numerator_lower": 0, "denominator_upper": 0.05},
        {"numerator_lower": 0.06, "denominator_upper": 0.05},
        {"numerator_lower": 0.1, "denominator_upper": math.nextafter(0, 1)},
        {"numerator_lower": math.nan, "denominator_upper": 0.05},
        {"numerator_lower": True, "denominator_upper": 0.05},
        "equal",
        [0.05, 0.05],
    ],
)
def test_tail_allocation_cannot_exceed_familywise_alpha_or_add_unbudgeted_terms(tails):
    _assert_rejected(lambda: _epsilon(tails=tails))


def test_asymmetric_tail_allocation_uses_the_requested_probabilities_once():
    tails = {"numerator_lower": 0.02, "denominator_upper": 0.07}
    result = _epsilon(tails=tails)
    lower = 0.02 ** (1 / 20)
    upper = 1 - 0.07 ** (1 / 20)
    expected = max(math.log(lower / upper), math.log((1 - upper) / (1 - lower)), 0)
    assert result["limits"]["numerator_lower"] == pytest.approx(lower)
    assert result["limits"]["denominator_upper"] == pytest.approx(upper)
    assert result["epsilon_value"] == pytest.approx(expected)
    assert result["tail_allocation"] == tails
    assert tails == {"numerator_lower": 0.02, "denominator_upper": 0.07}


def test_ordinary_alpha_default_halves_are_not_rejected_by_decimal_spelling_roundoff():
    alpha = 0.14997105299598545
    half = alpha / 2
    assert 2 * Fraction.from_float(half) == Fraction.from_float(alpha)
    result = _epsilon(alpha=alpha)
    lower = half ** (1 / 20)
    upper = 1 - lower
    assert result["status"] == "finite_lower_bound"
    assert result["bound_kind"] == "finite"
    assert result["epsilon_value"] == pytest.approx(math.log(lower / upper), rel=1e-13)
    assert result["limits"]["numerator_lower"] == pytest.approx(lower, rel=1e-13)
    assert result["limits"]["denominator_upper"] == pytest.approx(upper, rel=1e-13)
    assert result["tail_allocation"] == {"numerator_lower": half, "denominator_upper": half}


def test_explicit_tail_budget_compares_the_actual_binary64_probabilities():
    tails = {"numerator_lower": 0.1, "denominator_upper": 0.2}
    assert Fraction.from_float(0.1) + Fraction.from_float(0.2) > Fraction.from_float(0.3)
    _assert_rejected(lambda: _epsilon(alpha=0.3, tails=tails))


def test_reverse_event_direction_is_explicit_and_swaps_the_hypothesis_counts():
    forward = _epsilon(0, 7, 20, 20)
    reverse = _epsilon(0, 7, 20, 20, event_direction="D0_over_D1")
    canonical = _epsilon(20, 20, 0, 7)
    assert forward["status"] == "no_positive_lower_bound"
    assert reverse["status"] == "finite_lower_bound"
    assert reverse["epsilon_value"] == pytest.approx(canonical["epsilon_value"])
    assert reverse["limits"] == canonical["limits"]
    assert reverse["event_direction"] == "D0_over_D1"
    assert reverse["counts"] == {
        "D1": {"successes": 0, "support": 7},
        "D0": {"successes": 20, "support": 20},
    }


@pytest.mark.parametrize("direction", ["auto", "best", "both", "D1", None])
def test_event_direction_cannot_be_selected_automatically_from_confirmation(direction):
    _assert_rejected(lambda: _epsilon(event_direction=direction))
