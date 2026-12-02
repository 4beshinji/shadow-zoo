"""A7-R rare expert: hierarchical shrinkage of a local rare estimate.

Inference consumes only visible QI and C/background features. A local estimate
is shrunk smoothly toward a global prior by the local effective sample size;
zero support falls back to the prior instead of deciding "not rare".
"""

from __future__ import annotations

import numpy as np

from shadow_zoo.methods.aia.conditional_window.consistency import distribution_window_heads
from shadow_zoo.methods.aia.conditional_window.distribution import (
    TimeDistributionBatch,
    validate_time_distribution,
)
from shadow_zoo.methods.common.aia_contracts import CandidateBatch

GROUP_ORDER = ("common_member", "common_control", "rare_member", "rare_control")


def map_joint_group_probability(
    predicted: np.ndarray,
    classes: np.ndarray,
    *,
    fallback_prior: np.ndarray,
    class_support: dict[int, int],
    minimum_support: int,
) -> tuple[np.ndarray, dict]:
    """Map a classifier's classes_ to the fixed four-group order or use prior."""
    values = np.asarray(predicted, dtype=float)
    labels = tuple(classes)
    prior = np.asarray(fallback_prior, dtype=float)
    if (
        values.ndim != 2
        or len(values) == 0
        or values.shape[1] != len(labels)
        or not labels
        or len(set(labels)) != len(labels)
        or any(
            not isinstance(label, (int, np.integer)) or label not in range(4) for label in labels
        )
        or prior.shape != (4,)
        or not isinstance(minimum_support, int)
        or minimum_support < 0
        or not isinstance(class_support, dict)
        or set(class_support) != set(range(4))
        or any(
            not isinstance(count, (int, np.integer)) or count < 0
            for count in class_support.values()
        )
    ):
        raise ValueError("Invalid four-group class schema")
    if (
        not np.isfinite(values).all()
        or (values < 0).any()
        or not np.allclose(values.sum(axis=1), 1.0, rtol=0, atol=1e-12)
        or not np.isfinite(prior).all()
        or (prior < 0).any()
        or not np.isclose(prior.sum(), 1.0, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid four-group probabilities or fallback prior")
    unsupported = [
        index
        for index in range(4)
        if index not in labels or class_support[index] < max(1, minimum_support)
    ]
    diagnostics = {
        "group_order": list(GROUP_ORDER),
        "model_classes": [int(label) for label in labels],
        "class_support": {GROUP_ORDER[index]: class_support[index] for index in range(4)},
        "minimum_support": minimum_support,
        "unsupported_groups": [GROUP_ORDER[index] for index in unsupported],
        "fallback": bool(unsupported),
    }
    if unsupported:
        return np.broadcast_to(prior, (len(values), 4)).copy(), diagnostics
    mapped = np.zeros((len(values), 4), dtype=float)
    for column, label in enumerate(labels):
        mapped[:, label] = values[:, column]
    return mapped, diagnostics


def rare_probability_from_joint(group_probability: np.ndarray) -> np.ndarray:
    """Marginalize the two rare groups from a valid joint four-group head."""
    values = np.asarray(group_probability, dtype=float)
    if (
        values.ndim != 2
        or values.shape[1] != 4
        or not len(values)
        or not np.isfinite(values).all()
        or (values < 0).any()
        or not np.allclose(values.sum(axis=1), 1.0, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid joint group probability")
    return values[:, 2] + values[:, 3]


def effective_sample_size(weights: np.ndarray) -> np.ndarray:
    """``(sum w)^2 / sum w^2`` per row; a local support indicator, not independence."""
    w = np.asarray(weights, dtype=float)
    if w.ndim != 2 or not np.isfinite(w).all() or (w < 0).any():
        raise ValueError("Invalid neighborhood weights")
    denominator = (w**2).sum(axis=1)
    numerator = w.sum(axis=1) ** 2
    return np.where(denominator > 0, numerator / np.maximum(denominator, 1e-12), 0.0)


def shrink_probability(local, global_prior, n_eff, *, alpha: float):
    """Shrink a local probability toward a global prior by effective support."""
    p, g, n = np.broadcast_arrays(
        np.asarray(local, dtype=float),
        np.asarray(global_prior, dtype=float),
        np.asarray(n_eff, dtype=float),
    )
    if not np.isfinite(alpha) or alpha <= 0:
        raise ValueError("alpha must be positive")
    if not all(np.isfinite(x).all() for x in (p, g, n)):
        raise ValueError("Nonfinite shrinkage input")
    if ((p < 0) | (p > 1) | (g < 0) | (g > 1) | (n < 0)).any():
        raise ValueError("Invalid probabilities/support")
    return (n * p + alpha * g) / (n + alpha)


def estimate_rare_probability(
    local_rate: np.ndarray,
    local_support: np.ndarray,
    global_rate: float,
    *,
    alpha: float,
) -> np.ndarray:
    """Local rare rate shrunk to the global rate with the given alpha."""
    if not 0 <= global_rate <= 1:
        raise ValueError("Invalid global rare rate")
    return shrink_probability(
        local_rate, np.full(np.shape(local_rate), global_rate), local_support, alpha=alpha
    )


def shrink_cells(
    local: np.ndarray,
    parent: np.ndarray,
    n_eff: np.ndarray,
    *,
    alpha: float,
) -> np.ndarray:
    """Shrink aligned per-query cell mass toward its parent distribution."""
    p = np.asarray(local, dtype=float)
    g = np.asarray(parent, dtype=float)
    n = np.asarray(n_eff, dtype=float)
    if p.ndim != 2 or min(p.shape) == 0 or g.shape != p.shape or n.shape != (len(p),):
        raise ValueError("Invalid shrinkage shape")
    if (
        not np.isfinite(p).all()
        or not np.isfinite(g).all()
        or not np.isfinite(n).all()
        or not np.isfinite(alpha)
        or alpha <= 0
        or (n < 0).any()
        or (p < 0).any()
        or (g < 0).any()
        or not np.allclose(p.sum(axis=1), 1, rtol=0, atol=1e-12)
        or not np.allclose(g.sum(axis=1), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid shrinkage mass, support or alpha")
    shrunk = (n[:, None] * p + alpha * g) / (n[:, None] + alpha)
    shrunk[n == 0] = g[n == 0]
    return shrunk


def hierarchical_shrink_time_distribution(
    global_distribution: TimeDistributionBatch,
    block_distribution: TimeDistributionBatch,
    local_distribution: TimeDistributionBatch,
    block_support: np.ndarray,
    local_support: np.ndarray,
    *,
    alpha_block: float,
    alpha_local: float,
) -> tuple[TimeDistributionBatch, dict]:
    """Shrink global to sex/prefecture block, then to a local QI estimate."""
    batches = (global_distribution, block_distribution, local_distribution)
    for batch in batches:
        validate_time_distribution(batch)
        if (
            batch.query_ids != global_distribution.query_ids
            or not np.array_equal(batch.bin_edges, global_distribution.bin_edges)
            or not np.array_equal(batch.atom_times, global_distribution.atom_times)
        ):
            raise ValueError("Hierarchy distributions use different query or time coordinates")
    cell_mass = [np.concatenate((batch.bin_mass, batch.atom_mass), axis=1) for batch in batches]
    block = shrink_cells(cell_mass[1], cell_mass[0], block_support, alpha=alpha_block)
    local = shrink_cells(cell_mass[2], block, local_support, alpha=alpha_local)
    bin_count = global_distribution.bin_mass.shape[1]
    result = TimeDistributionBatch(
        global_distribution.query_ids,
        global_distribution.bin_edges,
        local[:, :bin_count],
        global_distribution.atom_times,
        local[:, bin_count:],
        {},
    )
    validate_time_distribution(result)
    block_n = np.asarray(block_support, dtype=float)
    local_n = np.asarray(local_support, dtype=float)
    diagnostics = {
        "query_ids": list(result.query_ids),
        "parent_levels": ["global", "sex_prefecture_block", "qi_local"],
        "block_n_eff": block_n.tolist(),
        "local_n_eff": local_n.tolist(),
        "block_local_fraction": (block_n / (block_n + alpha_block)).tolist(),
        "qi_local_fraction": (local_n / (local_n + alpha_local)).tolist(),
        "alpha_block": alpha_block,
        "alpha_local": alpha_local,
    }
    return result, diagnostics


def soft_rare_time_distribution(
    common: TimeDistributionBatch,
    rare: TimeDistributionBatch,
    group_probability: np.ndarray,
    query_ids: tuple[str, ...],
) -> TimeDistributionBatch:
    """Mix common and rare time mass by the rare marginal of a joint head."""
    for batch in (common, rare):
        validate_time_distribution(batch)
    if (
        common.query_ids != rare.query_ids
        or common.query_ids != tuple(query_ids)
        or not np.array_equal(common.bin_edges, rare.bin_edges)
        or not np.array_equal(common.atom_times, rare.atom_times)
    ):
        raise ValueError("Common and rare distributions use different query or time coordinates")
    rare_probability = rare_probability_from_joint(group_probability)
    if len(rare_probability) != len(common.query_ids):
        raise ValueError("Group probability query coverage mismatch")
    if np.all(rare_probability == 0):
        return common
    if np.all(rare_probability == 1):
        return rare
    common_fraction = 1 - rare_probability[:, None]
    rare_fraction = rare_probability[:, None]
    result = TimeDistributionBatch(
        common.query_ids,
        common.bin_edges,
        common_fraction * common.bin_mass + rare_fraction * rare.bin_mass,
        common.atom_times,
        common_fraction * common.atom_mass + rare_fraction * rare.atom_mass,
        {},
    )
    validate_time_distribution(result)
    return result


def soft_rare_prediction_heads(
    common: TimeDistributionBatch,
    rare: TimeDistributionBatch,
    group_distributions: tuple[TimeDistributionBatch, ...],
    group_probability: np.ndarray,
    candidates: CandidateBatch,
    *,
    tau: float = 0.5,
) -> tuple[TimeDistributionBatch, np.ndarray]:
    """Keep the soft time expert and four group-conditional candidate hits separate."""
    overall = soft_rare_time_distribution(
        common,
        rare,
        group_probability,
        candidates.query_ids,
    )
    for distribution in group_distributions:
        validate_time_distribution(distribution)
        if (
            distribution.query_ids != overall.query_ids
            or not np.array_equal(distribution.bin_edges, overall.bin_edges)
            or not np.array_equal(distribution.atom_times, overall.atom_times)
        ):
            raise ValueError("Group distribution uses different query or time coordinates")
    conditional_hits = distribution_window_heads(group_distributions, candidates, tau=tau)
    return overall, conditional_hits
