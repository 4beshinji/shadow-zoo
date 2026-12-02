"""Schema-general bootstrap indices and linear percentile arithmetic.

Zoo-original finite calculation specification; evaluator identities and claims
belong to callers. A copy position distinguishes repeated draws of one source.
"""

from __future__ import annotations

import hashlib
import itertools
import math
from fractions import Fraction

import numpy as np


def bootstrap_indices(
    cluster_count: int,
    *,
    draws: int,
    seed: int,
    mode: str = "random",
    max_index_cells: int = 2_000_000,
) -> np.ndarray:
    """Return one shared (draw, copy-position) int64 matrix.

    Exhaustive mode enumerates every ordered length-P sample from P clusters;
    draws remains the requested random budget and does not truncate enumeration.
    The allocation guard bounds this invocation, not available research methods.
    """
    for name, value, lower in (
        ("cluster_count", cluster_count, 0),
        ("draws", draws, 1),
        ("seed", seed, 0),
        ("max_index_cells", max_index_cells, 1),
    ):
        if type(value) is not int or value < lower:
            raise ValueError(f"{name} must be an integer >= {lower}")
    if mode not in ("random", "exhaustive"):
        raise ValueError("Unsupported resampling mode")
    if cluster_count == 0:
        return np.empty((0, 0), dtype=np.int64)
    count = draws
    if mode == "exhaustive":
        # Bound exponentiation as well as allocation for untrusted large counts.
        count = 1
        for _ in range(cluster_count):
            count *= cluster_count
            if count * cluster_count > max_index_cells:
                raise ValueError("Requested index matrix exceeds allocation budget")
    if count * cluster_count > max_index_cells:
        raise ValueError("Requested index matrix exceeds allocation budget")
    if mode == "exhaustive":
        return np.fromiter(
            itertools.chain.from_iterable(
                itertools.product(range(cluster_count), repeat=cluster_count)
            ),
            dtype=np.int64,
            count=count * cluster_count,
        ).reshape(count, cluster_count)
    return np.random.Generator(np.random.PCG64(seed)).integers(
        0,
        cluster_count,
        (draws, cluster_count),
        dtype=np.int64,
    )


def index_matrix_sha256(indices: np.ndarray) -> str:
    """Hash shape and canonical little-endian signed int64 row-major bytes."""
    if indices.ndim != 2 or indices.dtype.kind not in "iu":
        raise ValueError("A two-dimensional integer matrix is required")
    header = f"zoo-index-v1:{indices.shape[0]}:{indices.shape[1]}:<i8:C\n".encode()
    return hashlib.sha256(header + indices.astype("<i8", copy=False).tobytes(order="C")).hexdigest()


def copy_instance_ids(index_row: np.ndarray) -> list[dict]:
    """Retain source indices and distinct occurrence positions within a draw."""
    if index_row.ndim != 1 or index_row.dtype.kind not in "iu" or np.any(index_row < 0):
        raise ValueError("A nonnegative one-dimensional integer index row is required")
    return [{"source_index": int(source), "copy_instance": i} for i, source in enumerate(index_row)]


def finite_mean(values: list[float]) -> float:
    """Compute a finite mean, preserving subnormals and representable extremes.

    fsum preserves tiny identical values before division. If the finite sum is
    outside float range, exact rational arithmetic avoids overflowing a mean
    that must lie between finite input extrema.
    """
    if not values or any(not math.isfinite(v) for v in values):
        raise ValueError("Nonempty finite values required")
    try:
        result = math.fsum(values) / len(values)
    except OverflowError:
        result = float(sum((Fraction(v) for v in values), Fraction()) / len(values))
    if not math.isfinite(result):
        raise ValueError("Nonfinite intermediate mean")
    return result


def percentile_interval(samples: list[float], confidence: float) -> list[float]:
    """Linear sample quantiles at (1-confidence)/2 and its complement."""
    if type(confidence) not in (float, int) or not 0 < confidence < 1:
        raise ValueError("Finite confidence strictly between zero and one required")
    if not samples or any(not math.isfinite(v) for v in samples):
        raise ValueError("Nonempty finite replicates required")
    ordered = sorted(samples)

    def quantile(q: float) -> float:
        position = (len(ordered) - 1) * q
        low = math.floor(position)
        high = math.ceil(position)
        fraction = position - low
        # Round the weighted sum once, retaining subnormal interpolation.
        weight = Fraction(fraction)
        return float((1 - weight) * Fraction(ordered[low]) + weight * Fraction(ordered[high]))

    tail = (1 - confidence) / 2
    return [quantile(tail), quantile(1 - tail)]
