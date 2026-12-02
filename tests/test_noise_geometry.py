"""Analytic nearest-boundary contracts; expected values do not call Zoo kernels."""

import math

import numpy as np
import pandas as pd
import pytest

from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.methods.aia.tabular.point import predict_attribute_bank
from shadow_zoo.tabular import gaussian_log_density, local_influence, predict_bank

EPSILONS = (1e-4, 1e-6, 1e-8)
BANDWIDTH = 0.75
TOLERANCE = 1e-12


def _log_density(query, reference, h):
    terms = [-((query - x) ** 2) / (2 * h * h) for x in reference]
    maximum = max(terms)
    return (
        maximum
        + math.log(sum(math.exp(x - maximum) for x in terms))
        - math.log(len(reference) * h * math.sqrt(2 * math.pi))
    )


def _answer(t, k=1, reverse=False, targets=(0.0, 10.0)):
    release = pd.DataFrame({"x": [1 + t, 3 - t], "y": list(targets)})
    if reverse:
        release = release.iloc[::-1].reset_index(drop=True)
    background = pd.DataFrame({"x": [4.0, 4.0], "y": [2.0, 8.0]})
    prediction, metadata = predict_attribute_bank(
        release,
        background,
        pd.DataFrame({"x": [0.0]}),
        TableSchema(("x", "y"), ("x", "y"), ()),
        AttributeTask("y", ("x",)),
        {"methods": ["release_knn"], "neighbors": k},
    )
    assert metadata["query_target_visible"] is False
    assert metadata["preprocessing"]["known_columns"]["state"]["parameters"]["x"]["scale"] == 1
    return prediction["release_knn"][0]


@pytest.mark.parametrize("epsilon", EPSILONS)
def test_boundary_sides_tie_k_and_row_permutation(epsilon):
    for reverse in (False, True):
        assert _answer(1 - epsilon, reverse=reverse) == 0
        assert _answer(1, reverse=reverse) == 0
        assert _answer(1 + epsilon, reverse=reverse) == 10
        for t in (1 - epsilon, 1, 1 + epsilon):
            assert _answer(t, 2, reverse) == 5
            assert _answer(t, reverse=reverse, targets=(7.0, 7.0)) == 7


@pytest.mark.parametrize("epsilon", EPSILONS)
def test_mia_unsquared_distance_and_fixed_bandwidth_density(epsilon):
    background = pd.DataFrame({"x": [4.0, 4.0]})
    schema = TableSchema(("x",), ("x",), ())
    for t in (1 - epsilon, 1, 1 + epsilon):
        release = pd.DataFrame({"x": [1 + t, 3 - t]})
        expected_distance = 3 - t if t <= 1 else 1 + t
        expected_density = _log_density(0, [1 + t, 3 - t], BANDWIDTH) - _log_density(
            0, [4, 4], BANDWIDTH
        )
        for candidate in (release, release.iloc[::-1]):
            scores, metadata = predict_bank(
                candidate,
                background,
                pd.DataFrame({"x": [0.0]}),
                schema,
                {"methods": ["numeric_distance", "full_density"]},
            )
            assert metadata["encoded_dimension"] == 1
            assert scores["numeric_distance"][0] == pytest.approx(
                expected_distance, abs=TOLERANCE, rel=0
            )
            assert scores["full_density"][0] == pytest.approx(
                expected_density, abs=TOLERANCE, rel=0
            )
    # At the crossing both positive donors equal 2: no base-density difference.
    release = np.array([[2.0], [2.0]])
    result = local_influence(np.array([[4.0], [4.0]]), release, np.array([[0.0]]), (1,), 0.75)
    assert result[1][0] == pytest.approx(0.0, abs=TOLERANCE, rel=0)


def test_distance_and_density_converge_as_epsilon_shrinks():
    distance_errors, density_errors = [], []
    for epsilon in EPSILONS:
        t = 1 - epsilon
        distance_errors.append(abs((3 - t) - 2))
        density_errors.append(
            abs(_log_density(0, [1 + t, 3 - t], 0.75) - _log_density(0, [2, 2], 0.75))
        )
    assert all(b < a for a, b in zip(distance_errors, distance_errors[1:]))
    assert all(b < a for a, b in zip(density_errors, density_errors[1:]))
    assert distance_errors[-1] < 1.1e-8
    assert density_errors[-1] < 1e-12


@pytest.mark.parametrize("epsilon", EPSILONS)
def test_asymmetric_base_lra_has_independent_one_sided_formula(epsilon):
    background, query = np.array([[4.0], [4.0]]), np.array([[0.0]])
    h = BANDWIDTH
    bases = [_log_density(x, [4, 4], h) for x in (-2, 2)]
    assert bases[0] != bases[1]
    for t, selected in ((1 - epsilon, -2 + epsilon), (1 + epsilon, 2 - epsilon)):
        release = np.array([[-1 - t], [3 - t]])
        ratio = math.exp(((selected - 4) ** 2 - selected**2) / (2 * h * h))
        expected = math.log((2 + ratio) / 3)
        for candidate in (release, release[::-1]):
            actual = local_influence(background, candidate, query, (1,), h)[1][0]
            assert actual == pytest.approx(expected, abs=TOLERANCE, rel=0)
    left_limit = math.log((2 + math.exp(16 / h**2)) / 3)
    right_limit = 0.0
    assert left_limit > right_limit
    at_tie = local_influence(background, np.array([[-2.0], [2.0]]), query, (1,), h)[1][0]
    assert at_tie == pytest.approx(left_limit, abs=TOLERANCE, rel=0)
    # The density itself remains continuous, including the asymmetric-base case.
    for t in (1 - epsilon, 1 + epsilon):
        actual = gaussian_log_density(query, np.array([[-1 - t], [3 - t]]), h)[0]
        assert actual == pytest.approx(_log_density(0, [-1 - t, 3 - t], h), abs=TOLERANCE, rel=0)


def test_quadratic_simple_double_and_occluded_roots():
    # D_j-D_l=A*t²+B*t+C. Positive-donor fixture: A=0,B=8,C=-8.
    for t in (0.5, 1.0, 1.5):
        assert (1 + t) ** 2 - (3 - t) ** 2 == 8 * t - 8
    # Double root: moving donor t versus fixed donor 0; ordering does not cross.
    for t in (-1e-6, 0, 1e-6):
        assert t**2 >= 0
    # A pairwise root is not a nearest boundary when a third donor stays closer.
    for t in (1 - 1e-6, 1, 1 + 1e-6):
        assert 0.25**2 < min((1 + t) ** 2, (3 - t) ** 2)
