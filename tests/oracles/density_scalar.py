"""Small scalar density oracles, independent of production and array libraries.

These fixtures evaluate kernel sums directly, including an explicitly supplied
2D covariance. They do not estimate covariance, choose bandwidths, fit encoders,
rank scores, or reproduce an original research pipeline.
"""

from __future__ import annotations

import math
from decimal import Decimal, localcontext

# 100 decimal places; truncation contributes far below the 90-digit oracle budget.
_PI = Decimal(
    "3.1415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679"
)


def squared_distance(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    """Euclidean squared distance using only scalar arithmetic."""
    if len(left) != len(right):
        raise ValueError("Mismatched dimensions")
    return math.fsum((a - b) ** 2 for a, b in zip(left, right, strict=True))


def isotropic_density(
    query: tuple[float, ...], reference: tuple[tuple[float, ...], ...], bandwidth: float
) -> float:
    """Direct finite Gaussian mixture, intended for ordinary small fixtures."""
    if not reference or bandwidth <= 0:
        raise ValueError("Positive bandwidth and nonempty reference required")
    kernels = [
        math.exp(-squared_distance(query, row) / (2 * bandwidth**2)) for row in reference
    ]
    normalizer = len(reference) * (math.sqrt(2 * math.pi) * bandwidth) ** len(query)
    return math.fsum(kernels) / normalizer


def isotropic_log_density(
    query: tuple[float, ...], reference: tuple[tuple[float, ...], ...], bandwidth: float
) -> float:
    """Log of the direct density, without logsumexp or a density floor."""
    return math.log(isotropic_density(query, reference, bandwidth))


def covariance_density_2d(
    query: tuple[float, float],
    reference: tuple[tuple[float, float], ...],
    covariance: tuple[tuple[float, float], tuple[float, float]],
) -> float:
    """Direct 2D Gaussian mixture with explicit determinant and inverse."""
    (a, b), (c, d) = covariance
    determinant = a * d - b * c
    if b != c or a <= 0 or determinant <= 0 or not reference:
        raise ValueError("Positive-definite symmetric covariance required")
    kernels = []
    for x, y in reference:
        u, v = query[0] - x, query[1] - y
        quadratic = (d * u * u - (b + c) * u * v + a * v * v) / determinant
        kernels.append(math.exp(-quadratic / 2) / (2 * math.pi * math.sqrt(determinant)))
    return math.fsum(kernels) / len(reference)


def add_one_log_ratios(
    reference: tuple[tuple[float, ...], ...],
    release: tuple[tuple[float, ...], ...],
    queries: tuple[tuple[float, ...], ...],
    neighbors: tuple[int, ...],
    bandwidth: float,
) -> dict[int, list[float]]:
    """Refit the literal R+[q] mixture at each selected release point.

    Distance ties use encoded feature tuple order. Query rows are evaluated in
    their supplied order; duplicate query rows are retained. No logaddexp or
    production add-one identity is used to derive the expected values.
    """
    if not neighbors or min(neighbors) < 1 or max(neighbors) > len(release):
        raise ValueError("Invalid neighborhood")
    result: dict[int, list[float]] = {k: [] for k in neighbors}
    for query in queries:
        selected = sorted(release, key=lambda row: (squared_distance(query, row), row))
        for k in neighbors:
            changes = [
                math.log(isotropic_density(row, reference + (query,), bandwidth))
                - math.log(isotropic_density(row, reference, bandwidth))
                for row in selected[:k]
            ]
            result[k].append(math.fsum(changes))
    return result


def decimal_log_density(
    query: tuple[int, ...], reference: tuple[tuple[int, ...], ...], bandwidth: int = 1
) -> Decimal:
    """90-digit direct mixture for integer fixtures below float density range.

    A wide exponent range keeps exp(-2_000_000) representable. Decimal.ln is
    applied to the density sum itself, rather than a floating logsumexp identity.
    """
    with localcontext() as ctx:
        ctx.prec = 90
        ctx.Emin = -999_999_999
        ctx.Emax = 999_999_999
        h = Decimal(bandwidth)
        normalizer = (2 * _PI).sqrt() ** len(query) * h ** len(query)
        kernels = []
        for row in reference:
            distance = sum(
                (Decimal(a) - Decimal(b)) ** 2 for a, b in zip(query, row, strict=True)
            )
            kernels.append((-distance / (2 * h * h)).exp())
        density = sum(kernels) / Decimal(len(reference)) / normalizer
        return density.ln()


def decimal_add_one_log_ratio(
    point: tuple[int, ...], reference: tuple[tuple[int, ...], ...], bandwidth: int = 1
) -> Decimal:
    """High-precision literal add-one ratio for the point being added."""
    with localcontext() as ctx:
        ctx.prec = 90
        return (decimal_log_density(point, reference + (point,), bandwidth)
                - decimal_log_density(point, reference, bandwidth))


# J10-W01 v1 extends the retained G07 section above. These additional scalar
# fixtures explicitly calculate a 1D Scott variance and midranks; they do not fit
# encoders or reproduce a paper pipeline. Production calls remain in test modules.
def j10_density_1d(point: float, reference: tuple[float, ...], variance: float) -> float:
    """Finite direct Gaussian mixture with an explicitly supplied kernel variance."""
    if not reference or variance <= 0:
        raise ValueError("Positive variance and nonempty reference required")
    return math.fsum(math.exp(-(point - x) ** 2 / (2 * variance)) for x in reference) / (
        len(reference) * math.sqrt(2 * math.pi * variance)
    )


def j10_scott_variance_1d(reference: tuple[float, ...]) -> float:
    """Unbiased scalar sample variance times Scott's n**(-2/5), not a fit call."""
    n = len(reference)
    if n < 2:
        raise ValueError("Scott fixture requires at least two reference rows")
    mean = math.fsum(reference) / n
    variance = math.fsum((x - mean) ** 2 for x in reference) / (n - 1)
    if variance <= 0:
        raise ValueError("Scott fixture requires positive sample variance")
    return variance * n ** (-2 / 5)


def j10_log_ratio_1d(
    point: float,
    release: tuple[float, ...],
    reference: tuple[float, ...],
    release_variance: float,
    reference_variance: float,
    floor: float = 0.0,
) -> float:
    """Log of direct numerator density divided by denominator density plus floor."""
    if floor < 0:
        raise ValueError("Nonnegative denominator floor required")
    return math.log(j10_density_1d(point, release, release_variance)) - math.log(
        j10_density_1d(point, reference, reference_variance) + floor
    )


def j10_midranks(values: tuple[float, ...], *, extra_denominator: int = 1) -> list[float]:
    """Explicit pairwise average ranks, separately normalized by N or N+1."""
    if not values or extra_denominator not in (0, 1) or not all(map(math.isfinite, values)):
        raise ValueError("Finite nonempty ranks and N/N+1 normalization required")
    n = len(values)
    return [
        (sum(x < value for x in values) + (sum(x == value for x in values) + 1) / 2)
        / (n + extra_denominator)
        for value in values
    ]


def j10_decimal_log_ratio_1d(
    point: str,
    release: tuple[str, ...],
    reference: tuple[str, ...],
    release_variance: str,
    reference_variance: str,
    floor: str = "0",
    *,
    precision: int = 60,
) -> Decimal:
    """Direct Decimal mixtures with an explicit precision and wide exponent range.

    Inputs are decimal strings. Precision 20..80 leaves at least 20 guard digits
    in the retained 100-place pi constant. The whole ratio uses one context;
    no float density, logsumexp or subtraction of separately rounded logs enters.
    """
    if not 20 <= precision <= 80:
        raise ValueError("Decimal fixture precision must be between 20 and 80")
    with localcontext() as ctx:
        ctx.prec = precision
        ctx.Emin, ctx.Emax = -999_999_999, 999_999_999
        q, epsilon = Decimal(point), Decimal(floor)
        if not epsilon.is_finite() or epsilon < 0:
            raise ValueError("Nonnegative finite floor required")

        def density(rows: tuple[str, ...], supplied_variance: str) -> Decimal:
            variance = Decimal(supplied_variance)
            if not rows or not variance.is_finite() or variance <= 0:
                raise ValueError("Positive finite variance and nonempty reference required")
            kernels = [(-(q - Decimal(x)) ** 2 / (2 * variance)).exp() for x in rows]
            return sum(kernels) / (Decimal(len(rows)) * (2 * _PI * variance).sqrt())

        return density(release, release_variance).ln() - (
            density(reference, reference_variance) + epsilon
        ).ln()
