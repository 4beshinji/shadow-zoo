"""EI values against a positive-part normal-density integral, with a controlled GP.

The supplied posterior fixtures test acquisition arithmetic, not GP calibration or
population coverage. The real GP posterior matrix oracle belongs to D02-W01.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

import numpy as np
import pytest
from scipy.integrate import quad

from shadow_zoo import bayesian_search as search

COORDINATES = [[1.0], [0.25], [0.75], [0.0], [0.5], [0.4]]
REMAINING = [0, 2, 3, 5]
OBSERVATIONS = [{"candidate": 4, "mean": 0.25}, {"candidate": 1, "mean": 0.75}]
OPTIMIZER = {
    "initial_indices": [4, 1],
    "trial_count": 3,
    "transforms": ["linear"],
    "length_scale": [0.3],
    "signal_variance": 0.04,
    "noise_floor": 0.0001,
    "improvement_margin": 0.0,
}
DIRECTION = {
    "maximize": {"center": 0.5, "best": 0.75, "target": [-0.25, 0.25], "sign": 1},
    "minimize": {"center": -0.5, "best": -0.25, "target": [0.25, -0.25], "sign": -1},
}


def normal_improvement_integral(delta: float, std: float) -> float:
    """Integrate E[(delta + std Z)+] directly, without a normal CDF or EI formula."""
    if std == 0:
        return max(delta, 0.0)

    def integrand(z):
        return max(delta + std * z, 0.0) * math.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)

    options = {"epsabs": 1e-14, "epsrel": 2e-13, "limit": 200}
    if delta < 0:
        # The positive part is zero below this endpoint. A positive lower bound
        # remains safe for very large standardized negative improvements.
        return quad(integrand, -delta / std, math.inf, **options)[0]
    # A huge negative finite endpoint can make quadrature miss the normal mass.
    # These infinite half-lines retain that mass without truncating the density.
    return (
        quad(integrand, -math.inf, 0.0, **options)[0] + quad(integrand, 0.0, math.inf, **options)[0]
    )


@dataclass
class PosteriorCapture:
    """Test-only GP interactions; no production target centering is reproduced."""

    constructor: dict = field(default_factory=dict)
    fit_coordinates: np.ndarray | None = None
    fit_targets: np.ndarray | None = None
    prediction_coordinates: np.ndarray | None = None
    return_std: bool | None = None
    fit_calls: int = 0
    predict_calls: int = 0


def controlled_proposal(
    monkeypatch,
    direction: str,
    restored_means: list[float],
    stds: list[float],
    *,
    center: float,
    margin: float = 0.0,
    observations: list[dict] | None = None,
    optimizer: dict | None = None,
) -> tuple[dict, PosteriorCapture]:
    """Return declared restored means through a stub that returns mu minus literal c."""
    capture = PosteriorCapture()

    class FixedPosterior:
        def __init__(self, **kwargs):
            capture.constructor = kwargs

        def fit(self, coordinates, targets):
            capture.fit_calls += 1
            capture.fit_coordinates = np.array(coordinates, copy=True)
            capture.fit_targets = np.array(targets, copy=True)
            return self

        def predict(self, coordinates, *, return_std):
            capture.predict_calls += 1
            capture.prediction_coordinates = np.array(coordinates, copy=True)
            capture.return_std = return_std
            return np.array(restored_means, dtype=float) - center, np.array(stds, dtype=float)

    monkeypatch.setattr(search, "GaussianProcessRegressor", FixedPosterior)
    opt = copy.deepcopy(OPTIMIZER if optimizer is None else optimizer)
    opt["improvement_margin"] = margin
    result = search.propose(
        np.array(COORDINATES),
        copy.deepcopy(OBSERVATIONS if observations is None else observations),
        opt,
        direction,
    )
    return result, capture


def assert_capture(capture: PosteriorCapture, target, *, noise_floor=0.0001):
    """Check literal target and role/order contracts separately from the EI oracle."""
    assert capture.fit_calls == capture.predict_calls == 1
    np.testing.assert_array_equal(capture.fit_coordinates, [[0.5], [0.25]])
    np.testing.assert_allclose(
        capture.fit_targets, target, rtol=1e-14, atol=1e-15, err_msg="literal centered fit targets"
    )
    np.testing.assert_array_equal(capture.prediction_coordinates, [[1.0], [0.75], [0.0], [0.4]])
    assert capture.return_std is True
    assert set(capture.constructor) == {"kernel", "alpha", "optimizer", "normalize_y"}
    assert capture.constructor["alpha"] == noise_floor
    assert capture.constructor["optimizer"] is None
    assert capture.constructor["normalize_y"] is False


def assert_posterior(result: dict, means, stds, deltas):
    """Compare every returned EI value, not merely the selected candidate."""
    rows = result["posterior"]
    assert result["strategy"] == "gp_expected_improvement"
    assert [row["candidate"] for row in rows] == REMAINING
    np.testing.assert_allclose(
        [row["oriented_mean"] for row in rows],
        means,
        rtol=1e-14,
        atol=1e-15,
        err_msg="restored oriented means",
    )
    np.testing.assert_array_equal([row["std"] for row in rows], stds)
    expected = [normal_improvement_integral(d, s) for d, s in zip(deltas, stds, strict=True)]
    np.testing.assert_allclose(
        [row["expected_improvement"] for row in rows],
        expected,
        rtol=1e-10,
        atol=1e-12,
        err_msg="independent normal integral EI",
    )
    assert result["candidate"] == REMAINING[max(range(len(expected)), key=expected.__getitem__)]


@pytest.mark.parametrize("direction", ["maximize", "minimize"])
@pytest.mark.parametrize("delta", [-1.0, 0.0, 1.0])
@pytest.mark.parametrize("std", [0.0, 1e-8, 0.2])
@pytest.mark.parametrize("margin", [0.0, 0.1])
def test_ei_values_match_independent_normal_integral(monkeypatch, direction, delta, std, margin):
    literal = DIRECTION[direction]
    means = [literal["best"] + margin + delta] * 4
    stds = [std] * 4
    result, capture = controlled_proposal(
        monkeypatch,
        direction,
        means,
        stds,
        center=literal["center"],
        margin=margin,
    )
    assert_capture(capture, literal["target"])
    assert_posterior(result, means, stds, [delta] * 4)
    assert result["candidate"] == 0  # All EI values tie; declaration order wins.


@pytest.mark.parametrize("direction", ["maximize", "minimize"])
@pytest.mark.parametrize("delta,expected", [(-1.0, 0.0), (0.0, 0.0), (1.0, 1.0)])
def test_zero_variance_has_literal_positive_part(monkeypatch, direction, delta, expected):
    literal = DIRECTION[direction]
    means = [literal["best"] + delta] * 4
    result, capture = controlled_proposal(
        monkeypatch,
        direction,
        means,
        [0.0] * 4,
        center=literal["center"],
    )
    assert_capture(capture, literal["target"])
    assert [row["expected_improvement"] for row in result["posterior"]] == [expected] * 4


@pytest.mark.parametrize("direction", ["maximize", "minimize"])
@pytest.mark.parametrize("std", [1e-8, 0.2, 1.0])
def test_zero_delta_has_normal_half_moment(monkeypatch, direction, std):
    literal = DIRECTION[direction]
    result, capture = controlled_proposal(
        monkeypatch,
        direction,
        [literal["best"]] * 4,
        [std] * 4,
        center=literal["center"],
    )
    assert_capture(capture, literal["target"])
    expected = std / math.sqrt(2 * math.pi)
    np.testing.assert_allclose(
        [row["expected_improvement"] for row in result["posterior"]],
        [expected] * 4,
        rtol=1e-10,
        atol=1e-12,
    )


@pytest.mark.parametrize("direction", ["maximize", "minimize"])
@pytest.mark.parametrize("margin", [0.0, 0.1])
def test_raw_shift_changes_only_restored_mean(monkeypatch, direction, margin):
    literal = DIRECTION[direction]
    deltas, stds = [-1.0, 0.0, 0.1, 0.1], [0.0, 0.2, 0.05, 0.05]
    means = [literal["best"] + margin + d for d in deltas]
    before, first = controlled_proposal(
        monkeypatch,
        direction,
        means,
        stds,
        center=literal["center"],
        margin=margin,
    )
    shifted_observations = [{"candidate": 4, "mean": 0.95}, {"candidate": 1, "mean": 1.45}]
    shift = 0.7 if direction == "maximize" else -0.7
    shifted_center = 1.2 if direction == "maximize" else -1.2
    after_means = [m + shift for m in means]
    after, second = controlled_proposal(
        monkeypatch,
        direction,
        after_means,
        stds,
        center=shifted_center,
        margin=margin,
        observations=shifted_observations,
    )
    assert_capture(first, literal["target"])
    assert_capture(second, literal["target"])
    np.testing.assert_array_equal(first.fit_targets, second.fit_targets)
    assert_posterior(before, means, stds, deltas)
    assert_posterior(after, after_means, stds, deltas)
    np.testing.assert_allclose(
        [
            b["oriented_mean"] - a["oriented_mean"]
            for a, b in zip(before["posterior"], after["posterior"], strict=True)
        ],
        [shift] * 4,
        rtol=1e-14,
        atol=1e-15,
    )
    np.testing.assert_allclose(
        [r["expected_improvement"] for r in before["posterior"]],
        [r["expected_improvement"] for r in after["posterior"]],
        rtol=1e-10,
        atol=1e-12,
    )
    assert before["candidate"] == after["candidate"]


@pytest.mark.parametrize("direction", ["maximize", "minimize"])
@pytest.mark.parametrize("factor", [1e-8, 0.5, 2.0, 1e8])
def test_conditional_ei_positive_unit_scaling(monkeypatch, direction, factor):
    """Scale an already supplied posterior; actual GP matrix scaling is D02 scope."""
    literal = DIRECTION[direction]
    deltas, stds, margin = [-1.0, 0.0, 0.1, 0.1], [0.0, 0.2, 0.05, 0.05], 0.1
    means = [literal["best"] + margin + d for d in deltas]
    before, first = controlled_proposal(
        monkeypatch,
        direction,
        means,
        stds,
        center=literal["center"],
        margin=margin,
    )
    observations = [
        {"candidate": 4, "mean": 0.25 * factor},
        {"candidate": 1, "mean": 0.75 * factor},
    ]
    opt = copy.deepcopy(OPTIMIZER)
    opt["signal_variance"] *= factor**2
    opt["noise_floor"] *= factor**2
    scaled_means, scaled_stds = [m * factor for m in means], [s * factor for s in stds]
    after, second = controlled_proposal(
        monkeypatch,
        direction,
        scaled_means,
        scaled_stds,
        center=literal["center"] * factor,
        margin=margin * factor,
        observations=observations,
        optimizer=opt,
    )
    assert_capture(first, literal["target"])
    assert_capture(second, [x * factor for x in literal["target"]], noise_floor=0.0001 * factor**2)
    assert_posterior(before, means, stds, deltas)
    assert_posterior(after, scaled_means, scaled_stds, [d * factor for d in deltas])
    np.testing.assert_allclose(
        [r["expected_improvement"] for r in after["posterior"]],
        [r["expected_improvement"] * factor for r in before["posterior"]],
        rtol=1e-10,
        atol=1e-12,
    )
    assert before["candidate"] == after["candidate"]


@pytest.mark.parametrize("direction", ["maximize", "minimize"])
def test_distinct_ei_tie_preserves_remaining_declaration_order(monkeypatch, direction):
    literal = DIRECTION[direction]
    deltas, stds, margin = [-1.0, 0.0, 0.1, 0.1], [0.0, 0.2, 0.05, 0.05], 0.1
    means = [literal["best"] + margin + d for d in deltas]
    result, capture = controlled_proposal(
        monkeypatch,
        direction,
        means,
        stds,
        center=literal["center"],
        margin=margin,
    )
    assert_capture(capture, literal["target"])
    assert_posterior(result, means, stds, deltas)
    assert result["candidate"] == 3


# D02-W01: actual pinned GP, with an independent scalar covariance/linear solve.
D02_COORDINATES = {
    1: [[0.0], [1.0], [0.25], [0.75], [0.5], [0.125], [0.625], [0.875]],
    2: [[0.0, 0.0], [1.0, 1.0], [0.25, 0.8], [0.75, 0.2],
        [0.5, 0.5], [0.125, 0.4], [0.625, 0.9], [0.875, 0.1]],
}
D02_USED = {2: [0, 1], 3: [0, 1, 4], 4: [0, 1, 4, 2]}
D02_TARGETS = {2: [0.2, 0.8], 3: [0.2, 0.8, 0.5], 4: [0.2, 0.8, 0.5, 1.3]}
D02_LENGTH_SCALES = {1: [0.35], 2: [0.35, 0.65]}
D02_SETTINGS = [
    (count, dimensions, alpha, variance, direction)
    for count in (2, 3, 4)
    for dimensions in (1, 2)
    for alpha in (1e-6, 1e-2)
    for variance in (0.04, 1.0)
    for direction in ("maximize", "minimize")
]


def _d02_fixture(setting):
    count, dimensions, alpha, variance, direction = setting
    coordinates = copy.deepcopy(D02_COORDINATES[dimensions])
    observations = [
        {"candidate": i, "mean": mean, "repetition_std": 0.0}
        for i, mean in zip(D02_USED[count], D02_TARGETS[count], strict=True)
    ]
    optimizer = {
        "initial_indices": [0, 1], "trial_count": count + 1,
        "transforms": ["linear"] * dimensions,
        "length_scale": D02_LENGTH_SCALES[dimensions].copy(),
        "signal_variance": variance, "noise_floor": alpha, "improvement_margin": 0.03,
    }
    return coordinates, observations, optimizer, direction


def _d02_covariance(left, right, length_scale, variance):
    """Matérn 5/2 definition; no sklearn kernel or distance helper is used."""
    r2 = math.fsum(((a - b) / ell) ** 2 for a, b, ell in
                   zip(left, right, length_scale, strict=True))
    root = math.sqrt(5.0 * r2)
    return variance * (1.0 + root + 5.0 * r2 / 3.0) * math.exp(-root)


def _d02_solve(matrix, rhs):
    """Small independent partial-pivot elimination, not a GP/library solve call."""
    count = len(rhs)
    rows = [[float(x) for x in row] + [float(b)]
            for row, b in zip(matrix, rhs, strict=True)]
    for column in range(count):
        pivot = max(range(column, count), key=lambda i: abs(rows[i][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        assert rows[column][column] != 0.0
        for row in range(column + 1, count):
            multiplier = rows[row][column] / rows[column][column]
            for j in range(column, count + 1):
                rows[row][j] -= multiplier * rows[column][j]
    answer = [0.0] * count
    for i in reversed(range(count)):
        answer[i] = (rows[i][-1] - math.fsum(rows[i][j] * answer[j]
                                           for j in range(i + 1, count))) / rows[i][i]
    return answer


def _d02_direct_posterior(coordinates, observations, optimizer, direction):
    """Latent conditional Gaussian using only math/scalar lists for GP arithmetic."""
    used = [o["candidate"] for o in observations]
    remaining = [i for i in range(len(coordinates)) if i not in used]
    oriented = [(1 if direction == "maximize" else -1) * o["mean"] for o in observations]
    center = math.fsum(oriented) / len(oriented)
    length_scale = optimizer["length_scale"]
    variance, alpha = optimizer["signal_variance"], optimizer["noise_floor"]
    train = [coordinates[i] for i in used]
    matrix = [
        [_d02_covariance(x, z, length_scale, variance) + (alpha if i == j else 0.0)
         for j, z in enumerate(train)]
        for i, x in enumerate(train)
    ]
    coefficients = _d02_solve(matrix, [y - center for y in oriented])
    rows = []
    for candidate in remaining:
        cross = [_d02_covariance(coordinates[candidate], x, length_scale, variance)
                 for x in train]
        mean = center + math.fsum(k * b for k, b in zip(cross, coefficients, strict=True))
        solved_cross = _d02_solve(matrix, cross)
        latent_variance = variance - math.fsum(k * b for k, b in
                                               zip(cross, solved_cross, strict=True))
        # These separated, moderate fixtures must not exercise a variance clip.
        assert math.isfinite(latent_variance) and latent_variance > 0.0
        std = math.sqrt(latent_variance)
        delta = mean - max(oriented) - optimizer["improvement_margin"]
        ei = normal_improvement_integral(delta, std)
        rows.append({"candidate": candidate, "mean": mean, "variance": latent_variance,
                     "std": std, "ei": ei})
    return rows


def _d02_assert_real_proposal(fixture):
    coordinates, observations, optimizer, direction = fixture
    expected = _d02_direct_posterior(*fixture)
    result = search.propose(np.array(coordinates), copy.deepcopy(observations),
                            copy.deepcopy(optimizer), direction)
    assert result["strategy"] == "gp_expected_improvement"
    assert [r["candidate"] for r in result["posterior"]] == [r["candidate"] for r in expected]
    for row, oracle in zip(result["posterior"], expected, strict=True):
        np.testing.assert_allclose(row["oriented_mean"], oracle["mean"], atol=1e-12, rtol=1e-10)
        np.testing.assert_allclose(row["std"] ** 2, oracle["variance"], atol=1e-12, rtol=1e-10)
        np.testing.assert_allclose(row["std"], oracle["std"], atol=1e-12, rtol=1e-10)
        np.testing.assert_allclose(row["expected_improvement"], oracle["ei"],
                                   atol=1e-12, rtol=1e-10)
        # Adding alpha at prediction time is a different, noisy-observation variance.
        assert not math.isclose(row["std"] ** 2,
                                oracle["variance"] + optimizer["noise_floor"],
                                abs_tol=1e-12, rel_tol=1e-10)
    winner = max(expected, key=lambda row: row["ei"])["candidate"]
    assert result["candidate"] == winner
    return result


@pytest.mark.parametrize("setting", D02_SETTINGS)
def test_d02_actual_gp_matches_direct_latent_posterior(setting):
    _d02_assert_real_proposal(_d02_fixture(setting))


@pytest.mark.parametrize("setting", D02_SETTINGS)
@pytest.mark.parametrize("factor", [0.5, 2.0])
def test_d02_actual_gp_positive_unit_scaling(setting, factor):
    fixture = _d02_fixture(setting)
    before = _d02_assert_real_proposal(fixture)
    scaled = copy.deepcopy(fixture)
    for observation in scaled[1]:
        observation["mean"] *= factor
    scaled[2]["improvement_margin"] *= factor
    scaled[2]["signal_variance"] *= factor**2
    scaled[2]["noise_floor"] *= factor**2
    after = _d02_assert_real_proposal(scaled)
    assert before["candidate"] == after["candidate"]
    for a, b in zip(before["posterior"], after["posterior"], strict=True):
        for metric in ("oriented_mean", "std", "expected_improvement"):
            np.testing.assert_allclose(b[metric], a[metric] * factor, atol=1e-12, rtol=1e-10)
        np.testing.assert_allclose(b["std"] ** 2, a["std"] ** 2 * factor**2,
                                   atol=1e-12, rtol=1e-10)


@pytest.mark.parametrize("setting", D02_SETTINGS)
def test_d02_repetition_std_is_not_gp_noise(setting):
    fixture = _d02_fixture(setting)
    before = _d02_assert_real_proposal(fixture)
    changed = copy.deepcopy(fixture)
    for i, observation in enumerate(changed[1]):
        observation["repetition_std"] = 10.0 + i
    after = _d02_assert_real_proposal(changed)
    assert after == before


@pytest.mark.parametrize("setting", D02_SETTINGS)
def test_d02_actual_gp_centers_without_scale_normalization(setting):
    fixture = _d02_fixture(setting)
    before = _d02_assert_real_proposal(fixture)
    shifted = copy.deepcopy(fixture)
    for observation in shifted[1]:
        observation["mean"] += 4.0
    after = _d02_assert_real_proposal(shifted)
    signed_shift = 4.0 if fixture[3] == "maximize" else -4.0
    assert before["candidate"] == after["candidate"]
    for a, b in zip(before["posterior"], after["posterior"], strict=True):
        np.testing.assert_allclose(b["oriented_mean"], a["oriented_mean"] + signed_shift,
                                   atol=1e-12, rtol=1e-10)
        for metric in ("std", "expected_improvement"):
            np.testing.assert_allclose(b[metric], a[metric], atol=1e-12, rtol=1e-10)


# D03-W01: independent Decimal expectations; retain all D01/D02 prefix bytes and AST.
@pytest.mark.parametrize("transform,values", [
    ("linear", [2, 4, 8]), ("log", [1, 10, 100]),
])
@pytest.mark.parametrize("order", [(0, 1, 2), (2, 0, 1)])
def test_d03_coordinate_matches_decimal_ratio_and_exponent_oracles(transform, values, order):
    from decimal import Decimal, localcontext

    from .test_bayesian_search import d03_coordinate_config

    declared = [values[i] for i in order]
    config = d03_coordinate_config(declared, transform)
    development, confirmation, coordinate = search.validate_config(config)
    # Linear expectations are exact rational differences. Log expectations use
    # log(10**k) = k*log(10), so the common log(10) factor cancels analytically.
    with localcontext() as context:
        context.prec = 60
        if transform == "linear":
            expected_in_value_order = [Decimal(0), Decimal(2) / Decimal(6), Decimal(1)]
        else:
            assert values == [10**k for k in (0, 1, 2)]
            expected_in_value_order = [Decimal(0), Decimal(1) / Decimal(2), Decimal(1)]
        expected = [[float(expected_in_value_order[i])] for i in order]
    np.testing.assert_allclose(coordinate, expected, rtol=0, atol=1e-14)
    assert coordinate.shape == (3, 1)
    assert np.isfinite(coordinate).all()
    np.testing.assert_array_equal(coordinate.min(axis=0), [0])
    np.testing.assert_array_equal(coordinate.max(axis=0), [1])
    assert len(np.unique(coordinate, axis=0)) == len(declared)
    assert [candidate["values"] for candidate in development] == [[v] for v in declared]
    assert [candidate["values"] for candidate in confirmation] == [[v] for v in declared]
    # Matrix repetitions remain one candidate each, in the declared order.
    for candidate, value in zip(development, declared, strict=True):
        assert [cell["parameter_values"] for cell in candidate["cells"]] == [[value]]
        assert [cell["partition_seed"] for cell in candidate["cells"]] == [71]
        assert [cell["processing_seed"] for cell in candidate["cells"]] == [81]
    assert config["development"]["parameters"] == config["confirmation"]["parameters"]
