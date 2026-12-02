"""Exact finite noise-model arithmetic, not a GP/NEI or production policy test.

All probability laws and costs are hand-entered protocol fixtures. No random
sampling, trained surrogate, posterior backend or population experiment is run.
"""

from __future__ import annotations

import ast
from fractions import Fraction as F
from itertools import product
from pathlib import Path

import pytest

LOW = ((F(-1), F(1, 2)), (F(1), F(1, 2)))
HIGH = ((F(-2), F(1, 2)), (F(2), F(1, 2)))


def expectation(law):
    return sum(value * probability for value, probability in law)


def variance(law):
    mean = expectation(law)
    return sum((value - mean) ** 2 * probability for value, probability in law)


def mean_law(mu, noise, count):
    """Enumerate independent conditional noise draws; never assume new populations."""
    result = {}
    for draws in product(noise, repeat=count):
        value = mu + sum(x for x, _ in draws) / count
        probability = F(1)
        for _, p in draws:
            probability *= p
        result[value] = result.get(value, F(0)) + probability
    assert sum(result.values()) == 1
    return tuple(sorted(result.items()))


def recommendation_error(mu_a, law_a, n_a, mu_b, law_b, n_b):
    """Higher is better; exact ties use the first-declared setting A."""
    risk, regret = F(0), F(0)
    for (a, pa), (b, pb) in product(mean_law(mu_a, law_a, n_a), mean_law(mu_b, law_b, n_b)):
        winner_mean = mu_b if b > a else mu_a
        loss = max(mu_a, mu_b) - winner_mean
        risk += pa * pb * (loss > 0)
        regret += pa * pb * loss
    return risk, regret


def finite_allocation(variances, costs, policy, total_actions):
    """Known-model count arithmetic, not an implementation of a search controller."""
    counts = [1, 1]  # two common, charged initial setting x one-seed-block actions
    while sum(counts) < total_actions:
        if policy == "equal_repetition":
            selected = min(range(2), key=lambda i: counts[i])
        else:
            reduction = [variances[i] / (counts[i] * (counts[i] + 1)) for i in range(2)]
            if policy == "cost_adjusted":
                reduction = [reduction[i] / costs[i] for i in range(2)]
            else:
                assert policy == "conditional_uncertainty_reduction"
            selected = max(range(2), key=lambda i: reduction[i])
        counts[selected] += 1
    return tuple(counts)


def test_finite_oracle_imports_no_statistical_backend():
    tree = ast.parse(Path(__file__).read_text())
    modules = {
        node.module if isinstance(node, ast.ImportFrom) else alias.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    assert modules == {"__future__", "ast", "fractions", "itertools", "pathlib", "pytest"}


@pytest.mark.parametrize(
    "noise,expected_variance", [(LOW, F(1)), (HIGH, F(4))], ids=["low_noise", "high_noise"]
)
def test_constant_mean_can_have_different_conditional_variance(noise, expected_variance):
    law = mean_law(F(1), noise, 1)
    assert expectation(law) == 1
    assert variance(law) == expected_variance


@pytest.mark.parametrize("noise", [LOW, HIGH], ids=["low_noise", "high_noise"])
@pytest.mark.parametrize("count", [1, 2, 4])
def test_independent_seed_mean_variance_is_conditional_only(noise, count):
    law = mean_law(F(1), noise, count)
    assert expectation(law) == 1
    assert variance(law) == variance(noise) / count
    # The known finite law supplies the conditional variance, not two observed seeds.
    uncertainty_fields = {
        "conditional_block_mean_variance": variance(law),
        "independent_population_interval": None,
        "independent_population_support": None,
    }
    assert uncertainty_fields["independent_population_interval"] is None


@pytest.mark.parametrize("counts", [(1, 1), (2, 2)])
def test_equal_latent_means_have_zero_regret_despite_noisy_winner(counts):
    error, regret = recommendation_error(F(1), LOW, counts[0], F(1), HIGH, counts[1])
    assert error == regret == 0  # selecting a different tied optimum is not an error


@pytest.mark.parametrize(
    "counts,expected_error",
    [
        ((1, 1), F(1, 4)),
        ((2, 1), F(3, 8)),
        ((1, 2), F(1, 8)),
        ((2, 2), F(3, 16)),
        ((1, 3), F(1, 4)),
    ],
)
def test_heteroscedastic_recommendation_error_is_exact(counts, expected_error):
    error, regret = recommendation_error(F(1), LOW, counts[0], F(0), HIGH, counts[1])
    assert error == expected_error
    assert regret == expected_error  # true objective gap is one score unit


@pytest.mark.parametrize(
    "variances,costs,policy,expected",
    [
        ((F(1), F(4)), (F(1), F(1)), "equal_repetition", (2, 2)),
        ((F(1), F(4)), (F(1), F(1)), "conditional_uncertainty_reduction", (1, 3)),
        ((F(1), F(4)), (F(1), F(1)), "cost_adjusted", (1, 3)),
        ((F(1), F(1)), (F(1), F(4)), "equal_repetition", (2, 2)),
        ((F(1), F(1)), (F(1), F(4)), "conditional_uncertainty_reduction", (2, 2)),
        ((F(1), F(1)), (F(1), F(4)), "cost_adjusted", (3, 1)),
    ],
)
def test_known_model_allocation_counts_at_equal_four_action_budget(
    variances, costs, policy, expected
):
    assert finite_allocation(variances, costs, policy, 4) == expected
    assert sum(expected) == 4  # includes both initial actions and all reobservations


def test_variance_reduction_can_worsen_recommendation_error():
    # Two extra actions: equal repetition gives(2,2), known-variance allocation(1,3).
    equal = recommendation_error(F(1), LOW, 2, F(0), HIGH, 2)[0]
    adaptive = recommendation_error(F(1), LOW, 1, F(0), HIGH, 3)[0]
    assert equal == F(3, 16) < adaptive == F(1, 4)
    assert F(4, 3) < F(4, 2)  # B's conditional mean variance still decreased
    assert F(1) + F(4, 3) < F(1, 2) + F(4, 2)  # summed variance decreased too


@pytest.mark.parametrize(
    "counts,expected_error,expected_cost",
    [
        ((2, 2), F(1, 16), F(10)),
        ((3, 1), F(1, 4), F(7)),
    ],
)
def test_equal_variance_unequal_cost_can_trade_accuracy_for_cost(
    counts, expected_error, expected_cost
):
    error, _ = recommendation_error(F(1), LOW, counts[0], F(0), LOW, counts[1])
    assert error == expected_error
    assert counts[0] * F(1) + counts[1] * F(4) == expected_cost
    assert sum(counts) == 4  # equal information actions, unequal monetary cost


@pytest.mark.parametrize(
    "correlation,expected_covariance,expected_difference_variance",
    [
        ("positive", F(1), F(0)),
        ("independent", F(0), F(2)),
        ("negative", F(-1), F(4)),
    ],
)
def test_shared_seed_covariance_changes_paired_difference_variance(
    correlation, expected_covariance, expected_difference_variance
):
    if correlation == "independent":
        joint = [(a, b, pa * pb) for (a, pa), (b, pb) in product(LOW, LOW)]
    else:
        sign = 1 if correlation == "positive" else -1
        joint = [(z, sign * z, probability) for z, probability in LOW]
    covariance = sum(a * b * probability for a, b, probability in joint)
    difference = tuple((a - b, probability) for a, b, probability in joint)
    assert covariance == expected_covariance
    assert variance(difference) == 2 - 2 * covariance == expected_difference_variance
    # Two independent joint seed-block draws, still conditional on one fixed source.
    assert variance(mean_law(F(0), difference, 2)) == expected_difference_variance / 2
    if covariance != 0:
        assert variance(difference) != 2  # a diagonal-only noise assumption is different


def test_two_seed_observations_do_not_identify_conditional_variance():
    alternative = tuple((F(v), F(1, 4)) for v in (-3, -1, 1, 3))
    assert variance(LOW) == 1 and variance(alternative) == 5
    # The same ordered observations (-1,+1) have positive probability under both laws.
    assert dict(LOW)[F(-1)] * dict(LOW)[F(1)] == F(1, 4)
    assert dict(alternative)[F(-1)] * dict(alternative)[F(1)] == F(1, 16)
    observations = (F(0), F(2))
    mean = sum(observations) / 2
    descriptive_ddof0 = sum((v - mean) ** 2 for v in observations) / 2
    sample_ddof1 = sum((v - mean) ** 2 for v in observations)
    assert descriptive_ddof0 == 1 and sample_ddof1 == 2


def test_observed_maximum_can_exceed_the_best_latent_mean():
    observed_max = sum(
        max(a, b) * pa * pb
        for (a, pa), (b, pb) in product(mean_law(F(1), LOW, 1), mean_law(F(0), HIGH, 1))
    )
    assert observed_max == F(3, 2) > F(1)


def test_latent_incumbent_integration_differs_from_plug_in():
    # A finite law-of-total-expectation example, not Gaussian NEI or a backend test.
    joint = ((F(0), F(1), F(1, 2)), (F(2), F(1), F(1, 2)))
    integrated = sum(max(F(0), candidate - baseline) * p for baseline, candidate, p in joint)
    baseline_mean = sum(baseline * p for baseline, _, p in joint)
    candidate_mean = sum(candidate * p for _, candidate, p in joint)
    assert integrated == F(1, 2)
    assert max(F(0), candidate_mean - baseline_mean) == 0


def test_new_seed_actions_are_charged_while_receipt_retry_is_not_new_information():
    new_actions = [("A", "s0"), ("B", "s0"), ("B", "s1"), ("B", "s2")]
    assert len(set(new_actions)) == len(new_actions) == 4
    retry_verifications = [("B", "s1"), ("B", "s1")]
    assert set(retry_verifications) <= set(new_actions)
    assert len(set(new_actions + retry_verifications)) == 4
    assert sum(a[0] == "B" for a in new_actions) == 3
    # An intentional score redisclosure is a separate charged event per E01;
    # these two operations are receipt verification only, with no fresh disclosure.
    charged_disclosure_events = new_actions + [("B", "s1")]
    assert len(charged_disclosure_events) == 5
    assert len(set(charged_disclosure_events)) == 4  # n_unique_actions differs from q


def test_variance_units_scale_quadratically_and_do_not_create_population_intervals():
    scale = F(3, 2)
    scaled = tuple((scale * value, p) for value, p in LOW)
    assert variance(scaled) == F(9, 4)
    assert variance(mean_law(F(0), scaled, 2)) == F(9, 8)
    fields = {
        "conditional_seed_variance": {"value": F(9, 4), "unit": "u^2"},
        "conditional_block_mean_variance": {"value": F(9, 8), "unit": "u^2"},
        "gp_latent_std": None,
        "gp_predictive_std": None,
        "corpus_effect_se_or_interval": None,
    }
    assert fields["gp_latent_std"] is fields["corpus_effect_se_or_interval"] is None


def test_known_model_predictive_coverage_is_not_empirical_gp_calibration():
    # A declared discrete predictive law, not a fitted GP interval or corpus interval.
    law = ((F(-3), F(1, 20)), (F(-1), F(9, 20)), (F(1), F(9, 20)), (F(3), F(1, 20)))
    assert expectation(law) == 0
    assert variance(law) == F(9, 5)
    coverage = sum(p for value, p in law if F(-1) <= value <= F(1))
    assert coverage == F(9, 10)
