"""Independent dense one-hot/distance/KDE geometry; no learned-level fabrication."""

import math

import numpy as np
import pandas as pd
import pytest

from shadow_zoo.contracts import TableSchema
from shadow_zoo.tabular import encode, gaussian_log_density, local_influence

BANDWIDTH = 0.75
PADDING_DIMENSIONS = 5
TOLERANCE = 1e-12


def _squared_distance(left, right):
    return sum((a - b) ** 2 for a, b in zip(left, right))


def _log_density(query, reference, bandwidth):
    terms = [-_squared_distance(query, row) / (2 * bandwidth**2) for row in reference]
    largest = max(terms)
    return (
        largest
        + math.log(sum(math.exp(x - largest) for x in terms))
        - math.log(len(reference))
        - len(query) * math.log(bandwidth * math.sqrt(2 * math.pi))
    )


def _local_expected(background, release, query, k, bandwidth):
    selected = sorted(release, key=lambda row: (_squared_distance(query, row), tuple(row)))[:k]
    normalizer = len(query) * math.log(bandwidth * math.sqrt(2 * math.pi))
    changes = []
    for row in selected:
        log_ratio = -_squared_distance(query, row) / (2 * bandwidth**2) - normalizer
        log_ratio -= _log_density(row, background, bandwidth)
        changes.append(math.log((len(background) + math.exp(log_ratio)) / (len(background) + 1)))
    return sum(changes)


def test_background_sd_onehot_unknown_and_pairwise_oracle():
    background = pd.DataFrame({"x": [0.0, 2.0], "c": ["A", "B"], "d": ["X", "Y"]})
    frame = pd.DataFrame(
        {"x": [0.0, 2.0, 3.0, 4.0], "c": ["A", "B", "U", "V"], "d": ["X", "Y", "U", "V"]}
    )
    schema = TableSchema(("x", "c", "d"), ("x",), ("c", "d"))
    actual = encode(background, [frame], schema, schema.columns)[0]
    expected = np.array(
        [
            [-1, 1, 0, 0, 1, 0, 0],
            [1, 0, 1, 0, 0, 1, 0],
            [2, 0, 0, 1, 0, 0, 1],
            [3, 0, 0, 1, 0, 0, 1],
        ],
        dtype=float,
    )
    np.testing.assert_array_equal(actual, expected)
    for i in range(4):
        for j in range(4):
            numeric = (frame.x[i] - frame.x[j]) ** 2  # B mean1, ddof0 SD1.
            mismatch = sum(
                expected[i, start : start + 3].tolist() != expected[j, start : start + 3].tolist()
                for start in (1, 4)
            )
            assert _squared_distance(actual[i], actual[j]) == numeric + 2 * mismatch
    assert _squared_distance(actual[2, 1:], actual[3, 1:]) == 0  # Unknown-unknown.
    assert _squared_distance(actual[0, 1:4], actual[2, 1:4]) == 2  # Known-unknown.


def test_numeric_scale_and_ten_category_mismatches_are_separate_causes():
    names = tuple(f"c{i}" for i in range(10))
    background = pd.DataFrame({"x": [0.0, 2.0], **{c: ["A", "B"] for c in names}})
    frame = pd.DataFrame({"x": [0.0, 0.0, 100.0], **{c: ["A", "B", "A"] for c in names}})
    schema = TableSchema(("x", *names), ("x",), names)
    encoded = encode(background, [frame], schema, schema.columns)[0]
    assert _squared_distance(encoded[0], encoded[1]) == 20
    assert _squared_distance(encoded[0], encoded[2]) == 10000
    # Constant-background SD fallback is one, not a fitted zero or query-dependent scale.
    constant_schema = TableSchema(("x",), ("x",), ())
    actual = encode(
        pd.DataFrame({"x": [5.0, 5.0]}),
        [pd.DataFrame({"x": [5.0, 105.0]})],
        constant_schema,
        ("x",),
    )[0]
    np.testing.assert_array_equal(actual, [[0.0], [100.0]])


@pytest.mark.parametrize("padding", (0, PADDING_DIMENSIONS))
def test_fixed_bandwidth_zero_padding_cancels_in_ratio_and_local_influence(padding):
    b0, s0, q0 = [[0.0], [2.0]], [[0.5], [1.5]], [[0.0], [1.0], [3.0]]
    background, release, query = [
        np.array([row + [0.0] * padding for row in rows]) for rows in (b0, s0, q0)
    ]
    ratio = gaussian_log_density(query, release, BANDWIDTH) - gaussian_log_density(
        query, background, BANDWIDTH
    )
    expected = [_log_density(q, s0, BANDWIDTH) - _log_density(q, b0, BANDWIDTH) for q in q0]
    np.testing.assert_allclose(ratio, expected, atol=TOLERANCE, rtol=TOLERANCE)
    local = local_influence(background, release, query, (1, 2), BANDWIDTH)
    for k in (1, 2):
        expected = [_local_expected(b0, s0, q, k, BANDWIDTH) for q in q0]
        np.testing.assert_allclose(local[k], expected, atol=TOLERANCE, rtol=TOLERANCE)
    for i in range(len(query)):
        for j in range(len(release)):
            assert _squared_distance(query[i], release[j]) == _squared_distance(q0[i], s0[j])


def test_dimension_dependent_bandwidth_is_a_separate_change():
    background = np.array([[0.0], [2.0]])
    release = np.array([[0.5], [1.5]])
    query = [[0.0], [1.0], [3.0]]
    results = []
    for dimension in (1, 6):
        h = (2 * (dimension + 2) / 4) ** (-1 / (dimension + 4))
        assert h == pytest.approx(
            1.5 ** (-0.2) if dimension == 1 else 4 ** (-0.1), abs=TOLERANCE, rel=0
        )

        def pad(rows):
            return np.pad(np.asarray(rows), ((0, 0), (0, dimension - 1)))

        actual = local_influence(pad(background), pad(release), pad(query), (1,), h)[1]
        expected = [_local_expected(background.tolist(), release.tolist(), q, 1, h) for q in query]
        np.testing.assert_allclose(actual, expected, atol=TOLERANCE, rtol=TOLERANCE)
        results.append(actual)
    assert np.any(np.abs(results[0] - results[1]) > 1e-6)


def test_dense_payload_byte_accounting_is_not_a_peak_rss_measurement():
    n, dimension = 7, 11
    array = np.zeros((n, dimension), dtype=np.float64)
    assert array.nbytes == 8 * n * dimension == 616
