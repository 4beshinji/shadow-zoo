"""A6 population-level AIA objective and group tensor contracts.

Group order is fixed as common_member, common_control, rare_member, rare_control,
matching the existing ``2*is_rare + (label==control)`` encoding. The plug-in
group score feeds predicted hit and group counts into the reference
``expected_score``; it is a surrogate, not the official pair score."""

from __future__ import annotations

import numpy as np

from shadow_zoo.methods.aia.answer_objective.population import expected_score
from shadow_zoo.methods.common.aia_contracts import CandidateBatch, validate_candidate_batch

GROUP_ORDER = ("common_member", "common_control", "rare_member", "rare_control")


def map_group_classes(
    probability: np.ndarray,
    classes: np.ndarray,
    *,
    missing_prior: np.ndarray | None = None,
) -> np.ndarray:
    """Map sklearn class columns to four groups; require an explicit missing prior."""
    raw = np.asarray(probability, dtype=float)
    labels = np.asarray(classes)
    if (
        raw.ndim != 2
        or not len(raw)
        or labels.ndim != 1
        or raw.shape[1] != len(labels)
        or not np.isfinite(raw).all()
        or (raw < 0).any()
        or not np.allclose(raw.sum(axis=1), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid group classifier probabilities/classes")
    indices = []
    for label in labels:
        if isinstance(label, (int, np.integer)) and 0 <= label < 4:
            index = int(label)
        elif isinstance(label, str) and label in GROUP_ORDER:
            index = GROUP_ORDER.index(label)
        else:
            raise ValueError("Unknown group classifier class")
        indices.append(index)
    if len(set(indices)) != len(indices):
        raise ValueError("Duplicate group classifier class")
    result = np.zeros((len(raw), 4))
    if len(indices) < 4:
        if missing_prior is None:
            raise ValueError("Missing group class requires a declared prior")
        prior = np.asarray(missing_prior, dtype=float)
        if (
            prior.shape != (4,)
            or not np.isfinite(prior).all()
            or (prior < 0).any()
            or not np.isclose(prior.sum(), 1, atol=1e-12)
        ):
            raise ValueError("Invalid missing group prior")
        missing = [index for index in range(4) if index not in indices]
        result[:, missing] = prior[missing]
        raw = raw * (1 - prior[missing].sum())
    result[:, indices] = raw
    return result


def validate_group_tensors(p: np.ndarray, g: np.ndarray, candidates: CandidateBatch) -> None:
    """Reject malformed probability tensors instead of silently clipping them."""
    validate_candidate_batch(candidates)
    n, k = candidates.values.shape
    p = np.asarray(p, dtype=float)
    g = np.asarray(g, dtype=float)
    if p.shape != (n, 4, k):
        raise ValueError("Group hit probability shape mismatch")
    if g.shape != (n, 4):
        raise ValueError("Group probability shape mismatch")
    if not np.isfinite(p).all() or not np.isfinite(g).all():
        raise ValueError("Nonfinite group probability")
    if ((p < 0) | (p > 1)).any():
        raise ValueError("Hit probability outside [0, 1]")
    if (g < 0).any() or not np.allclose(g.sum(axis=1), 1.0, rtol=0, atol=1e-12):
        raise ValueError("Group probabilities must be nonnegative and sum to one")


def group_contribution(p: np.ndarray, g: np.ndarray) -> np.ndarray:
    """Expected group hit contribution ``P * G[:, :, None]`` of shape (n, 4, k)."""
    return np.asarray(p, dtype=float) * np.asarray(g, dtype=float)[:, :, None]


def plugin_group_score(p: np.ndarray, g: np.ndarray, candidates: CandidateBatch, chosen) -> float:
    """Plug-in surrogate: ``score(E[group hits], E[group counts])``."""
    validate_group_tensors(p, g, candidates)
    chosen = np.asarray(chosen, dtype=np.int64)
    n = len(candidates.query_ids)
    if chosen.shape != (n,):
        raise ValueError("Chosen action shape mismatch")
    if ((chosen < 0) | (chosen >= candidates.values.shape[1])).any():
        raise ValueError("Chosen action out of range")
    if not candidates.valid[np.arange(n), chosen].all():
        raise ValueError("Chosen action must be valid")
    contribution = group_contribution(p, g)
    totals = contribution[np.arange(n), :, chosen].sum(axis=0)
    counts = np.asarray(g, dtype=float).sum(axis=0)
    return float(expected_score(totals, counts))
