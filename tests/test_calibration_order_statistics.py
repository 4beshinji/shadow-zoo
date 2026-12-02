"""C02 v1 finite order-statistic contracts; no calibration implementation change.

Fraction expectations distinguish nominal decimal alpha, its actual binary64
value, and the separately rounded 1-alpha/index used by the current higher
quantile. A one-rank difference is an observation, never a population guarantee.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import asdict, dataclass
from fractions import Fraction

import numpy as np
import pytest

from shadow_zoo.generalization import rate_interval
from shadow_zoo.tabular import calibrate_threshold, membership_metrics

SIZES = (2, 10, 32, 96, 100, 1001)
ALPHAS = ("0.1", "0.01", "0.001")
LAYOUTS = ("distinct", "all_equal", "top_ten_equal")


@dataclass(frozen=True)
class FloatCase:
    n: int
    family: str
    exact_boundary: str
    neighbor: str
    alpha_hex: str

    @property
    def alpha(self) -> float:
        return float.fromhex(self.alpha_hex)


def _ceil(value: Fraction) -> int:
    return -(-value.numerator // value.denominator)


def _rank(n: int, alpha: Fraction) -> int:
    """Exact 1-origin higher rank ceil((n-1)*(1-alpha))+1, with rational inputs."""
    return _ceil((n - 1) * (1 - alpha)) + 1


def _binary64_rank(n: int, alpha: float) -> int:
    """Independent scalar rounding model, not a NumPy/quantile call.

    Each float(Fraction) rounds the exact operation once to binary64. The
    nominal decimal and exact binary alpha ranks remain separate expectations.
    """
    q = Fraction.from_float(float(1 - Fraction.from_float(alpha)))
    index = Fraction.from_float(float((n - 1) * q))
    return _ceil(index) + 1


def _float_cases() -> tuple[FloatCase, ...]:
    result = []
    for n in SIZES:
        boundaries = [("nominal_" + a, Fraction(a)) for a in ALPHAS]
        numerators = {1, n - 2}
        numerators.update(int((n - 1) * Fraction(a)) for a in ALPHAS)
        boundaries += [
            ("rank_grid_" + str(j), Fraction(j, n - 1))
            for j in sorted(numerators) if 0 < j < n - 1
        ]
        for family, boundary in boundaries:
            center = float(boundary)
            for neighbor, value in (("below", math.nextafter(center, -math.inf)),
                                    ("nearest", center),
                                    ("above", math.nextafter(center, math.inf))):
                assert 0 < value < 1
                result.append(FloatCase(n, family, str(boundary), neighbor, value.hex()))
        for label, value in (("above_zero", math.nextafter(0.0, 1.0)),
                             ("below_one", math.nextafter(1.0, 0.0))):
            result.append(FloatCase(n, label, label, "inside", value.hex()))
    return tuple(result)


FLOAT_CASES = _float_cases()
INVALID_SCORES = (
    ("empty", ()), ("scalar", 0.0), ("two_dimensional", ((0.0, 1.0),)),
    ("nan", (0.0, "nan")), ("positive_infinity", (0.0, "inf")),
    ("negative_infinity", (0.0, "-inf")),
)
INVALID_ALPHAS = (
    ("zero", 0.0), ("one", 1.0), ("negative", -0.1), ("above_one", 1.1),
    ("nan", "nan"), ("positive_infinity", "inf"), ("negative_infinity", "-inf"),
    ("below_zero", math.nextafter(0.0, -math.inf)),
    ("above_one_adjacent", math.nextafter(1.0, math.inf)),
)


def _scores(n: int, layout: str) -> tuple[float, ...]:
    if layout == "distinct":
        return tuple(float(i) for i in range(n))
    if layout == "all_equal":
        return (7.0,) * n
    if layout == "top_ten_equal":
        tied = min(10, n)
        return tuple(float(i) for i in range(n - tied)) + (float(n - tied),) * tied
    raise AssertionError("Unknown fixture")


def _observe(values: tuple[float, ...], alpha: float) -> dict:
    """Actual calibration call followed by scalar observation, not an expectation."""
    threshold = calibrate_threshold(np.array(values, dtype=float), alpha)
    left = 1 + sum(value < threshold for value in values)
    right = sum(value <= threshold for value in values)
    return {
        "threshold": threshold, "threshold_hex": threshold.hex(),
        "rank_interval": [left, right],
        "unique_selected_rank": left if left == right else None,
        "strict_fp": sum(value > threshold for value in values),
        "nonstrict_fp_control": sum(value >= threshold for value in values),
    }


def _record(record_property, name: str, value: dict) -> None:
    record_property(name, json.dumps(value, sort_keys=True, allow_nan=False))


@pytest.mark.parametrize("n", SIZES)
@pytest.mark.parametrize("nominal_alpha", ALPHAS)
@pytest.mark.parametrize("layout", LAYOUTS)
def test_nominal_ranks_partial_ties_and_exact_confirmation_boundary(
    n, nominal_alpha, layout, record_property
):
    exact = Fraction(nominal_alpha)
    alpha = float(nominal_alpha)
    rational_rank = _rank(n, exact)
    binary_alpha_rank = _rank(n, Fraction.from_float(alpha))
    float_rank = _binary64_rank(n, alpha)
    values = _scores(n, layout)
    observed = _observe(values, alpha)
    assert observed["threshold"] == sorted(values)[float_rank - 1]
    left, right = observed["rank_interval"]
    assert left <= float_rank <= right
    assert observed["strict_fp"] == n - right
    rational_fp = ((n - 1) * exact).numerator // ((n - 1) * exact).denominator
    assert n - rational_rank == rational_fp
    if layout == "distinct":
        assert observed["unique_selected_rank"] == rational_rank == float_rank
        assert observed["strict_fp"] == rational_fp
    else:
        assert observed["strict_fp"] <= rational_fp
    threshold = observed["threshold"]
    confirmation = np.array([
        math.nextafter(threshold, -math.inf), threshold, threshold,
        math.nextafter(threshold, math.inf),
    ])
    metrics = membership_metrics(
        confirmation, np.array([0, 0, 1, 1]), threshold, np.zeros(4, dtype=bool)
    )
    assert metrics["nonmember_positives"] == 0
    assert metrics["member_positives"] == 1
    assert metrics["fpr"] == 0.0 and metrics["tpr"] == 0.5
    _record(record_property, "calibration_order_observation", {
        "n": n, "nominal_alpha": nominal_alpha, "alpha_hex": alpha.hex(),
        "layout": layout, "top_tie_rows": min(10, n) if layout == "top_ten_equal" else None,
        "nominal_rational_rank": rational_rank, "exact_binary_alpha_rank": binary_alpha_rank,
        "binary64_rounding_model_rank": float_rank, "nominal_rational_fp": rational_fp,
        "confirmation_equal_threshold_positive": False, **observed,
    })


@pytest.mark.parametrize(
    "case", FLOAT_CASES,
    ids=lambda c: f"n{c.n}-{c.family}-{c.neighbor}",
)
def test_adjacent_float_ranks_are_recorded_separately_from_exact_rationals(case, record_property):
    assert sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
    alpha = case.alpha
    rational_rank = _rank(case.n, Fraction.from_float(alpha))
    float_rank = _binary64_rank(case.n, alpha)
    observed = _observe(_scores(case.n, "distinct"), alpha)
    assert observed["unique_selected_rank"] == float_rank
    assert observed["strict_fp"] == case.n - float_rank
    assert abs(float_rank - rational_rank) <= 1  # Only this declared finite matrix.
    _record(record_property, "float_rank_observation", {
        **asdict(case), "alpha_exact_binary_ratio": str(Fraction.from_float(alpha)),
        "exact_binary_alpha_rank": rational_rank,
        "exact_binary_alpha_fp": case.n - rational_rank,
        "binary64_rounding_model_rank": float_rank,
        "float_minus_exact_rank": float_rank - rational_rank,
        "rational_disagreement": float_rank != rational_rank,
        "guarantee_claim": False, **observed,
    })


def test_known_float_rounding_difference_is_an_explicit_contract_observation(record_property):
    n, alpha = 1001, math.nextafter(0.1, 0.0)
    exact_rank = _rank(n, Fraction.from_float(alpha))
    observed = _observe(_scores(n, "distinct"), alpha)
    assert exact_rank == 902
    assert observed["unique_selected_rank"] == _binary64_rank(n, alpha) == 901
    assert n - exact_rank == 99 and observed["strict_fp"] == 100
    _record(record_property, "known_float_difference", {
        "n": n, "alpha_hex": alpha.hex(), "exact_binary_rank": exact_rank,
        "exact_binary_fp": 99, "actual_float_fp": 100, **observed,
        "decision": "Retain current float semantics; numeric specification decision remains "
        "explicit. A runtime calculation change requires a separate source-bound unit.",
        "population_guarantee": False,
    })


def test_top_ten_tie_strict_and_nonstrict_rules_are_distinct():
    observed = _observe(_scores(100, "top_ten_equal"), 0.01)
    assert observed["threshold"] == 90.0
    assert observed["rank_interval"] == [91, 100]
    assert observed["strict_fp"] == 0
    assert observed["nonstrict_fp_control"] == 10


@pytest.mark.parametrize("n", SIZES)
def test_all_ties_keep_zero_rates_and_empty_rare_interval_none(n):
    values = np.full(n, 7.0)
    threshold = calibrate_threshold(values, 0.1)
    labels = np.array([0] * (n // 2) + [1] * (n - n // 2))
    metrics = membership_metrics(values, labels, threshold, np.zeros(n, dtype=bool))
    assert threshold == 7.0
    assert metrics["auc"] == 0.5
    assert metrics["tpr"] == metrics["fpr"] == 0.0
    for role in ("rare_member", "rare_nonmember"):
        assert metrics[role + "_support"] == metrics[role + "_positives"] == 0
        assert metrics[role + "_rate"] is None
        assert rate_interval(metrics[role + "_positives"], metrics[role + "_support"], 0.95) is None
    assert rate_interval(0, 0, 0.95) is None


@pytest.mark.parametrize("name,values", INVALID_SCORES, ids=[v[0] for v in INVALID_SCORES])
def test_invalid_score_guards_remain_value_errors(name, values):
    del name
    with pytest.raises(ValueError, match="Invalid calibration scores or FPR"):
        calibrate_threshold(np.asarray(values, dtype=float), 0.1)


@pytest.mark.parametrize("name,alpha", INVALID_ALPHAS, ids=[v[0] for v in INVALID_ALPHAS])
def test_invalid_alpha_guards_remain_value_errors(name, alpha):
    del name
    with pytest.raises(ValueError, match="Invalid calibration scores or FPR"):
        calibrate_threshold(np.array([0.0, 1.0]), float(alpha))
