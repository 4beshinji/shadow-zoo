"""Independent Gaussian laws and explicit theorem assumptions; no attack training."""

import math
import struct
from fractions import Fraction
from statistics import NormalDist

import pytest

SIGMAS = (0.5, 1.0, 2.0)
WINDOW = {"r": 0.5, "a": 1.0, "b": 2.0}
INTEGRATION_INTERVALS = 4096
TOLERANCE = 1e-10


def _window_probability(x, r, sigma):
    if sigma <= 0:
        raise ValueError("Positive sigma required; zero is a separate limit")
    normal = NormalDist()
    return normal.cdf((r - x) / sigma) - normal.cdf((-r - x) / sigma)


def _integrated_probability(x, r, sigma):
    # Composite Simpson integration of the density over [-r,r], not a CDF call.
    n = INTEGRATION_INTERVALS
    step = 2 * r / n

    def density(y):
        return math.exp(-(((y - x) / sigma) ** 2) / 2) / (sigma * math.sqrt(2 * math.pi))

    weighted = density(-r) + density(r)
    weighted += sum((4 if i % 2 else 2) * density(-r + i * step) for i in range(1, n))
    return weighted * step / 3


def _binary_pair_auc(positive_probability, negative_probability):
    p, q = positive_probability, negative_probability
    # Probability(score1>score0) + half the tie probability.
    return p * (1 - q) + (p * q + (1 - p) * (1 - q)) / 2


@pytest.mark.parametrize("sigma", SIGMAS)
def test_fixed_window_cdf_independent_integral_and_binary_auc(sigma):
    r, a, b = WINDOW["r"], WINDOW["a"], WINDOW["b"]
    pa, pb = [_window_probability(x, r, sigma) for x in (a, b)]
    for x, probability in ((a, pa), (b, pb)):
        assert probability == pytest.approx(
            _integrated_probability(x, r, sigma), abs=TOLERANCE, rel=0
        )
    assert pa > pb > 0
    assert _binary_pair_auc(pa, pb) == pytest.approx(0.5 + (pa - pb) / 2, abs=1e-15, rel=0)
    assert _binary_pair_auc(pa, pa) == pytest.approx(0.5, abs=1e-15, rel=0)


def test_window_extreme_limits_and_outside_condition_example():
    for sigma in (1e-5, 1e5):
        pa, pb = [_window_probability(x, 0.5, sigma) for x in (1, 2)]
        assert abs(pa - pb) < 1e-10
    # Outside r<a: a=1<r=2<b=3, the small-noise advantage tends to one.
    assert _window_probability(1, 2, 1e-5) == 1
    assert _window_probability(3, 2, 1e-5) == 0
    # Strict deterministic window at x=r excludes the endpoint, but its limit is half.
    assert not abs(2) < 2
    assert _window_probability(2, 2, 1e-5) == 0.5
    with pytest.raises(ValueError):
        _window_probability(1, 0.5, 0)


def test_location_discrimination_and_zero_noise_limits():
    delta = 2.0
    values = [NormalDist().cdf(delta / (math.sqrt(2) * sigma)) for sigma in SIGMAS]
    assert values[0] > values[1] > values[2] > 0.5
    # Delta>0 has sigma-down-to-zero limit one; equal positions have AUC one half.
    assert NormalDist().cdf(delta / (math.sqrt(2) * 1e-5)) == 1
    assert NormalDist().cdf(0) == 0.5
    assert NormalDist().cdf(delta / (math.sqrt(2) * 1e8)) == pytest.approx(0.5, abs=1e-8, rel=0)


def test_truth_common_gaussian_kernel_variance_identity():
    # This verifies the algebra, not independence from numerical draws.
    for low, high in ((0, 1), (1, 2), (2, 2)):
        added_variance = Fraction(high**2 - low**2)
        assert added_variance >= 0
        assert Fraction(low**2) + added_variance == high**2
    assumptions = {"Z_independent_of_joint_T_R_V": True, "randomized_attacks_allowed": True}
    assert all(assumptions.values())


def test_correlated_counterexample_is_outside_the_common_kernel_theorem():
    # V is constant. T is independent of Z, but R=(2T-1)Z is not jointly independent of Z.
    for z in (-2.0, -0.25, 0.25, 2.0):
        assert (2 * 0 - 1) * z + z == 0
        assert (2 * 1 - 1) * z + z == 2 * z != 0
    # At sigma0, R|-T are +/-standard Gaussian, hence equal laws, not equal trajectories.
    assert "joint" not in {"T_independent_of_Z_only"}
    # Input rounding: binary32 ties-to-even, then binary64 multiplication, not all-f32 math.
    z_real_nonzero = Fraction(1, 2**150)
    z_float32 = struct.unpack("f", struct.pack("f", float(z_real_nonzero)))[0]
    assert z_real_nonzero != 0 and z_float32 == 0
    assert 2 * z_float32 == 0
    true_double_rounded_once = struct.unpack("f", struct.pack("f", float(2 * z_real_nonzero)))[0]
    assert true_double_rounded_once == 2**-149 != 0
    # A tolerance rule is another classifier, with nonzero observations assigned to zero.
    z, tolerance = 0.01, 0.1
    assert 2 * z != 0 and abs(2 * z) <= tolerance
