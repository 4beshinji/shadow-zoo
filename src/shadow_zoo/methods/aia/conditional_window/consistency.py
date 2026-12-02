"""Separate coherent time distributions from direct AIA hit-window heads."""

from __future__ import annotations

import math

import numpy as np

from shadow_zoo.methods.aia.conditional_window.distribution import (
    TimeDistributionBatch,
    window_probability,
)
from shadow_zoo.methods.common.aia_contracts import CandidateBatch, validate_candidate_batch


def distribution_window_heads(
    distributions: tuple[TimeDistributionBatch, ...],
    candidates: CandidateBatch,
    *,
    tau: float,
) -> np.ndarray:
    """Compute group-conditional candidate hits from four full distributions."""
    validate_candidate_batch(candidates)
    if (
        len(distributions) != 4
        or not isinstance(tau, (int, float))
        or not math.isfinite(tau)
        or tau < 0
    ):
        raise ValueError("Four distributions and a valid hit tolerance are required")
    n, k = candidates.values.shape
    result = np.zeros((n, 4, k), dtype=float)
    for group, distribution in enumerate(distributions):
        if distribution.query_ids != candidates.query_ids:
            raise ValueError("Distribution and candidate query IDs differ")
        for index in range(k):
            result[:, group, index] = window_probability(
                distribution, candidates.values[:, index], tau=tau
            )
    result *= candidates.valid[:, None, :]
    if not np.isfinite(result).all() or ((result < 0) | (result > 1)).any():
        raise ValueError("Invalid distribution-derived window heads")
    return result


def validate_time_prediction_route(
    window_hit: np.ndarray,
    candidates: CandidateBatch,
    *,
    source: str,
    posterior_monte_carlo: bool,
    distributions: tuple[TimeDistributionBatch, ...] | None,
    tau: float,
) -> dict:
    """Require a full time distribution whenever posterior sampling is requested."""
    validate_candidate_batch(candidates)
    n, k = candidates.values.shape
    heads = np.asarray(window_hit, float)
    if (
        heads.shape != (n, 4, k)
        or not np.isfinite(heads).all()
        or ((heads < 0) | (heads > 1)).any()
        or np.any(heads[~np.broadcast_to(candidates.valid[:, None, :], heads.shape)] != 0)
        or not isinstance(posterior_monte_carlo, bool)
        or not isinstance(tau, (int, float))
        or not math.isfinite(tau)
        or tau < 0
    ):
        raise ValueError("Invalid candidate window heads")
    if source not in ("distribution", "direct_head"):
        raise ValueError("Unknown time prediction route")
    if source == "distribution" or posterior_monte_carlo:
        if distributions is None:
            raise ValueError("Posterior sampling needs a coherent time distribution")
        coherent = distribution_window_heads(distributions, candidates, tau=tau)
        if source == "distribution" and not np.allclose(heads, coherent, atol=1e-12, rtol=0):
            raise ValueError("Window heads disagree with the time distribution")
    elif distributions is not None:
        distribution_window_heads(distributions, candidates, tau=tau)
    return {
        "source": source,
        "posterior_monte_carlo": posterior_monte_carlo,
        "time_distribution_available": distributions is not None,
        "candidate_probability_sum_is_pmf": False,
    }
